# -*- coding: utf-8 -*-
import itertools
import json
import os
import re
import threading
import time
import atexit
from .diagnostic_context import get_logger
from concurrent.futures import ThreadPoolExecutor

from .client import CENTER_TRANSPORTS, CfquantError, create_rpc_client
from .config import get_config
from .channels import channels_for_bridge, normalize_bridge_id
from .protocol import new_id
from .rpc_timing import timed_sdk_call, timing_options
from .order_meta import positive_order_id
from .order_identity import prepare_order_remark, order_remark_key, is_unique_order_remark
from . import xtconstant
from .stock_connect import connect_account_type, validate_connect_order
from .xttype import (
    CreditAssure,
    CreditSloCode,
    CreditSubjects,
    DictObject,
    StkCompacts,
    XtAccountInfo,
    XtCreditDetail,
    XtAsset,
    XtAccountStatus,
    XtBankTransferResponse,
    XtCancelOrderResponse,
    XtCancelError,
    XtCreditDeal,
    XtCreditOrder,
    XtOrder,
    XtOrderError,
    XtOrderResponse,
    XtPosition,
    XtPositionStatistics,
    XtSmtAppointmentResponse,
    XtTrade,
    filter_cancelable_orders,
    to_objects,
)


# QMT reports a failed cancel through orderError_callback as bare text, for example
# "委托 [1000000001] 撤单失败，原因：当前委托状态[已成]不可撤". The bracketed value is the
# order's contract number (order_sysid), not an error code.
_CANCEL_FAILURE_TEXT = re.compile(r"委托\s*\[([^\[\]\s]+)\]\s*撤单失败")

_trade_client = None
_trade_client_lock = threading.Lock()
_account_bridge_cache = {}
_account_bridge_lock = threading.RLock()
_session_id_seq = itertools.count(1)
_session_id_lock = threading.Lock()

# The wire bridge represents native QMT objects as dictionaries so they can
# cross the process boundary. Restore the public xtquant object contract for
# query methods whose native API returns typed objects. Query methods absent
# from this table intentionally keep the bridge's native dict/list shape.
_COMPAT_QUERY_OBJECT_TYPES = {
    "query_account_info": XtAccountInfo,
    "query_account_infos": XtAccountInfo,
    "query_account_status": XtAccountStatus,
    "query_position_statistics": XtPositionStatistics,
    "query_credit_detail": XtCreditDetail,
    "query_stk_compacts": StkCompacts,
    "query_credit_subjects": CreditSubjects,
    "query_credit_slo_code": CreditSloCode,
    "query_credit_assure": CreditAssure,
    "query_secu_account": DictObject,
    "query_bank_info": DictObject,
    "query_bank_amount": DictObject,
    "query_bank_transfer_stream": DictObject,
}


_COMPAT_TRANSFER_RESULT_METHODS = {
    "bank_transfer_in",
    "bank_transfer_out",
    "fund_transfer",
    "secu_transfer",
    "ctp_transfer_future_to_option",
    "ctp_transfer_option_to_future",
}


_MISSING = object()


def _result_field(value, *names):
    if value is None:
        return _MISSING
    for name in names:
        if isinstance(value, dict) and name in value:
            return value.get(name)
        try:
            return getattr(value, name)
        except AttributeError:
            pass
    return _MISSING


def _restore_transfer_result(result):
    if isinstance(result, (list, tuple)) and len(result) >= 2:
        return (result[0], result[1])
    success = _result_field(result, "success", "m_bSuccess", "ok", "accepted")
    msg = _result_field(result, "msg", "m_strMsg", "m_strError", "message", "error", "error_msg")
    if success is not _MISSING or msg is not _MISSING:
        return (
            False if success is _MISSING else success,
            "" if msg is _MISSING else msg,
        )
    return result


def _async_transfer_response(method, result, seq):
    if method not in _COMPAT_TRANSFER_RESULT_METHODS:
        return result
    if isinstance(result, (list, tuple)) and len(result) >= 2:
        return {"seq": seq, "success": result[0], "msg": result[1]}
    if isinstance(result, dict):
        data = dict(result)
        data.setdefault("seq", seq)
        return data
    if hasattr(result, "__dict__"):
        data = dict(vars(result))
        data.setdefault("seq", seq)
        return data
    return result


def _restore_compat_query_result(method, result):
    if method in _COMPAT_TRANSFER_RESULT_METHODS:
        return _restore_transfer_result(result)
    query_type = _COMPAT_QUERY_OBJECT_TYPES.get(method)
    return to_objects(result, query_type) if query_type else result


def get_trade_client():
    global _trade_client

    with _trade_client_lock:
        if _trade_client is None:
            _trade_client = _new_trade_client()
        return _trade_client


def close_trade_client():
    global _trade_client

    with _trade_client_lock:
        client = _trade_client
        _trade_client = None
    if client is not None:
        try:
            client.close()
        except Exception:
            pass


def _trade_request(action, params=None, timeout=None):
    return get_trade_client().request(action, params or {}, timeout=timeout)


def _first_response_item(result):
    if result is None:
        return None
    if isinstance(result, list):
        return result[0] if result else None
    return result


def _truthy_param(value):
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(value)


def _async_cancel_result_failed(value):
    """Return whether a bridge result explicitly rejects an async cancel."""
    if isinstance(value, dict):
        if value.get("accepted") is False or value.get("seq") == -1:
            return True
        if "cancel_result" in value:
            return _async_cancel_result_failed(value.get("cancel_result"))
        if "request_result" in value:
            return _async_cancel_result_failed(value.get("request_result"))
        return False
    if value is None:
        return False
    if isinstance(value, bool):
        return not value
    if isinstance(value, (int, float)):
        return value < 0
    text = str(value).strip().lower()
    return text in ("-1", "false", "failed", "error", "none", "null")


def _account_type_value(account_type):
    if account_type is None or account_type == "":
        return xtconstant.SECURITY_ACCOUNT
    if isinstance(account_type, str):
        text = connect_account_type(account_type)
        if not text:
            return xtconstant.SECURITY_ACCOUNT
        if text.isdigit():
            return int(text)
        aliases = {
            "FUTURE": xtconstant.FUTURE_ACCOUNT,
            "FUTURE_ACCOUNT": xtconstant.FUTURE_ACCOUNT,
            "SECURITY": xtconstant.SECURITY_ACCOUNT,
            "SECURITY_ACCOUNT": xtconstant.SECURITY_ACCOUNT,
            "STOCK_ACCOUNT": xtconstant.SECURITY_ACCOUNT,
            "MARGIN": xtconstant.CREDIT_ACCOUNT,
            "CREDIT_ACCOUNT": xtconstant.CREDIT_ACCOUNT,
            "FUTURE_OPTION": xtconstant.FUTURE_OPTION_ACCOUNT,
            "FUTURE_OPTION_ACCOUNT": xtconstant.FUTURE_OPTION_ACCOUNT,
            "FUTUREOPTION": xtconstant.FUTURE_OPTION_ACCOUNT,
            "STOCK_OPTION": xtconstant.STOCK_OPTION_ACCOUNT,
            "STOCK_OPTION_ACCOUNT": xtconstant.STOCK_OPTION_ACCOUNT,
            "STOCKOPTION": xtconstant.STOCK_OPTION_ACCOUNT,
            "OPTION": xtconstant.STOCK_OPTION_ACCOUNT,
        }
        if text in aliases:
            return aliases[text]
        for int_type, str_type in xtconstant.ACCOUNT_TYPE_DICT.items():
            if text == str(str_type).upper():
                return int_type
    return account_type


def _attach_account_fields(value, account):
    if value is None:
        return None
    if isinstance(value, list):
        return [_attach_account_fields(item, account) for item in value]
    if not hasattr(value, "__dict__"):
        return value
    payload = _account_payload(account)
    account_id = str(payload.get("account_id") or "").strip()
    if account_id:
        setattr(value, "account_id", account_id)
    elif getattr(value, "account_id", None) in (None, ""):
        setattr(value, "account_id", "")
    setattr(value, "account_type", _account_type_value(payload.get("account_type", xtconstant.SECURITY_ACCOUNT)))
    return value


def _next_session_id():
    with _session_id_lock:
        return os.getpid() * 1000000 + next(_session_id_seq)


def _normalize_session_id(session_id):
    if session_id is None:
        return _next_session_id()
    if isinstance(session_id, str):
        text = session_id.strip()
        if not text:
            return _next_session_id()
        try:
            session_id = int(text)
        except Exception:
            return _next_session_id()
    try:
        session_id = int(session_id)
    except Exception:
        return _next_session_id()
    return session_id if session_id > 0 else _next_session_id()


def _new_trade_client(client_id=None, bridge_id=None):
    cfg = get_config()
    bridge_id = normalize_bridge_id(bridge_id or cfg.get("bridge_id"))
    trade_channel = channels_for_bridge(bridge_id)["trade"]
    return create_rpc_client(
        request_channel=trade_channel,
        timeout=cfg["timeout"],
        client_id=client_id or new_id("trade_client"),
        bridge_id=bridge_id,
    )


atexit.register(close_trade_client)


class XtQuantTraderCallback(object):
    def on_connected(self):
        pass

    def on_disconnected(self):
        pass

    def on_account_status(self, status):
        pass

    def on_stock_asset(self, asset):
        pass

    def on_stock_order(self, order):
        pass

    def on_stock_trade(self, trade):
        pass

    def on_stock_position(self, position):
        pass

    def on_order_error(self, order_error):
        pass

    def on_cancel_error(self, cancel_error):
        pass

    def on_order_stock_async_response(self, response):
        pass

    def on_cancel_order_stock_async_response(self, response):
        pass

    def on_bank_transfer_async_response(self, response):
        pass

    def on_ctp_internal_transfer_async_response(self, response):
        pass

    def on_smt_appointment_async_response(self, response):
        pass


class XtQuantTrader(object):
    _seq = itertools.count(1)
    _event_types = {
        "on_connected": None,
        "on_disconnected": None,
        "on_account_status": XtAccountStatus,
        "on_stock_asset": XtAsset,
        "on_stock_order": XtOrder,
        "on_stock_trade": XtTrade,
        "on_stock_position": XtPosition,
        "on_order_error": XtOrderError,
        "on_cancel_error": XtCancelError,
        "on_order_stock_async_response": XtOrderResponse,
        "on_cancel_order_stock_async_response": XtCancelOrderResponse,
        "on_bank_transfer_async_response": XtBankTransferResponse,
        "on_ctp_internal_transfer_async_response": XtBankTransferResponse,
        "on_smt_appointment_async_response": XtSmtAppointmentResponse,
    }

    def __init__(self, path="", session_id=0, callback=None, account=None):
        self.path = path
        # 兼容 miniQMT：未显式传 session_id 或传 0 时，自动分配一个正整数标识。
        self.session_id = _normalize_session_id(session_id)
        self.callback = callback or XtQuantTraderCallback()
        self.account = account
        self.account_id = _account_id(account)
        self.bridge_id = normalize_bridge_id(_bridge_id_from_account(account) or get_config().get("bridge_id"))
        self.client_id = new_id("trade_client_%s" % _safe_client_part(self.account_id))
        self._client = None
        self._clients = {}
        self.connected = False
        self.last_connect_error = ""
        self.last_connect_error_type = ""
        self.last_connect_stage = ""
        self._registered_events = set()
        self._subscribed_accounts = {}
        self._subscription_lock = threading.RLock()
        self._subscription_stop = threading.Event()
        self._subscription_thread = None
        self._subscription_client = None
        self._subscription_errors = {}
        self._subscription_retries = {}
        self._subscription_probe_after = {}
        self._subscription_interval = 2.0
        self._subscription_timeout = 5.0
        self._pending_async_orders = []
        self._pending_async_orders_lock = threading.RLock()
        self._completed_async_order_seqs = {}
        self._pending_async_cancels = {}
        self._completed_async_cancel_seqs = {}
        self._pending_async_cancels_lock = threading.RLock()
        self.timeout = 0
        self.relaxed_response_order_enabled = True
        self._query_lock = threading.RLock()
        self._query_executor = None
        self._query_callback_executor = None
        self._queries_stopped = False
        self._query_generation = 0
        self._query_context = threading.local()
        # QMT may deliver a delayed partial-fill notification after the
        # terminal filled notification. Keep this local guard so consumers
        # never observe a state regression for the same order.
        self._order_terminal_statuses = {}
        self._order_terminal_statuses_lock = threading.RLock()
        # (account_id, order_sysid) -> (order_id, stock_code), from order callbacks.
        self._orders_by_sysid = {}
        self._orders_by_sysid_lock = threading.Lock()

    def start(self):
        with self._query_lock:
            self._queries_stopped = False
        self._get_client().start()
        self._register_trader_events()
        if self.account is not None and _subscription_key(self.account) not in self._subscribed_accounts:
            result = self.subscribe(self.account)
            if result is False or (isinstance(result, (int, float)) and result < 0):
                raise CfquantError("account subscription rejected: %s" % result,
                                   details={"code": "ACCOUNT_SUBSCRIPTION_REJECTED",
                                            "stage": "session_init", "dispatched": False})
        with self._subscription_lock:
            self._start_subscription_recovery()
        self.connected = True

    def stop(self):
        self._stop_query_workers()
        self._stop_subscription_recovery()
        was_connected = self.connected
        self.connected = False
        for payload in list(self._subscribed_accounts.values()):
            try:
                bridge_id = normalize_bridge_id(_bridge_id_from_params({"account": payload}) or self.bridge_id)
                client = self._clients.get(bridge_id)
                if client is not None and getattr(client, "_closed", False):
                    continue
                self._trade_request("xttrader.unsubscribe", {
                    "account": dict(payload),
                }, timeout=2)
            except Exception:
                pass
        self._subscribed_accounts.clear()
        self._subscription_errors.clear()
        self._subscription_retries.clear()
        self._subscription_probe_after.clear()
        with self._query_lock:
            clients = list(self._clients.values())
            self._client = None
            self._clients.clear()
            self._registered_events.clear()
        for client in clients:
            try:
                client.close()
            except Exception:
                pass
        if was_connected:
            self._emit_noarg_callback("on_disconnected")

    def connect(self):
        self.last_connect_error = ""
        self.last_connect_error_type = ""
        self.last_connect_stage = "start"
        error = None
        for attempt in range(2):
            try:
                if attempt:
                    self.last_connect_stage = "rebuild"
                    self._rebuild_connection()
                    self.last_connect_stage = "start"
                self.start()
                self.last_connect_stage = "ping"
                result = self._trade_request("cfquant.ping", timeout=3)
                if result is False or (isinstance(result, (int, float)) and result < 0):
                    raise CfquantError("cfquant ping rejected: %s" % result,
                                       details={"code": "SESSION_NOT_READY",
                                                "stage": "ping", "dispatched": False})
                self.connected = True
                self.last_connect_stage = ""
                self._emit_noarg_callback("on_connected")
                return 0
            except Exception as caught:
                error = caught
                self.connected = False
        self.last_connect_error = str(error) or repr(error)
        self.last_connect_error_type = type(error).__name__ if error is not None else "RuntimeError"
        return -1

    def disconnect(self):
        self.stop()
        return 0

    def register_callback(self, callback):
        self.callback = callback
        self._register_trader_events()

    def subscribe(self, account):
        account = self._resolve_account(account)
        payload = _account_payload(account)
        with self._subscription_lock:
            result = self._trade_request("xttrader.subscribe", {
                "account": payload,
            })
            if result is not False and not (isinstance(result, (int, float)) and result < 0):
                key = _subscription_key_from_payload(payload)
                self._subscribed_accounts[key] = payload
                self._subscription_errors.pop(key, None)
                self._subscription_retries.pop(key, None)
                self._start_subscription_recovery()
            return result

    def unsubscribe(self, account):
        account = self._resolve_account(account)
        payload = _account_payload(account)
        with self._subscription_lock:
            # Serialize with renewal and forget intent even if QMT is offline.
            # A later recovery must not undo an explicit unsubscribe.
            key = _subscription_key_from_payload(payload)
            self._subscribed_accounts.pop(key, None)
            self._subscription_errors.pop(key, None)
            self._subscription_retries.pop(key, None)
            self._subscription_probe_after.pop(key, None)
            return self._trade_request("xttrader.unsubscribe", {
                "account": payload,
            })

    def _start_subscription_recovery(self):
        # Called under _subscription_lock. Keep the original RPC clients and
        # handlers so reconnecting cannot duplicate user callback delivery.
        if not self._subscribed_accounts:
            return
        if self._subscription_thread is not None and self._subscription_thread.is_alive():
            return
        self._subscription_stop = threading.Event()
        self._subscription_thread = threading.Thread(
            target=self._recover_subscriptions, args=(self._subscription_stop,),
            name="cfquant-account-subscriptions", daemon=True,
        )
        self._subscription_thread.start()

    def _rebuild_connection(self):
        """Replace a stale transport while preserving desired subscriptions.

        Rebuilding is only used by an explicit connect(). It never replays
        orders or cancels; account subscriptions are idempotent registrations.
        """
        self._stop_subscription_recovery()
        with self._subscription_lock:
            payloads = [dict(payload) for payload in self._subscribed_accounts.values()]
            clients = list(self._clients.values())
            self._clients.clear()
            self._client = None
            self._registered_events.clear()
            self._subscribed_accounts.clear()
        for client in clients:
            try:
                client.close()
            except Exception:
                pass
        with self._query_lock:
            self._queries_stopped = False
        try:
            for payload in payloads:
                result = self.subscribe(payload)
                if result is False or (isinstance(result, (int, float)) and result < 0):
                    raise CfquantError("account subscription rejected after session rebuild: %s" % result,
                                       details={"code": "ACCOUNT_SUBSCRIPTION_REJECTED",
                                                "stage": "session_rebuild", "dispatched": False})
        except Exception:
            # Keep the desired subscription set so the background recovery
            # worker can retry after a temporary QMT/transport outage.
            with self._subscription_lock:
                for payload in payloads:
                    self._subscribed_accounts.setdefault(
                        _subscription_key_from_payload(payload), payload)
            raise

    def _renew_account_subscription(self, client, payload, key, stop, diagnostics):
        def request(action, params):
            diagnostics.clear()
            diagnostics["action"] = action
            return client.request(action, params, timeout=self._subscription_timeout,
                                  response_meta=diagnostics)

        # Old Web/QMT versions keep the original renewal protocol. Cache only
        # explicit unsupported-action responses, never timeouts or auth errors.
        if time.monotonic() >= self._subscription_probe_after.get(key, 0):
            try:
                result = request("cfquant.account_subscription_status", {"account": dict(payload)})
            except CfquantError as error:
                message = str(error).lower()
                if ("cfquant.account_subscription_status" not in message or
                        not message.startswith(("unsupported action:", "unsupported external center action:"))):
                    raise
                self._subscription_probe_after[key] = time.monotonic() + 60.0
            else:
                if not isinstance(result, dict) or type(result.get("subscribed")) is not bool:
                    raise CfquantError("invalid account subscription status response")
                if result["subscribed"]:
                    return 0
        if stop.is_set():
            return 0
        # Only missing registrations (or legacy peers) enter the ordered QMT
        # request pump. The probe itself must never mutate native QMT state.
        return request("xttrader.subscribe", {"account": dict(payload), "subscription_renewal": True})

    def _recover_subscriptions(self, stop):
        # QMT/Web can restart without disconnecting the user's Hub/TCP socket.
        # Check both callback registrations, not just a transport ping.
        # This never retries orders/cancels or replays historical events.
        while not stop.wait(self._subscription_interval):
            with self._subscription_lock:
                keys = list(self._subscribed_accounts)
            for key in keys:
                with self._subscription_lock:
                    if stop.is_set():
                        return
                    payload = self._subscribed_accounts.get(key)
                    if payload is None:
                        continue
                    retry = self._subscription_retries.get(key, {})
                    if time.monotonic() < retry.get('due', 0):
                        continue
                    diagnostics = {}
                    try:
                        bridge_id = _bridge_id_from_params({"account": payload}) or self.bridge_id
                        self._register_trader_events(bridge_id)
                        client = self._get_client(bridge_id)
                        self._subscription_client = client
                        if stop.is_set():
                            return
                        result = self._renew_account_subscription(client, payload, key, stop, diagnostics)
                        if stop.is_set():
                            return
                        if result is False or (isinstance(result, (int, float)) and result < 0):
                            raise CfquantError(
                                "account subscription rejected: %s" % result,
                                details={"code": "ACCOUNT_SUBSCRIPTION_REJECTED",
                                         "stage": "subscription_recovery", "dispatched": False})
                        if self._subscription_errors.pop(key, None) is not None:
                            get_logger(__name__).info("account callback subscription restored account=%s", key)
                        self._subscription_retries.pop(key, None)
                    except Exception as error:
                        if not stop.is_set():
                            detail = "%s: %s" % (type(error).__name__, error)
                            now = time.monotonic()
                            failures = min(retry.get('failures', 0) + 1, 6)
                            delay = min(30.0, self._subscription_interval * (2 ** (failures - 1)))
                            logged_at = retry.get('logged_at', 0)
                            if key not in self._subscription_errors or now - logged_at >= 30:
                                error_details = getattr(error, "error_details", {}) or {}
                                missing_bridge = (error_details.get("code") == "QMT_BRIDGE_NOT_CONNECTED" or
                                                  "QMT pipe bridge not connected for channel=" in str(error))
                                request_channel = error_details.get("request_channel", "")
                                if not request_channel and "not connected for channel=" in str(error):
                                    request_channel = str(error).split("not connected for channel=", 1)[1].split()[0].rstrip(";")
                                channel_state = error_details.get("channel_state") or {}
                                get_logger(__name__).warning(
                                    "account callback subscription recovery failed account=%s; retry in %.1fs: %s "
                                    "action=%s request_id=%s timeout=%.1fs rpc=%s web=%s "
                                    "code=%s request_channel=%s state=%s bridge_state=%s%s",
                                    key, delay, detail, diagnostics.get("action", "connect"),
                                    diagnostics.get("request_id", "-"), self._subscription_timeout,
                                    diagnostics.get("rpc", {}), diagnostics.get("web", {}),
                                    error_details.get("code") or ("QMT_BRIDGE_NOT_CONNECTED" if missing_bridge else "-"),
                                    request_channel or "-", "waiting_bridge" if missing_bridge else "retrying",
                                    channel_state.get("status", "unknown") if isinstance(channel_state, dict) else "unknown",
                                    "; check the bound QMT strategy and its request channel registration" if missing_bridge else "")
                                logged_at = now
                            self._subscription_errors[key] = detail
                            self._subscription_retries[key] = {
                                'failures': failures, 'due': now + delay, 'logged_at': logged_at,
                            }
                        # A missed renewal response does not prove disconnection.
                        # Keep all clients, pending RPCs and callback handlers.
                        # Each transport's receive loop/start() reconnects its own
                        # failed connection; the next renewal restores registration.
                    finally:
                        self._subscription_client = None

    def _stop_subscription_recovery(self):
        worker = self._subscription_thread
        if worker is None or worker is threading.current_thread():
            return
        self._subscription_stop.set()
        # TCP can be waiting for its connection handshake. Interrupt that work
        # before waiting, without taking the lock held by the renewal RPC.
        while worker.is_alive():
            client = self._subscription_client
            if client is not None:
                client.close()
            worker.join(0.05)
        self._subscription_thread = None

    def set_timeout(self, timeout=0):
        self.timeout = timeout
        if timeout:
            for client in self._clients.values():
                client.timeout = float(timeout)

    def set_relaxed_response_order_enabled(self, enabled):
        """RPC responses always bypass user callbacks to allow nested requests.

        False is accepted for source compatibility, but strict response ordering
        is not supported. It must not restore the receive-thread deadlock.
        """
        if not enabled:
            get_logger(__name__).warning(
                "cfquant always enables relaxed response ordering; False is ignored"
            )
        self.relaxed_response_order_enabled = True

    def sleep(self, time):
        import time as _time

        _time.sleep(time)

    def common_op_sync_with_seq(self, seq, callable):
        func = callable[0]
        args = callable[1:]
        return func(*args)

    def common_op_async_with_seq(self, seq, callable, callback):
        result = self.common_op_sync_with_seq(seq, callable)
        if callable_callback(callback):
            callback(result)
        return seq

    def order_stock(
        self,
        account,
        stock_code,
        order_type,
        order_volume,
        price_type,
        price,
        strategy_name="",
        order_remark="",
    ):
        result = self._trade_request("xttrader.order_stock", {
            "account": _account_payload(account),
            "stock_code": validate_connect_order({"stock_code": stock_code}, _account_payload(account).get("account_type")),
            "order_type": order_type,
            "order_volume": order_volume,
            "price_type": price_type,
            "price": price,
            "strategy_name": strategy_name,
            "order_remark": order_remark,
        })
        if isinstance(result, dict):
            return result.get("order_id", -1)
        return result

    def order_stock_async(self, account, stock_code, order_type, order_volume, price_type, price, strategy_name="", order_remark=""):
        seq = next(self._seq)
        request = {
            "account": _account_payload(account),
            "stock_code": validate_connect_order({"stock_code": stock_code}, _account_payload(account).get("account_type")),
            "order_type": order_type,
            "order_volume": order_volume,
            "price_type": price_type,
            "price": price,
            "strategy_name": strategy_name,
            "order_remark": order_remark,
            "seq": seq,
        }
        self._register_pending_async_order(request)
        try:
            result = self._trade_request("xttrader.order_stock_async", request)
        except Exception:
            self._discard_pending_async_order(seq)
            raise
        if isinstance(result, dict):
            if result.get("accepted") is False or result.get("seq") == -1:
                self._discard_pending_async_order(seq)
                return -1
        elif result == -1:
            self._discard_pending_async_order(seq)
            return -1
        return seq

    def cancel_order_stock(self, account, order_id):
        result = self._trade_request("xttrader.cancel_order_stock", {
            "account": _account_payload(account),
            "order_id": order_id,
        })
        if isinstance(result, dict):
            return result.get("cancel_result", -1)
        return result

    def cancel_order_stock_async(self, account, order_id):
        seq = next(self._seq)
        self._register_pending_async_cancel(seq)
        try:
            result = self._trade_request("xttrader.cancel_order_stock_async", {
                "account": _account_payload(account),
                "order_id": order_id,
                "seq": seq,
            })
        except Exception:
            self._discard_pending_async_cancel(seq)
            raise
        if _async_cancel_result_failed(result):
            self._discard_pending_async_cancel(seq)
            return -1
        return seq

    def cancel_order_stock_sysid(self, account, market, sysid):
        result = self._trade_request("xttrader.cancel_order_stock_sysid", {
            "account": _account_payload(account),
            "market": market,
            "sysid": sysid,
        })
        if isinstance(result, dict):
            return result.get("cancel_result", -1)
        return result

    def cancel_order_stock_sysid_async(self, account, market, sysid):
        seq = next(self._seq)
        self._register_pending_async_cancel(seq)
        try:
            result = self._trade_request("xttrader.cancel_order_stock_sysid_async", {
                "account": _account_payload(account),
                "market": market,
                "sysid": sysid,
                "seq": seq,
            })
        except Exception:
            self._discard_pending_async_cancel(seq)
            raise
        if _async_cancel_result_failed(result):
            self._discard_pending_async_cancel(seq)
            return -1
        return seq

    @timed_sdk_call
    def query_stock_asset(self, account, *, response_meta=None):
        result = self._trade_request("xttrader.query_stock_asset", {
            "account": _account_payload(account),
        }, **timing_options(response_meta))
        return _attach_account_fields(XtAsset.from_any(_first_response_item(result)), account)

    def query_stock_asset_async(self, account, callback, *, response_meta=None):
        return self._submit_query(self.query_stock_asset, (_account_payload(account),), callback,
                                  **timing_options(response_meta))

    @timed_sdk_call
    def query_stock_orders(self, account, cancelable_only=False, *, response_meta=None):
        cancelable_only = _truthy_param(cancelable_only)
        result = self._trade_request("xttrader.query_stock_orders", {
            "account": _account_payload(account),
            "cancelable_only": cancelable_only,
        }, **timing_options(response_meta))
        order_type = XtCreditOrder if _account_type_value(_account_payload(account).get("account_type")) == xtconstant.CREDIT_ACCOUNT else XtOrder
        orders = to_objects(result, order_type)
        if cancelable_only:
            orders = filter_cancelable_orders(orders)
        return _attach_account_fields(orders, account)

    def query_stock_orders_async(self, account, callback, cancelable_only=False, *, response_meta=None):
        return self._submit_query(self.query_stock_orders, (_account_payload(account), cancelable_only), callback,
                                  **timing_options(response_meta))

    @timed_sdk_call
    def query_stock_order(self, account, order_id, *, response_meta=None):
        orders = self.query_stock_orders(account, **timing_options(response_meta)) or []
        target_order_id = str(order_id)
        for order in orders:
            if str(getattr(order, "order_id", "")) == target_order_id:
                return order
            if str(getattr(order, "m_strOrderSysID", "")) == target_order_id:
                return order
            if str(getattr(order, "order_sysid", "")) == target_order_id:
                return order
        return None

    @timed_sdk_call
    def query_stock_trades(self, account, *, response_meta=None):
        result = self._trade_request("xttrader.query_stock_trades", {
            "account": _account_payload(account),
        }, **timing_options(response_meta))
        trade_type = XtCreditDeal if _account_type_value(_account_payload(account).get("account_type")) == xtconstant.CREDIT_ACCOUNT else XtTrade
        return _attach_account_fields(to_objects(result, trade_type), account)

    def query_stock_trades_async(self, account, callback, *, response_meta=None):
        return self._submit_query(self.query_stock_trades, (_account_payload(account),), callback,
                                  **timing_options(response_meta))

    @timed_sdk_call
    def query_stock_positions(self, account, *, response_meta=None):
        result = self._trade_request("xttrader.query_stock_positions", {
            "account": _account_payload(account),
        }, **timing_options(response_meta))
        return _attach_account_fields(to_objects(result, XtPosition), account)

    def query_stock_positions_async(self, account, callback, *, response_meta=None):
        return self._submit_query(self.query_stock_positions, (_account_payload(account),), callback,
                                  **timing_options(response_meta))

    @timed_sdk_call
    def query_stock_position(self, account, stock_code, *, response_meta=None):
        positions = self.query_stock_positions(account, **timing_options(response_meta)) or []
        for position in positions:
            if getattr(position, "stock_code", None) == stock_code:
                return position
            qmt_code = "%s.%s" % (getattr(position, "m_strInstrumentID", ""), getattr(position, "m_strExchangeID", ""))
            if qmt_code == stock_code:
                return position
        return None

    def query_account_info(self):
        return self._compat_request("query_account_info")

    def query_account_infos(self):
        return self._compat_request("query_account_infos")

    def query_account_infos_async(self, callback):
        return self._async_compat_request("query_account_infos", {}, callback)

    def query_account_status(self):
        return self._compat_request("query_account_status")

    def query_account_status_async(self, callback):
        return self._async_compat_request("query_account_status", {}, callback)

    def query_com_fund(self, account):
        return self._compat_account_request("query_com_fund", account)

    def query_com_position(self, account):
        return self._compat_account_request("query_com_position", account)

    def get_hkt_exchange_rate(self, account):
        """Return QMT's Stock Connect reference rates without synthesizing FX values."""
        payload = _account_payload(account)
        if connect_account_type(payload.get("account_type")) not in ("HUGANGTONG", "SHENGANGTONG"):
            raise ValueError("get_hkt_exchange_rate requires a Stock Connect account")
        return self._trade_request("xttrader.get_hkt_exchange_rate", {"account": payload})

    def query_position_statistics(self, account):
        return self._compat_account_request("query_position_statistics", account)

    def query_secu_account(self, account):
        return self._compat_account_request("query_secu_account", account)

    def query_credit_detail(self, account):
        return self._compat_account_request("query_credit_detail", account)

    def query_credit_detail_async(self, account, callback):
        return self._async_compat_request("query_credit_detail", self._account_params(account), callback)

    def query_credit_subjects(self, account):
        return self._compat_account_request("query_credit_subjects", account)

    def query_credit_subjects_async(self, account, callback):
        return self._async_compat_request("query_credit_subjects", self._account_params(account), callback)

    def query_credit_slo_code(self, account):
        return self._compat_account_request("query_credit_slo_code", account)

    def query_credit_slo_code_async(self, account, callback):
        return self._async_compat_request("query_credit_slo_code", self._account_params(account), callback)

    def query_credit_assure(self, account):
        return self._compat_account_request("query_credit_assure", account)

    def query_credit_assure_async(self, account, callback):
        return self._async_compat_request("query_credit_assure", self._account_params(account), callback)

    def query_stk_compacts(self, account):
        return self._compat_account_request("query_stk_compacts", account)

    def query_stk_compacts_async(self, account, callback):
        return self._async_compat_request("query_stk_compacts", self._account_params(account), callback)

    def query_ipo_data(self):
        return self._compat_request("query_ipo_data")

    def query_ipo_data_async(self, callback):
        return self._async_compat_request("query_ipo_data", {}, callback)

    def query_new_purchase_limit(self, account):
        return self._compat_account_request("query_new_purchase_limit", account)

    def query_new_purchase_limit_async(self, account, callback):
        return self._async_compat_request("query_new_purchase_limit", self._account_params(account), callback)

    def query_bank_info(self, account):
        return self._compat_account_request("query_bank_info", account)

    def query_bank_amount(self, account, bank_no, bank_account, bank_pwd):
        return self._compat_account_request("query_bank_amount", account, [bank_no, bank_account, bank_pwd])

    def query_bank_transfer_stream(self, account, start_date, end_date, bank_no="", bank_account=""):
        return self._compat_account_request("query_bank_transfer_stream", account, [start_date, end_date, bank_no, bank_account])

    def bank_transfer_in(self, account, bank_no, bank_account, balance, bank_pwd="", fund_pwd=""):
        return self._compat_account_request("bank_transfer_in", account, [bank_no, bank_account, balance, bank_pwd, fund_pwd])

    def bank_transfer_in_async(self, account, bank_no, bank_account, balance, bank_pwd="", fund_pwd=""):
        return self._async_compat_request(
            "bank_transfer_in",
            self._account_params(account, [bank_no, bank_account, balance, bank_pwd, fund_pwd]),
            self._object_callback("on_bank_transfer_async_response", XtBankTransferResponse),
        )

    def bank_transfer_out(self, account, bank_no, bank_account, balance, bank_pwd="", fund_pwd=""):
        return self._compat_account_request("bank_transfer_out", account, [bank_no, bank_account, balance, bank_pwd, fund_pwd])

    def bank_transfer_out_async(self, account, bank_no, bank_account, balance, bank_pwd="", fund_pwd=""):
        return self._async_compat_request(
            "bank_transfer_out",
            self._account_params(account, [bank_no, bank_account, balance, bank_pwd, fund_pwd]),
            self._object_callback("on_bank_transfer_async_response", XtBankTransferResponse),
        )

    def fund_transfer(self, account, transfer_direction, price):
        return self._compat_account_request("fund_transfer", account, [transfer_direction, price])

    def secu_transfer(self, account, transfer_direction, stock_code, volume, transfer_type):
        return self._compat_account_request("secu_transfer", account, [transfer_direction, stock_code, volume, transfer_type])

    def ctp_transfer_future_to_option(self, opt_account_id, ft_account_id, balance):
        return self._compat_request("ctp_transfer_future_to_option", {"args": [opt_account_id, ft_account_id, balance]})

    def ctp_transfer_future_to_option_async(self, opt_account_id, ft_account_id, balance):
        return self._async_compat_request(
            "ctp_transfer_future_to_option",
            {"args": [opt_account_id, ft_account_id, balance]},
            self._object_callback("on_ctp_internal_transfer_async_response", XtBankTransferResponse),
        )

    def ctp_transfer_option_to_future(self, opt_account_id, ft_account_id, balance):
        return self._compat_request("ctp_transfer_option_to_future", {"args": [opt_account_id, ft_account_id, balance]})

    def ctp_transfer_option_to_future_async(self, opt_account_id, ft_account_id, balance):
        return self._async_compat_request(
            "ctp_transfer_option_to_future",
            {"args": [opt_account_id, ft_account_id, balance]},
            self._object_callback("on_ctp_internal_transfer_async_response", XtBankTransferResponse),
        )

    def query_data(self, account, result_path, data_type, start_time=None, end_time=None, user_param={}):
        return self._compat_account_request("query_data", account, [os.fsdecode(result_path), data_type, start_time, end_time, user_param])

    def export_data(self, account, result_path, data_type, start_time=None, end_time=None, user_param={}):
        return self._compat_account_request("export_data", account, [os.fsdecode(result_path), data_type, start_time, end_time, user_param])

    def sync_transaction_from_external(self, operation, data_type, account, deal_list):
        return self._compat_account_request("sync_transaction_from_external", account, [operation, data_type, deal_list])

    def smt_query_compact(self, account):
        return self._compat_account_request("smt_query_compact", account)

    def smt_query_order(self, account):
        return self._compat_account_request("smt_query_order", account)

    def smt_query_quoter(self, account):
        return self._compat_account_request("smt_query_quoter", account)

    def smt_appointment_order_async(self, account, order_code, date, amount, apply_rate):
        return self._async_compat_request(
            "smt_appointment_order",
            self._account_params(account, [order_code, date, amount, apply_rate]),
            self._object_callback("on_smt_appointment_async_response", XtSmtAppointmentResponse),
        )

    def smt_appointment_cancel_async(self, account, apply_id):
        return self._async_compat_request(
            "smt_appointment_cancel",
            self._account_params(account, [apply_id]),
            self._object_callback("on_smt_appointment_async_response", XtSmtAppointmentResponse),
        )

    def smt_negotiate_order_async(self, account, src_group_id, order_code, date, amount, apply_rate, dict_param={}):
        return self._async_compat_request(
            "smt_negotiate_order",
            self._account_params(account, [src_group_id, order_code, date, amount, apply_rate, dict_param]),
            self._object_callback("on_smt_appointment_async_response", XtSmtAppointmentResponse),
        )

    def smt_compact_return_async(self, account, src_group_id, cash_compact_id, order_code, occur_amount):
        return self._async_compat_request(
            "smt_compact_return",
            self._account_params(account, [src_group_id, cash_compact_id, order_code, occur_amount]),
            self._object_callback("on_smt_appointment_async_response", XtSmtAppointmentResponse),
        )

    def smt_compact_renewal_async(self, account, cash_compact_id, order_code, defer_days, defer_num, apply_rate):
        return self._async_compat_request(
            "smt_compact_renewal",
            self._account_params(account, [cash_compact_id, order_code, defer_days, defer_num, apply_rate]),
            self._object_callback("on_smt_appointment_async_response", XtSmtAppointmentResponse),
        )

    def run_forever(self):
        import time

        try:
            self.start()
            while self.connected:
                time.sleep(.2)
        finally:
            self.stop()

    def _register_trader_events(self, bridge_id=None):
        bridge_id = normalize_bridge_id(bridge_id or self.bridge_id)
        with self._query_lock:
            client = self._get_client(bridge_id)
            for name in self._event_types:
                event_name = "%s:trader:%s" % (bridge_id, name)
                if event_name in self._registered_events:
                    continue
                client.add_callback("trader:%s" % name, self._make_trader_handler(name))
                self._registered_events.add(event_name)

    def _make_trader_handler(self, name):
        def handler(data):
            data_account_id = _event_account_id(data)
            if self.account_id and data_account_id and data_account_id != self.account_id:
                return
            cls = self._event_types.get(name)
            raw_account_type = (
                data.get("account_type") if isinstance(data, dict)
                else getattr(data, "account_type", None)
            )
            if raw_account_type in (None, ""):
                raw_account_type = getattr(self.account, "account_type", xtconstant.SECURITY_ACCOUNT)
            account_type = _account_type_value(raw_account_type)
            if name == "on_stock_order" and account_type == xtconstant.CREDIT_ACCOUNT:
                cls = XtCreditOrder
            elif name == "on_stock_trade" and account_type == xtconstant.CREDIT_ACCOUNT:
                cls = XtCreditDeal
            if cls is not None:
                data = cls.from_any(data)
            callback_name = name
            if name == "on_stock_order":
                self._remember_order_sysid(data)
            elif name == "on_order_error":
                cancel_error = self._cancel_error_from_order_error(data)
                if cancel_error is not None:
                    callback_name, data = "on_cancel_error", cancel_error
            if name == "on_stock_order" and not self._accept_order_update(data):
                return
            if name == "on_order_stock_async_response" and not self._accept_async_order_response(data):
                return
            if name == "on_cancel_order_stock_async_response" and not self._accept_async_cancel_response(data):
                return
            async_response = None
            if name == "on_stock_order":
                async_response = self._async_order_response_from_order(data)
            func = getattr(self.callback, callback_name, None)
            if callable(func):
                if name in ("on_connected", "on_disconnected"):
                    func()
                else:
                    func(data)
            if async_response is not None:
                response_func = getattr(self.callback, "on_order_stock_async_response", None)
                if callable(response_func):
                    response_func(async_response)

        return handler

    def _remember_order_sysid(self, order):
        order_id, sysid = getattr(order, "order_id", None), getattr(order, "order_sysid", None)
        if not sysid or not isinstance(order_id, int) or order_id <= 0:
            return
        key = (_event_account_id(order), str(sysid))
        with self._orders_by_sysid_lock:
            self._orders_by_sysid[key] = (order_id, getattr(order, "stock_code", "") or "")
            if len(self._orders_by_sysid) > 16384:
                self._orders_by_sysid.pop(next(iter(self._orders_by_sysid)))

    def _cancel_error_from_order_error(self, error):
        """Return the XtCancelError that xtquant would push, or None for other order errors."""
        message = getattr(error, "error_msg", "") or ""
        match = _CANCEL_FAILURE_TEXT.search(message)
        if match is None:
            return None
        sysid = match.group(1)
        account_id = _event_account_id(error)
        with self._orders_by_sysid_lock:
            order_id, stock_code = self._orders_by_sysid.get((account_id, sysid), (-1, ""))
        data = {
            "account_id": account_id,
            "account_type": getattr(error, "account_type", None),
            "order_id": order_id,
            "order_sysid": sysid,
            "error_msg": message,
        }
        if stock_code:
            data["stock_code"] = stock_code
            data["market"] = stock_code.rsplit(".", 1)[-1]
        return XtCancelError.from_any(data)

    def _accept_order_update(self, order):
        """Drop a late QMT PART_SUCC event after the order was SUCCEEDED."""
        status = getattr(order, "order_status", None)
        try:
            status = int(status)
        except (TypeError, ValueError):
            return True
        if status not in (
            getattr(xtconstant, "ORDER_PART_SUCC", 55),
            getattr(xtconstant, "ORDER_SUCCEEDED", 56),
        ):
            return True
        order_id = None
        for name in ("order_sysid", "order_id", "m_nRef", "m_nOrderID", "m_strOrderRef", "m_strOrderID"):
            value = getattr(order, name, None)
            if value not in (None, ""):
                order_id = str(value).strip()
                if order_id:
                    break
        if not order_id:
            return True
        key = (_event_account_id(order), order_id)
        partial = getattr(xtconstant, "ORDER_PART_SUCC", 55)
        succeeded = getattr(xtconstant, "ORDER_SUCCEEDED", 56)
        with self._order_terminal_statuses_lock:
            if status == partial and self._order_terminal_statuses.get(key) == succeeded:
                return False
            if status == succeeded:
                self._order_terminal_statuses[key] = succeeded
                if len(self._order_terminal_statuses) > 4096:
                    self._order_terminal_statuses.pop(next(iter(self._order_terminal_statuses)))
        return True

    def _register_pending_async_order(self, request):
        internal_remark = prepare_order_remark(request)
        account = request.get("account") or {}
        record = {
            "seq": request.get("seq"),
            "account_id": str(account.get("account_id") or "").strip(),
            "account_type": account.get("account_type", xtconstant.SECURITY_ACCOUNT),
            "stock_code": str(request.get("stock_code") or "").strip().upper(),
            "strategy_name": str(request.get("strategy_name") or ""),
            "order_remark": str(request.get("order_remark") or ""),
            "cfquant_order_remark": internal_remark,
            "created_at": time.time(),
        }
        with self._pending_async_orders_lock:
            self._prune_async_order_state_locked()
            self._pending_async_orders.append(record)

    def _discard_pending_async_order(self, seq):
        with self._pending_async_orders_lock:
            self._pending_async_orders[:] = [
                item for item in self._pending_async_orders if item.get("seq") != seq
            ]

    def _prune_async_order_state_locked(self):
        cutoff = time.time() - 120.0
        self._pending_async_orders[:] = [
            item for item in self._pending_async_orders if item.get("created_at", 0) >= cutoff
        ]
        self._completed_async_order_seqs = {
            seq: completed_at
            for seq, completed_at in self._completed_async_order_seqs.items()
            if completed_at >= cutoff
        }

    def _accept_async_order_response(self, response):
        seq = getattr(response, "seq", None)
        if seq is None:
            return True
        with self._pending_async_orders_lock:
            self._prune_async_order_state_locked()
            if seq in self._completed_async_order_seqs:
                return False
            self._pending_async_orders[:] = [
                item for item in self._pending_async_orders if item.get("seq") != seq
            ]
            self._completed_async_order_seqs[seq] = time.time()
        return True

    def _async_order_response_from_order(self, order):
        # Cross-QMT notifications can carry a market-prefixed broker sysid.
        # It must not complete the seq and suppress the real async response.
        order_id = None
        for name in ("order_id", "m_nRef", "m_nOrderID", "m_strOrderRef", "m_strOrderID"):
            order_id = positive_order_id(getattr(order, name, None))
            if order_id is not None:
                break
        if order_id is None:
            return None
        account_id = _event_account_id(order)
        stock_code = str(getattr(order, "stock_code", "") or "").strip().upper()
        stock_code_base = stock_code.split(".", 1)[0]
        order_remark = order_remark_key(order)
        with self._pending_async_orders_lock:
            self._prune_async_order_state_locked()
            matched = None
            for index, item in enumerate(self._pending_async_orders):
                if account_id and item.get("account_id") and item.get("account_id") != account_id:
                    continue
                expected_code = str(item.get("stock_code") or "").upper()
                if expected_code and stock_code and expected_code.split(".", 1)[0] != stock_code_base:
                    continue
                expected_remark = order_remark_key(item)
                if is_unique_order_remark(expected_remark) and order_remark != expected_remark:
                    continue
                if order_remark and expected_remark and order_remark != expected_remark:
                    continue
                matched = self._pending_async_orders.pop(index)
                break
            if matched is None:
                return None
            self._completed_async_order_seqs[matched.get("seq")] = time.time()
        order.order_remark = matched.get("order_remark", "")
        order.strategy_name = matched.get("strategy_name", "")
        return XtOrderResponse.from_any({
            "account_type": matched.get("account_type"),
            "account_id": matched.get("account_id", ""),
            "order_id": order_id,
            "strategy_name": matched.get("strategy_name", ""),
            "order_remark": matched.get("order_remark", ""),
            "cfquant_order_remark": matched.get("cfquant_order_remark", ""),
            "seq": matched.get("seq"),
        })

    def _register_pending_async_cancel(self, seq):
        with self._pending_async_cancels_lock:
            self._prune_async_cancel_state_locked()
            self._pending_async_cancels[seq] = time.time()

    def _discard_pending_async_cancel(self, seq):
        with self._pending_async_cancels_lock:
            self._pending_async_cancels.pop(seq, None)

    def _prune_async_cancel_state_locked(self):
        cutoff = time.time() - 120.0
        self._pending_async_cancels = {
            seq: created_at
            for seq, created_at in self._pending_async_cancels.items()
            if created_at >= cutoff
        }
        self._completed_async_cancel_seqs = {
            seq: completed_at
            for seq, completed_at in self._completed_async_cancel_seqs.items()
            if completed_at >= cutoff
        }

    def _accept_async_cancel_response(self, response):
        seq = getattr(response, "seq", None)
        if seq is None:
            return True
        with self._pending_async_cancels_lock:
            self._prune_async_cancel_state_locked()
            if seq in self._completed_async_cancel_seqs:
                return False
            self._pending_async_cancels.pop(seq, None)
            self._completed_async_cancel_seqs[seq] = time.time()
        return True

    def _emit_noarg_callback(self, name):
        func = getattr(self.callback, name, None)
        if callable(func):
            try:
                func()
            except Exception:
                pass

    def _object_callback(self, name, cls):
        func = getattr(self.callback, name, None)
        if not callable(func):
            return None

        def handler(data):
            func(cls.from_any(data))

        return handler

    def _get_client(self, bridge_id=None):
        bridge_id = normalize_bridge_id(bridge_id or self.bridge_id)
        with self._query_lock:
            generation = getattr(self._query_context, "generation", None)
            if generation is not None and (self._queries_stopped or generation != self._query_generation):
                raise RuntimeError("asynchronous query cancelled because trader stopped")
            client = self._clients.get(bridge_id)
            if client is None:
                client_id = self.client_id
                if bridge_id != normalize_bridge_id(self.bridge_id):
                    client_id = "%s_%s" % (self.client_id, _safe_client_part(bridge_id))
                client = _new_trade_client(client_id=client_id, bridge_id=bridge_id)
                if self.timeout:
                    client.timeout = float(self.timeout)
                self._clients[bridge_id] = client
                if self._client is None:
                    self._client = client
            return client

    def _trade_request(self, action, params=None, timeout=None, response_meta=None):
        params = dict(params or {})
        # No-argument queries still belong to this trader's bound account.
        # A otherwise selects its global default after receiving the request.
        if self.account is not None and not any(params.get(key) for key in (
                "account", "account_id", "account_key", "bridge_id")):
            params["account"] = _account_payload(self.account)
        bridge_id = _bridge_id_from_params(params) or self.bridge_id
        self._register_trader_events(bridge_id)
        return self._get_client(bridge_id).request(action, params, timeout=timeout, **timing_options(response_meta))

    def _resolve_account(self, account):
        account = account or self.account
        if account is None:
            raise ValueError("account is required")
        return account

    def _compat_request(self, method, params=None):
        result = self._trade_request("xttrader.%s" % method, params or {})
        return _restore_compat_query_result(method, result)

    def _compat_account_request(self, method, account, args=None, kwargs=None):
        return self._compat_request(method, self._account_params(account, args=args, kwargs=kwargs))

    def _account_params(self, account, args=None, kwargs=None):
        return {
            "account": _account_payload(account),
            "args": list(args or []),
            "kwargs": kwargs or {},
        }

    def _async_compat_request(self, method, params=None, callback=None):
        seq = next(self._seq)
        body = dict(params or {})
        body["seq"] = seq
        if method.startswith("query_"):
            return self._submit_query(self._compat_request, (method, body), callback, seq=seq)
        if method.startswith("smt_"):
            result = self._compat_request(method, body)
            if not isinstance(result, dict) or result.get("accepted") is not True:
                return -1
            if result.get("seq") != seq:
                raise RuntimeError("SMT bridge returned a different request seq")
            # The bridge delivers the actual business response through the
            # registered trader event; the request acknowledgement is not a callback.
            return seq
        result = self._compat_request(method, body)
        if callable_callback(callback):
            callback(_async_transfer_response(method, result, seq))
        return seq

    def _submit_query(self, function, args, callback, seq=None, response_meta=None):
        if response_meta is not None:
            from functools import partial
            if not isinstance(response_meta, dict):
                raise TypeError("response_meta must be a dict")
            function = partial(function, response_meta=response_meta)
        with self._query_lock:
            if self._queries_stopped:
                raise RuntimeError("trader is stopped; start it before submitting asynchronous queries")
            if self._query_executor is None:
                self._query_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cfquant-query")
                self._query_callback_executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cfquant-query-callback")
            seq = next(self._seq) if seq is None else seq
            generation = self._query_generation
            self._query_executor.submit(self._run_query, generation, seq, function, args, callback)
        return seq

    def _run_query(self, generation, seq, function, args, callback):
        with self._query_lock:
            if self._queries_stopped or generation != self._query_generation:
                return
        self._query_context.generation = generation
        try:
            result = function(*args)
        except Exception:
            get_logger(__name__).exception("asynchronous query failed seq=%s", seq)
            return
        finally:
            del self._query_context.generation
        with self._query_lock:
            if self._queries_stopped or generation != self._query_generation or not callable_callback(callback):
                return
            self._query_callback_executor.submit(self._deliver_query, generation, seq, callback, result)

    def _deliver_query(self, generation, seq, callback, result):
        with self._query_lock:
            if self._queries_stopped or generation != self._query_generation:
                return
        try:
            callback(result)
        except Exception:
            get_logger(__name__).exception("asynchronous query callback failed seq=%s", seq)

    def _stop_query_workers(self):
        with self._query_lock:
            self._queries_stopped = True
            self._query_generation += 1
            workers = (self._query_executor, self._query_callback_executor)
            self._query_executor = self._query_callback_executor = None
        # No self-join when a query callback calls stop(). Queued old tasks are
        # suppressed by generation checks, including after a subsequent start().
        for worker in workers:
            if worker is not None:
                worker.shutdown(wait=False)


def _account_payload(account):
    if isinstance(account, dict):
        payload = {
            "account_id": account.get("account_id") or account.get("m_strAccountID") or "",
            "account_type": account.get("account_type", xtconstant.SECURITY_ACCOUNT),
        }
    else:
        payload = {
            "account_id": account.account_id,
            "account_type": getattr(account, "account_type", xtconstant.SECURITY_ACCOUNT),
        }
    bridge_id = _bridge_id_from_account(account)
    if bridge_id:
        payload["bridge_id"] = bridge_id
    return payload


def _bridge_id_from_params(params):
    if not isinstance(params, dict):
        return ""
    bridge_id = _bridge_id_value(params.get("bridge_id") or params.get("qmt_bridge_id"))
    if bridge_id:
        return bridge_id
    if "account" in params:
        return _bridge_id_from_account(params.get("account")) or _default_bridge_id()
    return ""


def _bridge_id_from_account(account):
    if account is None:
        return ""
    if isinstance(account, dict):
        bridge_id = _bridge_id_value(account.get("bridge_id") or account.get("qmt_bridge_id"))
        account_id = str(account.get("account_id") or account.get("m_strAccountID") or "").strip()
        account_type = account.get("account_type", xtconstant.SECURITY_ACCOUNT)
    else:
        bridge_id = _bridge_id_value(getattr(account, "bridge_id", "") or getattr(account, "qmt_bridge_id", ""))
        account_id = _account_id(account)
        account_type = getattr(account, "account_type", xtconstant.SECURITY_ACCOUNT)
    if bridge_id:
        return bridge_id
    return _bridge_id_for_account(account_id, account_type)


def _bridge_id_value(value):
    value = str(value or "").strip()
    if not value:
        return ""
    return normalize_bridge_id(value)


def _subscription_key(account):
    return _subscription_key_from_payload(_account_payload(account))


def _subscription_key_from_payload(payload):
    bridge_id = _bridge_id_from_account(payload) or _default_bridge_id()
    return (
        normalize_bridge_id(bridge_id),
        _account_type_name(payload.get("account_type", xtconstant.SECURITY_ACCOUNT)),
        str(payload.get("account_id") or "").strip(),
    )


def _default_bridge_id():
    return normalize_bridge_id(get_config().get("bridge_id"))


def _bridge_id_for_account(account_id, account_type=xtconstant.SECURITY_ACCOUNT):
    mode = str(get_config().get("transport") or "auto").strip().lower()
    if mode in CENTER_TRANSPORTS:
        # A owns account routing. Local deployment files (including cached
        # mappings) may describe a different server or an earlier binding.
        # Explicit account bridge IDs are handled by _bridge_id_from_account.
        return ""
    account_id = str(account_id or "").strip()
    if not account_id:
        return ""
    account_type = _account_type_name(account_type)
    pairs = _account_bridge_pairs()
    for value in pairs.values():
        if not isinstance(value, dict):
            continue
        if str(value.get("account_id") or "").strip() != account_id:
            continue
        if _account_type_name(value.get("account_type", xtconstant.SECURITY_ACCOUNT)) != account_type:
            continue
        return _bridge_id_value(value.get("bridge_id"))
    legacy = pairs.get(account_id)
    if isinstance(legacy, dict):
        return _bridge_id_value(legacy.get("bridge_id"))
    return legacy or ""


def _account_bridge_pairs():
    paths = _account_bridge_config_paths()
    stamp_parts = []
    for path in paths:
        try:
            stat = os.stat(path)
            stamp_parts.append((path, stat.st_mtime, stat.st_size))
        except Exception:
            stamp_parts.append((path, 0, 0))
    stamp = tuple(stamp_parts)
    with _account_bridge_lock:
        cached = _account_bridge_cache.get("stamp")
        if cached == stamp:
            return dict(_account_bridge_cache.get("pairs") or {})
        pairs = {}
        for path, mtime, _size in stamp_parts:
            if not mtime:
                continue
            try:
                with open(path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                values = (raw.get("account_pairs") or {}) if isinstance(raw, dict) else {}
                if not values and isinstance(raw, dict):
                    values = raw.get("account_configs") or {}
                if isinstance(values, dict):
                    items = []
                    for key, item in values.items():
                        if isinstance(item, dict):
                            row = dict(item)
                            row.setdefault("account_key", key)
                            items.append(row)
                        else:
                            items.append({"account_key": key, "account_id": key, "bridge_id": item})
                else:
                    items = values
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    account_id = str(item.get("account_id") or "").strip()
                    account_type = _account_type_name(item.get("account_type", xtconstant.SECURITY_ACCOUNT))
                    bridge_id = _bridge_id_value(item.get("bridge_id"))
                    if account_id and bridge_id:
                        account_key = str(item.get("account_key") or "").strip()
                        if not account_key:
                            account_key = "%s:%s:%s" % (bridge_id, account_type, account_id)
                        pairs[account_key] = {
                            "account_key": account_key,
                            "account_id": account_id,
                            "account_type": account_type,
                            "bridge_id": bridge_id,
                        }
                        pairs.setdefault(account_id, bridge_id)
            except Exception:
                pass
        _account_bridge_cache["stamp"] = stamp
        _account_bridge_cache["pairs"] = pairs
        return dict(pairs)


def _account_bridge_config_paths():
    paths = []
    env_path = os.environ.get("CFQUANT_WEB_CONFIG_FILE")
    if env_path:
        paths.append(os.path.abspath(env_path))
    project_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
    cwd = os.path.abspath(os.getcwd())
    paths.extend([
        os.path.join(project_dir, "runtime", "config", "cfquant_web_config.json"),
        os.path.join(cwd, "runtime", "config", "cfquant_web_config.json"),
        os.path.join(project_dir, "cfquant_web_config.json"),
        os.path.join(cwd, "cfquant_web_config.json"),
    ])
    result = []
    seen = set()
    for path in paths:
        key = os.path.normcase(path)
        if key in seen:
            continue
        seen.add(key)
        result.append(path)
    return result


def _account_id(account):
    if account is None:
        return ""
    if isinstance(account, dict):
        return str(account.get("account_id") or account.get("m_strAccountID") or "").strip()
    return str(getattr(account, "account_id", "") or getattr(account, "m_strAccountID", "") or "").strip()


def _account_type_name(account_type):
    mapping = dict((value, name) for value, name in xtconstant.ACCOUNT_TYPE_DICT.items())
    if isinstance(account_type, str):
        text = connect_account_type(account_type)
        aliases = {
            "1": "FUTURE",
            "FUTURE_ACCOUNT": "FUTURE",
            "2": "STOCK",
            "SECURITY": "STOCK",
            "SECURITY_ACCOUNT": "STOCK",
            "STOCK_ACCOUNT": "STOCK",
            "3": "CREDIT",
            "CREDIT_ACCOUNT": "CREDIT",
            "MARGIN": "CREDIT",
            "5": "FUTURE_OPTION",
            "FUTURE_OPTION_ACCOUNT": "FUTURE_OPTION",
            "FUTUREOPTION": "FUTURE_OPTION",
            "6": "STOCK_OPTION",
            "STOCK_OPTION_ACCOUNT": "STOCK_OPTION",
            "STOCKOPTION": "STOCK_OPTION",
            "OPTION": "STOCK_OPTION",
        }
        return aliases.get(text, text or "STOCK")
    return mapping.get(account_type, "STOCK")


def _safe_client_part(value):
    text = str(value or "account").strip()
    result = []
    for char in text:
        result.append(char if char.isalnum() else "_")
    return "".join(result) or "account"


def callable_callback(callback):
    return callback is not None and callable(callback)


def _event_account_id(data):
    if isinstance(data, dict):
        for key in ("account_id", "m_strAccountID", "m_strAccountId", "m_strAccount", "m_accountID"):
            value = data.get(key)
            if value:
                return str(value).strip()
    for name in ("account_id", "m_strAccountID", "m_strAccountId", "m_strAccount", "m_accountID"):
        value = getattr(data, name, None)
        if value:
            return str(value).strip()
    return ""
