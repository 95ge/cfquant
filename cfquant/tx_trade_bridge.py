from .diagnostic_context import versioned_message
# -*- coding: utf-8 -*-
import os
import gc
import inspect
import json
import sys
import threading
import time
import uuid

from .protocol import batch_memory_headroom, encode_value, loads_message, pack_event, pack_response
from .qmt_inner_runtime import dispatch_inner_api
from .subscription_bridge import dispatch_managed_subscription, push_subscription_event, expire_managed_subscriptions
from .order_identity import prepare_order_remark, order_remark_key, original_order_remark, restore_order_remark, is_unique_order_remark
from .order_identity import OrderCallbackCache, order_remark_matches_reference
from .stock_connect import connect_account_type, validate_connect_order, validate_connect_market, query_connect_exchange_rate
from .batch_orders import (
    CFTRADER_BATCH_CANCEL_ACTIONS,
    CFTRADER_BATCH_ORDER_ACTIONS,
    execute_qmt_batch,
    execute_qmt_cancel_batch,
)
from .level2 import (
    L2_GET_PERIODS,
    L2_PERIODS,
    l2_query,
    market_data_legacy_shape,
    market_data_result_needs_fallback,
    normalize_market_data_result,
    quote_plain,
    require_l2_callable,
    thousand_price,
)
from .version import __version__ as CORE_VERSION
from . import account_routing
from . import order_meta
from .logging_i18n import get_log_enabled, get_log_language, set_log_enabled, set_log_language, translate_log
from .runtime_report import build_qmt_runtime_report, module_source_state, source_sha256, write_qmt_runtime_marker
from .xttype import (
    CreditAssure, CreditSloCode, CreditSubjects, StkCompacts, XtCreditDetail, XtPositionStatistics,
    XtAccountInfo, XtAccountStatus,
    filter_cancelable_orders, normalize_order_price_type, _is_zero_time_value, _with_qmt_compact_aliases,
)


_LOADED_SOURCE_SHA256 = "" if os.environ.get("CFQUANT_QMT_NO_FILE_IO") == "1" else source_sha256(__file__)


# A single all-in-one QMT entry can create both a normal bridge and a trade
# bridge against the same ContextInfo. QMT treats every
# set_auto_trade_callback(True) call as a new registration, so keep the
# registration state shared across bridge instances.
_AUTO_TRADE_CALLBACK_LOCK = threading.RLock()
_AUTO_TRADE_CALLBACK_REGISTRY = {}

# A normal bridge and a trade bridge can be created for the same QMT context.
# Keep a small relay registry so a stock-order callback received by either
# entry point can wake the synchronous order resolver immediately.
_SYNC_ORDER_CALLBACK_RELAY_LOCK = threading.RLock()
_SYNC_ORDER_CALLBACK_RELAYS = {}


def _register_sync_order_callback_relay(bridge):
    context = getattr(bridge, "context", None)
    if context is None:
        return
    key = id(context)
    with _SYNC_ORDER_CALLBACK_RELAY_LOCK:
        bucket = _SYNC_ORDER_CALLBACK_RELAYS.setdefault(key, [])
        if bridge not in bucket:
            bucket.append(bridge)


def _unregister_sync_order_callback_relay(bridge):
    context = getattr(bridge, "context", None)
    if context is None:
        return
    key = id(context)
    with _SYNC_ORDER_CALLBACK_RELAY_LOCK:
        bucket = _SYNC_ORDER_CALLBACK_RELAYS.get(key, [])
        bucket[:] = [item for item in bucket if item is not bridge]
        if not bucket:
            _SYNC_ORDER_CALLBACK_RELAYS.pop(key, None)


def relay_sync_order_callback(context, order):
    """Forward a formatted order callback to trade bridges sharing context."""
    if context is None:
        return 0
    with _SYNC_ORDER_CALLBACK_RELAY_LOCK:
        bridges = list(_SYNC_ORDER_CALLBACK_RELAYS.get(id(context), ()))
    matched = 0
    for bridge in bridges:
        try:
            if bridge._resolve_pending_sync_order_callback(order):
                matched += 1
        except Exception:
            continue
    return matched


XTTRADER_COMPAT_CANDIDATES = {
    "query_account_info": ("query_account_info", "get_account_info"),
    "query_account_infos": ("query_account_infos", "get_account_infos", "query_account_info", "get_account_info"),
    "query_account_status": ("query_account_status", "get_account_status"),
    "query_position_statistics": ("query_position_statistics", "get_position_statistics"),
    "query_secu_account": ("query_secu_account", "get_secu_account"),
    "query_credit_detail": ("query_credit_detail", "get_credit_detail"),
    "query_credit_subjects": ("query_credit_subjects", "get_credit_subjects"),
    "query_credit_slo_code": ("query_credit_slo_code", "get_credit_slo_code"),
    "query_credit_assure": ("query_credit_assure", "get_credit_assure"),
    "query_stk_compacts": ("query_stk_compacts", "get_stk_compacts"),
    "query_ipo_data": ("query_ipo_data", "get_ipo_data"),
    "query_new_purchase_limit": ("query_new_purchase_limit", "get_new_purchase_limit"),
    "query_bank_info": ("query_bank_info", "get_bank_info"),
    "query_bank_amount": ("query_bank_amount", "get_bank_amount"),
    "query_bank_transfer_stream": ("query_bank_transfer_stream", "get_bank_transfer_stream"),
    "bank_transfer_in": ("bank_transfer_in", "transfer_bank_to_security"),
    "bank_transfer_out": ("bank_transfer_out", "transfer_security_to_bank"),
    "fund_transfer": ("fund_transfer",),
    "secu_transfer": ("secu_transfer",),
    "ctp_transfer_future_to_option": ("ctp_transfer_future_to_option",),
    "ctp_transfer_option_to_future": ("ctp_transfer_option_to_future",),
    "query_data": ("query_data",),
    "export_data": ("export_data",),
    "sync_transaction_from_external": ("sync_transaction_from_external",),
    "smt_query_compact": ("smt_query_compact",),
    "smt_query_order": ("smt_query_order",),
    "smt_query_quoter": ("smt_query_quoter",),
    "smt_appointment_order": ("smt_appointment_order",),
    "smt_appointment_cancel": ("smt_appointment_cancel",),
    "smt_negotiate_order": ("smt_negotiate_order",),
    "smt_compact_return": ("smt_compact_return",),
    "smt_compact_renewal": ("smt_compact_renewal",),
}


SMT_ASYNC_ARGUMENT_COUNTS = {
    "smt_appointment_order": 4,
    "smt_appointment_cancel": 1,
    "smt_negotiate_order": 6,
    "smt_compact_return": 4,
    "smt_compact_renewal": 5,
}


XTTRADER_OBJECT_QUERY_TYPES = {
    "query_account_info": XtAccountInfo,
    "query_account_infos": XtAccountInfo,
    "query_account_status": XtAccountStatus,
    "query_position_statistics": XtPositionStatistics,
    "query_secu_account": None,
    "query_bank_info": None,
    "query_bank_amount": None,
    "query_bank_transfer_stream": None,
}


XTTRADER_TRANSFER_RESULT_METHODS = {
    "bank_transfer_in",
    "bank_transfer_out",
    "fund_transfer",
    "secu_transfer",
    "ctp_transfer_future_to_option",
    "ctp_transfer_option_to_future",
}


XTDATA_COMPAT_CANDIDATES = {
    "get_trading_calendar": ("get_trading_calendar",),
    "get_trading_period": ("get_trading_period",),
    "get_kline_trading_period": ("get_kline_trading_period",),
    "get_all_trading_periods": ("get_all_trading_periods",),
    "get_period_list": ("get_period_list",),
    "create_sector": ("create_sector",),
    "add_sector": ("add_sector",),
    "remove_sector": ("remove_sector",),
    "reset_sector": ("reset_sector",),
    "remove_stock_from_sector": ("remove_stock_from_sector",),
    "create_formula": ("create_formula",),
    "call_formula": ("call_formula",),
    "subscribe_formula": ("subscribe_formula",),
    "unsubscribe_formula": ("unsubscribe_formula",),
    "get_formula_result": ("get_formula_result",),
    "get_tabular_data": ("get_tabular_data",),
    "download_tabular_data": ("download_tabular_data", "down_tabular_data"),
    "push_custom_data": ("push_custom_data",),
    "download_sector_data": ("download_sector_data", "down_sector_data"),
    "download_index_weight": ("download_index_weight", "down_index_weight"),
    "download_history_contracts": ("download_history_contracts", "down_history_contracts"),
    "download_holiday_data": ("download_holiday_data", "down_holiday_data"),
    "download_etf_info": ("download_etf_info", "down_etf_info"),
    "download_cb_data": ("download_cb_data", "down_cb_data"),
    "download_his_st_data": ("download_his_st_data", "down_his_st_data"),
    "download_metatable_data": ("download_metatable_data", "down_metatable_data"),
}

XTDATA_MAINCHAIN_UNSUPPORTED = {
    "connect",
    "disconnect",
    "reconnect",
    "get_quote_server_status",
    "watch_quote_server_status",
    "get_quote_server_config",
    "get_data_dir",
    "set_data_dir",
    "read_feather",
    "write_feather",
}


class TxTradeBridge(object):
    def __init__(
        self,
        context,
        ip="127.0.0.1",
        port=2049,
        token="cfquant",
        request_channel="cfquant.request",
        bridge_id="default",
        account_id="",
        show=True,
        globals_dict=None,
        order_meta_enabled=True,
    ):
        self.context = context
        self.ip = ip
        self.port = int(port)
        self.token = token
        self.request_channel = request_channel
        self.bridge_id = bridge_id or "default"
        self.account_id = account_id
        self.show = show
        self.globals_dict = globals_dict or {}
        self.running = False
        self.tx = None
        self.log_file = self._default_log_file()
        self.account_subscribers = {}
        self.confirmed_account_subscriptions = set()
        self.client_accounts = {}
        self.subscriber_lock = threading.RLock()
        self.started_at = 0.0
        self.account_type = ""
        self.auto_trade_callback_enabled = False
        self.pending_async_orders = []
        self.pending_async_orders_lock = threading.RLock()
        self.pending_sync_orders = []
        self.pending_sync_orders_lock = threading.RLock()
        self.order_request_metadata = {}
        self.order_request_metadata_lock = threading.RLock()
        self.order_callback_cache = OrderCallbackCache()
        self.order_error_contexts = {}
        self.order_error_contexts_lock = threading.RLock()
        self.order_meta_enabled = bool(order_meta_enabled)
        self.order_meta_cache = order_meta.OrderMetaCache(self.bridge_id)
        self.order_meta_store_lock = threading.RLock()
        self.order_meta_store_initialized = set()

    def set_context(self, context):
        if self.context is not None and self.context is not context:
            self._release_auto_trade_callback(self.context)
            _unregister_sync_order_callback_relay(self)
        self.context = context
        if self.account_id:
            self._set_context_account(self.account_id, self.account_type)
        self._enable_auto_trade_callback()
        _register_sync_order_callback_relay(self)
        self._log("tx trade bridge context ready")
        self._publish_runtime_report("context_ready")

    def start(self):
        if self.running:
            return self
        self.running = True
        if not self.started_at:
            self.started_at = time.time()
        SocketTransport = self._transport_factory()
        self.tx = SocketTransport(self.ip, self.port, self.token)
        self.tx.probe_handler = self._handle_probe
        self.tx.start_tx()
        self.tx.start_txg(self.request_channel)
        self._log(
            "tx trade bridge started TCP=%s:%s request_channel=%s"
            % (self.ip, self.port, self.request_channel)
        )
        self._publish_runtime_report("start")
        return self

    def close(self):
        expire_managed_subscriptions(self, close=True)
        self.running = False
        self._release_auto_trade_callback()
        _unregister_sync_order_callback_relay(self)
        tx = self.tx
        self.tx = None
        if tx is not None:
            try:
                tx.close()
            except Exception:
                pass
        self._log("tx trade bridge stopped")

    def run_forever(self, sleep_seconds=0.05):
        self.start()
        while self.running:
            self.poll(max_messages=100, timeout=sleep_seconds)

    def poll(self, max_messages=100, timeout=0):
        self.start()
        count = 0
        while self.running and count < max_messages:
            try:
                raw = self.tx.Q.get(timeout=timeout if count == 0 else 0)
            except Exception:
                break
            if raw is None:
                break
            self._handle_raw(raw)
            count += 1
        return count

    def _handle_probe(self, raw):
        msg = loads_message(raw)
        if not msg or msg.get('type') != 'request' or msg.get('action') not in ('cfquant.ping', 'cfquant.status'):
            return False
        self._handle_raw(raw)
        return True

    def _handle_raw(self, raw):
        received_at = time.time()
        msg = loads_message(raw)
        if not msg or msg.get("type") != "request":
            return
        msg["_received_monotonic"] = time.perf_counter()
        msg["_received_at"] = getattr(raw, "received_at", received_at)
        msg["_dequeued_at"] = received_at
        msg["_pipe_received"] = getattr(raw, "received_monotonic", None)
        request_id = msg.get("id")
        action = msg.get("action")
        client_id = msg.get("client_id") or msg.get("reply_channel")
        renewal = (action == "cfquant.account_subscription_status" or
                   (action == "xttrader.subscribe" and (msg.get("params") or {}).get("subscription_renewal") is True))
        try:
            result = self._dispatch(action, msg.get("params") or {}, msg)
            response = pack_response(request_id, ok=True, result=result, meta=msg.get("_response_meta"))
            if not renewal:
                self._log("tx trade response_ready action=%s id=%s" % (action, request_id))
        except Exception as e:
            response = pack_response(request_id, ok=False, error=e, meta=msg.get("_response_meta"))
            self._log("tx trade request_error action=%s id=%s error=%s" % (action, request_id, e))
        if client_id:
            self.tx.push("response", response, client_id)
            if not renewal:
                self._log(
                    "tx trade response_sent action=%s id=%s client_id=%s total_ms=%.2f"
                    % (action, request_id, client_id, (time.time() - received_at) * 1000)
                )

    def _dispatch(self, action, params, msg):
        if action == 'cfquant.managed_subscription':
            return dispatch_managed_subscription(self, params, msg)
        if action.startswith("qmt_inner."):
            return dispatch_inner_api(self, action, params, msg)
        if action in ("xtdata.get_market_data", "xtdata.get_market_data_ex", "xtdata.get_full_tick"):
            return self._dispatch_timed_market_data(action, params, msg)
        if action == "xttrader.get_hkt_exchange_rate":
            return query_connect_exchange_rate(self, params)
        if action in CFTRADER_BATCH_ORDER_ACTIONS:
            return execute_qmt_batch(self, params, msg, action.endswith("_async"))
        if action in CFTRADER_BATCH_CANCEL_ACTIONS:
            return execute_qmt_cancel_batch(self, params, msg, action.endswith("_async"))
        if action == "cfquant.ping":
            return {
                "pong": True,
                "ts": time.time(),
                "request_channel": self.request_channel,
                "bridge_id": self.bridge_id,
            }
        if action == "cfquant.status":
            return self._status()
        if action == "cfquant.account_subscription_status":
            return self._account_subscription_status(params, msg)
        if action == "cfquant.set_log_language":
            return self._set_log_language(params)
        if action == "cfquant.get_log_language":
            return {"language": get_log_language()}
        if action == "cfquant.set_log_enabled":
            return self._set_log_enabled(params)
        if action == "cfquant.get_log_enabled":
            return {"enabled": self._get_log_enabled()}
        if action == "cfquant.cleanup_qmt_logs":
            return self._cleanup_qmt_userdata_logs(params)
        if action == "cfquant.query_info":
            return self._query_info(params)
        if action == "xttrader.subscribe":
            return self._subscribe_account(params, msg)
        if action == "xttrader.unsubscribe":
            return self._unsubscribe_account(params, msg)
        if action == "xttrader.query_stock_positions":
            return self._dispatch_timed_account_query(action, params, msg, "position")
        if action == "xttrader.query_stock_orders":
            return self._dispatch_timed_account_query(action, params, msg, "order")
        if action == "xttrader.query_stock_trades":
            return self._dispatch_timed_account_query(action, params, msg, "deal")
        if action == "xttrader.query_stock_asset":
            return self._dispatch_timed_account_query(action, params, msg, "account")
        if action == "xttrader.order_stock":
            return self._order_stock(params, msg)
        if action == "xttrader.order_stock_batch":
            return self._order_stock_batch(params, msg)
        if action == "xttrader.order_stock_async":
            return self._order_stock_async(params, msg)
        if action == "xttrader.cancel_order_stock":
            return self._cancel_order_stock(params)
        if action == "xttrader.cancel_order_stock_async":
            return self._cancel_order_stock_async(params, msg)
        if action == "xttrader.cancel_order_stock_sysid":
            return self._cancel_order_stock_sysid(params)
        if action == "xttrader.cancel_order_stock_sysid_async":
            return self._cancel_order_stock_sysid_async(params, msg)
        if action == "xtdata.get_local_data":
            return self._get_local_data(params)
        if action == "xtdata.download_history_data":
            return self._download_history_data(params, msg)
        if action == "xtdata.download_history_data2":
            return self._download_history_data2(params, msg)
        if action == "xtdata.get_financial_data":
            return self._get_financial_data(params)
        if action == "xtdata.get_raw_financial_data":
            return self._get_raw_financial_data(params)
        if action == "xtdata.download_financial_data":
            return self._download_financial_data(params, msg)
        if action == "xtdata.download_financial_data2":
            return self._download_financial_data(params, msg)
        if action == "xtdata.get_basic_batch":
            return self._get_basic_batch(params)
        if action == "xtdata.get_instrument_detail":
            return self._get_instrument_detail(params)
        if action == "xtdata.get_stock_list_in_sector":
            return self._get_stock_list_in_sector(params)
        if action.startswith("xtdata."):
            return self._dispatch_xtdata_compat(action, params, msg)
        if action.startswith("xttrader."):
            return self._dispatch_xttrader_compat(action, params, msg)
        raise ValueError("unsupported action: %s" % action)

    def _status(self):
        runtime = self._runtime_info()
        status = {
            "bridge": type(self).__name__,
            "bridge_id": self.bridge_id,
            "running": self.running,
            "request_channel": self.request_channel,
            "account_id": self.account_id,
            "version": CORE_VERSION,
            "core_version": CORE_VERSION,
            "runtime_core_version": CORE_VERSION,
            "qmt_runtime_core_version": CORE_VERSION,
            "runtime": runtime,
            "account_subscribers": self._account_subscriber_status(),
            "log_language": get_log_language(),
            "log_enabled": self._get_log_enabled(),
            "context_ready": self.context is not None,
            "tx_ready": self.tx is not None,
            "ts": time.time(),
        }
        try:
            extra = self._status_extra()
            if extra:
                status.update(extra)
        except Exception as e:
            status["status_extra_error"] = str(e)
        return status

    def _runtime_info(self):
        globals_dict = self.globals_dict or {}
        config = globals_dict.get("RUNTIME_CONFIG") if isinstance(globals_dict.get("RUNTIME_CONFIG"), dict) else {}
        channels = globals_dict.get("BRIDGE_CHANNELS") if isinstance(globals_dict.get("BRIDGE_CHANNELS"), dict) else {}
        if not channels and isinstance(config.get("channels"), dict):
            channels = config.get("channels")
        channel_key = "normal" if "normal" in str(self.request_channel or "").lower() else "trade"
        transport = "pipe" if getattr(self, "pipe_name", "") else "socket"
        entry_file = ""
        try:
            entry_file = str(globals_dict.get("__file__") or "")
        except Exception:
            entry_file = ""
        return build_qmt_runtime_report(
            reason="status",
            version=CORE_VERSION,
            core_version=CORE_VERSION,
            bridge=type(self).__name__,
            bridge_id=self.bridge_id,
            account_id=self.account_id,
            account_type=self.account_type or config.get("account_type") or globals_dict.get("DEFAULT_ACCOUNT_TYPE"),
            account_key=config.get("account_key"),
            mode=config.get("mode") or transport,
            transport=transport,
            runtime_mode=type(self).__name__,
            channel_key=channel_key,
            request_channel=self.request_channel,
            channels=channels,
            pipe_name=getattr(self, "pipe_name", ""),
            market=config.get("market") or globals_dict.get("QMT_MARKET"),
            market_role=config.get("market_role"),
            market_route_parent_bridge_id=config.get("market_route_parent_bridge_id"),
            config=config,
            globals_dict=globals_dict,
            entry_file=entry_file,
            module_file=__file__,
            started_at=self.started_at,
            extra=self._source_state(),
        )

    def _publish_runtime_report(self, reason):
        if not getattr(self, "file_io_enabled", True):
            # NormalQmtBridge publishes the report through its Pipe callback channel.
            return
        try:
            channel_key = "normal" if "normal" in str(self.request_channel or "").lower() else "trade"
            if not self.started_at:
                self.started_at = time.time()
            data = self._runtime_info()
            data.update({
                "reason": reason,
                "transport": "pipe" if getattr(self, "pipe_name", "") else "socket",
                "channel_key": channel_key,
            })
            try:
                config = self.globals_dict.get("RUNTIME_CONFIG") if isinstance(self.globals_dict.get("RUNTIME_CONFIG"), dict) else {}
                entry_file = str((self.globals_dict or {}).get("__file__") or "")
                entry_base_dir = os.path.dirname(os.path.abspath(entry_file)) if entry_file and not entry_file.startswith("<") else ""
                marker = write_qmt_runtime_marker(data, config=config, entry_base_dir=entry_base_dir)
                if marker.get("ok"):
                    self._log(
                        "qmt runtime marker written version=%s reason=%s file=%s"
                        % (data.get("core_version") or "-", reason, marker.get("primary_file") or "")
                    )
                elif marker.get("errors"):
                    self._log("qmt runtime marker write failed reason=%s error=%s" % (reason, "; ".join(marker.get("errors") or [])))
            except Exception as e:
                self._log("qmt runtime marker write failed reason=%s error=%s" % (reason, e))

            tx = self.tx
            if tx is None or not hasattr(tx, "put"):
                return
            payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            key = "cfquant.qmt.runtime.%s" % self.bridge_id
            tx.put(key, payload)
            tx.put("%s.%s" % (key, channel_key), payload)
            tx.put("%s.version" % key, CORE_VERSION)
            self._log("tx trade runtime report published version=%s reason=%s" % (CORE_VERSION, reason))
        except Exception as e:
            self._log("tx trade runtime report failed:%s" % e)

    def _status_extra(self):
        return {}

    def _set_log_language(self, params):
        params = params or {}
        lang = set_log_language(params.get("language") or params.get("lang"))
        self._log("QMT日志语言已切换为:%s" % ("中文" if lang == "zh" else "English"))
        return {"language": lang}

    def _get_log_enabled(self):
        getter = self.globals_dict.get("get_log_enabled")
        if callable(getter):
            return bool(getter())
        return get_log_enabled()

    def _set_log_enabled(self, params):
        params = params or {}
        if "enabled" in params:
            value = params.get("enabled")
        else:
            value = params.get("show")
        setter = self.globals_dict.get("set_log_enabled") or set_log_enabled
        enabled = setter(value)
        self.show = True
        self._log("QMT log output enabled=%s" % ("1" if enabled else "0"))
        return {"enabled": enabled}

    def _cleanup_qmt_userdata_logs(self, params):
        if not getattr(self, "file_io_enabled", True):
            raise NotImplementedError("QMT file IO is disabled; clean logs from the external Web process.")
        params = params or {}
        retention_days = self._retention_days(params.get("retention_days"), default=5)
        dry_run = str(params.get("dry_run") or "").strip().lower() in ("1", "true", "yes", "on")
        log_dir, candidate_dirs, python_dir, entry_file = self._qmt_userdata_log_dir()
        result = {
            "bridge_id": self.bridge_id,
            "request_channel": self.request_channel,
            "retention_days": retention_days,
            "dry_run": dry_run,
            "entry_file": entry_file,
            "python_dir": python_dir,
            "log_dir": log_dir,
            "candidate_dirs": candidate_dirs,
            "exists": bool(log_dir and os.path.isdir(log_dir)),
            "scanned_files": 0,
            "kept_files": 0,
            "deleted_files": 0,
            "would_delete_files": 0,
            "failed_files": 0,
            "deleted_bytes": 0,
            "errors": [],
            "ts": time.time(),
        }
        if not result["exists"]:
            return result

        cutoff = time.time() - retention_days * 86400
        for current_root, dirs, files in os.walk(log_dir):
            for name in files:
                path = os.path.join(current_root, name)
                result["scanned_files"] += 1
                try:
                    stat_result = os.stat(path)
                    if stat_result.st_mtime >= cutoff:
                        result["kept_files"] += 1
                        continue
                    if dry_run:
                        result["would_delete_files"] += 1
                        result["deleted_bytes"] += stat_result.st_size
                    else:
                        os.remove(path)
                        result["deleted_files"] += 1
                        result["deleted_bytes"] += stat_result.st_size
                except Exception as e:
                    result["failed_files"] += 1
                    result["errors"].append("%s: %s" % (path, e))
        self._log(
            "qmt userdata log cleanup log_dir=%s retention_days=%s deleted=%s failed=%s dry_run=%s"
            % (log_dir, retention_days, result["deleted_files"], result["failed_files"], dry_run)
        )
        return result

    def _qmt_userdata_log_dir(self):
        entry_file = self.globals_dict.get("__file__") or ""
        if entry_file:
            entry_file = os.path.abspath(entry_file)
            python_dir = os.path.dirname(entry_file)
        else:
            python_dir = os.path.abspath(os.getcwd())
        candidate_dirs = []
        if os.path.basename(python_dir).lower() == "python":
            candidate_dirs.append(os.path.join(os.path.dirname(python_dir), "userdata", "log"))
        candidate_dirs.append(os.path.join(python_dir, "userdata", "log"))

        normalized = []
        seen = set()
        for path in candidate_dirs:
            path = os.path.abspath(path)
            key = path.lower()
            if key in seen:
                continue
            seen.add(key)
            normalized.append(path)
        for path in normalized:
            if os.path.isdir(path):
                return path, normalized, python_dir, entry_file
        return normalized[0] if normalized else "", normalized, python_dir, entry_file

    def _retention_days(self, value, default=5):
        try:
            days = int(value)
        except Exception:
            days = int(default)
        if days < 1:
            days = 1
        if days > 3650:
            days = 3650
        return days

    def _query_info(self, params):
        return {
            "orders": self._query_trade_detail(params, "order"),
            "deals": self._query_trade_detail(params, "deal"),
            "positions": self._query_trade_detail(params, "position"),
            "accounts": self._query_trade_detail(params, "account"),
        }

    def _query_trade_detail(self, params, detail_type, timing=None):
        func = self._get_callable("get_trade_detail_data")
        if not func:
            raise NotImplementedError("get_trade_detail_data not found")
        if timing is not None:
            native_func = func
            def timed_detail(*args):
                return self._timed_market_call(timing, "get_trade_detail_data", native_func, *args)
            func = timed_detail
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id") or self.account_id
        if not account_id:
            raise ValueError("account_id is required")
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        self._log(
            "query_trade_detail start account=%s account_type=%s detail_type=%s"
            % (account_id, account_type.lower(), detail_type.lower())
        )
        try:
            rows = self._call_trade_detail_data(
                func,
                account_id,
                account_type.lower(),
                detail_type.lower(),
            ) or []
        except Exception as e:
            self._log(
                "query_trade_detail call failed account=%s detail_type=%s error=%s"
                % (account_id, detail_type, e)
            )
            raise

        result = []
        for index, row in enumerate(rows):
            try:
                formatted = self._format_trade_detail(row, detail_type)
                if isinstance(formatted, dict):
                    if not formatted.get("account_id"):
                        formatted["account_id"] = account_id
                    if formatted.get("account_type") in (None, ""):
                        formatted["account_type"] = (
                            account.get("account_type") or params.get("account_type") or account_type.upper()
                        )
                    if detail_type.lower() in ("order", "deal"):
                        self._enrich_order_request_fields(formatted)
                        self._enrich_query_order_meta_fields(formatted, account_id, account_type)
                        if detail_type.lower() == "order":
                            self._remember_order_callback_fields(formatted)
                result.append(formatted)
            except Exception as e:
                self._log(
                    "query_trade_detail format failed detail_type=%s index=%s type=%s error=%s"
                    % (detail_type, index, type(row).__name__, e)
                )
                result.append({
                    "format_error": str(e),
                    "raw_type": type(row).__name__,
                })
        if detail_type.lower() == "order" and self._truthy_param(params.get("cancelable_only")):
            result = filter_cancelable_orders(result)
        self._log(
            "query_trade_detail done detail_type=%s count=%s"
            % (detail_type, len(result))
        )
        return result

    def _call_trade_detail_data(self, func, account_id, account_type, detail_type):
        # QMT's fourth argument is strategyname, not ContextInfo.
        variants = [
            ((account_id, account_type, detail_type), {}),
            ((account_id, account_type, detail_type, ""), {}),
        ]
        last_error = None
        for args, kwargs in variants:
            try:
                return func(*args, **kwargs)
            except TypeError as e:
                last_error = e
                continue
        if last_error is not None:
            raise last_error
        raise RuntimeError("no available trade detail call variant")

    def _passorder_optype(self, params, account_type):
        validate_connect_order(params, account_type)
        qmt_optype = self._first_param(params, ("qmt_optype", "passorder_optype"))
        if qmt_optype is not None:
            return self._coerce_optype(qmt_optype)
        account_type_text = str(account_type or "").strip().upper()
        credit_action_names = ("credit_action", "credit_business")
        if account_type_text == "CREDIT":
            credit_action_names += ("order_action", "business_type", "action")
        credit_action = self._first_param(params, credit_action_names)
        if credit_action is not None:
            return self._credit_action_optype(credit_action)
        derivative_action = self._first_param(params, (
            "future_action",
            "future_business",
            "stock_option_action",
            "future_option_action",
            "option_action",
            "option_business",
            "derivative_action",
            "business_type",
            "order_action",
            "action",
        ))
        if derivative_action is not None:
            return self._derivative_action_optype(account_type_text, derivative_action)
        order_type = params.get("optype", params.get("order_type"))
        if isinstance(order_type, str):
            text = order_type.strip().lower()
            if text in ("buy", "stock_buy"):
                return 33 if account_type_text == "CREDIT" else 23
            if text in ("sell", "stock_sell"):
                return 34 if account_type_text == "CREDIT" else 24
            if text in self._credit_action_optype_map():
                return self._credit_action_optype(text)
            if account_type_text in ("FUTURE", "FUTURE_OPTION", "STOCK_OPTION"):
                return self._derivative_action_optype(account_type_text, text)
        order_type = self._coerce_optype(order_type)
        if order_type is None:
            raise ValueError("order_type is required")
        return self._qmt_account_optype(order_type, account_type_text)

    def _coerce_optype(self, value):
        if isinstance(value, str):
            text = value.strip()
            if text.lstrip("+-").isdigit():
                return int(text)
        return value

    def _credit_action_optype(self, value):
        text = str(value or "").strip().lower()
        key = text if text.startswith("credit_") else self._credit_action_aliases().get(text) or "credit_%s" % text
        actions = self._credit_action_optype_map()
        if key not in actions:
            raise ValueError("unknown credit order action: %s" % value)
        return actions[key]

    def _qmt_credit_optype(self, order_type):
        mapping = {
            23: 33,
            24: 34,
            40: 70,
            41: 71,
            42: 72,
            43: 73,
            44: 74,
            45: 75,
        }
        return mapping.get(order_type, order_type)

    def _qmt_stock_option_optype(self, order_type):
        mapping = {
            48: 50,
            49: 51,
            50: 52,
            51: 53,
            52: 54,
            53: 55,
            54: 56,
            55: 57,
            56: 58,
            57: 59,
        }
        return mapping.get(order_type, order_type)

    def _qmt_account_optype(self, order_type, account_type):
        account_type = str(account_type or "").strip().upper()
        if account_type == "CREDIT":
            return self._qmt_credit_optype(order_type)
        if account_type == "STOCK_OPTION":
            return self._qmt_stock_option_optype(order_type)
        return order_type

    def _derivative_action_optype(self, account_type, value):
        account_type = str(account_type or "").strip().upper()
        coerced = self._coerce_optype(value)
        if isinstance(coerced, int):
            return self._qmt_account_optype(coerced, account_type)
        text = str(value or "").strip().lower()
        if account_type in ("FUTURE", "FUTURE_OPTION"):
            aliases = self._future_action_aliases()
            actions = self._future_action_optype_map()
            if account_type == "FUTURE_OPTION":
                actions = dict(actions, **self._future_option_action_optype_map())
            key = text if text in actions else aliases.get(text)
            if key is None and not text.startswith("future_") and ("future_%s" % text) in actions:
                key = "future_%s" % text
            if key in actions:
                return actions[key]
        if account_type == "STOCK_OPTION":
            aliases = self._stock_option_action_aliases()
            actions = self._stock_option_action_optype_map()
            key = text if text in actions else aliases.get(text)
            if key is None and not text.startswith("stock_option_") and ("stock_option_%s" % text) in actions:
                key = "stock_option_%s" % text
            if key in actions:
                return actions[key]
        raise ValueError("unknown %s order action: %s" % (account_type or "derivative", value))

    def _credit_action_aliases(self):
        return {
            "buy": "credit_buy",
            "collateral_buy": "credit_buy",
            "assure_buy": "credit_buy",
            "sell": "credit_sell",
            "collateral_sell": "credit_sell",
            "assure_sell": "credit_sell",
            "fin_buy": "credit_fin_buy",
            "finance_buy": "credit_fin_buy",
            "margin_buy": "credit_fin_buy",
            "slo_sell": "credit_slo_sell",
            "short_sell": "credit_slo_sell",
            "buy_secu_repay": "credit_buy_secu_repay",
            "buy_security_repay": "credit_buy_secu_repay",
            "direct_secu_repay": "credit_direct_secu_repay",
            "direct_security_repay": "credit_direct_secu_repay",
            "sell_secu_repay": "credit_sell_secu_repay",
            "sell_security_repay": "credit_sell_secu_repay",
            "direct_cash_repay": "credit_direct_cash_repay",
            "cash_repay": "credit_direct_cash_repay",
            "fin_buy_special": "credit_fin_buy_special",
            "finance_buy_special": "credit_fin_buy_special",
            "margin_buy_special": "credit_fin_buy_special",
            "slo_sell_special": "credit_slo_sell_special",
            "short_sell_special": "credit_slo_sell_special",
            "buy_secu_repay_special": "credit_buy_secu_repay_special",
            "direct_secu_repay_special": "credit_direct_secu_repay_special",
            "sell_secu_repay_special": "credit_sell_secu_repay_special",
            "direct_cash_repay_special": "credit_direct_cash_repay_special",
        }

    def _credit_action_optype_map(self):
        return {
            "credit_buy": 33,
            "credit_sell": 34,
            "credit_fin_buy": 27,
            "credit_slo_sell": 28,
            "credit_buy_secu_repay": 29,
            "credit_direct_secu_repay": 30,
            "credit_sell_secu_repay": 31,
            "credit_direct_cash_repay": 32,
            "credit_fin_buy_special": 70,
            "credit_slo_sell_special": 71,
            "credit_buy_secu_repay_special": 72,
            "credit_direct_secu_repay_special": 73,
            "credit_sell_secu_repay_special": 74,
            "credit_direct_cash_repay_special": 75,
        }

    def _future_action_aliases(self):
        return {
            "open_long": "future_open_long",
            "buy_open": "future_open_long",
            "close_long": "future_close_long_history_first",
            "sell_close": "future_close_long_history_first",
            "close_long_history": "future_close_long_history",
            "close_long_today": "future_close_long_today",
            "open_short": "future_open_short",
            "sell_open": "future_open_short",
            "close_short": "future_close_short_history_first",
            "buy_close": "future_close_short_history_first",
            "close_short_history": "future_close_short_history",
            "close_short_today": "future_close_short_today",
            "open": "future_open",
            "close": "future_close",
            "exercise": "future_option_exercise",
            "future_option_exercise": "future_option_exercise",
            "option_future_option_exercise": "future_option_exercise",
        }

    def _future_action_optype_map(self):
        return {
            "future_open_long": 0,
            "future_close_long_history": 1,
            "future_close_long_today": 2,
            "future_open_short": 3,
            "future_close_short_history": 4,
            "future_close_short_today": 5,
            "future_close_long_today_first": 6,
            "future_close_long_history_first": 7,
            "future_close_short_today_first": 8,
            "future_close_short_history_first": 9,
            "future_close_long_today_history_then_open_short": 10,
            "future_close_long_history_today_then_open_short": 11,
            "future_close_short_today_history_then_open_long": 12,
            "future_close_short_history_today_then_open_long": 13,
            "future_open": 14,
            "future_close": 15,
            "future_arbitrage_open": 16,
            "future_arbitrage_close_history_first": 17,
            "future_arbitrage_close_today_first": 18,
            "future_renew_long_close_history_first": 19,
            "future_renew_long_close_today_first": 20,
            "future_renew_short_close_history_first": 21,
            "future_renew_short_close_today_first": 22,
            "future_hedge": 400,
        }

    def _future_option_action_optype_map(self):
        return {
            "future_option_exercise": 100,
        }

    def _stock_option_action_aliases(self):
        return {
            "buy_open": "stock_option_buy_open",
            "open_long": "stock_option_buy_open",
            "sell_close": "stock_option_sell_close",
            "close_long": "stock_option_sell_close",
            "sell_open": "stock_option_sell_open",
            "open_short": "stock_option_sell_open",
            "buy_close": "stock_option_buy_close",
            "close_short": "stock_option_buy_close",
            "covered_open": "stock_option_covered_open",
            "covered_close": "stock_option_covered_close",
            "call_exercise": "stock_option_call_exercise",
            "put_exercise": "stock_option_put_exercise",
            "secu_lock": "stock_option_secu_lock",
            "secu_unlock": "stock_option_secu_unlock",
            "lock": "stock_option_secu_lock",
            "unlock": "stock_option_secu_unlock",
        }

    def _stock_option_action_optype_map(self):
        return {
            "stock_option_buy_open": 50,
            "stock_option_sell_close": 51,
            "stock_option_sell_open": 52,
            "stock_option_buy_close": 53,
            "stock_option_covered_open": 54,
            "stock_option_covered_close": 55,
            "stock_option_call_exercise": 56,
            "stock_option_put_exercise": 57,
            "stock_option_secu_lock": 58,
            "stock_option_secu_unlock": 59,
        }

    def _order_stock(self, params, msg, resolve_order_id=True, capture_previous_id=True, trust_request_order_id=True):
        passorder = self._get_callable("passorder")
        if not passorder:
            raise NotImplementedError("passorder not found")
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id") or self.account_id
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        params = dict(params)
        params["stock_code"] = validate_connect_order(params, account_type)
        order_type = self._passorder_optype(params, account_type)
        if not account_id:
            raise ValueError("account_id is required")
        price_type = params.get("price_type", 11)
        order_remark = prepare_order_remark(params, msg.get("id", "tx_order"))
        strategy_name = params.get("strategy_name", "")
        qmt_strategy_name = self._register_order_error_context(
            account_id,
            params.get("stock_code", params.get("code", "")),
            strategy_name,
            order_remark,
        )
        order_meta_record = None
        if self.order_meta_enabled:
            order_meta_record = self._build_order_meta_record(
                params,
                msg,
                account_id,
                account_type,
                order_type,
                price_type,
                order_remark,
                strategy_name,
            )
            self._publish_order_meta_record(order_meta_record, push=True, persist=True)
        previous_order_id = self._get_last_order_id(account_id, account_type, strategy_name) if capture_previous_id else None
        pending_sync_order = None
        if resolve_order_id:
            pending_sync_order = self._register_pending_sync_order(
                account_id,
                account_type,
                params.get("stock_code", params.get("code", "")),
                order_remark,
                strategy_name,
                previous_order_id,
            )
        if order_meta_record is not None:
            order_meta_record["previous_order_id"] = previous_order_id
        if not self.order_meta_enabled:
            # Register before passorder so a synchronous QMT error can still be correlated.
            self._remember_order_request(
                account_id,
                params.get("stock_code", params.get("code", "")),
                order_remark,
                strategy_name,
            )
        try:
            result = passorder(
                order_type,
                params.get("qmt_order_type", 1101),
                account_id,
                params.get("stock_code", params.get("code", "")),
                price_type,
                params.get("price", 0),
                params.get("order_volume", params.get("num", 0)),
                qmt_strategy_name,
                params.get("quick_trade", 2),
                order_remark,
                self.context,
            )
        except Exception as e:
            self._discard_order_error_context(account_id, params.get("stock_code", params.get("code", "")), qmt_strategy_name)
            if pending_sync_order is not None:
                self._discard_pending_sync_order(pending_sync_order)
            if order_meta_record is not None:
                order_meta_record.update({
                    "status": "failed",
                    "error": str(e),
                })
                self._publish_order_meta_record(order_meta_record, push=True, persist=True)
            raise

        failed = self._is_failed_order_result(result)
        order_id = self._normalize_order_id(result) if trust_request_order_id else None
        if (
            order_id is not None
            and previous_order_id is not None
            and self._order_reference_key(order_id) == self._order_reference_key(previous_order_id)
        ):
            # Some QMT builds expose the previous get_last_order_id value as
            # passorder's result. Treat it as unresolved and match the new
            # order from the post-submit detail/callback path instead.
            order_id = None
        if order_meta_record is not None:
            order_meta_record["request_result"] = self._plain_value(result)
            if order_id is not None:
                order_meta_record["order_id"] = order_id
                order_meta_record["canonical_order_id"] = order_id
                order_meta_record["order_ref"] = str(order_id)
        if failed:
            if pending_sync_order is not None:
                self._discard_pending_sync_order(pending_sync_order)
            if order_meta_record is not None:
                order_meta_record["status"] = "failed"
                self._publish_order_meta_record(order_meta_record, push=True, persist=True)
        else:
            if order_meta_record is not None:
                order_meta_record["status"] = "accepted"
                self._publish_order_meta_record(order_meta_record, push=True, persist=True)
            self._remember_order_request(
                account_id,
                params.get("stock_code", params.get("code", "")),
                order_remark,
                strategy_name,
                order_id=order_id,
            )
        if resolve_order_id and order_id is None and not failed:
            order_id = self._find_order_id(
                account_id,
                account_type,
                order_remark,
                strategy_name,
                previous_order_id,
                params,
                pending_sync_order,
            )
            if order_meta_record is not None and order_id is not None:
                order_meta_record["order_id"] = order_id
                order_meta_record["canonical_order_id"] = order_id
                order_meta_record["order_ref"] = str(order_id)
                order_meta_record["status"] = "bound"
                self._publish_order_meta_record(order_meta_record, push=True, persist=True)
        if not failed:
            self._remember_order_request(
                account_id,
                params.get("stock_code", params.get("code", "")),
                order_remark,
                strategy_name,
                order_id=order_id,
            )
        if pending_sync_order is not None:
            self._discard_pending_sync_order(pending_sync_order)
        return restore_order_remark({
            "request_result": result,
            "order_id": order_id if order_id is not None else -1,
            "order_remark": original_order_remark(order_remark),
            "cfquant_order_remark": order_remark,
            "order_type": order_type,
            "account_type": str(account_type or "").upper(),
            "previous_order_id": previous_order_id,
        })

    @staticmethod
    def _order_error_code(stock_code):
        text = str(stock_code or "").strip().upper()
        if text.startswith(("SH", "SZ", "BJ")) and "." not in text and len(text) > 2:
            text = text[2:]
        return text.split(".", 1)[0]

    def _register_order_error_context(self, account_id, stock_code, strategy_name, order_remark):
        original = str(strategy_name or "")
        internal = "%s&&&_cfq_%s" % (original, uuid.uuid4().hex[:12]) if original else "cfq_%s" % uuid.uuid4().hex[:12]
        key = (str(account_id or "").strip(), self._order_error_code(stock_code), internal)
        now = time.time()
        with self.order_error_contexts_lock:
            cutoff = now - 300.0
            self.order_error_contexts = {
                item_key: item for item_key, item in self.order_error_contexts.items()
                if item.get("created_at", now) >= cutoff
            }
            self.order_error_contexts[key] = {
                "account_id": key[0], "stock_code": key[1],
                "internal_strategy_name": internal, "strategy_name": original,
                "order_remark": str(order_remark or ""), "created_at": now,
                "lifecycle": "pending",
            }
            while len(self.order_error_contexts) > 4096:
                self.order_error_contexts.pop(next(iter(self.order_error_contexts)))
        return internal

    def _discard_order_error_context(self, account_id, stock_code, internal_strategy):
        key = (str(account_id or "").strip(), self._order_error_code(stock_code), str(internal_strategy or ""))
        with self.order_error_contexts_lock:
            self.order_error_contexts.pop(key, None)

    def _consume_order_error_context(self, account_id, stock_code, internal_strategy):
        key = (str(account_id or "").strip(), self._order_error_code(stock_code), str(internal_strategy or ""))
        with self.order_error_contexts_lock:
            return self.order_error_contexts.pop(key, None)

    def _register_pending_sync_order(
        self,
        account_id,
        account_type,
        stock_code,
        order_remark,
        strategy_name,
        previous_order_id,
    ):
        record = {
            "account_id": str(account_id or "").strip(),
            "account_type": str(account_type or "").upper(),
            "stock_code": str(stock_code or "").strip().upper(),
            "order_remark": str(order_remark or ""),
            "strategy_name": str(strategy_name or ""),
            "previous_order_id": previous_order_id,
            "created_at": time.time(),
            "event": threading.Event(),
        }
        with self.pending_sync_orders_lock:
            self.pending_sync_orders.append(record)
        _register_sync_order_callback_relay(self)
        return record

    def _discard_pending_sync_order(self, record):
        if record is None:
            return
        with self.pending_sync_orders_lock:
            self.pending_sync_orders[:] = [
                item for item in self.pending_sync_orders if item is not record
            ]

    def _resolve_pending_sync_order_callback(self, order):
        """Wake a synchronous resolver when QMT publishes the matching order.

        The callback is only a wake-up signal here.  The canonical order id is
        still read from the following ORDER query, because callback m_nRef and
        the order-list id can differ between QMT terminals.
        """
        if not isinstance(order, dict):
            return False
        account_id = str(self._first_value(order, ("account_id", "m_strAccountID")) or "").strip()
        order_remark = order_remark_key(order)
        strategy_name = str(self._first_value(order, ("strategy_name", "m_strStrategyName")) or "")
        stock_code = str(self._first_value(order, ("stock_code", "m_strInstrumentID")) or "").upper()
        stock_base = stock_code.split(".", 1)[0]
        order_sysid = self._first_value(order, ("order_sysid", "m_strOrderSysID"))
        with self.pending_sync_orders_lock:
            for record in list(self.pending_sync_orders):
                if account_id and record.get("account_id") and account_id != record.get("account_id"):
                    continue
                expected_code = str(record.get("stock_code") or "").upper()
                if (
                    expected_code
                    and stock_code
                    and expected_code != stock_code
                    and expected_code.split(".", 1)[0] != stock_base
                ):
                    continue
                expected_remark = str(record.get("order_remark") or "")
                if not order_remark or order_remark != expected_remark:
                    continue
                expected_strategy = str(record.get("strategy_name") or "")
                if not order_remark and strategy_name and expected_strategy and strategy_name != expected_strategy:
                    continue
                if self._is_previous_order_detail(order, record.get("previous_order_id")):
                    continue
                # Some QMT builds include the internal reference directly in
                # the callback.  Keep it so the synchronous path can return
                # without a full ORDER-history query.
                callback_order_id = None
                for name in ("m_nRef", "m_nOrderID", "order_id"):
                    callback_order_id = self._normalize_order_id(self._get_value(order, name))
                    if callback_order_id is not None:
                        break
                previous_key = self._order_reference_key(record.get("previous_order_id"))
                if callback_order_id is not None and self._order_reference_key(callback_order_id) != previous_key:
                    record["callback_order_id"] = callback_order_id
                if order_sysid not in (None, ""):
                    record["callback_order_sysid"] = str(order_sysid)
                record["callback_seen_at"] = time.time()
                record["event"].set()
                return True
        return False

    def _get_last_order_id(self, account_id, account_type, strategy_name=""):
        func = self._get_callable("get_last_order_id")
        if not func:
            return None
        args = (account_id, str(account_type or "stock").lower(), "order")
        try:
            if strategy_name:
                return self._normalize_order_id(func(*(args + (strategy_name,))))
            return self._normalize_order_id(func(*args))
        except TypeError:
            try:
                return self._normalize_order_id(func(*args))
            except Exception:
                return None
        except Exception:
            return None

    def _find_order_id(self, account_id, account_type, order_remark, strategy_name, previous_order_id, params, pending_sync_order=None):
        wait_seconds = params.get("find_order_wait", os.environ.get("CFQUANT_ORDER_ID_WAIT_SECONDS", 2.0))
        try:
            wait_seconds = max(0.0, float(wait_seconds or 0))
        except Exception:
            wait_seconds = 2.0
        deadline = time.time() + wait_seconds
        while True:
            if pending_sync_order is not None:
                callback_order_id = pending_sync_order.get("callback_order_id")
                if callback_order_id is not None:
                    return callback_order_id
            # A callback is the cheap readiness signal.  Waiting for it before
            # querying the complete ORDER list avoids repeatedly transferring
            # multi-megabyte histories through QMT while the new order is still
            # being committed.  A zero wait keeps the one-shot lookup behavior
            # used by callers that explicitly disable waiting.
            if (
                pending_sync_order is not None
                and wait_seconds > 0
                and not pending_sync_order.get("callback_seen_at")
                and time.time() < deadline
            ):
                pending_sync_order["event"].wait(min(0.05, max(0.0, deadline - time.time())))
                pending_sync_order["event"].clear()
                continue
            try:
                orders = self._query_trade_detail({
                    "account": {"account_id": account_id, "account_type": account_type},
                }, "order")
                candidates = []
                callback_candidates = []
                callback_sysid = self._order_reference_key(
                    pending_sync_order.get("callback_order_sysid")
                    if pending_sync_order is not None else None
                )
                for order in orders or []:
                    if order_remark_key(order) != str(order_remark or ""):
                        continue
                    stock_code = str(params.get("stock_code", params.get("code", "")) or "").upper()
                    candidate_code = str(self._first_value(order, ("stock_code", "m_strInstrumentID")) or "").upper()
                    if (
                        stock_code
                        and candidate_code
                        and stock_code != candidate_code
                        and stock_code.split(".", 1)[0] != candidate_code.split(".", 1)[0]
                    ):
                        continue
                    if self._is_previous_order_detail(order, previous_order_id):
                        continue
                    order_id = self._order_id_from_detail(order)
                    if order_id is not None:
                        candidates.append(order_id)
                        if callback_sysid:
                            detail_sysids = []
                            for name in ("m_strOrderSysID", "order_sysid"):
                                detail_sysid = self._order_reference_key(self._get_value(order, name))
                                if detail_sysid and detail_sysid not in detail_sysids:
                                    detail_sysids.append(detail_sysid)
                            if callback_sysid in detail_sysids:
                                callback_candidates.append(order_id)
                if callback_sysid:
                    candidates = callback_candidates
                unique_candidates = []
                seen_candidates = set()
                for order_id in candidates:
                    key = self._order_reference_key(order_id)
                    if key in seen_candidates:
                        continue
                    seen_candidates.add(key)
                    unique_candidates.append(order_id)
                # A repeated remark can match several orders.  QMT does not
                # guarantee the order of get_trade_detail_data(), so never
                # select one by list position.
                if len(unique_candidates) == 1:
                    return unique_candidates[0]
            except Exception as error:
                if pending_sync_order is not None:
                    pending_sync_order["lookup_error"] = str(error)
            # QMT's latest order number is a broker sysid, not the internal ID
            # returned by order queries/callbacks. Wait for the matching detail.
            if time.time() >= deadline:
                return None
            if pending_sync_order is not None:
                pending_sync_order["event"].wait(min(0.05, max(0.0, deadline - time.time())))
                pending_sync_order["event"].clear()
            else:
                time.sleep(0.05)

    def _order_id_from_detail(self, order):
        # Prefer raw QMT references.  order_id may have been filled by the
        # metadata reconciler from another callback and must not overwrite the
        # reference belonging to this query row.
        for name in ("m_nRef", "m_nOrderID", "m_strOrderRef", "m_strOrderID", "order_id"):
            order_id = self._normalize_order_id(self._get_value(order, name))
            if order_id is not None:
                return order_id
        return None

    def _order_reference_key(self, value):
        if value is None or isinstance(value, bool):
            return ""
        text = str(value).strip()
        if not text or text in ("0", "-1"):
            return ""
        try:
            number = int(text)
            return str(number) if number > 0 else ""
        except Exception:
            return text

    def _order_reference_values(self, order):
        primary_values = []
        for name in (
            "m_nRef",
            "m_nOrderID",
        ):
            key = self._order_reference_key(self._get_value(order, name))
            if key and key not in primary_values:
                primary_values.append(key)
        if primary_values:
            for name in ("m_strOrderSysID", "order_sysid"):
                key = self._order_reference_key(self._get_value(order, name))
                if key and key not in primary_values:
                    primary_values.append(key)
            return primary_values
        raw_values = []
        for name in ("m_strOrderRef", "m_strOrderID", "m_strOrderSysID", "order_sysid"):
            key = self._order_reference_key(self._get_value(order, name))
            if key and key not in raw_values:
                raw_values.append(key)
        if raw_values:
            return raw_values
        canonical = self._order_reference_key(self._get_value(order, "order_id"))
        return [canonical] if canonical else []

    def _is_previous_order_detail(self, order, previous_order_id):
        previous_key = self._order_reference_key(previous_order_id)
        return bool(previous_key and previous_key in self._order_reference_values(order))

    def _normalize_order_id(self, value):
        if value is None or isinstance(value, bool):
            return None
        if isinstance(value, (int, float)):
            if value <= 0:
                return None
            return int(value) if int(value) == value else value
        text = str(value).strip()
        if not text or text in ("0", "-1"):
            return None
        try:
            number = int(text)
            return number if number > 0 else None
        except Exception:
            return None

    def _is_failed_order_result(self, value):
        if value is False:
            return True
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value < 0
        return str(value).strip() == "-1" if value is not None else False

    def _build_order_meta_record(
        self,
        params,
        msg,
        account_id,
        account_type,
        order_type,
        price_type,
        order_remark,
        strategy_name,
    ):
        return order_meta.normalize_record(
            {
                "bridge_id": self.bridge_id,
                "account_id": account_id,
                "account_type": str(account_type or "").upper(),
                "stock_code": params.get("stock_code", params.get("code", "")),
                "order_type": order_type,
                "price_type": price_type,
                "price": params.get("price", 0),
                "order_volume": params.get("order_volume", params.get("num", 0)),
                "strategy_name": strategy_name,
                "order_remark": original_order_remark(order_remark),
                "cfquant_order_remark": order_remark,
                "user_order_id": order_remark,
                "client_order_id": order_remark,
                "quick_trade": params.get("quick_trade", 2),
                "request_id": (msg or {}).get("id", ""),
                "request_channel": self.request_channel,
                "status": "pending",
                "created_at": time.time(),
            },
            bridge_id=self.bridge_id,
            account_type=account_type,
            account_id=account_id,
        )

    def _publish_order_meta_record(self, record, push=True, persist=True):
        if not self.order_meta_enabled:
            return record
        record = order_meta.normalize_record(record, bridge_id=self.bridge_id)
        self.order_meta_cache.upsert(record)
        payload = order_meta.encode_record(record)
        tx = self.tx
        if tx is None:
            return record
        if push:
            try:
                channel = order_meta.account_meta_channel(
                    record.get("bridge_id") or self.bridge_id,
                    record.get("account_type"),
                    record.get("account_id"),
                )
                tx.push(order_meta.ORDER_META_PUSH_KEY, payload, channel)
            except Exception as e:
                self._log("order meta push failed:%s" % e)
        if persist:
            self._persist_order_meta_record(record, payload=payload)
        return record

    def _persist_order_meta_record(self, record, payload=None):
        if not self.order_meta_enabled:
            return False
        tx = self.tx
        if tx is None:
            return False
        store_key = order_meta.account_store_key(
            record.get("bridge_id") or self.bridge_id,
            record.get("account_type"),
            record.get("account_id"),
        )
        if not store_key:
            return False
        if not self._ensure_order_meta_store(store_key):
            return False
        payload = payload or order_meta.encode_record(record)
        dict_change = getattr(tx, "dict_change", None)
        if not callable(dict_change):
            return False
        ok = False
        for item_key, _ in order_meta.store_entries_for_record(record):
            if not item_key:
                continue
            try:
                dict_change(store_key, item_key, payload)
                ok = True
            except Exception as e:
                self._log("order meta dict_change failed key=%s error=%s" % (store_key, e))
        return ok

    def _ensure_order_meta_store(self, store_key):
        with self.order_meta_store_lock:
            if store_key in self.order_meta_store_initialized:
                return True
            tx = self.tx
            if tx is None:
                return False
            get_func = getattr(tx, "get", None)
            put_func = getattr(tx, "put", None)
            store_value = None
            if callable(get_func):
                try:
                    store_value = get_func(store_key)
                except Exception as e:
                    self._log("order meta get store failed key=%s error=%s" % (store_key, e))
            decoded = store_value if isinstance(store_value, dict) else order_meta.decode_record_payload(store_value)
            if not isinstance(decoded, dict) and callable(put_func):
                try:
                    put_func(store_key, {})
                except Exception as e:
                    self._log("order meta init store failed key=%s error=%s" % (store_key, e))
                    return False
            self.order_meta_store_initialized.add(store_key)
            return True

    def _load_order_meta_store(self, account_id, account_type):
        if not self.order_meta_enabled:
            return {"loaded": 0, "stale": 0}
        tx = self.tx
        if tx is None or not account_id:
            return {"loaded": 0, "stale": 0}
        store_key = order_meta.account_store_key(self.bridge_id, account_type, account_id)
        get_func = getattr(tx, "get", None)
        put_func = getattr(tx, "put", None)
        if not callable(get_func):
            return {"loaded": 0, "stale": 0}
        try:
            store_value = get_func(store_key)
        except Exception as e:
            self._log("order meta load store failed key=%s error=%s" % (store_key, e))
            return {"loaded": 0, "stale": 0}
        if store_value in (None, ""):
            if callable(put_func):
                try:
                    put_func(store_key, {})
                    with self.order_meta_store_lock:
                        self.order_meta_store_initialized.add(store_key)
                except Exception:
                    pass
            return {"loaded": 0, "stale": 0}
        info = self.order_meta_cache.load_store(
            store_value,
            bridge_id=self.bridge_id,
            account_type=account_type,
            account_id=account_id,
        )
        with self.order_meta_store_lock:
            self.order_meta_store_initialized.add(store_key)
        if info.get("loaded") or info.get("stale"):
            self._log(
                "order meta store loaded account=%s type=%s loaded=%s stale=%s"
                % (account_id, str(account_type or "").upper(), info.get("loaded"), info.get("stale"))
            )
        return info

    def _reset_order_meta_store(self, account_id, account_type, reason="manual"):
        if not self.order_meta_enabled:
            return False
        tx = self.tx
        if tx is None or not account_id:
            return False
        store_key = order_meta.account_store_key(self.bridge_id, account_type, account_id)
        put_func = getattr(tx, "put", None)
        if not callable(put_func):
            return False
        try:
            put_func(store_key, {})
            self.order_meta_cache.clear_account(self.bridge_id, account_type, account_id)
            with self.order_meta_store_lock:
                self.order_meta_store_initialized.add(store_key)
            self._log(
                "order meta store reset account=%s type=%s reason=%s"
                % (account_id, str(account_type or "").upper(), reason)
            )
            return True
        except Exception as e:
            self._log("order meta reset failed key=%s error=%s" % (store_key, e))
            return False

    def _order_stock_async(self, params, msg):
        seq = params.get("seq")
        result = self._order_stock(params, msg, resolve_order_id=False, trust_request_order_id=False)
        request_result = result.get("request_result")
        accepted = not self._is_failed_order_result(request_result)
        if not accepted:
            return {"seq": -1, "accepted": False, "request_result": request_result}

        pending = self._async_order_record(params, msg, result)
        self._register_pending_async_order(pending)
        return {"seq": seq, "accepted": True, "request_result": request_result}

    def _async_order_record(self, params, msg, result):
        account = params.get("account") or {}
        return {
            "seq": params.get("seq"),
            "client_id": msg.get("client_id") or msg.get("reply_channel"),
            "account_id": account.get("account_id") or params.get("account_id") or self.account_id,
            "account_type": result.get("account_type") or self._account_type_name(
                account.get("account_type") or params.get("account_type")
            ).upper(),
            "stock_code": str(params.get("stock_code", params.get("code", "")) or "").upper(),
            "strategy_name": params.get("strategy_name", ""),
            "order_remark": order_remark_key(result) or order_remark_key(params),
            "previous_order_id": result.get("previous_order_id"),
            "created_at": time.time(),
        }

    def _register_pending_async_order(self, record):
        with self.pending_async_orders_lock:
            self._prune_pending_async_orders_locked()
            self.pending_async_orders.append(record)

    def _remember_order_request(self, account_id, stock_code, order_remark, strategy_name, order_id=None):
        key = (
            str(account_id or "").strip(),
            str(stock_code or "").strip().upper().split(".", 1)[0],
            str(order_remark or ""),
        )
        if not key[0] or not key[2]:
            return
        metadata = {
            "strategy_name": str(strategy_name or ""),
            "order_remark": str(order_remark or ""),
            "order_id": self._normalize_order_id(order_id),
        }
        with self.order_request_metadata_lock:
            self.order_request_metadata[key] = metadata
            while len(self.order_request_metadata) > 1000:
                self.order_request_metadata.pop(next(iter(self.order_request_metadata)))

    def _enrich_order_request_fields(self, order):
        if not isinstance(order, dict):
            return order
        key = (
            str(self._first_value(order, ("account_id", "m_strAccountID")) or "").strip(),
            str(self._first_value(order, ("stock_code", "m_strInstrumentID")) or "").strip().upper().split(".", 1)[0],
            order_remark_key(order),
        )
        with self.order_request_metadata_lock:
            metadata = self.order_request_metadata.get(key)
            matched_key = key if metadata is not None else None
            if metadata is None and key[0]:
                callback_order_ids = set()
                for name in (
                    "order_id",
                    "m_nRef",
                    "m_nOrderID",
                    "m_strOrderRef",
                    "m_strOrderID",
                ):
                    order_id = self._normalize_order_id(self._first_value(order, (name,)))
                    if order_id is not None:
                        callback_order_ids.add(str(order_id))
                if callback_order_ids:
                    matches = []
                    for candidate_key, candidate in self.order_request_metadata.items():
                        if candidate_key[0] != key[0]:
                            continue
                        if not order_remark_matches_reference(candidate_key[2], key[2]):
                            continue
                        if key[1] and candidate_key[1] and key[1] != candidate_key[1]:
                            continue
                        if isinstance(candidate, dict):
                            candidate_id = self._normalize_order_id(candidate.get("order_id"))
                        else:
                            candidate_id = None
                        if candidate_id is not None and str(candidate_id) in callback_order_ids:
                            matches.append((candidate_key, candidate))
                    if len(matches) == 1:
                        matched_key, metadata = matches[0]
        if isinstance(metadata, dict):
            strategy_name = str(metadata.get("strategy_name") or "")
            order_remark = str(
                metadata.get("order_remark")
                or (matched_key[2] if matched_key is not None else "")
            )
            order_id = self._normalize_order_id(metadata.get("order_id"))
        else:
            # Keep compatibility with bridges created before metadata became structured.
            strategy_name = metadata
            order_remark = str(matched_key[2] if matched_key is not None else "")
            order_id = None
        if strategy_name is not None and not order.get("strategy_name"):
            order["strategy_name"] = strategy_name
            if not order.get("m_strStrategyName"):
                order["m_strStrategyName"] = strategy_name
        if order_remark and not order.get("order_remark"):
            order["order_remark"] = order_remark
        if order_remark:
            for name in ("m_strRemark", "m_strOrderRemark"):
                if not order.get(name):
                    order[name] = order_remark
        # A submission UUID can be shared by several native children. It is
        # sufficient for text metadata, never for replacing a different ID.
        native_id = self._order_id_from_detail(order)
        broker_id = self._first_value(order, ("order_sysid", "m_strOrderSysID"))
        missing_id_unambiguous = (native_id is None and not broker_id
                                 and not self.order_callback_cache.submission_is_ambiguous(
                                     order, self._account_type_name(order.get("account_type"))))
        if order_id is not None and (native_id == order_id or missing_id_unambiguous):
            order_meta.reconcile_order_id(order, order_id)
            for name in ("m_nRef", "m_nOrderID"):
                if self._normalize_order_id(order.get(name)) is None:
                    order[name] = order_id
            for name in ("m_strOrderRef", "m_strOrderID"):
                if order.get(name) is None or str(order.get(name)).strip() in ("", "0", "-1"):
                    order[name] = str(order_id)
        self.order_callback_cache.enrich(order, self._account_type_name(order.get("account_type")))
        return restore_order_remark(order)

    def _remember_order_callback_fields(self, order):
        self.order_callback_cache.remember(order, self._account_type_name(order.get("account_type")))

    def _enrich_query_order_meta_fields(self, data, account_id="", account_type=""):
        if not isinstance(data, dict):
            return data
        if not self.order_meta_enabled:
            return data
        account_id = str(account_id or self._first_value(data, ("account_id", "m_strAccountID")) or "").strip()
        account_type = order_meta.normalize_account_type(account_type or data.get("account_type") or self.account_type)
        if account_id:
            data.setdefault("account_id", account_id)
            data.setdefault("m_strAccountID", account_id)
        if account_type:
            data.setdefault("account_type", account_type)
        try:
            record, match_info = self._resolve_direct_query_order_meta(data, account_id, account_type)
            if record is None and account_id:
                self._load_order_meta_store(account_id, account_type)
                record, match_info = self._resolve_direct_query_order_meta(data, account_id, account_type)
            if record:
                canonical_bound = False
                query_order_id = self._normalize_order_id(data.get("order_id"))
                if (
                    query_order_id is not None
                    and order_meta.canonical_order_id_from_record(record) is None
                ):
                    record["order_id"] = query_order_id
                    record["canonical_order_id"] = query_order_id
                    record["updated_at"] = time.time()
                    canonical_bound = True
                order_meta.apply_record_to_callback(data, record, match_info)
                if canonical_bound or match_info.get("bound_order_ref"):
                    self._persist_order_meta_record(record, payload=order_meta.encode_record(record))
        except Exception as e:
            self._log("query order meta enrich failed account=%s type=%s error=%s" % (account_id or "-", account_type or "-", e))
        return data

    def _resolve_direct_query_order_meta(self, data, account_id, account_type):
        return self.order_meta_cache.resolve_callback(
            data, bridge_id=self.bridge_id, account_type=account_type,
            account_id=account_id, allow_pending=False, query=True,
        )

    def _prune_pending_async_orders_locked(self):
        wait_seconds = os.environ.get("CFQUANT_ASYNC_ORDER_RESPONSE_WAIT_SECONDS", 60.0)
        try:
            wait_seconds = max(1.0, float(wait_seconds or 60.0))
        except Exception:
            wait_seconds = 60.0
        cutoff = time.time() - wait_seconds
        self.pending_async_orders[:] = [
            item for item in self.pending_async_orders
            if item.get("created_at", 0) >= cutoff
        ]

    def _consume_pending_async_order(self, order):
        order_id = self._order_id_from_detail(order)
        if order_id is None:
            return None
        account_id = str(self._first_value(order, ("account_id", "m_strAccountID")) or "").strip()
        order_remark = order_remark_key(order)
        strategy_name = str(self._first_value(order, ("strategy_name", "m_strStrategyName")) or "")
        stock_code = str(self._first_value(order, ("stock_code", "m_strInstrumentID")) or "").upper()
        stock_code_base = stock_code.split(".", 1)[0]
        with self.pending_async_orders_lock:
            self._prune_pending_async_orders_locked()
            for index, item in enumerate(self.pending_async_orders):
                if account_id and str(item.get("account_id") or "").strip() != account_id:
                    continue
                if item.get("previous_order_id") is not None and order_id == item.get("previous_order_id"):
                    continue
                expected_remark = str(item.get("order_remark") or "")
                expected_strategy = str(item.get("strategy_name") or "")
                if is_unique_order_remark(expected_remark) and order_remark != expected_remark:
                    continue
                if order_remark and expected_remark and order_remark != expected_remark:
                    continue
                if not order_remark and strategy_name and expected_strategy and strategy_name != expected_strategy:
                    continue
                expected_code = str(item.get("stock_code") or "").upper()
                if (
                    expected_code
                    and stock_code
                    and expected_code != stock_code
                    and expected_code.split(".", 1)[0] != stock_code_base
                ):
                    continue
                return self.pending_async_orders.pop(index), order_id
        return None

    def _handle_async_order_callback(self, order):
        matched = self._consume_pending_async_order(order)
        if not matched:
            return False
        record, order_id = matched
        if isinstance(order, dict):
            order["order_remark"] = record.get("order_remark", "")
            order["strategy_name"] = record.get("strategy_name", "")
            if not order.get("m_strRemark"):
                order["m_strRemark"] = record.get("order_remark", "")
            if not order.get("m_strStrategyName"):
                order["m_strStrategyName"] = record.get("strategy_name", "")
        self._remember_order_request(
            record.get("account_id"),
            record.get("stock_code"),
            record.get("order_remark"),
            record.get("strategy_name"),
            order_id=order_id,
        )
        self._send_async_order_response(record, order_id)
        restore_order_remark(order)
        return True

    def _send_async_order_response(self, record, order_id):
        data = {
            "account_type": record.get("account_type"),
            "account_id": record.get("account_id", ""),
            "order_id": order_id,
            "strategy_name": record.get("strategy_name", ""),
            "order_remark": record.get("order_remark", ""),
            "seq": record.get("seq"),
        }
        self._send_trader_event(record.get("client_id"), "on_order_stock_async_response", restore_order_remark(data))

    def _order_stock_batch(self, params, msg):
        orders = params.get("orders") or []
        if not isinstance(orders, list) or not orders:
            raise ValueError("orders must be a non-empty list")
        common_account = params.get("account") or {}
        stop_on_error = bool(params.get("stop_on_error"))
        results = []
        for index, order in enumerate(orders):
            row = dict(params)
            row.pop("orders", None)
            row.update(order or {})
            if common_account and not row.get("account"):
                row["account"] = common_account
            if self._first_param(row, ("order_remark", "remark", "strategy_name")) is None:
                row["order_remark"] = "%s_%s" % (params.get("order_remark") or msg.get("id", "batch_order"), index + 1)
            try:
                result = self._order_stock(row, msg)
                results.append({
                    "index": index,
                    "ok": True,
                    "stock_code": row.get("stock_code", row.get("code", "")),
                    "result": result,
                })
            except Exception as e:
                results.append({
                    "index": index,
                    "ok": False,
                    "stock_code": row.get("stock_code", row.get("code", "")),
                    "error": str(e),
                })
                if stop_on_error:
                    break
        return {
            "total": len(orders),
            "submitted": len([item for item in results if item.get("ok")]),
            "failed": len([item for item in results if not item.get("ok")]),
            "results": results,
        }

    def _cancel_order_stock(self, params):
        cancel_func = self._get_callable("cancel")
        if not cancel_func:
            raise NotImplementedError("cancel not found")
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id") or self.account_id
        order_id = str(params.get("order_id", ""))
        if not account_id:
            raise ValueError("account_id is required")
        if not order_id:
            raise ValueError("order_id is required")
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        validate_connect_market(account_type, params.get("stock_code"), self._market_suffix(params.get("market")))
        result = cancel_func(order_id, account_id, account_type, self.context)
        return {"cancel_result": 0 if result else -1, "request_result": result, "order_id": order_id}

    def _cancel_order_stock_async(self, params, msg):
        result = self._cancel_order_stock(params)
        data = {
            "seq": params.get("seq"),
            "account_id": (params.get("account") or {}).get("account_id", params.get("account_id", "")),
            "account_type": self._account_type_name((params.get("account") or {}).get("account_type") or params.get("account_type")).upper(),
            "order_id": params.get("order_id"),
            "order_sysid": result.get("order_sysid", "") if isinstance(result, dict) else "",
            "cancel_result": result.get("cancel_result", -1) if isinstance(result, dict) else result,
            "error_msg": result.get("error_msg", "") if isinstance(result, dict) else "",
        }
        self._send_trader_event(msg.get("client_id"), "on_cancel_order_stock_async_response", data)
        return result

    def _cancel_order_stock_sysid(self, params):
        row = dict(params)
        row["order_id"] = params.get("sysid", params.get("order_id", ""))
        result = self._cancel_order_stock(row)
        result["market"] = params.get("market")
        result["sysid"] = params.get("sysid")
        return result

    def _cancel_order_stock_sysid_async(self, params, msg):
        result = self._cancel_order_stock_sysid(params)
        data = {
            "seq": params.get("seq"),
            "account_id": (params.get("account") or {}).get("account_id", params.get("account_id", "")),
            "account_type": self._account_type_name((params.get("account") or {}).get("account_type") or params.get("account_type")).upper(),
            "order_id": params.get("sysid", params.get("order_id")),
            "order_sysid": params.get("sysid", ""),
            "cancel_result": result.get("cancel_result", -1) if isinstance(result, dict) else result,
            "error_msg": result.get("error_msg", "") if isinstance(result, dict) else "",
        }
        self._send_trader_event(msg.get("client_id"), "on_cancel_order_stock_async_response", data)
        return result

    def _dispatch_xttrader_compat(self, action, params, msg):
        method = action.split(".", 1)[1]
        if method in SMT_ASYNC_ARGUMENT_COUNTS:
            return self._smt_request(params, msg, method)
        if method in ("smt_query_quoter", "smt_query_compact", "smt_query_order"):
            self._credit_account_id(params)
            rows = self._generic_xttrader_call(method, params)
            if rows is None:
                return None
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                raise ValueError("%s requires a list of SMT result dictionaries" % method)
            return self._plain_value(rows)
        if method in XTTRADER_OBJECT_QUERY_TYPES and method != "query_position_statistics":
            rows = self._generic_xttrader_call(method, params)
            return self._format_compat_query_objects(rows, XTTRADER_OBJECT_QUERY_TYPES[method], force_list=True)
        if method == "query_position_statistics":
            if self._get_callable("get_trade_detail_data"):
                return self._query_qmt_objects(params, XtPositionStatistics, "get_trade_detail_data", "FUTURE")
            rows = self._generic_xttrader_call(method, params)
            return self._format_compat_query_objects(rows, XtPositionStatistics, force_list=True)
        if method == "query_credit_detail":
            return self._query_credit_detail(params)
        if method == "query_stk_compacts":
            return self._query_stk_compacts(params)
        if method in ("query_credit_assure", "query_credit_subjects", "query_credit_slo_code"):
            self._credit_account_id(params)
            cls, source = {
                "query_credit_assure": (CreditAssure, "get_assure_contract"),
                "query_credit_subjects": (CreditSubjects, "get_assure_contract"),
                "query_credit_slo_code": (CreditSloCode, "get_enable_short_contract"),
            }[method]
            if self._get_callable(source):
                return self._query_qmt_objects(params, cls, source, "CREDIT")
            rows = self._generic_xttrader_call(method, params)
            return self._format_credit_rows(rows, params, cls, method)
        if method == "query_new_purchase_limit":
            func = self._get_callable("get_new_purchase_limit")
            if func:
                return func(self._query_account_id(params))
        if method == "query_ipo_data":
            func = self._get_callable("get_ipo_data")
            if func:
                return func()
        if method == "query_com_fund":
            rows = self._query_trade_detail(params, "account")
            return rows[0] if rows else {}
        if method == "query_com_position":
            return self._query_trade_detail(params, "position")
        if method == "query_stock_asset_async":
            return self._query_trade_detail(params, "account")
        if method == "query_stock_orders_async":
            return self._query_trade_detail(params, "order")
        if method == "query_stock_trades_async":
            return self._query_trade_detail(params, "deal")
        if method == "query_stock_positions_async":
            return self._query_trade_detail(params, "position")
        if method in XTTRADER_TRANSFER_RESULT_METHODS:
            result = self._generic_xttrader_call(method, params)
            return self._format_transfer_result(result, params)
        return self._generic_xttrader_call(method, params)

    def _query_account_id(self, params):
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id") or self.account_id
        if not isinstance(account_id, str) or not account_id.strip():
            raise ValueError("account_id must be a non-empty string")
        return account_id

    def _query_credit_detail(self, params):
        account_id = self._credit_account_id(params)
        func = self._get_callable("get_trade_detail_data")
        if not func:
            rows = self._generic_xttrader_call("query_credit_detail", params)
            return self._format_credit_rows(rows, params, XtCreditDetail, "query_credit_detail")
        rows = self._call_trade_detail_data(func, account_id, "credit", "account")
        return self._format_credit_rows(rows, params, XtCreditDetail, "get_trade_detail_data")

    def _smt_response_data(self, raw):
        # Validate before SDK coercion: bool("false") and str([]) must never
        # turn a malformed acknowledgement into a final business response.
        data = self._plain_object(raw)
        data = dict(data) if isinstance(data, dict) else {}
        aliases = {
            "success": ("m_bSuccess",),
            "msg": ("m_strMsg", "m_strError", "error"),
            "apply_id": ("m_strApplyID", "m_strApplyId", "applyId"),
            "account_id": (), "m_strAccountID": (),
            "account_type": (), "m_nAccountType": (),
            "m_strAccountType": (), "m_nBrokerType": (),
        }
        for target, sources in aliases.items():
            for name in (target,) + sources:
                value = self._get_value(raw, name)
                if value is not None:
                    data[target] = value
                    break
        return data

    def _smt_request(self, params, msg, method):
        account_id = self._credit_account_id(params)
        seq = params.get("seq")
        client_id = msg.get("client_id") or msg.get("reply_channel")
        if isinstance(seq, bool) or not isinstance(seq, int) or seq <= 0 or not client_id:
            raise ValueError("SMT request requires a positive seq and client_id")
        args = list(params.get("args") or [])
        if len(args) != SMT_ASYNC_ARGUMENT_COUNTS[method] or params.get("kwargs"):
            raise ValueError("invalid arguments for %s" % method)
        func = self._get_callable(method)
        if not func:
            raise NotImplementedError(
                "xttrader.%s_async is unavailable: this QMT does not expose %s with a final SMT business response"
                % (method, method)
            )
        # A broker extension must return its final business response. Do not
        # retry a mutating call with alternative signatures or treat an ACK as success.
        raw = func(account_id, *args)
        if raw is False or (isinstance(raw, int) and not isinstance(raw, bool) and raw == -1):
            return {"seq": -1, "accepted": False}
        data = self._smt_response_data(raw)
        if not data:
            raise RuntimeError("%s returned no final business response; outcome unknown, reconcile before retrying" % method)
        for name in ("account_id", "m_strAccountID"):
            if data.get(name) not in (None, "", account_id):
                raise ValueError("%s returned a different account" % method)
        for name in ("account_type", "m_nAccountType", "m_strAccountType", "m_nBrokerType"):
            if data.get(name) not in (None, "") and str(data[name]).upper() not in ("3", "CREDIT"):
                raise ValueError("%s returned a non-CREDIT account" % method)
        apply_id = data.get("apply_id")
        valid_apply_id = isinstance(apply_id, str) and bool(apply_id.strip())
        if isinstance(apply_id, int) and not isinstance(apply_id, bool) and apply_id == -1:
            valid_apply_id = data.get("success") is False
        if (not isinstance(data.get("success"), bool)
                or not valid_apply_id
                or not isinstance(data.get("msg"), str)):
            raise RuntimeError("%s returned an incomplete business response; outcome unknown, reconcile before retrying" % method)
        if data["success"] and str(data["apply_id"]) == "-1":
            raise RuntimeError("%s returned success without a valid apply_id" % method)
        data.update(seq=seq, account_id=account_id, account_type=3)
        self._send_trader_event(client_id, "on_smt_appointment_async_response", data)
        return {"seq": seq, "accepted": True}

    def _credit_account_id(self, params):
        account_id = self._query_account_id(params)
        account = params.get("account") or {}
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        if account_type.upper() != "CREDIT":
            raise ValueError("credit query requires a CREDIT account")
        return account_id

    def _query_stk_compacts(self, params):
        account_id = self._credit_account_id(params)
        func = self._get_callable("get_unclosed_compacts")
        if func:
            rows = func(account_id, "CREDIT")
            source = "get_unclosed_compacts"
        else:
            func = self._get_callable("get_debt_contract")
            if func:
                rows = func(account_id)
                source = "get_debt_contract"
            else:
                rows = self._generic_xttrader_call("query_stk_compacts", params)
                source = "query_stk_compacts"
        return self._format_credit_rows(rows, params, StkCompacts, source)

    def _format_credit_rows(self, rows, params, cls, source):
        account_id = self._credit_account_id(params)
        if rows is None:
            return None
        if isinstance(rows, (str, bytes, dict)):
            raise ValueError("%s returned an invalid credit query result" % source)
        result = []
        known_fields = cls.known_field_names() if hasattr(cls, "known_field_names") else set(getattr(cls, "_field_aliases", {}))
        for row in rows:
            if isinstance(row, dict):
                data = self._plain_value(row)
            else:
                data = {}
                for name in dir(row):
                    if not name.startswith("m_") and name not in known_fields:
                        continue
                    value = getattr(row, name)
                    if not callable(value):
                        data[name] = self._plain_value(value)
            if not data:
                raise ValueError("%s returned an invalid credit account row" % source)
            for name in ("account_id", "m_strAccountID"):
                if data.get(name) not in (None, "", account_id):
                    raise ValueError("%s returned a different account" % source)
            for name in ("account_type", "m_nAccountType", "m_strAccountType", "m_nBrokerType"):
                if data.get(name) not in (None, "") and str(data[name]).upper() not in ("3", "CREDIT"):
                    raise ValueError("%s returned a non-CREDIT account" % source)
            data["account_id"] = account_id
            data["account_type"] = 3
            if cls is XtCreditDetail and source == "get_trade_detail_data":
                # Cached QMT quotas mean "used", whereas XtCreditDetail defines
                # these two names as "frozen". Preserve them outside SDK fields.
                raw_quotas = {name: data.pop(name) for name in ("m_dFinUsedQuota", "m_dSloUsedQuota") if name in data}
                if raw_quotas:
                    data["cfquant_qmt_fields"] = raw_quotas
            data = dict(vars(cls.from_any(data)))
            data["cfquant_source"] = source
            data["cfquant_missing_fields"] = [name for name in cls._field_aliases if data.get(name) is None]
            result.append(data)
        return result

    def _query_qmt_objects(self, params, cls, source, required_account_type):
        account_id = self._query_account_id(params)
        account = params.get("account") or {}
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        if account_type.upper() != required_account_type:
            raise ValueError("%s requires a %s account" % (cls.__name__, required_account_type))
        func = self._get_callable(source)
        if not func:
            raise NotImplementedError("%s not found" % source)
        if cls is XtPositionStatistics:
            rows = self._call_trade_detail_data(func, account_id, "future", "position_statistics")
        else:
            rows = func(account_id)
        if required_account_type == "CREDIT":
            return self._format_credit_rows(rows, params, cls, source)
        if rows is None:
            return None
        result = []
        for row in rows:
            obj = cls.from_any(row, normalize=self._plain_value)
            if not isinstance(obj, cls):
                raise ValueError("%s returned an invalid query row" % source)
            data = dict(vars(obj))
            if not data.get("account_id"):
                data["account_id"] = account_id
            if str(data["account_id"]) != account_id:
                raise ValueError("%s returned a different account" % source)
            result.append(data)
        return result

    def _format_compat_query_objects(self, rows, cls=None, force_list=False):
        if rows is None:
            return None
        is_list = isinstance(rows, (list, tuple))
        values = list(rows) if is_list else [rows]
        result = [self._format_compat_query_object(row, cls) for row in values]
        return result if force_list or is_list else result[0]

    def _format_compat_query_object(self, row, cls=None):
        data = self._plain_object(row, self._known_query_fields(cls))
        if not isinstance(data, dict):
            return data
        if cls is None:
            return data
        obj = cls.from_any(data)
        if hasattr(obj, "__dict__"):
            return self._plain_value(vars(obj))
        return self._plain_value(obj)

    def _known_query_fields(self, cls):
        if cls is None:
            return None
        if hasattr(cls, "known_field_names"):
            return cls.known_field_names()
        if cls is XtAccountStatus:
            return set(_with_qmt_compact_aliases(
                "account_id",
                "account_type",
                "m_strAccountID",
                "m_nAccountType",
                "m_strAccountType",
                "m_nBrokerType",
                "status",
                "m_nStatus",
                "m_nLoginStatus",
                "login_status",
            ))
        return None

    def _plain_object(self, value, known_fields=None):
        if value is None or isinstance(value, (str, bool, int, float, bytes)):
            return self._plain_value(value)
        if isinstance(value, dict):
            return self._plain_value(value)
        if isinstance(value, (list, tuple)):
            return [self._plain_object(item, known_fields) for item in value]
        if hasattr(value, "__dict__"):
            return self._plain_value(vars(value))
        data = {}
        for name in dir(value):
            if name.startswith("_"):
                continue
            if known_fields is not None and name not in known_fields and not name.startswith("m_"):
                continue
            try:
                field = getattr(value, name)
            except Exception as e:
                self._log(
                    "query object getattr failed type=%s field=%s error=%s"
                    % (type(value).__name__, name, e)
                )
                continue
            if callable(field):
                continue
            data[name] = self._plain_value(field)
        return data if data else self._plain_value(value)

    def _format_transfer_result(self, result, params):
        seq = params.get("seq")
        if isinstance(result, (list, tuple)) and len(result) >= 2:
            return {"seq": seq, "success": self._plain_value(result[0]), "msg": self._plain_value(result[1])}
        data = self._plain_object(result)
        if isinstance(data, dict):
            success = self._first_present(data, ("success", "m_bSuccess", "ok", "accepted"))
            msg = self._first_present(data, ("msg", "m_strMsg", "m_strError", "message", "error", "error_msg"), "")
            return {
                "seq": seq if seq is not None else self._first_present(data, ("seq", "m_nSeq", "request_id")),
                "success": success,
                "msg": msg,
            }
        return data

    def _first_present(self, data, names, default=None):
        for name in names:
            if name in data and data.get(name) is not None:
                return data.get(name)
        return default

    def _dispatch_xtdata_compat(self, action, params, msg):
        method = action.split(".", 1)[1]
        if method in L2_GET_PERIODS:
            return l2_query(self._get_callable("get_market_data_ex"), L2_GET_PERIODS[method], params)
        if method == "get_l2thousand_queue":
            func = require_l2_callable(self._get_callable(method), method)
            return quote_plain(func(params.get("stock_code", ""), gear_num=params.get("gear_num"), price=thousand_price(params)))
        adapters = {
            "get_cb_info": self._get_cb_info,
            "get_divid_factors": self._get_divid_factors,
            "get_sector_list": self._get_sector_list,
            "create_sector_folder": self._create_sector_folder,
            "create_sector": self._create_sector,
            "reset_sector": self._reset_sector,
            "remove_stock_from_sector": self._remove_stock_from_sector,
            "call_formula_batch": self._call_formula_batch,
        }
        if method in adapters:
            return adapters[method](*(params.get("args") or []), **(params.get("kwargs") or {}))
        if method == "get_trading_dates":
            return self._get_trading_dates(params)
        if method in (
            "is_stock",
            "is_fund",
            "is_future",
            "get_stock_type",
            "get_stock_name",
            "get_open_date",
            "get_contract_expire_date",
            "get_contract_multiplier",
        ):
            return self._call_stock_callable(method, params)
        if method == "get_weight_in_index":
            return self._get_weight_in_index(params)
        if method == "get_turnover_rate":
            return self._get_turnover_rate(params)
        if method in ("get_ETF_list", "get_etf_list"):
            return self._get_etf_list(params)
        if method == "get_option_detail_data":
            return self._get_option_detail_data(params)
        if method == "get_option_list":
            return self._get_option_list(params)
        if method == "get_option_undl":
            return self._get_option_undl(params)
        if method == "get_option_undl_data":
            return self._get_option_undl_data(params)
        if method == "get_his_st_data":
            return self._get_his_st_data(params)
        if method == "get_his_index_data":
            return self._get_his_index_data(params)
        if method == "get_factor_data":
            return self._get_factor_data(params)
        if method in ("get_financial_data_ori", "get_financial_data_raw"):
            return self._get_raw_financial_data(params)
        if method in XTDATA_MAINCHAIN_UNSUPPORTED:
            raise NotImplementedError(
                "xtdata.%s belongs to MiniQMT client/local data-dir management and is not implemented in cfquant QMT bridge"
                % method
            )
        if method in XTDATA_COMPAT_CANDIDATES:
            return self._generic_xtdata_call(method, params, msg)
        source = self._source_state()
        hint = "; bridge source changed on disk, restart the QMT process to load the updated module" if source["restart_required"] else ""
        raise NotImplementedError("xtdata.%s is not implemented by cfquant QMT bridge%s" % (method, hint))

    def _generic_xtdata_call(self, method, params, msg=None):
        candidates = XTDATA_COMPAT_CANDIDATES.get(method, (method,))
        func = self._get_callable(*candidates)
        if not func:
            raise NotImplementedError(
                "xtdata.%s requires QMT callable: %s"
                % (method, ", ".join(candidates))
            )
        args = list(params.get("args") or [])
        kwargs = dict(params.get("kwargs") or {})
        callback_event = params.get("callback_event")
        callback_positions = []
        for item in params.get("callback_positions") or []:
            try:
                callback_positions.append(int(item))
            except Exception:
                pass
        client_id = msg.get("client_id") if msg else None

        variants = []
        if callback_event and client_id:
            def callback(data):
                self._send_event(
                    client_id,
                    callback_event,
                    data,
                    meta=self._generic_xtdata_event_meta(params, method, "callback"),
                )

            callback_args = list(args)
            for index in callback_positions:
                if 0 <= index < len(callback_args):
                    callback_args[index] = callback
            if callback_positions:
                variants.append((tuple(callback_args), dict(kwargs)))
            callback_kwargs = dict(kwargs)
            callback_kwargs.setdefault(params.get("callback_name") or "callback", callback)
            variants.append((tuple(args), callback_kwargs))
            variants.append((tuple(args) + (callback,), dict(kwargs)))
        variants.extend([
            (tuple(args), dict(kwargs)),
            ((params,), {}),
            ((), {}),
        ])
        return self._call_variants(func, variants)

    def _generic_xtdata_event_meta(self, params, method, stage):
        meta = {
            "xtdata_generic": True,
            "method": method,
            "stage": stage,
            "bridge_id": self.bridge_id,
        }
        for key in ("job_id", "download_job_id", "stock_code", "stockcode", "period", "start_time", "end_time"):
            value = params.get(key)
            if value not in (None, ""):
                meta[key] = value
        return meta

    def _generic_xttrader_call(self, method, params):
        candidates = XTTRADER_COMPAT_CANDIDATES.get(method, (method,))
        if method == "query_account_info":
            candidates += ("query_account_infos", "get_account_infos")
        func = self._get_callable(*candidates)
        if not func:
            if method in ("query_account_info", "query_account_infos", "query_account_status"):
                return self._query_account_records(method, params)
            raise NotImplementedError(
                "xttrader.%s requires QMT callable: %s"
                % (method, ", ".join(candidates))
            )
        args = list(params.get("args") or [])
        kwargs = dict(params.get("kwargs") or {})
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id") or self.account_id
        account_type_value = account.get("account_type") or params.get("account_type")
        account_type = self._account_type_name(account_type_value)
        variants = []
        if account:
            variants.extend([
                ((account,) + tuple(args), kwargs),
                ((account_id,) + tuple(args), kwargs),
                ((account_id, account_type.lower()) + tuple(args), kwargs),
                ((account_id, account_type) + tuple(args), kwargs),
                ((account_id, account_type_value) + tuple(args), kwargs),
            ])
        variants.extend([
            (tuple(args), kwargs),
            ((params,), {}),
        ])
        return self._call_variants(func, variants)

    def _account_record_type(self, value):
        # Match the account types accepted by QMT's trade-detail API. Keep
        # unknown values explicit instead of silently treating them as STOCK.
        names = {"FUTURE": 1, "STOCK": 2, "SECURITY": 2, "CREDIT": 3,
                 "FUTURE_OPTION": 5, "STOCK_OPTION": 6, "HUGANGTONG": 7,
                 "NEW3BOARD": 10, "SHENGANGTONG": 11}
        text = str(self._plain_value(value)).strip().upper()
        result = names.get(text)
        if result is None and text.isdigit():
            result = int(text)
        if isinstance(value, bool) or result not in names.values():
            raise ValueError("unsupported account type for QMT account query: %s" % text)
        return result

    def _account_record_status(self, data):
        # Do not infer login state from a successful RPC or a cached balance.
        names = ("login_status", "m_nLoginStatus", "status", "m_nStatus", "m_strStatus")
        states = {"无效": -1, "正常": 0, "连接中": 1, "登录中": 2, "登陆中": 2,
                  "失败": 3, "初始化中": 4, "数据刷新校正中": 5, "收盘后": 6,
                  "穿透副链接断开": 7, "系统停用": 8, "用户停用": 9}
        for name in names:
            value = data.get(name)
            if value is None or value == "":
                continue
            text = str(value).strip()
            if not isinstance(value, bool) and text in {str(i) for i in range(-1, 10)}:
                return int(text)
            if text in states:
                return states[text]
            # An unrecognized explicit status must not become a stale "OK"
            # from a lower-priority alias.
            return None
        return None

    def _account_record_value(self, row, name):
        # Some standalone QMT builds expose mstrAccountID/mnBrokerType.
        value = self._get_value(row, name)
        if value is None and name.startswith("m_"):
            value = self._get_value(row, "m" + name[2:])
        return value

    def _query_account_records(self, method, params):
        func = self._get_callable("get_trade_detail_data")
        if not func:
            raise NotImplementedError(
                "xttrader.%s requires QMT account query functions or "
                "get_trade_detail_data(account_id, account_type, 'account')" % method)
        account_id = self._query_account_id(params)
        account = params.get("account") or {}
        requested_type = account.get("account_type") or params.get("account_type") or self.account_type or "STOCK"
        account_type = self._account_record_type(requested_type)
        rows = self._call_trade_detail_data(func, account_id, self._account_type_name(account_type).lower(), "account")
        if rows is None:
            return []
        if isinstance(rows, (str, bytes, dict)):
            raise ValueError("get_trade_detail_data returned an invalid account query result")
        result = []
        identity_fields = ("account_id", "m_strAccountID", "m_strAccountId", "m_strAccount", "fund_account", "m_strFundAccount")
        type_fields = ("account_type", "m_nAccountType", "m_strAccountType", "broker_type", "m_nBrokerType")
        aliases = {"platform_id": ("platform_id", "m_nPlatformID"),
                   "account_classification": ("account_classification", "m_nAccountClassification")}
        status_fields = ("login_status", "m_nLoginStatus", "status", "m_nStatus", "m_strStatus")
        fields = identity_fields + type_fields + status_fields + tuple(name for group in aliases.values() for name in group)
        for row in rows:
            # Read native C++ properties as well as dicts, including compact
            # field spellings; never expose unrelated native row attributes.
            data = {name: self._account_record_value(row, name) for name in fields}
            if not any(data.get(name) not in (None, "") for name in identity_fields):
                raise ValueError("get_trade_detail_data returned an account row without account_id")
            for name in identity_fields:
                if data[name] not in (None, "") and str(data[name]).strip() != account_id:
                    raise ValueError("get_trade_detail_data returned a different account")
            for name in type_fields:
                if data[name] not in (None, "") and self._account_record_type(data[name]) != account_type:
                    raise ValueError("get_trade_detail_data returned a different account type")
            status = self._account_record_status(data)
            item = {"account_id": account_id, "account_type": account_type,
                    "cfquant_source": "get_trade_detail_data"}
            if method == "query_account_status":
                item["status"] = status
                missing = ["status"] if status is None else []
            else:
                item.update(broker_type=account_type, login_status=status)
                for target, sources in aliases.items():
                    item[target] = next((data[name] for name in sources if data[name] not in (None, "")), None)
                missing = [name for name in ("platform_id", "account_classification", "login_status")
                           if item[name] is None]
            item["cfquant_missing_fields"] = missing
            item["cfquant_qmt_status"] = {name: data[name] for name in status_fields if data[name] is not None}
            result.append(item)
        return result

    def _dispatch_timed_account_query(self, action, params, msg, detail_type):
        started = time.perf_counter()
        received = msg.get("_received_monotonic")
        timing = {
            "available": True,
            "received_at": msg.get("_received_at"), "dequeued_at": msg.get("_dequeued_at"),
            "queue_ms": round(max(0.0, started - received) * 1000, 3) if received is not None else None,
            "dispatch_at": time.time(), "native_ms": 0.0, "native_calls": [],
        }
        if msg.get("_pipe_received") is not None:
            timing["receive_queue_ms"] = round((received - msg["_pipe_received"]) * 1000, 3)
        msg["_response_meta"] = {"timing": {"qmt": timing}}
        # Log before calling native code too: a blocked call never reaches finally.
        self._log("account_query_start action=%s id=%s queue_ms=%s" % (action, msg.get("id"), timing["queue_ms"]))
        try:
            return self._query_trade_detail(params, detail_type, timing=timing)
        finally:
            timing["execute_ms"] = round((time.perf_counter() - started) * 1000, 3)
            timing["finished_at"] = time.time()
            self._log("account_query_done action=%s id=%s queue_ms=%s native_ms=%.3f execute_ms=%.3f" % (
                action, msg.get("id"), timing["queue_ms"], timing["native_ms"], timing["execute_ms"]))

    def _dispatch_timed_market_data(self, action, params, msg):
        started = time.perf_counter()
        received = msg.get("_received_monotonic")
        timing = {
            "available": True,
            "received_at": msg.get("_received_at"), "dequeued_at": msg.get("_dequeued_at"),
            "dispatch_at": time.time(),
            "queue_ms": round(max(0.0, started - received) * 1000, 3) if received is not None else None,
            "native_ms": 0.0, "convert_ms": 0.0,
            "native_calls": [], "fallback_used": False,
        }
        if msg.get("_pipe_received") is not None:
            timing["receive_queue_ms"] = round((received - msg["_pipe_received"]) * 1000, 3)
        msg["_response_meta"] = {"timing": {"qmt": timing}}
        try:
            if action == "xtdata.get_full_tick":
                return self._timed_market_call(timing, "get_full_tick", self.context.get_full_tick,
                                               params.get("code_list", []))
            if action == "xtdata.get_market_data_ex":
                return self._get_market_data_ex(params, timing=timing)
            return self._get_market_data(params, timing=timing)
        finally:
            timing["execute_ms"] = round((time.perf_counter() - started) * 1000, 3)
            timing["finished_at"] = time.time()
            self._log(
                "market_timing action=%s id=%s queue_ms=%s native_ms=%.3f convert_ms=%.3f execute_ms=%.3f fallback=%s"
                % (action, msg.get("id"), timing["queue_ms"], timing["native_ms"],
                   timing["convert_ms"], timing["execute_ms"], timing["fallback_used"])
            )

    def _timed_market_call(self, timing, name, func, *args):
        if timing is None:
            return func(*args)
        started = time.perf_counter()
        started_at = time.time()
        succeeded = False
        try:
            result = func(*args)
            succeeded = True
            return result
        finally:
            elapsed = (time.perf_counter() - started) * 1000
            timing["native_ms"] = round(timing["native_ms"] + elapsed, 3)
            timing["native_calls"].append({"method": name, "elapsed_ms": round(elapsed, 3), "ok": succeeded,
                                           "started_at": started_at, "finished_at": time.time()})

    def _legacy_market_result(self, result, params, timing, native=False):
        started = time.perf_counter()
        try:
            convert = normalize_market_data_result if native else market_data_legacy_shape
            return convert(result, params.get("period", "1d"),
                           params.get("field_list", []), params.get("stock_list", []))
        finally:
            if timing is not None:
                timing["convert_ms"] = round(timing["convert_ms"] + (time.perf_counter() - started) * 1000, 3)

    def _get_market_data(self, params, timing=None):
        if params.get("period") in L2_PERIODS:
            result = self._get_market_data_ex(params, timing=timing)
            return self._legacy_market_result(result, params, timing)
        func = self._get_callable("get_market_data")
        if not func:
            if timing is not None:
                timing["fallback_used"] = True
            result = self._get_market_data_ex(params, timing=timing)
            return self._legacy_market_result(result, params, timing)
        result = self._timed_market_call(
            timing, "get_market_data", func,
            params.get("field_list", []),
            params.get("stock_list", []),
            params.get("start_time", ""),
            params.get("end_time", ""),
            params.get("skip_paused", params.get("fill_data", True)),
            params.get("period", "1d"),
            params.get("dividend_type", "none"),
            params.get("count", -1),
        )
        if not market_data_result_needs_fallback(result):
            normalized = self._legacy_market_result(result, params, timing, native=True)
            if normalized is not None:
                return normalized
        if timing is not None:
            timing["fallback_used"] = True
        result = self._get_market_data_ex(params, timing=timing)
        return self._legacy_market_result(result, params, timing)

    def _get_market_data_ex(self, params, timing=None):
        func = self._get_callable("get_market_data_ex")
        if not func:
            raise NotImplementedError("get_market_data_ex not found")
        return self._timed_market_call(
            timing, "get_market_data_ex", func,
            params.get("field_list", []),
            params.get("stock_list", []),
            params.get("period", "1d"),
            params.get("start_time", ""),
            params.get("end_time", ""),
            params.get("count", -1),
            params.get("dividend_type", "none"),
            False if params.get("period") in L2_PERIODS else params.get("fill_data", True),
        )

    def _get_local_data(self, params):
        modern = self._get_callable("get_market_data_ex")
        if modern:
            # The ninth QMT argument disables subscription and reads local data.
            arguments = (
                params.get("field_list", []),
                params.get("stock_list") or params.get("code_list") or ([params["stock_code"]] if params.get("stock_code") else []),
                params.get("period", "1d"),
                params.get("start_time", ""),
                params.get("end_time", ""),
                params.get("count", -1),
                params.get("dividend_type", "none"),
                params.get("fill_data", True),
                False,
            )
            try:
                signature = inspect.signature(modern)
            except (TypeError, ValueError):
                signature = None
            if signature is not None:
                try:
                    signature.bind(*arguments)
                except TypeError:
                    modern = None
            if modern is not None:
                return modern(*arguments)
        func = self._get_callable("get_local_data")
        if not func:
            raise NotImplementedError("get_local_data requires local QMT data access")
        stock_code = self._first_param(params, ("stock_code", "stockcode", "stock", "code"), "")
        stock_list = self._list_param(params.get("stock_list", params.get("code_list", [])))
        if not stock_code and stock_list:
            return dict((code, self._call_local_data(func, code, params)) for code in stock_list)
        return self._call_local_data(func, stock_code, params)

    def _call_local_data(self, func, stock_code, params):
        start_time = params.get("start_time") or params.get("start_date") or "19700101"
        end_time = params.get("end_time") or params.get("end_date") or "22010101"
        return self._call_variants(func, [
            ((
                stock_code,
                start_time,
                end_time,
                params.get("period", "follow"),
                params.get("divid_type", params.get("dividend_type", "none")),
                params.get("count", -1),
            ), {}),
            ((
                stock_code,
                start_time,
                end_time,
                params.get("period", "follow"),
                params.get("divid_type", params.get("dividend_type", "none")),
            ), {}),
            ((
                stock_code,
                start_time,
                end_time,
            ), {}),
            ((stock_code,), {}),
        ])

    def _download_event_meta(self, params, kind, stage):
        meta = {
            "download": True,
            "download_kind": kind,
            "stage": stage,
            "bridge_id": self.bridge_id,
        }
        job_id = params.get("download_job_id") or params.get("job_id")
        if job_id:
            meta["job_id"] = str(job_id)
        for name in ("stock_code", "period", "start_time", "end_time"):
            value = params.get(name)
            if value not in (None, ""):
                meta[name] = value
        for name in ("stock_list", "code_list", "table_list"):
            value = params.get(name)
            if value:
                meta[name] = value
        return meta

    def _send_download_event(self, client_id, params, kind, stage, data=None):
        callback_event = params.get("callback_event")
        if not callback_event or not client_id:
            return
        self._send_event(
            client_id,
            callback_event,
            data if data is not None else {},
            meta=self._download_event_meta(params, kind, stage),
        )

    def _download_history_data(self, params, msg=None):
        client_id = msg.get("client_id") if msg else None
        emit_lifecycle = bool(params.get("download_emit_lifecycle"))
        func = self._get_callable("download_history_data", "down_history_data")
        if not func:
            if emit_lifecycle:
                self._send_download_event(client_id, params, "history", "error", {
                    "stage": "error",
                    "error": "download_history_data not found",
                })
            raise NotImplementedError("download_history_data not found")
        variants = []
        incrementally = params.get("incrementally")
        if incrementally is not None:
            variants.append((
                (
                    params.get("stock_code", ""),
                    params.get("period", "1d"),
                    params.get("start_time", ""),
                    params.get("end_time", ""),
                    incrementally,
                ),
                {},
            ))
        variants.append((
            (
                params.get("stock_code", ""),
                params.get("period", "1d"),
                params.get("start_time", ""),
                params.get("end_time", ""),
            ),
            {},
        ))
        if emit_lifecycle:
            self._send_download_event(client_id, params, "history", "submitted", {
                "stage": "submitted",
                "message": "history download request submitted",
            })
        try:
            result = self._call_variants(func, variants)
        except Exception as e:
            if emit_lifecycle:
                self._send_download_event(client_id, params, "history", "error", {
                    "stage": "error",
                    "error": str(e),
                })
            raise
        if emit_lifecycle:
            self._send_download_event(client_id, params, "history", "request_done", {
                "stage": "request_done",
                "result": result,
            })
        return result

    def _download_history_data2(self, params, msg):
        client_id = msg.get("client_id")
        callback_event = params.get("callback_event")
        emit_lifecycle = bool(params.get("download_emit_lifecycle"))
        func = self._get_callable("download_history_data2", "down_history_data2")
        if not func:
            if emit_lifecycle:
                self._send_download_event(client_id, params, "history", "error", {
                    "stage": "error",
                    "error": "download_history_data2 not found",
                })
            raise NotImplementedError("download_history_data2 not found")

        stock_list = params.get("stock_list", params.get("code_list", []))
        if isinstance(stock_list, str):
            stock_list = [item.strip() for item in stock_list.replace("，", ",").split(",") if item.strip()]
        else:
            stock_list = list(stock_list or [])
        batches = self._history_download_batches(stock_list, params)
        total = len(stock_list)
        completed = 0

        def callback(data, batch_offset=0, batch_index=0, batch_total=1):
            if callback_event and client_id:
                payload = dict(data) if isinstance(data, dict) else {"message": str(data)}
                batch_finished = payload.get("finished")
                try:
                    batch_finished = max(0, min(int(batch_finished), len(batches[batch_index])))
                except (TypeError, ValueError, IndexError):
                    batch_finished = 0
                payload.update({
                    "finished": min(total, batch_offset + batch_finished),
                    "total": total,
                    "batch_index": batch_index + 1,
                    "batch_total": batch_total,
                    "batch_finished": batch_finished,
                    "batch_size": len(batches[batch_index]) if batch_index < len(batches) else 0,
                })
                self._send_event(
                    client_id,
                    callback_event,
                    payload,
                    meta=self._download_event_meta(params, "history", "progress"),
                )

        if emit_lifecycle:
            self._send_download_event(client_id, params, "history", "submitted", {
                "stage": "submitted",
                "message": "history download request submitted",
                "total": total,
                "batch_total": len(batches),
                "batch_size": self._history_download_batch_size(params),
            })
        try:
            incrementally = params.get("incrementally")
            batch_total = len(batches)
            for batch_index, batch in enumerate(batches):
                batch_offset = completed
                callback_func = (
                    (lambda data, offset=batch_offset, index=batch_index:
                     callback(data, offset, index, batch_total))
                    if callback_event else None
                )
                variants = []
                if incrementally is not None:
                    variants.append((
                        (
                            batch,
                            params.get("period", "1d"),
                            params.get("start_time", ""),
                            params.get("end_time", ""),
                            callback_func,
                            incrementally,
                        ),
                        {},
                    ))
                variants.append((
                    (
                        batch,
                        params.get("period", "1d"),
                        params.get("start_time", ""),
                        params.get("end_time", ""),
                        callback_func,
                    ),
                    {},
                ))
                self._call_variants(func, variants)
                completed += len(batch)
                if emit_lifecycle:
                    self._send_download_event(client_id, params, "history", "batch_done", {
                        "stage": "batch_done",
                        "finished": completed,
                        "total": total,
                        "batch_index": batch_index + 1,
                        "batch_total": batch_total,
                        "batch_size": len(batch),
                    })
                # The native QMT downloader owns its persistent cache. This
                # only releases temporary Python objects held by the bridge,
                # but doing it between batches avoids retaining callback and
                # argument graphs for the whole request.
                gc.collect()
        except Exception as e:
            if emit_lifecycle:
                self._send_download_event(client_id, params, "history", "error", {
                    "stage": "error",
                    "error": str(e),
                })
            raise
        if emit_lifecycle:
            self._send_download_event(client_id, params, "history", "request_done", {
                "stage": "request_done",
                "result": None,
                "finished": completed,
                "total": total,
            })
        return None

    @staticmethod
    def _history_download_batch_size(params):
        params = params or {}
        value = params.get("download_batch_size", params.get("batch_size"))
        if value is None:
            value = os.environ.get("CFQUANT_HISTORY_DOWNLOAD_BATCH_SIZE")
        if value is None or str(value).strip() == "":
            period = str(params.get("period") or "").lower()
            if period == "tick":
                return 20
            if period == "1m":
                return 50
            if period.endswith("m") or period.endswith("h"):
                return 100
            return 200
        try:
            value = int(value)
        except (TypeError, ValueError):
            return 50
        return max(1, value)

    @classmethod
    def _history_download_batches(cls, stock_list, params):
        if not stock_list:
            return [stock_list]
        size = cls._history_download_batch_size(params)
        return [stock_list[index:index + size] for index in range(0, len(stock_list), size)]

    def _get_basic_batch(self, params):
        method = params.get('method')
        codes = params.get('code_list')
        if method not in ('get_instrument_detail', 'get_stock_name', 'get_stock_type', 'get_open_date',
                          'get_contract_expire_date', 'get_contract_multiplier', 'is_stock', 'is_fund', 'is_future'):
            raise ValueError('Unsupported batch query: %s' % method)
        transfer_limit = int(params.get('transfer_limit', 8 * 1024 * 1024))
        budget = min(1024 * 1024, transfer_limit, int(params.get('page_bytes', 1024 * 1024)), batch_memory_headroom() // 16)
        if budget < 256:
            raise MemoryError('QMT batch stopped to preserve 5% available memory')
        market = params.get('market')
        if market is not None:
            if codes is not None or market not in ('SH', 'SZ', 'BJ', 'SHSZ', 'ALL'):
                raise ValueError('Invalid batch market or conflicting code_list')
            sector = '沪深京A股' if market in ('BJ', 'ALL') else '沪深A股'
            members = self._get_callable('get_stock_list_in_sector')
            if not members:
                raise NotImplementedError('get_stock_list_in_sector not found')
            codes = members(sector)
            if not isinstance(codes, (list, tuple)):
                raise ValueError('Invalid QMT sector members')
            suffixes = {'ALL': ('.SH', '.SZ', '.BJ'), 'SHSZ': ('.SH', '.SZ')}.get(market, ('.' + market,))
            codes = list(dict.fromkeys(code for code in codes if code.endswith(suffixes)))
        if not isinstance(codes, list) or any(
                not isinstance(code, str) or not code.strip() for code in codes):
            raise ValueError('Expected a list of security codes')
        result = {}
        page = {'rows': result}
        if market is not None:
            page['codes'] = codes
        used = 0
        if market is not None:
            used = len(json.dumps(codes).encode('utf-8'))
            if used >= budget:
                raise MemoryError('Insufficient memory for market codes; specify a smaller code_list')
        deadline = time.monotonic() + 0.2
        for code in codes:
            try:
                if method == 'get_instrument_detail':
                    result[code] = self._get_instrument_detail(dict(stock_code=code, iscomplete=params.get('iscomplete', False)))
                else:
                    result[code] = self._call_stock_callable(method, dict(stock_code=code))
                size = len(json.dumps({code: encode_value(result[code])}, ensure_ascii=False,
                                      separators=(',', ':')).encode('utf-8'))
                used += max(128, size)
                if len(result) == 1 or len(result) % 64 == 0 or size > 65536:
                    budget = min(budget, batch_memory_headroom() // 16)
                if used > transfer_limit or (used > budget and used > batch_memory_headroom() // 8):
                    raise MemoryError('QMT batch exceeds memory budget')
                if used + max(128, size) > budget or time.monotonic() >= deadline:
                    break
            except MemoryError:
                raise
            except Exception as error:
                raise RuntimeError('%s failed for %s: %s' % (method, code, error)) from error
        if used > batch_memory_headroom() // 8:
            raise MemoryError('QMT batch stopped before encoding to preserve 5% available memory')
        return page

    def _get_instrument_detail(self, params):
        params = params or {}
        stock_code = self._first_param(params, ("stock_code", "stockcode", "stock", "code"), "")
        iscomplete = params.get("iscomplete", params.get("is_complete", params.get("complete", False)))
        for name in ("get_instrument_detail", "get_instrumentdetail"):
            func = self._get_callable(name)
            if not func:
                continue
            try:
                if name == "get_instrumentdetail":
                    result = func(stock_code)
                    if isinstance(result, dict):
                        result = dict(result)
                        result["cfquant_detail_partial"] = True
                        result["cfquant_detail_source"] = name
                    return result
                return self._call_variants(func, [((stock_code, iscomplete), {}), ((stock_code,), {})])
            except Exception as e:
                if not self._instrument_detail_callable_missing(e):
                    raise
                self._log("%s unavailable: %s" % (name, e))
        self._log("get_instrument_detail not found, using fallback")
        return self._fallback_instrument_detail(params, stock_code)

    def _require_qmt_callable(self, *names):
        func = self._get_callable(*names)
        if not func:
            raise NotImplementedError("requires QMT callable: %s" % ", ".join(names))
        return func

    def _get_cb_info(self, stockcode):
        # The Python source supplies two fields, not the similarly named VBA API.
        data = self._require_qmt_callable("get_convert_bond_info")(stockcode)
        if data is None or data == {}:
            return data
        if not isinstance(data, dict):
            raise ValueError("QMT get_convert_bond_info must return a dictionary")
        result = {
            "bondCode": stockcode,
            "cfquant_partial": True,
            "cfquant_source": "get_convert_bond_info",
        }
        for source, target in (("stockcode", "stockCode"), ("convert_price", "bondConvPrice")):
            if source in data:
                result[target] = data[source]
        return result

    def _get_divid_factors(self, stock_code):
        return self._require_qmt_callable("get_divid_factors")(stock_code)

    def _get_stock_list_in_sector(self, params):
        func = self._require_qmt_callable("get_stock_list_in_sector")
        sector = params.get("sector_name", "")
        timetag = params.get("real_timetag", -1)
        if timetag == -1:
            return func(sector)
        # Never retry without a requested historical timestamp.
        return func(sector, timetag)

    def _get_sector_list(self):
        func = self._require_qmt_callable("get_sector_list")
        pending, visited, sectors, seen = [""], set(), [], set()
        while pending:
            node = pending.pop()
            if node in visited:
                continue
            visited.add(node)
            if len(visited) > 10000:
                raise ValueError("QMT sector tree exceeds 10000 nodes")
            info = func(node)
            if not isinstance(info, (list, tuple)) or len(info) != 2:
                raise ValueError("QMT get_sector_list must return [sectors, folders]")
            if any(not isinstance(items, (list, tuple)) for items in info):
                raise ValueError("invalid QMT sector tree node")
            if any(not isinstance(name, str) or not name for items in info for name in items):
                raise ValueError("invalid QMT sector or folder name")
            for sector in info[0]:
                if sector not in seen:
                    seen.add(sector)
                    sectors.append(sector)
            pending.extend(reversed(info[1]))
        return sectors

    def _create_sector_folder(self, parent_node, folder_name, overwrite=True):
        return self._require_qmt_callable("create_sector_folder")(parent_node, folder_name, overwrite)

    def _create_sector(self, parent_node, sector_name, overwrite=True):
        return self._require_qmt_callable("create_sector")(parent_node, sector_name, overwrite)

    def _validate_sector_stocks(self, sector_name, stock_list):
        if not isinstance(sector_name, str) or not sector_name.strip():
            raise ValueError("sector_name must be a non-empty string")
        if not isinstance(stock_list, (list, tuple)) or any(
            not isinstance(code, str) or not code.strip() for code in stock_list
        ):
            raise ValueError("stock_list must be a list of non-empty stock codes")

    def _reset_sector(self, sector_name, stock_list):
        self._validate_sector_stocks(sector_name, stock_list)
        return self._require_qmt_callable("reset_sector_stock_list", "reset_sector")(sector_name, list(stock_list))

    def _remove_stock_from_sector(self, sector_name, stock_list):
        self._validate_sector_stocks(sector_name, stock_list)
        func = self._require_qmt_callable("remove_stock_from_sector")
        succeeded = True
        for code in dict.fromkeys(stock_list):
            # Evaluate every deletion; False must not short-circuit the remaining stocks.
            if not func(sector_name, code):
                succeeded = False
        return succeeded

    def _call_formula_batch(self, formula_names, stock_codes, period, start_time="", end_time="",
                            count=-1, dividend_type="none", extend_params=None):
        return self._require_qmt_callable("call_formula_batch")(
            formula_names, stock_codes, period, start_time, end_time, count, dividend_type,
            [] if extend_params is None else extend_params,
        )

    def _instrument_detail_callable_missing(self, error):
        if isinstance(error, NotImplementedError):
            return True
        text = str(error or "").strip().lower().replace("_", " ")
        if not text:
            return False
        missing_markers = ("not found", "not implemented", "unsupported", "no attribute")
        is_detail = "get instrument detail" in text or "get instrumentdetail" in text
        return is_detail and any(marker in text for marker in missing_markers)

    def _fallback_instrument_detail(self, params, stock_code):
        code_info = self._instrument_code_info(stock_code)
        candidates = self._stock_code_candidates(code_info)
        stock_name = self._optional_stock_callable("get_stock_name", candidates)
        stock_type = self._optional_stock_callable("get_stock_type", candidates)
        open_date = self._optional_stock_callable("get_open_date", candidates, prefer_nonzero=True)
        expire_date = self._optional_stock_callable("get_contract_expire_date", candidates, prefer_nonzero=True)
        multiplier = self._optional_stock_callable("get_contract_multiplier", candidates, prefer_nonzero=True)
        is_stock = self._optional_stock_bool("is_stock", candidates)
        is_fund = self._optional_stock_bool("is_fund", candidates)
        is_future = self._optional_stock_bool("is_future", candidates)
        product_id = self._fallback_product_id(code_info, is_stock, is_fund, is_future)
        canonical_code = code_info.get("canonical") or code_info.get("raw") or ""

        detail = {
            "ExchangeID": code_info.get("exchange_id", ""),
            "InstrumentID": code_info.get("instrument_id", ""),
            "InstrumentName": stock_name if stock_name is not None else "",
            "ProductID": product_id,
            "ProductName": product_id,
            "ExchangeCode": code_info.get("exchange_id", ""),
            "RzrkCode": "",
            "UniCode": canonical_code,
            "CreateDate": "",
            "OpenDate": open_date if open_date is not None else "",
            "ExpireDate": expire_date if expire_date is not None else "",
            "TradingDay": time.strftime("%Y%m%d"),
            "PreClose": 0.0,
            "SettlementPrice": 0.0,
            "UpStopPrice": 0.0,
            "DownStopPrice": 0.0,
            "FloatVolumn": 0,
            "TotalVolumn": 0,
            "FloatVolume": 0,
            "TotalVolume": 0,
            "LongMarginRatio": 0.0,
            "ShortMarginRatio": 0.0,
            "PriceTick": 0.0,
            "VolumeMultiple": multiplier if multiplier is not None else 0,
            "MainContract": 0,
            "LastVolume": 0,
            "InstrumentStatus": 0,
            "IsTrading": False,
            "IsRecent": False,
            "HSGTFlag": "",
            "StockCode": canonical_code,
            "stock_code": canonical_code,
            "InputStockCode": code_info.get("raw", ""),
            "cfquant_detail_fallback": True,
            "cfquant_detail_partial": True,
        }
        if stock_type is not None:
            detail["StockType"] = stock_type
        if is_stock is not None:
            detail["IsStock"] = is_stock
        if is_fund is not None:
            detail["IsFund"] = is_fund
        if is_future is not None:
            detail["IsFuture"] = is_future
        return detail

    def _instrument_code_info(self, stock_code):
        raw = str(stock_code or "").strip().upper()
        instrument_id = raw
        exchange_id = ""
        if "." in raw:
            left, right = raw.rsplit(".", 1)
            instrument_id = left.strip()
            exchange_id = self._market_suffix(right.strip())
        elif len(raw) > 2 and raw[:2] in ("SH", "SZ", "BJ") and raw[2:].isdigit():
            exchange_id = self._market_suffix(raw[:2])
            instrument_id = raw[2:]
        elif len(raw) > 2 and raw[-2:] in ("SH", "SZ", "BJ") and raw[:-2].isdigit():
            exchange_id = self._market_suffix(raw[-2:])
            instrument_id = raw[:-2]
        else:
            exchange_id = self._infer_stock_exchange_id(raw)
        canonical = "%s.%s" % (instrument_id, exchange_id) if instrument_id and exchange_id else raw
        return {
            "raw": raw,
            "instrument_id": instrument_id,
            "exchange_id": exchange_id,
            "canonical": canonical,
        }

    def _infer_stock_exchange_id(self, instrument_id):
        code = str(instrument_id or "").strip().upper()
        if not code:
            return ""
        if code.startswith(("43", "83", "87", "88", "92")) and len(code) == 6:
            return "BJ"
        if code.startswith(("600", "601", "603", "605", "688", "689", "900")):
            return "SH"
        if code.startswith(("510", "511", "512", "513", "515", "516", "517", "518", "519", "588", "589")):
            return "SH"
        if code.startswith(("000", "001", "002", "003", "159", "184", "200", "300", "301", "399")):
            return "SZ"
        return ""

    def _stock_code_candidates(self, code_info):
        raw = code_info.get("raw", "")
        instrument_id = code_info.get("instrument_id", "")
        exchange_id = code_info.get("exchange_id", "")
        canonical = code_info.get("canonical", "")
        prefixed = "%s%s" % (exchange_id, instrument_id) if exchange_id in ("SH", "SZ", "BJ") and instrument_id else ""
        values = []
        for value in (raw, canonical, prefixed, instrument_id):
            if value and value not in values:
                values.append(value)
        return values

    def _optional_stock_callable(self, method, candidates, prefer_nonzero=False):
        func = self._get_callable(method)
        if not func:
            return None
        fallback_value = None
        for stock_code in candidates:
            try:
                value = self._plain_value(func(stock_code))
            except Exception:
                continue
            if value is None or value == "":
                continue
            if prefer_nonzero and value in (0, "0", False):
                fallback_value = value
                continue
            return value
        return fallback_value

    def _optional_stock_bool(self, method, candidates):
        func = self._get_callable(method)
        if not func:
            return None
        fallback_value = None
        for stock_code in candidates:
            try:
                value = self._plain_value(func(stock_code))
            except Exception:
                continue
            if value is None or value == "":
                continue
            bool_value = self._coerce_optional_bool(value)
            if bool_value is True:
                return True
            if bool_value is False:
                fallback_value = False
        return fallback_value

    def _coerce_optional_bool(self, value):
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return bool(value)
        text = str(value).strip().lower()
        if text in ("1", "true", "yes", "y", "on"):
            return True
        if text in ("0", "false", "no", "n", "off"):
            return False
        return bool(text)

    def _fallback_product_id(self, code_info, is_stock, is_fund, is_future):
        if is_fund:
            return "FUND"
        if is_future:
            return "FUTURE"
        if is_stock:
            return "STOCK"
        exchange_id = code_info.get("exchange_id", "")
        instrument_id = code_info.get("instrument_id", "")
        if exchange_id in ("IF", "SF", "DF", "ZF", "INE", "GF"):
            return "FUTURE"
        if instrument_id.startswith(("510", "511", "512", "513", "515", "516", "517", "518", "519", "588", "589", "159")):
            return "FUND"
        if exchange_id in ("SH", "SZ", "BJ"):
            return "STOCK"
        return ""

    def _get_financial_data(self, params):
        func = self._get_callable("get_financial_data")
        if not func:
            raise NotImplementedError("get_financial_data not found")
        fields = params.get("field_list") or []
        stock_list = params.get("stock_list", params.get("code_list", []))
        table_list = params.get("table_list") or []
        start_time = params.get("start_time", params.get("start_date", ""))
        end_time = params.get("end_time", params.get("end_date", ""))
        report_type = params.get("report_type") or ("announce_time" if fields else "report_time")
        variants = []
        if fields:
            variants.append(((fields, stock_list, start_time, end_time, report_type), {}))
            variants.append(((fields, stock_list, start_time, end_time), {}))
        if not variants:
            raise ValueError("field_list is required")
        return self._call_variants(func, variants)

    def _get_raw_financial_data(self, params):
        func = self._get_callable("get_raw_financial_data")
        if not func:
            raise NotImplementedError("get_raw_financial_data not found")
        fields = params.get("field_list") or []
        stock_list = params.get("stock_list", params.get("code_list", []))
        if not fields:
            raise ValueError("field_list is required for get_raw_financial_data")
        return self._call_variants(func, [
            ((
                fields,
                stock_list,
                params.get("start_time", params.get("start_date", "")),
                params.get("end_time", params.get("end_date", "")),
                params.get("report_type") or "announce_time",
            ), {}),
            ((
                fields,
                stock_list,
                params.get("start_time", params.get("start_date", "")),
                params.get("end_time", params.get("end_date", "")),
            ), {}),
        ])

    def _default_financial_field(self, table):
        table = str(table or "").strip().upper()
        defaults = {
            "ASHAREBALANCESHEET": "fix_assets",
            "ASHAREINCOME": "net_profit_excl_min_int_inc",
            "ASHARECASHFLOW": "net_cash_flows_oper_act",
            "CAPITALSTRUCTURE": "capital",
            "PERSHAREINDEX": "eps",
        }
        return defaults.get(table, "fix_assets")

    def _financial_probe_fields(self, params):
        fields = self._list_param(params.get("field_list") or params.get("fields"))
        tables = self._list_param(params.get("table_list") or params.get("tables") or params.get("table"))
        if not tables:
            tables = ["ASHAREBALANCESHEET"]
        if not fields:
            fields = [self._default_financial_field(tables[0])]
        if len(tables) == 1:
            table = tables[0]
            fields = [
                field if "." in str(field) or "。" in str(field) else "%s.%s" % (table, field)
                for field in fields
            ]
        return fields

    def _summarize_data_result(self, value):
        if value is None:
            return {"type": "None", "empty": True}
        type_name = value.__class__.__name__
        if type_name == "DataFrame":
            shape = list(getattr(value, "shape", []) or [])
            columns = [str(item) for item in list(getattr(value, "columns", []) or [])[:20]]
            return {
                "type": "DataFrame",
                "shape": shape,
                "columns": columns,
                "empty": bool(getattr(value, "empty", False)),
            }
        if type_name == "Series":
            size = int(getattr(value, "size", 0) or 0)
            return {"type": "Series", "count": size, "empty": size <= 0}
        if isinstance(value, dict):
            return {
                "type": "dict",
                "count": len(value),
                "keys": [str(item) for item in list(value.keys())[:20]],
                "empty": len(value) <= 0,
            }
        if isinstance(value, (list, tuple, set)):
            return {"type": type_name, "count": len(value), "empty": len(value) <= 0}
        return {"type": type_name, "preview": str(value)[:200], "empty": False}

    def _check_local_financial_data(self, params):
        fields = self._financial_probe_fields(params)
        stock_list = params.get("stock_list", params.get("code_list", []))
        start_time = params.get("start_time", params.get("start_date", ""))
        end_time = params.get("end_time", params.get("end_date", ""))
        report_type = params.get("report_type") or "report_time"
        func = self._get_callable("get_raw_financial_data")
        action = "get_raw_financial_data"
        if not func:
            func = self._get_callable("get_financial_data")
            action = "get_financial_data"
        if not func:
            raise NotImplementedError("get_raw_financial_data/get_financial_data not found")
        result = self._call_variants(func, [
            ((fields, stock_list, start_time, end_time, report_type), {}),
            ((fields, stock_list, start_time, end_time), {}),
        ])
        return {
            "download_supported": False,
            "manual_download_required": True,
            "manual_download_hint": "QMT官方脚本侧未提供财务数据下载函数；请先在QMT客户端 数据管理 - 财务数据下载 中下载，再读取本地财务数据。",
            "query_action": action,
            "field_list": fields,
            "stock_list": stock_list,
            "query_summary": self._summarize_data_result(result),
            "result": True,
        }

    def _download_financial_data(self, params, msg=None):
        stock_list = params.get("stock_list", params.get("code_list", []))
        table_list = params.get("table_list") or []
        start_time = params.get("start_time", params.get("start_date", ""))
        end_time = params.get("end_time", params.get("end_date", ""))
        callback_event = params.get("callback_event")
        client_id = msg.get("client_id") if msg else None
        emit_lifecycle = bool(params.get("download_emit_lifecycle"))
        func = self._get_callable("download_financial_data2", "down_financial_data2")
        if func:
            def callback(data):
                if callback_event and client_id:
                    self._send_event(
                        client_id,
                        callback_event,
                        data,
                        meta=self._download_event_meta(params, "financial", "progress"),
                    )

            callback_func = callback if callback_event else None
            variants = [
                ((stock_list, table_list, start_time, end_time, callback_func), {}),
                ((stock_list, table_list, start_time, end_time), {}),
            ]
            if emit_lifecycle:
                self._send_download_event(client_id, params, "financial", "submitted", {
                    "stage": "submitted",
                    "message": "financial download request submitted",
                })
            try:
                result = self._call_variants(func, variants)
            except Exception as e:
                if emit_lifecycle:
                    self._send_download_event(client_id, params, "financial", "error", {
                        "stage": "error",
                        "error": str(e),
                    })
                raise
            if emit_lifecycle:
                self._send_download_event(client_id, params, "financial", "request_done", {
                    "stage": "request_done",
                    "result": result,
                })
            return result
        func = self._get_callable("download_financial_data", "down_financial_data")
        if not func:
            if emit_lifecycle:
                self._send_download_event(client_id, params, "financial_check", "submitted", {
                    "stage": "submitted",
                    "message": "开始校验本地财务数据，QMT官方脚本侧未提供财务下载函数。",
                })
            try:
                result = self._check_local_financial_data(params)
            except Exception as e:
                if emit_lifecycle:
                    self._send_download_event(client_id, params, "financial_check", "error", {
                        "stage": "error",
                        "error": str(e),
                    })
                raise
            if emit_lifecycle:
                self._send_download_event(client_id, params, "financial_check", "request_done", {
                    "stage": "request_done",
                    "message": "本地财务数据校验已返回。",
                    "summary": result.get("query_summary"),
                    "available": not bool((result.get("query_summary") or {}).get("empty")),
                })
            return result
        if emit_lifecycle:
            self._send_download_event(client_id, params, "financial", "submitted", {
                "stage": "submitted",
                "message": "financial download request submitted",
            })
        try:
            result = self._call_variants(func, [
                ((stock_list, table_list), {}),
                ((stock_list,), {}),
            ])
        except Exception as e:
            if emit_lifecycle:
                self._send_download_event(client_id, params, "financial", "error", {
                    "stage": "error",
                    "error": str(e),
                })
            raise
        if emit_lifecycle:
            self._send_download_event(client_id, params, "financial", "request_done", {
                "stage": "request_done",
                "result": result,
            })
        return result

    def _get_trading_dates(self, params):
        if "market" in params:
            import datetime

            market = params["market"]
            if not isinstance(market, str) or not market.strip() or "." in market:
                raise ValueError("market must be an exchange code, e.g. SH or SZ")
            market = market.strip().upper()
            count = params.get("count", -1)
            if isinstance(count, bool) or not isinstance(count, int) or count < -1:
                raise ValueError("count must be -1 or a non-negative integer")
            zone = datetime.timezone(datetime.timedelta(hours=8))

            def parse_date(value):
                if not isinstance(value, str) or len(value) not in (8, 14) or not value.isdigit():
                    raise ValueError("trading date must be YYYYMMDD or YYYYMMDDhhmmss")
                return datetime.datetime.strptime(
                    value, "%Y%m%d" if len(value) == 8 else "%Y%m%d%H%M%S"
                ).replace(tzinfo=zone)

            start = params.get("start_time", "")
            end = params.get("end_time", "")
            lower = parse_date(start) if start else None
            today = datetime.datetime.now(zone).strftime("%Y%m%d")
            upper = parse_date(end or today)
            # Trading dates are historical; future calendars belong to get_trading_calendar.
            end_day = min(upper.strftime("%Y%m%d"), today)
            start_day = lower.strftime("%Y%m%d") if lower else ""
            if count == 0 or (start_day and start_day > end_day):
                return []
            func = self._get_callable("get_trading_calendar")
            if not func:
                raise NotImplementedError(
                    "xtdata.get_trading_dates requires QMT get_trading_calendar; "
                    "ContextInfo.get_trading_dates queries security bars, not market dates"
                )
            # QMT calendar takes three arguments, has no count, and returns YYYYMMDD.
            raw = func(market, start_day, end_day)
            if raw is None:
                raise ValueError("QMT get_trading_calendar returned None")
            dates = set()
            for value in raw:
                day = parse_date(value)
                if day.strftime("%Y%m%d") > end_day or day > upper:
                    continue
                if lower is not None and day < lower:
                    continue
                dates.add(int(day.timestamp() * 1000))
            dates = sorted(dates)
            return dates[-count:] if count > 0 else dates

        # Retain support for requests from older SDKs using the QMT bar signature.
        func = self._get_callable("get_trading_dates")
        if not func:
            raise NotImplementedError("get_trading_dates not found")
        return func(
            self._first_param(params, ("stockcode", "stock_code", "stock", "code"), ""),
            params.get("start_date", params.get("start_time", "")),
            params.get("end_date", params.get("end_time", "")),
            params.get("count", -1),
            params.get("period", "1d"),
        )

    def _call_stock_callable(self, method, params):
        func = self._get_callable(method)
        if not func:
            raise NotImplementedError("%s not found" % method)
        return func(self._first_param(params, ("stock_code", "stockcode", "stock", "code"), ""))

    def _get_weight_in_index(self, params):
        func = self._get_callable("get_weight_in_index")
        if not func:
            raise NotImplementedError("get_weight_in_index not found")
        return func(
            self._first_param(params, ("mtkindexcode", "index_code", "index", "index_code_ref"), ""),
            self._first_param(params, ("stockcode", "stock_code", "stock", "code"), ""),
        )

    def _get_turnover_rate(self, params):
        func = self._get_callable("get_turnover_rate")
        if not func:
            raise NotImplementedError("get_turnover_rate not found")
        return func(
            self._first_param(params, ("stock_code", "stockcode", "stock", "code"), ""),
            params.get("start_time", params.get("start_date", "")),
            params.get("end_time", params.get("end_date", "")),
        )

    def _get_etf_list(self, params):
        func = self._get_callable("get_ETF_list", "get_etf_list")
        if not func:
            raise NotImplementedError("get_ETF_list not found")
        return func(
            params.get("market", ""),
            self._first_param(params, ("stockcode", "stock_code", "stock", "code"), ""),
            self._list_param(params.get("typeList", params.get("type_list", []))),
        )

    def _get_option_detail_data(self, params):
        func = self._get_callable("get_option_detail_data")
        if not func:
            raise NotImplementedError("get_option_detail_data not found")
        return func(self._first_param(params, ("stockcode", "stock_code", "opt_code", "code"), ""))

    def _get_option_list(self, params):
        func = self._get_callable("get_option_list")
        if not func:
            raise NotImplementedError("get_option_list not found")
        return func(
            self._first_param(params, ("object", "underlying_code", "undl_code", "stock_code", "code"), ""),
            params.get("dedate", params.get("expire_date", "")),
            params.get("opttype", params.get("option_type", "")),
            params.get("isavailavle", params.get("is_available", params.get("available", False))),
        )

    def _get_option_undl(self, params):
        func = self._get_callable("get_option_undl")
        if not func:
            raise NotImplementedError("get_option_undl not found")
        return func(self._first_param(params, ("opt_code", "stock_code", "stockcode", "code"), ""))

    def _get_option_undl_data(self, params):
        func = self._get_callable("get_option_undl_data")
        if not func:
            raise NotImplementedError("get_option_undl_data not found")
        return self._call_variants(func, [
            ((self._first_param(params, ("undl_code_ref", "undl_code", "underlying_code", "stock_code", "code"), ""),), {}),
            ((), {}),
        ])

    def _get_his_st_data(self, params):
        func = self._get_callable("get_his_st_data")
        if not func:
            raise NotImplementedError("get_his_st_data not found")
        return func(self._first_param(params, ("stockCode", "stock_code", "stockcode", "code"), ""))

    def _get_his_index_data(self, params):
        func = self._get_callable("get_his_index_data")
        if not func:
            raise NotImplementedError("get_his_index_data not found")
        return func(self._first_param(params, ("stockCode", "stock_code", "stockcode", "code"), ""))

    def _get_factor_data(self, params):
        func = self._get_callable("get_factor_data")
        if not func:
            raise NotImplementedError("get_factor_data not found")
        return func(
            params.get("field_list", params.get("fields", [])),
            params.get("stock_list", params.get("code_list", [])),
            params.get("start_date", params.get("start_time", "")),
            params.get("end_date", params.get("end_time", "")),
        )

    def _account_subscription_status(self, params, msg=None):
        # A read-only check: never switch the QMT account or restore routing on
        # the receiver thread. Routing is installed before native setup, so its
        # presence alone does not mean that setup completed successfully.
        account = params.get("account") or {}
        account_id = str(account.get("account_id") or params.get("account_id") or "").strip()
        if not account_id:
            raise ValueError("account_id is required")
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        key = (account_type.upper(), account_id)
        client_id = (msg or {}).get("client_id") or (msg or {}).get("reply_channel") or ""
        with self.subscriber_lock:
            subscribed = (bool(client_id) and client_id in self.account_subscribers.get(key, ())
                          and (key, client_id) in self.confirmed_account_subscriptions
                          and self.auto_trade_callback_enabled)
        return {"subscribed": bool(subscribed)}

    def _subscribe_account(self, params, msg=None):
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id") or self.account_id
        if not account_id:
            raise ValueError("account_id is required")
        account_id = str(account_id).strip()
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        subscriber_key = (account_type.upper(), account_id)
        client_id = ""
        if msg:
            client_id = msg.get("client_id") or msg.get("reply_channel") or ""
        with self.subscriber_lock:
            existing = client_id and client_id in self.account_subscribers.get(subscriber_key, ())
            confirmed = (subscriber_key, client_id) in self.confirmed_account_subscriptions
        renewal = existing and confirmed and params.get("subscription_renewal") is True
        previous_account = (self.account_id, self.account_type)
        if client_id:
            with self.subscriber_lock:
                self.account_subscribers.setdefault(subscriber_key, set()).add(client_id)
                self.client_accounts.setdefault(client_id, set()).add(subscriber_key)
                if not renewal:
                    self.confirmed_account_subscriptions.discard((subscriber_key, client_id))
            account_routing.subscribe(self.bridge_id, account_id, client_id, account_type=account_type)
        try:
            if not renewal:
                # Native setup can emit callbacks immediately; install routing first.
                self.account_id = account_id
                self.account_type = account_type
                self._set_context_account(account_id, account_type)
            self._enable_auto_trade_callback()
        except Exception:
            if client_id and not existing:
                self._unsubscribe_account({"account_id": account_id, "account_type": account_type}, msg)
            self.account_id, self.account_type = previous_account
            raise
        if client_id:
            with self.subscriber_lock:
                self.confirmed_account_subscriptions.add((subscriber_key, client_id))
        if not renewal:
            self._log("account subscribed account=%s client_id=%s" % (account_id, client_id or "-"))
        return 0

    def _unsubscribe_account(self, params, msg=None):
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id")
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        subscriber_key = None
        client_id = ""
        if msg:
            client_id = msg.get("client_id") or msg.get("reply_channel") or ""
        if account_id:
            account_id = str(account_id).strip()
            subscriber_key = (account_type.upper(), account_id)
        with self.subscriber_lock:
            if account_id and client_id:
                self.confirmed_account_subscriptions.discard((subscriber_key, client_id))
                subscribers = self.account_subscribers.get(subscriber_key)
                if subscribers:
                    subscribers.discard(client_id)
                    if not subscribers:
                        self.account_subscribers.pop(subscriber_key, None)
                accounts = self.client_accounts.get(client_id)
                if accounts:
                    accounts.discard(subscriber_key)
                    accounts.discard(account_id)
                    if not accounts:
                        self.client_accounts.pop(client_id, None)
            elif client_id:
                self.confirmed_account_subscriptions = {
                    item for item in self.confirmed_account_subscriptions if item[1] != client_id
                }
                accounts = self.client_accounts.pop(client_id, set())
                for item in accounts:
                    subscribers = self.account_subscribers.get(item)
                    if subscribers:
                        subscribers.discard(client_id)
                        if not subscribers:
                            self.account_subscribers.pop(item, None)
        account_routing.unsubscribe(self.bridge_id, account_id=account_id, client_id=client_id, account_type=account_type if account_id else None)
        if account_id and account_id == self.account_id:
            self.account_id = ""
            self.account_type = ""
        self._log("account unsubscribed account=%s client_id=%s" % (account_id or "-", client_id or "-"))
        return 0

    def _format_trade_detail(self, obj, detail_type):
        detail_type = str(detail_type).lower()
        if detail_type == "order":
            return {
                "account_id": self._get_value(obj, "m_strAccountID"),
                "stock_code": self._stock_code(obj),
                "market": self._get_value(obj, "m_strExchangeID"),
                "instrument_name": self._get_value(obj, "m_strInstrumentName"),
                "order_source": self._order_source(obj),
                "order_id": self._first_order_id(obj),
                "order_sysid": self._get_value(obj, "m_strOrderSysID"),
                "order_type": self._stock_order_type(obj),
                "order_time": self._first_value(obj, (
                    "time",
                    "order_time",
                    "entrust_time",
                    "insert_time",
                    "m_strOrderTime",
                    "m_strEntrustTime",
                    "m_strInsertTime",
                    "m_nOrderTime",
                    "m_nEntrustTime",
                    "m_nInsertTime",
                ), skip_zero=True),
                "order_date": self._first_value(obj, (
                    "order_date",
                    "entrust_date",
                    "insert_date",
                    "m_strOrderDate",
                    "m_strEntrustDate",
                    "m_strInsertDate",
                    "m_strTradingDay",
                    "m_nOrderDate",
                    "m_nEntrustDate",
                    "m_nInsertDate",
                )),
                "direction": self._get_value(obj, "m_nDirection"),
                "offset_flag": self._get_value(obj, "m_nOffsetFlag"),
                "order_volume": self._get_value(obj, "m_nVolumeTotalOriginal"),
                "price_type": normalize_order_price_type(
                    self._first_value(obj, ("price_type", "m_nPriceType", "m_nOrderPriceType")),
                    self._get_value(obj, "m_strExchangeID"),
                ),
                "price": self._first_value(obj, ("m_dLimitPrice", "m_dOrderPrice", "m_dPrice")),
                "traded_price": self._get_value(obj, "m_dTradedPrice"),
                "traded_volume": self._get_value(obj, "m_nVolumeTraded"),
                "trade_amount": self._get_value(obj, "m_dTradeAmount"),
                "order_status": self._get_value(obj, "m_nOrderStatus"),
                "status_msg": self._first_value(obj, ("m_strStatusMsg", "m_strErrorMsg", "m_strCancelInfo", "m_strStatus", "m_strOrderStatus")),
                "strategy_name": self._get_value(obj, "m_strStrategyName"),
                "order_remark": self._first_value(obj, ("m_strRemark", "m_strOrderRemark")),
                "contract_no": self._first_value(obj, ("contract_no", "m_strCompactNo", "m_strContractNo", "m_strCompactID")),
                "stock_code1": self._first_value(obj, ("stock_code1", "m_stockCode", "m_strStockCode1", "m_strUnderCode")),
                "m_strAccountID": self._get_value(obj, "m_strAccountID"),
                "m_strInstrumentID": self._get_value(obj, "m_strInstrumentID"),
                "m_strExchangeID": self._get_value(obj, "m_strExchangeID"),
                "m_strInstrumentName": self._get_value(obj, "m_strInstrumentName"),
                "m_nOrderType": self._get_value(obj, "m_nOrderType"),
                "m_nBusinessType": self._get_value(obj, "m_nBusinessType"),
                "m_nDirection": self._get_value(obj, "m_nDirection"),
                "m_nOffsetFlag": self._get_value(obj, "m_nOffsetFlag"),
                "m_nVolumeTotalOriginal": self._get_value(obj, "m_nVolumeTotalOriginal"),
                "m_nPriceType": self._get_value(obj, "m_nPriceType"),
                "m_nOrderPriceType": self._get_value(obj, "m_nOrderPriceType"),
                "m_dLimitPrice": self._get_value(obj, "m_dLimitPrice"),
                "m_dOrderPrice": self._get_value(obj, "m_dOrderPrice"),
                "m_dPrice": self._get_value(obj, "m_dPrice"),
                "m_dTradedPrice": self._get_value(obj, "m_dTradedPrice"),
                "m_nVolumeTraded": self._get_value(obj, "m_nVolumeTraded"),
                "m_dTradeAmount": self._get_value(obj, "m_dTradeAmount"),
                "m_strRemark": self._get_value(obj, "m_strRemark"),
                "m_strStrategyName": self._get_value(obj, "m_strStrategyName"),
                "m_strOrderSysID": self._get_value(obj, "m_strOrderSysID"),
                "m_nRef": self._get_value(obj, "m_nRef"),
                "m_strOrderRef": self._get_value(obj, "m_strOrderRef"),
                "m_nOrderID": self._first_value(obj, ("m_nOrderID", "m_nRef")),
                "m_strOrderID": self._first_value(obj, ("m_strOrderID", "m_strOrderRef")),
                "m_nOrderStatus": self._get_value(obj, "m_nOrderStatus"),
                "m_nOrderSubmitStatus": self._get_value(obj, "m_nOrderSubmitStatus"),
                "m_nVolumeTotal": self._get_value(obj, "m_nVolumeTotal"),
                "m_nErrorID": self._get_value(obj, "m_nErrorID"),
                "m_strErrorMsg": self._get_value(obj, "m_strErrorMsg"),
                "m_strCancelInfo": self._get_value(obj, "m_strCancelInfo"),
                "m_strOptName": self._get_value(obj, "m_strOptName"),
                "m_strOrderStatus": self._get_value(obj, "m_strOrderStatus"),
                "m_nOrderState": self._get_value(obj, "m_nOrderState"),
                "m_strStatus": self._get_value(obj, "m_strStatus"),
                "m_strOrderTime": self._get_value(obj, "m_strOrderTime"),
                "m_strEntrustTime": self._get_value(obj, "m_strEntrustTime"),
                "m_strInsertTime": self._get_value(obj, "m_strInsertTime"),
                "m_strInsertDate": self._get_value(obj, "m_strInsertDate"),
                "m_nOrderTime": self._get_value(obj, "m_nOrderTime"),
                "m_nEntrustTime": self._get_value(obj, "m_nEntrustTime"),
                "m_nInsertTime": self._get_value(obj, "m_nInsertTime"),
                "m_strOrderDate": self._get_value(obj, "m_strOrderDate"),
                "m_strEntrustDate": self._get_value(obj, "m_strEntrustDate"),
                "m_strTradingDay": self._get_value(obj, "m_strTradingDay"),
            }
        if detail_type == "deal":
            return {
                "account_id": self._get_value(obj, "m_strAccountID"),
                "stock_code": self._stock_code(obj),
                "market": self._get_value(obj, "m_strExchangeID"),
                "instrument_name": self._get_value(obj, "m_strInstrumentName"),
                "order_type": self._stock_order_type(obj),
                "order_id": self._first_order_id(obj),
                "order_sysid": self._get_value(obj, "m_strOrderSysID"),
                "traded_id": self._first_value(obj, ("m_strTradeID", "m_strDealID", "m_nTradeID", "m_nDealID")),
                "strategy_name": self._get_value(obj, "m_strStrategyName"),
                "order_remark": self._first_value(obj, ("m_strRemark", "m_strOrderRemark")),
                "contract_no": self._first_value(obj, ("contract_no", "m_strCompactNo", "m_strContractNo", "m_strCompactID")),
                "stock_code1": self._first_value(obj, ("stock_code1", "m_stockCode", "m_strStockCode1", "m_strUnderCode")),
                "trade_time": self._first_value(obj, (
                    "time",
                    "trade_time",
                    "deal_time",
                    "m_strTradeTime",
                    "m_strDealTime",
                    "m_nTradeTime",
                    "m_nDealTime",
                ), skip_zero=True),
                "trade_date": self._first_value(obj, (
                    "trade_date",
                    "deal_date",
                    "m_strTradeDate",
                    "m_strDealDate",
                    "m_strTradingDay",
                    "m_nTradeDate",
                    "m_nDealDate",
                )),
                "direction": self._get_value(obj, "m_nDirection"),
                "offset_flag": self._get_value(obj, "m_nOffsetFlag"),
                "price": self._get_value(obj, "m_dPrice"),
                "traded_price": self._get_value(obj, "m_dPrice"),
                "volume": self._get_value(obj, "m_nVolume"),
                "traded_volume": self._get_value(obj, "m_nVolume"),
                "trade_amount": self._get_value(obj, "m_dTradeAmount"),
                "traded_amount": self._get_value(obj, "m_dTradeAmount"),
                "commission": self._first_value(obj, ("m_dCommission", "m_dComssion")),
                "m_strInstrumentID": self._get_value(obj, "m_strInstrumentID"),
                "m_strExchangeID": self._get_value(obj, "m_strExchangeID"),
                "m_strInstrumentName": self._get_value(obj, "m_strInstrumentName"),
                "m_nOrderType": self._get_value(obj, "m_nOrderType"),
                "m_nBusinessType": self._get_value(obj, "m_nBusinessType"),
                "m_nDirection": self._get_value(obj, "m_nDirection"),
                "m_nOffsetFlag": self._get_value(obj, "m_nOffsetFlag"),
                "m_dPrice": self._get_value(obj, "m_dPrice"),
                "m_nVolume": self._get_value(obj, "m_nVolume"),
                "m_dTradeAmount": self._get_value(obj, "m_dTradeAmount"),
                "m_dCommission": self._get_value(obj, "m_dCommission"),
                "m_dComssion": self._get_value(obj, "m_dComssion"),
                "m_strAccountID": self._get_value(obj, "m_strAccountID"),
                "m_nRef": self._get_value(obj, "m_nRef"),
                "m_strOrderRef": self._get_value(obj, "m_strOrderRef"),
                "m_nOrderID": self._first_value(obj, ("m_nOrderID", "m_nRef")),
                "m_strOrderID": self._first_value(obj, ("m_strOrderID", "m_strOrderRef")),
                "m_strOrderSysID": self._get_value(obj, "m_strOrderSysID"),
                "m_strTradeID": self._get_value(obj, "m_strTradeID"),
                "m_strDealID": self._get_value(obj, "m_strDealID"),
                "m_nTradeID": self._get_value(obj, "m_nTradeID"),
                "m_nDealID": self._get_value(obj, "m_nDealID"),
                "m_strStrategyName": self._get_value(obj, "m_strStrategyName"),
                "m_strRemark": self._get_value(obj, "m_strRemark"),
                "m_strTradeTime": self._get_value(obj, "m_strTradeTime"),
                "m_strDealTime": self._get_value(obj, "m_strDealTime"),
                "m_nTradeTime": self._get_value(obj, "m_nTradeTime"),
                "m_nDealTime": self._get_value(obj, "m_nDealTime"),
                "m_strTradeDate": self._get_value(obj, "m_strTradeDate"),
                "m_strDealDate": self._get_value(obj, "m_strDealDate"),
                "m_strTradingDay": self._get_value(obj, "m_strTradingDay"),
            }
        if detail_type == "position":
            return {
                "stock_code": self._stock_code(obj),
                "market": self._get_value(obj, "m_strExchangeID"),
                "instrument_name": self._get_value(obj, "m_strInstrumentName"),
                "volume": self._get_value(obj, "m_nVolume"),
                "can_use_volume": self._get_value(obj, "m_nCanUseVolume"),
                "open_price": self._get_value(obj, "m_dOpenPrice"),
                "market_value": self._get_value(obj, "m_dInstrumentValue"),
                "position_cost": self._get_value(obj, "m_dPositionCost"),
                "position_profit": self._get_value(obj, "m_dPositionProfit"),
                "direction": self._get_value(obj, "m_nDirection"),
                "frozen_volume": self._get_value(obj, "m_nFrozenVolume"),
                "on_road_volume": self._get_value(obj, "m_nOnRoadVolume"),
                "yesterday_volume": self._get_value(obj, "m_nYesterdayVolume"),
                "last_price": self._get_value(obj, "m_dLastPrice"),
                "profit_rate": self._get_value(obj, "m_dProfitRate"),
                "m_strInstrumentID": self._get_value(obj, "m_strInstrumentID"),
                "m_strExchangeID": self._get_value(obj, "m_strExchangeID"),
                "m_strInstrumentName": self._get_value(obj, "m_strInstrumentName"),
                "m_nDirection": self._get_value(obj, "m_nDirection"),
                "m_nVolume": self._get_value(obj, "m_nVolume"),
                "m_nCanUseVolume": self._get_value(obj, "m_nCanUseVolume"),
                "m_nFrozenVolume": self._get_value(obj, "m_nFrozenVolume"),
                "m_nOnRoadVolume": self._get_value(obj, "m_nOnRoadVolume"),
                "m_nYesterdayVolume": self._get_value(obj, "m_nYesterdayVolume"),
                "m_dOpenPrice": self._get_value(obj, "m_dOpenPrice"),
                "m_dInstrumentValue": self._get_value(obj, "m_dInstrumentValue"),
                "m_dPositionCost": self._get_value(obj, "m_dPositionCost"),
                "m_dPositionProfit": self._get_value(obj, "m_dPositionProfit"),
                "m_dLastPrice": self._get_value(obj, "m_dLastPrice"),
                "m_dProfitRate": self._get_value(obj, "m_dProfitRate"),
            }
        if detail_type == "account":
            return {
                "balance": self._get_value(obj, "m_dBalance"),
                "assure_asset": self._get_value(obj, "m_dAssureAsset"),
                "market_value": self._get_value(obj, "m_dInstrumentValue"),
                "total_debit": self._get_value(obj, "m_dTotalDebit"),
                "available": self._get_value(obj, "m_dAvailable"),
                "position_profit": self._get_value(obj, "m_dPositionProfit"),
                "m_dBalance": self._get_value(obj, "m_dBalance"),
                "m_dAssureAsset": self._get_value(obj, "m_dAssureAsset"),
                "m_dInstrumentValue": self._get_value(obj, "m_dInstrumentValue"),
                "m_dTotalDebit": self._get_value(obj, "m_dTotalDebit"),
                "m_dAvailable": self._get_value(obj, "m_dAvailable"),
                "m_dPositionProfit": self._get_value(obj, "m_dPositionProfit"),
            }
        return {"value": str(obj)}

    def _first_order_id(self, obj, names=("m_nRef", "m_nOrderID", "m_strOrderRef", "m_strOrderID")):
        for name in names:
            value = self._get_value(obj, name)
            if value is None:
                continue
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)) and value <= 0:
                continue
            if isinstance(value, str) and value.strip() in ("", "0", "-1"):
                continue
            return value
        return None

    def _first_value(self, obj, names, skip_zero=False):
        for name in names:
            value = self._get_value(obj, name)
            if value is not None and value != "":
                if skip_zero and _is_zero_time_value(value):
                    continue
                return value
        return None

    def _stock_order_type(self, obj):
        order_type = self._first_value(obj, ("m_nOrderType", "m_nBusinessType"))
        if order_type not in (None, "", 0, "0"):
            return order_type
        market = self._market_suffix(self._get_value(obj, "m_strExchangeID"))
        if market not in ("SH", "SZ", "BJ", "HK", "HGT", "SGT"):
            return order_type
        try:
            offset_flag = int(self._get_value(obj, "m_nOffsetFlag"))
        except Exception:
            return order_type
        return {48: 23, 49: 24}.get(offset_flag, order_type)

    def _stock_code(self, obj):
        instrument_id = self._get_value(obj, "m_strInstrumentID")
        exchange_id = self._get_value(obj, "m_strExchangeID")
        if instrument_id and exchange_id:
            return "%s.%s" % (instrument_id, self._market_suffix(exchange_id))
        return instrument_id

    def _market_suffix(self, value):
        text = str(value or "").strip().upper()
        aliases = {
            "0": "SH",
            "SH": "SH",
            "SSE": "SH",
            "SHSE": "SH",
            "1": "SZ",
            "SZ": "SZ",
            "SZSE": "SZ",
            "70": "BJ",
            "BJ": "BJ",
            "BSE": "BJ",
            "3": "SF",
            "SF": "SF",
            "SHFE": "SF",
            "SHF": "SF",
            "4": "DF",
            "DF": "DF",
            "DCE": "DF",
            "DLCE": "DF",
            "5": "ZF",
            "ZF": "ZF",
            "CZCE": "ZF",
            "ZCE": "ZF",
            "2": "IF",
            "IF": "IF",
            "CFFEX": "IF",
            "CFX": "IF",
            "6": "INE",
            "INE": "INE",
            "75": "GF",
            "GF": "GF",
            "GFEX": "GF",
            "7": "SHO",
            "SHO": "SHO",
            "SSEOPTION": "SHO",
            "SSE_OPTION": "SHO",
            "67": "SZO",
            "SZO": "SZO",
            "SZSEOPTION": "SZO",
            "SZSE_OPTION": "SZO",
        }
        return aliases.get(text, text)

    def _order_source(self, obj):
        values = [
            self._get_value(obj, name)
            for name in (
                "order_source",
                "source",
                "order_remark",
                "strategy_name",
                "m_strRemark",
                "m_strOrderRemark",
                "m_strStrategyName",
            )
        ]
        text = " ".join(str(value or "") for value in values).strip().lower()
        return "cfquant" if "cfquant" in text else "other"

    def _get_value(self, obj, name):
        if obj is None:
            return None
        for field_name in _with_qmt_compact_aliases(name):
            try:
                value = getattr(obj, field_name)
                if value is not None:
                    return self._plain_value(value)
            except AttributeError:
                pass
            except Exception as e:
                self._log(
                    "trade detail getattr failed type=%s field=%s error=%s"
                    % (type(obj).__name__, field_name, e)
                )
            try:
                getter = getattr(obj, "get", None)
                if callable(getter):
                    value = getter(field_name)
                    if value is not None:
                        return self._plain_value(value)
            except AttributeError:
                pass
            except Exception as e:
                self._log(
                    "trade detail get failed type=%s field=%s error=%s"
                    % (type(obj).__name__, field_name, e)
                )
        return None

    def _plain_value(self, value):
        if value is None or isinstance(value, (str, bool, int, float)):
            return value
        if isinstance(value, bytes):
            for encoding in ("utf-8", "gbk"):
                try:
                    return value.decode(encoding)
                except Exception:
                    pass
            return value.decode("utf-8", errors="replace")
        try:
            item = getattr(value, "item", None)
            if callable(item):
                return self._plain_value(item())
        except Exception:
            pass
        if isinstance(value, (list, tuple)):
            return [self._plain_value(item) for item in value]
        if isinstance(value, dict):
            return dict((str(k), self._plain_value(v)) for k, v in value.items())
        return str(value)

    def _first_param(self, params, names, default=None):
        for name in names:
            value = params.get(name)
            if value is not None and value != "":
                return value
        return default

    def _truthy_param(self, value):
        if isinstance(value, str):
            return value.strip().lower() in ("1", "true", "yes", "y", "on")
        return bool(value)

    def _list_param(self, value):
        if value is None:
            return []
        if isinstance(value, (list, tuple)):
            return list(value)
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return [value]

    def _account_type_name(self, account_type):
        mapping = {
            1: "future",
            2: "stock",
            3: "credit",
            5: "future_option",
            6: "stock_option",
            7: "HUGANGTONG",
            10: "new3board",
            11: "SHENGANGTONG",
        }
        if isinstance(account_type, str):
            value = connect_account_type(account_type)
            return mapping.get(int(value), value) if value.isdigit() else value
        return mapping.get(account_type, "stock")

    def _set_context_account(self, account_id, account_type=None):
        if self.context is None or not account_id:
            return
        account_id = str(account_id).strip()
        account_type_text = str(account_type or "").strip().upper()
        try:
            if account_type_text:
                self.context.set_account(account_id, account_type_text)
                self._log("context account set account=%s account_type=%s mode=with_type" % (account_id, account_type_text))
            else:
                self.context.set_account(account_id)
                self._log("context account set account=%s account_type=%s mode=account_only" % (account_id, account_type_text or "-"))
        except Exception as e:
            try:
                self.context.set_account(account_id)
                self._log("context account set account=%s account_type=%s mode=fallback error=%s" % (account_id, account_type_text or "-", e))
            except Exception as fallback_error:
                self._log("context account set failed account=%s account_type=%s error=%s fallback_error=%s" % (account_id, account_type_text or "-", e, fallback_error))
                raise

    def _release_auto_trade_callback(self, context=None):
        context = context or self.context
        if context is None:
            self.auto_trade_callback_enabled = False
            return
        context_key = id(context)
        owner_key = id(self)
        with _AUTO_TRADE_CALLBACK_LOCK:
            record = _AUTO_TRADE_CALLBACK_REGISTRY.get(context_key)
            if record is not None and record.get("context") is context:
                owners = record.get("owners") or set()
                owners.discard(owner_key)
                # There is no portable QMT API to unregister this callback.
                # Keep the enabled marker even when all bridge objects close,
                # so a later bridge for the same ContextInfo does not register
                # the QMT callback a second time.
                record["owners"] = owners
        self.auto_trade_callback_enabled = False

    def _enable_auto_trade_callback(self):
        if self.context is None or self.auto_trade_callback_enabled:
            return

        context = self.context
        context_key = id(context)
        owner_key = id(self)
        with _AUTO_TRADE_CALLBACK_LOCK:
            record = _AUTO_TRADE_CALLBACK_REGISTRY.get(context_key)
            if record is not None and record.get("context") is context and record.get("enabled"):
                record.setdefault("owners", set()).add(owner_key)
                self.auto_trade_callback_enabled = True
                self._log("auto trade callback already enabled; reused shared registration")
                return
            if record is not None and record.get("context") is not context:
                _AUTO_TRADE_CALLBACK_REGISTRY.pop(context_key, None)

            func = getattr(context, "set_auto_trade_callback", None)
            call_with_context = False
            if not callable(func):
                func = self._get_callable("set_auto_trade_callback")
                call_with_context = True
            if not callable(func):
                self._log("auto trade callback enable skipped: set_auto_trade_callback not found")
                return

            try:
                if call_with_context:
                    try:
                        result = func(context, True)
                    except TypeError:
                        result = func(True)
                else:
                    result = func(True)
            except Exception as e:
                self._log("auto trade callback enable failed:%s" % e)
                return

            _AUTO_TRADE_CALLBACK_REGISTRY[context_key] = {
                "context": context,
                "enabled": True,
                "owners": {owner_key},
            }
            self.auto_trade_callback_enabled = True
            self._log("auto trade callback enabled result=%s" % result)

    def _send_trader_event(self, client_id, name, data):
        if client_id:
            self._send_event(client_id, "trader:%s" % name, data)

    def _client_ids_for_account(self, account_id, account_type=None):
        account_id = str(account_id or "").strip()
        if not account_id:
            return []
        account_type = self._account_type_name(account_type).upper() if account_type not in (None, "") else ""
        with self.subscriber_lock:
            if account_type:
                client_ids = set(self.account_subscribers.get((account_type, account_id), set()))
            else:
                client_ids = set()
                for key, ids in self.account_subscribers.items():
                    if isinstance(key, tuple) and len(key) == 2 and key[1] == account_id:
                        client_ids.update(ids)
                    elif key == account_id:
                        client_ids.update(ids)
        if account_type:
            client_ids.update(account_routing.client_ids(self.bridge_id, account_id, account_type=account_type))
        return sorted(client_ids)

    def _send_trader_event_to_account(self, account_id, name, data, account_type=None):
        if account_type and isinstance(data, dict):
            data.setdefault("account_type", self._account_type_name(account_type).upper())
        for client_id in self._client_ids_for_account(account_id, account_type=account_type):
            self._send_trader_event(client_id, name, data)

    def _account_subscriber_status(self):
        with self.subscriber_lock:
            status = {}
            for key, client_ids in self.account_subscribers.items():
                if isinstance(key, tuple) and len(key) == 2:
                    label = "%s:%s" % (key[0], key[1])
                else:
                    label = "STOCK:%s" % key
                status[label] = len(client_ids)
        for account_id, count in account_routing.status(self.bridge_id).items():
            status[account_id] = max(status.get(account_id, 0), count)
        return status

    def _send_event(self, client_id, name, data, subscription_id=None, meta=None):
        if not client_id or self.tx is None:
            return
        event = pack_event(name, data=data, client_id=client_id, subscription_id=subscription_id, meta=meta)
        push_subscription_event(self, event, client_id)

    def _call_variants(self, func, variants):
        last_error = None
        for args, kwargs in variants:
            try:
                return func(*args, **kwargs)
            except TypeError as e:
                last_error = e
                continue
        if last_error:
            raise last_error
        return func()

    def _get_callable(self, *names):
        owners = [self.globals_dict]
        if self.context is not None:
            owners.append(self.context)
            inner_context = getattr(self.context, "context", None)
            if inner_context is not None and inner_context is not self.context:
                owners.append(inner_context)
        for owner in owners:
            for name in names:
                if isinstance(owner, dict):
                    func = owner.get(name)
                else:
                    func = getattr(owner, name, None)
                if callable(func):
                    return func
        return None

    def _transport_factory(self):
        from .tcp_transport import SocketTransport
        return SocketTransport

    def _default_log_file(self):
        if not getattr(self, "file_io_enabled", True):
            return ""
        base_dir = os.getcwd()
        configured = os.environ.get("CFQUANT_QMT_LOG_DIR")
        if configured:
            log_dir = configured
        else:
            log_root = os.environ.get("CFQUANT_LOG_DIR")
            log_dir = os.path.join(log_root, "qmt_bridge") if log_root else os.path.join(base_dir, "log", "qmt_bridge")
        log_dir = os.path.abspath(log_dir)
        try:
            os.makedirs(log_dir, exist_ok=True)
        except Exception:
            log_dir = base_dir
        return os.path.join(log_dir, "cfquant_qmt_bridge.log")

    def _log(self, msg, force=False):
        if not force and not self._get_log_enabled():
            return
        msg = versioned_message(translate_log(msg))
        line = "%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
        if getattr(self, "file_io_enabled", True):
            try:
                with open(self.log_file, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except Exception:
                pass
        if self.show:
            print(msg)

    def _source_state(self):
        if not getattr(self, "file_io_enabled", True):
            return {"restart_required": False, "source_inspection_enabled": False}
        return module_source_state(__file__, _LOADED_SOURCE_SHA256, self.started_at)


def start_tx_trade_bridge(
    context,
    ip="127.0.0.1",
    port=2049,
    token="cfquant",
    request_channel="cfquant.request",
    bridge_id="default",
    account_id="",
    show=True,
):
    try:
        globals_dict = sys._getframe(1).f_globals
    except Exception:
        globals_dict = {}
    return TxTradeBridge(
        context,
        ip=ip,
        port=port,
        token=token,
        request_channel=request_channel,
        bridge_id=bridge_id,
        account_id=account_id,
        show=show,
        globals_dict=globals_dict,
    )
