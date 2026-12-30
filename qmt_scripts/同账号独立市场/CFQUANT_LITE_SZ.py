#coding:gbk
#! /usr/bin/python
# Embedded same-account market entry. Do not load parent entry files at runtime.

import os as _cfquant_market_os

_CFQUANT_MARKET = "SZ"


_cfquant_market_os.environ["CFQUANT_MARKET"] = _CFQUANT_MARKET
_cfquant_market_os.environ["CFQUANT_MARKET_SOURCE"] = "cfquant_market_entry"


# Embedded market entry: CFQUANT_LITE_SZ.py
#coding:gbk
#! /usr/bin/python
# CFQUANT_LITE_SZ.py
# Self-contained ctypes named-pipe entry for QMT whitelist environments.
# This file intentionally avoids importing the cfquant package.

import base64
import datetime as dt
import gc
import inspect
import json
import math
import os
import queue
import re
import struct
import sys
sys.dont_write_bytecode = True
os.environ["CFQUANT_QMT_NO_FILE_IO"] = "1"
import threading
from collections import deque
import time
import traceback
import uuid
import ctypes
from ctypes import wintypes

# BEGIN GENERATED CFTRADER BATCH
"""QMT Stock Connect conventions (also embedded in standalone Python 3.6 entries).

Source: https://dict.thinktrader.net/innerApi/variable_convention.html
Orders use HGT/SGT; HK is a distinct quotation market, not an account route.
"""


CONNECT_ACCOUNT_MARKETS = {"HUGANGTONG": "HGT", "SHENGANGTONG": "SGT"}


def connect_account_type(value):
    text = str(value or "").strip().upper()
    return {
        "7": "HUGANGTONG", "HGT": "HUGANGTONG",
        "HUGANGTONG_ACCOUNT": "HUGANGTONG",
        "11": "SHENGANGTONG", "SGT": "SHENGANGTONG",
        "SHENGANGTONG_ACCOUNT": "SHENGANGTONG",
    }.get(text, text)


def normalize_connect_code(value):
    text = str(value or "").strip()
    if "." not in text:
        return text
    code, market = text.rsplit(".", 1)
    market = market.strip().upper()
    if market not in ("HK", "HGT", "SGT"):
        return text
    code = code.strip()
    if not code or len(code) > 5 or not all("0" <= c <= "9" for c in code) or int(code) == 0:
        raise ValueError("HK/HGT/SGT stock code must contain 1 to 5 digits and be positive")
    return "%s.%s" % (code.zfill(5), market)


def validate_connect_market(account_type, stock_code="", market=""):
    account_type = connect_account_type(account_type)
    code = normalize_connect_code(stock_code)
    suffix = code.rsplit(".", 1)[-1].upper() if "." in code else ""
    market = str(market or "").strip().upper()
    if market and suffix and market != suffix and (market in ("HGT", "SGT") or suffix in ("HGT", "SGT")):
        raise ValueError("Stock Connect market does not match stock_code")
    target = market or suffix
    expected = CONNECT_ACCOUNT_MARKETS.get(account_type)
    if expected and target and target != expected:
        raise ValueError("%s requires .%s securities" % (account_type, expected))
    if target in ("HGT", "SGT") and target != expected:
        raise ValueError(".%s requires its matching HUGANGTONG/SHENGANGTONG account" % target)
    return code


def query_connect_exchange_rate(bridge, params):
    account = params.get("account") or {}
    account_id = str(account.get("account_id") or "").strip()
    kind = connect_account_type(account.get("account_type"))
    if not account_id or kind not in CONNECT_ACCOUNT_MARKETS:
        raise ValueError("get_hkt_exchange_rate requires a HUGANGTONG/SHENGANGTONG account")
    getter = getattr(bridge, "_get_callable", None) or bridge._get_global_func
    func = getter("get_hkt_exchange_rate")
    if not func:
        raise NotImplementedError("This QMT does not expose get_hkt_exchange_rate")
    return func(account_id, kind)


def validate_connect_order(params, account_type):
    code = validate_connect_market(account_type, params.get("stock_code", params.get("code", "")))
    expected = CONNECT_ACCOUNT_MARKETS.get(connect_account_type(account_type))
    if expected and not code.endswith("." + expected):
        raise ValueError("Stock Connect orders require an explicit .%s suffix" % expected)
    if expected:
        operation = next((params[name] for name in ("qmt_optype", "passorder_optype", "optype", "order_type")
                          if params.get(name) is not None), None)
        if operation is not None and str(operation).lower() not in ("23", "24", "buy", "sell", "stock_buy", "stock_sell"):
            raise ValueError("Stock Connect order_stock supports STOCK_BUY/SELL (23/24)")
        if any(params.get(name) for name in ("credit_action", "credit_business", "future_action",
                                            "future_business", "option_action", "option_business",
                                            "stock_option_action", "future_option_action", "derivative_action")):
            raise ValueError("Stock Connect does not support credit or derivative actions")
    if code.upper().endswith(".HK"):
        raise ValueError("Use .HGT/.SGT and the matching account for Stock Connect orders; .HK is quotation only")
    return code

"""Per-submission QMT remarks, compatible with embedded Python 3.6.

The public remark is user data, never a unique order key. Keep a UUID in the
native remark so independent QMT processes and restarts can recover both.
"""

import re
import threading
import time
import uuid
from collections import OrderedDict


_ORDER_REMARK_SUFFIX = re.compile(r"__cfq_([0-9a-f]{32})$")
_STRATEGY_NAME_SUFFIX = re.compile(r"(?:&&&_cfq_|^cfq_)[0-9a-f]{12}\Z")
# QMT: "order [contract number] cancel failed". Keep this module ASCII for Lite.
_CANCEL_FAILURE = re.compile(r"\u59d4\u6258\s*\[\s*([^\[\]\s]+)\s*\]\s*\u64a4\u5355\u5931\u8d25")


def cancel_failure_data(data, legacy=False):
    """Recognize a QMT orderError before its bracketed contract becomes an error code."""
    message = (data.get("error_msg") or data.get("m_strErrorMsg") or
               data.get("message") or data.get("msg") or "")
    match = _CANCEL_FAILURE.search(str(message))
    if not match:
        return None
    result = dict(data)
    sysid = match.group(1)
    result["error_msg"] = message
    native = result.get("order_sysid") or result.get("m_strOrderSysID") or result.get("sysid")
    conflict = native and str(native).strip() not in ("0", "-1", sysid)
    if legacy and conflict:
        # Older bridges could attach the next unrelated order while waiting
        # for an order rejection. Keep its fields out of XtCancelError.
        result = {name: value for name, value in result.items() if name in (
            "account_id", "account_type", "accountID", "m_strAccountID", "m_nAccountType",
            "error_msg", "m_strErrorMsg", "error_id", "m_nErrorID", "error_code", "seq")}
        result["cfquant_conflicting_order"] = dict(data)
        result["order_sysid"] = sysid
    elif conflict:
        result["cfquant_cancel_text_sysid"] = sysid
    else:
        result["order_sysid"] = sysid
    if not result.get("account_id") and result.get("accountID"):
        result["account_id"] = result["accountID"]
    if not result.get("strategy_name"):
        result["strategy_name"] = result.get("m_strStrategyName") or result.get("strategyName") or ""
    if not result.get("order_remark"):
        result["order_remark"] = (result.get("m_strRemark") or result.get("m_strOrderRemark")
                                  or result.get("remark") or "")
    if result.get("order_id") in (None, "", 0, "0", -1, "-1"):
        for name in ("m_nRef", "m_nOrderID", "m_strOrderRef", "m_strOrderID"):
            value = str(result.get(name) or "").strip()
            if value.isdigit() and int(value) > 0:
                result["order_id"] = int(value)
                break
    if not result.get("stock_code"):
        code = str(result.get("orderCode") or result.get("m_strInstrumentID") or "").strip().upper()
        if code.startswith(("SH", "SZ", "BJ")) and "." not in code:
            code = "%s.%s" % (code[2:], code[:2])
        if code:
            result["stock_code"] = code
    stock = str(result.get("stock_code") or "")
    if "." in stock and all(result.get(k) in ("", None) for k in ("market", "m_nMarket", "m_strExchangeID")):
        result["market"] = stock.rsplit(".", 1)[-1]
    # Old normal bridges guessed the first numeric bracket, losing leading zeros.
    if legacy and sysid.isdigit() and str(result.get("error_id")) == sysid.lstrip("0"):
        result.pop("error_id")
    if result.get("error_id") in (None, "", 0, "0"):
        result["error_id"] = result.get("m_nErrorID") or result.get("error_code") or None
    return result


def restore_strategy_name(data):
    """Remove our request token only at the public callback/object boundary.

    Keep the full strategy until error-context matching has finished. Match
    the generated suffix precisely so user underscores and delimiters survive.
    """
    if isinstance(data, dict):
        for name in ("strategy_name", "m_strStrategyName", "mstrStrategyName", "strategyName"):
            value = data.get(name)
            if isinstance(value, str):
                match = _STRATEGY_NAME_SUFFIX.search(value)
                if match:
                    data[name] = value[:match.start()]
    return data


def original_order_remark(value):
    text = str(value or "")
    match = _ORDER_REMARK_SUFFIX.search(text)
    return text[:match.start()] if match else text


def is_unique_order_remark(value):
    return bool(_ORDER_REMARK_SUFFIX.search(str(value or "")))


def prepare_order_remark(params, fallback=""):
    original = next((params[name] for name in ("order_remark", "remark", "strategy_name")
                     if params.get(name) not in (None, "")), "")
    original = str(original or "")
    internal = params.get("cfquant_order_remark")
    if not (is_unique_order_remark(internal) and
            original_order_remark(internal) in (original, original or str(fallback or ""))):
        original = original or str(fallback or "")
        internal = original + "__cfq_" + uuid.uuid4().hex
    params["cfquant_order_remark"] = internal
    return internal


def order_remark_key(data):
    getter = data.get if isinstance(data, dict) else lambda name: getattr(data, name, None)
    values = [getter(name) for name in (
        "cfquant_order_remark", "user_order_id", "client_order_id",
        "order_remark", "m_strRemark", "m_strOrderRemark", "remark",
    )]
    for value in values:
        if is_unique_order_remark(value):
            return str(value)
    return next((str(value) for value in values if value not in (None, "")), "")


def restore_order_remark(data):
    if isinstance(data, dict):
        internal = order_remark_key(data)
        if is_unique_order_remark(internal):
            data["cfquant_order_remark"] = internal
            data["order_remark"] = original_order_remark(internal)
            submission_id = _ORDER_REMARK_SUFFIX.search(internal).group(1)
            data["cfquant_submission_id"] = submission_id
            # The native remark identifies one submission, which QMT may split.
            # Derive the child key from the final public ID, never list position.
            data.pop("cfquant_child_id", None)
            order_id = str(data.get("order_id") or "").strip()
            if order_id.isdigit() and int(order_id) > 0:
                data["cfquant_child_id"] = submission_id + ":" + str(int(order_id))
    return data


def order_remark_matches_reference(expected, actual):
    """Compare remarks only AFTER an order reference has matched.

    Some DEAL reports echo the public remark without our UUID. A different
    UUID still identifies a different submission, even with the same text.
    """
    return (not actual or expected == actual or
            (is_unique_order_remark(expected) and
             not is_unique_order_remark(actual) and
             original_order_remark(expected) == actual))


class OrderCallbackCache(object):
    """Bounded, daily order metadata indexed by separate local/broker IDs."""

    def __init__(self, max_orders=4096):
        self.max_orders = max_orders
        self.lock = threading.RLock()
        self.day = ""
        self.records = OrderedDict()
        self.by_ref = {}

    def _identity(self, data, account_type, allow_missing_stock=False):
        day = time.strftime("%Y%m%d")
        if day != self.day:
            self.records.clear()
            self.by_ref.clear()
            self.day = day
        # Historical query rows must not seed today's broker-ID mapping.
        for name in ("order_date", "trade_date", "m_strOrderDate", "m_strInsertDate", "m_strTradeDate", "m_strTradingDay"):
            value = str(data.get(name) or "").replace("-", "").replace("/", "")
            if len(value) == 8 and value.isdigit() and value != day:
                return None, set()
        account = str(data.get("account_id") or data.get("m_strAccountID") or "").strip()
        stock = str(data.get("stock_code") or data.get("m_strInstrumentID") or "").strip().upper()
        market = next((str(data[name]).strip().upper() for name in
                       ("market", "m_strExchangeID", "m_nMarket", "exchange_id", "m_strMarket")
                       if data.get(name) not in (None, "")), "")
        market = {"0": "SH", "1": "SZ", "70": "BJ", "SSE": "SH", "SZSE": "SZ", "BSE": "BJ"}.get(market, market)
        if "." in stock:
            stock, suffix = stock.rsplit(".", 1)
            if allow_missing_stock and market and market != suffix:
                return None, set()
            market = suffix
        if not account or (not stock and not allow_missing_stock):
            return None, set()
        scope = (str(account_type).upper(), account, stock, market)
        refs = set()
        for name in ("order_id", "m_nRef", "m_nOrderID", "m_strOrderRef", "m_strOrderID"):
            value = str(data.get(name) or "").strip()
            if value.isdigit() and int(value) > 0:
                refs.add(("local", str(int(value))))
        for name in ("order_sysid", "m_strOrderSysID"):
            value = str(data.get(name) or "").strip()
            if value and value not in ("0", "-1"):
                refs.add(("broker", value))
        return scope, refs

    @staticmethod
    def _indexes(scope, refs):
        for ref in refs:
            yield scope, ref
            if ref[0] == "broker":
                # Bare cancel failures can omit account type, security and market.
                yield (scope[1],), ref

    def _matches(self, scope, refs, data):
        groups = [self.by_ref[(scope, ref)] for ref in refs if (scope, ref) in self.by_ref]
        candidates = set.intersection(*groups) if groups else set()
        matches = []
        for key in candidates:
            record = self.records[key]
            expected, actual = order_remark_key(record["data"]), order_remark_key(data)
            if expected and not order_remark_matches_reference(expected, actual):
                continue
            local = {ref for ref in refs if ref[0] == "local"}
            known = {ref for ref in record["refs"] if ref[0] == "local"}
            if local and known and not local.intersection(known):
                continue
            matches.append(key)
        return matches

    def remember(self, data, account_type):
        if not (data.get("strategy_name") or data.get("m_strStrategyName") or order_remark_key(data)
                or data.get("order_sysid") or data.get("m_strOrderSysID")):
            return
        with self.lock:
            scope, refs = self._identity(data, account_type)
            if scope is None or not refs:
                return
            matches = self._matches(scope, refs, data)
            local = sorted(ref for ref in refs if ref[0] == "local")
            identity = (local or sorted(refs))[0]
            key = (scope, identity)
            if len(matches) == 1:
                key = matches[0]
            record = self.records.get(key, {"data": {}, "refs": set()})
            record["data"].update({name: value for name, value in data.items() if value not in (None, "")})
            record["refs"].update(refs)
            self.records[key] = record
            self.records.move_to_end(key)
            for index in self._indexes(scope, refs):
                self.by_ref.setdefault(index, set()).add(key)
            while len(self.records) > self.max_orders:
                old_key, old = self.records.popitem(last=False)
                for index in self._indexes(old_key[0], old["refs"]):
                    self.by_ref[index].discard(old_key)
                    if not self.by_ref[index]:
                        del self.by_ref[index]

    def enrich_cancel(self, data, account_type):
        """Fill a text-only cancel from one unambiguous order, never from a pending submission."""
        if data.get("cfquant_cancel_text_sysid"):
            return data
        with self.lock:
            scope, refs = self._identity(data, account_type, allow_missing_stock=True)
            broker = [ref for ref in refs if ref[0] == "broker"]
            if scope is None or len(broker) != 1:
                return data
            candidates = self.by_ref.get(((scope[1],), broker[0]), ())
            matches = [key for key in candidates if all(
                not expected or expected == actual for expected, actual in zip(scope, key[0]))]
            if len(matches) != 1:
                return data
            key = matches[0]
            record = self.records[key]
            saved = record["data"]
            local = {ref for ref in refs if ref[0] == "local"}
            if local and not local.issubset(record["refs"]):
                return data
            if data.get("strategy_name") and saved.get("strategy_name") and data["strategy_name"] != saved["strategy_name"]:
                return data
            if order_remark_key(saved) and not order_remark_matches_reference(
                    order_remark_key(saved), order_remark_key(data)):
                return data
            if not data.get("stock_code"):
                data["stock_code"] = saved.get("stock_code") or key[0][2]
            if not data.get("account_type"):
                data["account_type"] = key[0][0]
            if data.get("market") in (None, ""):
                data["market"] = key[0][3]
            self._fill_order(data, saved)
        return restore_order_remark(data)

    def enrich(self, data, account_type):
        with self.lock:
            scope, refs = self._identity(data, account_type)
            matches = self._matches(scope, refs, data) if scope is not None else []
            if len(matches) != 1:
                return data
            self._fill_order(data, self.records[matches[0]]["data"])
        return restore_order_remark(data)

    @staticmethod
    def _fill_order(data, saved):
        strategy = saved.get("strategy_name") or saved.get("m_strStrategyName")
        remark = order_remark_key(saved)
        for name, value in (("strategy_name", strategy), ("m_strStrategyName", strategy),
                            ("order_remark", remark), ("m_strRemark", remark), ("m_strOrderRemark", remark)):
            if value and not data.get(name):
                data[name] = value
        if is_unique_order_remark(remark):
            data["cfquant_order_remark"] = remark
        order_id = str(data.get("order_id") or "").strip()
        if not (order_id.isdigit() and int(order_id) > 0):
            saved_id = saved.get("order_id")
            if str(saved_id or "").isdigit() and int(saved_id) > 0:
                data["order_id"] = int(saved_id)

    def submission_is_ambiguous(self, data, account_type):
        """Missing child IDs must not fall back to a split submission's first ID."""
        with self.lock:
            scope, _ = self._identity(data, account_type)
            remark = order_remark_key(data)
            ids = {str(record["data"].get("order_id")) for key, record in self.records.items()
                   if key[0] == scope and order_remark_key(record["data"]) == remark
                   and str(record["data"].get("order_id") or "").isdigit()
                   and int(record["data"]["order_id"]) > 0}
            return len(ids) > 1

"""Batch wire contract and QMT execution, compatible with embedded Python 3.6."""

import math
import os
import re
import time
from collections.abc import Mapping
from numbers import Integral, Real


CFTRADER_BATCH_ORDER_ACTIONS = frozenset(("cftrader.order_stock_batch", "cftrader.order_stock_batch_async"))
CFTRADER_BATCH_CANCEL_ACTIONS = frozenset((
    "cftrader.cancel_order_stock_batch",
    "cftrader.cancel_order_stock_batch_async",
))
CFTRADER_BATCH_ACTIONS = frozenset(tuple(CFTRADER_BATCH_ORDER_ACTIONS) + tuple(CFTRADER_BATCH_CANCEL_ACTIONS))
_BATCH_ORDER_FIELDS = {"stock_code", "order_type", "order_volume", "price_type", "price",
                       "strategy_name", "order_remark", "cfquant_order_remark"}
_BATCH_REQUIRED_FIELDS = {"stock_code", "order_type", "order_volume", "price_type", "price"}
_BATCH_CANCEL_FIELDS = {"order_id", "stock_code", "market", "order_remark"}
_VERSION_SUFFIX = re.compile(r"\s+\[cfquant\s+[^\]]+\]\s*$")


def _batch_error_text(error):
    """Keep row-level compatibility while request errors retain diagnostics."""
    text = str(error) or type(error).__name__
    return _VERSION_SUFFIX.sub("", text)


def batch_positive_id(value):
    if isinstance(value, bool):
        return False
    if isinstance(value, Integral):
        return value > 0
    return isinstance(value, str) and value.isdigit() and int(value) > 0


def prepare_batch_orders(orders, batch_id, strategy_name="", order_remark="", stop_on_error=False):
    if not isinstance(stop_on_error, bool):
        raise ValueError("stop_on_error must be a boolean")
    for name, value in (("batch_id", batch_id), ("strategy_name", strategy_name), ("order_remark", order_remark)):
        if not isinstance(value, str):
            raise ValueError("%s must be a string" % name)
    if not batch_id:
        raise ValueError("batch_id is required")
    if not isinstance(orders, (list, tuple)) or not orders:
        raise ValueError("orders must be a non-empty list or tuple of mappings")
    rows, correlations = [], set()
    for index, order in enumerate(orders):
        label = "orders[%s]" % index
        if not isinstance(order, Mapping):
            raise ValueError("%s must be a mapping" % label)
        missing = _BATCH_REQUIRED_FIELDS - order.keys()
        unexpected = order.keys() - _BATCH_ORDER_FIELDS
        if missing or unexpected:
            raise ValueError("%s: missing fields=%s; unexpected fields=%s" %
                             (label, sorted(missing), sorted(str(key) for key in unexpected)))
        row = dict(order)
        if not isinstance(row["stock_code"], str) or not row["stock_code"].strip():
            raise ValueError("%s.stock_code is required" % label)
        row["stock_code"] = normalize_connect_code(row["stock_code"].strip())
        for name in ("order_type", "order_volume", "price_type"):
            value = row[name]
            if isinstance(value, bool) or not isinstance(value, Integral):
                raise ValueError("%s.%s must be an integer" % (label, name))
            row[name] = int(value)
        if row["order_volume"] <= 0:
            raise ValueError("%s.order_volume must be positive" % label)
        price = row["price"]
        try:
            finite = isinstance(price, Real) and not isinstance(price, bool) and math.isfinite(price)
        except (OverflowError, ValueError):
            finite = False
        if not finite:
            raise ValueError("%s.price must be a finite number" % label)
        row["price"] = float(price)
        row.setdefault("strategy_name", strategy_name)
        row.setdefault("order_remark", "")
        for name in ("strategy_name", "order_remark"):
            if not isinstance(row[name], str):
                raise ValueError("%s.%s must be a string" % (label, name))
        row["order_remark"] = row["order_remark"] or "%s_%s" % (order_remark or batch_id, index + 1)
        # Preserve a distinct wire identity for every row, even with repeated
        # user remarks. Reject an explicitly reused internal identity.
        internal = prepare_order_remark(row)
        correlation = (row["stock_code"].upper().split(".", 1)[0], internal)
        if correlation in correlations:
            raise ValueError("%s repeats an internal order identity" % label)
        correlations.add(correlation)
        rows.append(row)
    return rows


def _infer_stock_market(stock_code):
    text = str(stock_code or "").strip().upper()
    if "." in text:
        suffix = text.rsplit(".", 1)[1]
        if suffix in ("SH", "SZ", "BJ", "HGT", "SGT"):
            return suffix
    code = text.split(".", 1)[0]
    if len(code) >= 2:
        if code.startswith(("60", "68", "51", "56", "58", "11", "50", "90")):
            return "SH"
        if code.startswith(("00", "30", "15", "16", "18", "12", "20")):
            return "SZ"
        if code.startswith(("43", "83", "87", "88", "92")):
            return "BJ"
    return ""


def prepare_batch_cancels(cancels, batch_id, stop_on_error=False):
    if not isinstance(stop_on_error, bool):
        raise ValueError("stop_on_error must be a boolean")
    if not isinstance(batch_id, str):
        raise ValueError("batch_id must be a string")
    if not batch_id:
        raise ValueError("batch_id is required")
    if not isinstance(cancels, (list, tuple)) or not cancels:
        raise ValueError("cancels must be a non-empty list or tuple")
    rows, seen = [], set()
    for index, cancel in enumerate(cancels):
        label = "cancels[%s]" % index
        if isinstance(cancel, Mapping):
            unexpected = cancel.keys() - _BATCH_CANCEL_FIELDS
            if unexpected:
                raise ValueError("%s: unexpected fields=%s" % (label, sorted(str(key) for key in unexpected)))
            row = dict(cancel)
        else:
            row = {"order_id": cancel}
        order_id = row.get("order_id")
        if isinstance(order_id, bool) or order_id is None or not str(order_id).strip():
            raise ValueError("%s.order_id is required" % label)
        row["order_id"] = str(order_id).strip()
        stock_code = str(row.get("stock_code") or "").strip().upper()
        market = str(row.get("market") or "").strip().upper()
        if market and market not in ("SH", "SZ", "BJ", "HGT", "SGT"):
            raise ValueError("%s.market must be SH, SZ, BJ, HGT or SGT" % label)
        if not market:
            market = _infer_stock_market(stock_code)
        row["stock_code"] = stock_code
        row["market"] = market
        row["order_remark"] = str(row.get("order_remark") or "")
        key = (row["order_id"], row["market"] or "")
        if key in seen:
            raise ValueError("%s repeats order_id and market" % label)
        seen.add(key)
        rows.append(row)
    return rows


def prepare_batch_request(params, asynchronous):
    account = params.get("account")
    if not isinstance(account, dict) or not str(account.get("account_id") or "").strip():
        raise ValueError("account_id is required")
    rows = prepare_batch_orders(params.get("orders"), params.get("batch_id"),
                                params.get("strategy_name", ""), params.get("order_remark", ""),
                                params.get("stop_on_error", False))
    seqs = params.get("seqs", [])
    if asynchronous:
        if (not isinstance(seqs, list) or len(seqs) != len(rows)
                or any(isinstance(seq, bool) or not isinstance(seq, int) or seq <= 0 for seq in seqs)
                or len(set(seqs)) != len(seqs)):
            raise ValueError("seqs must contain one distinct positive integer per order")
    elif seqs:
        raise ValueError("synchronous batches must not include seqs")
    return rows


def prepare_batch_cancel_request(params, asynchronous):
    account = params.get("account")
    if not isinstance(account, dict) or not str(account.get("account_id") or "").strip():
        raise ValueError("account_id is required")
    rows = prepare_batch_cancels(
        params.get("cancels", params.get("orders", params.get("order_ids"))),
        params.get("batch_id"),
        params.get("stop_on_error", False),
    )
    seqs = params.get("seqs", [])
    if asynchronous:
        if (not isinstance(seqs, list) or len(seqs) != len(rows)
                or any(isinstance(seq, bool) or not isinstance(seq, int) or seq <= 0 for seq in seqs)
                or len(set(seqs)) != len(seqs)):
            raise ValueError("seqs must contain one distinct positive integer per cancel")
    elif seqs:
        raise ValueError("synchronous batches must not include seqs")
    return rows


def batch_result_rows(orders, seqs=None):
    return [{"index": index, "stock_code": row["stock_code"], "status": "skipped", "ok": None,
             "order_id": None, "seq": seqs[index] if seqs else None,
             "strategy_name": row["strategy_name"], "order_remark": row["order_remark"], "error": ""}
            for index, row in enumerate(orders)]


def batch_cancel_result_rows(cancels, seqs=None):
    return [{"index": index, "order_id": row["order_id"], "stock_code": row.get("stock_code", ""),
             "market": row.get("market", ""), "status": "skipped", "ok": None,
             "seq": seqs[index] if seqs else None, "cancel_result": None, "error": ""}
            for index, row in enumerate(cancels)]


def batch_result(account, batch_id, asynchronous, results, operation="order"):
    if operation == "order":
        for row in results:
            restore_order_remark(row)
    counts = {name: sum(row["status"] == name for row in results)
              for name in ("submitted", "failed", "unknown", "skipped")}
    counts["rejected"] = sum(row.get("dispatched") is False for row in results)
    counts["retryable"] = sum(row.get("safe_to_retry") is True for row in results)
    return dict(counts, batch_id=batch_id, account=account, asynchronous=asynchronous,
                operation=operation, execution="qmt", total=len(results), attempted=len(results) - counts["skipped"],
                ok=counts["submitted"] == len(results), results=results)


def batch_unknown(rows, error):
    for row in rows:
        row.update(status="unknown", ok=None, error=_batch_error_text(error))


def batch_rejected(rows, error):
    """Mark a rejection known to happen before QMT dispatch."""
    details = getattr(error, "error_details", None)
    details = details if isinstance(details, dict) else {}
    message = _batch_error_text(error)
    for row in rows:
        row.update(status="failed", ok=False, error=message, dispatched=False,
                   safe_to_retry=details.get("safe_to_retry") is True,
                   retry_when=details.get("retry_when", ""),
                   error_code=details.get("code", ""),
                   error_stage=details.get("stage", "before_dispatch"))


def validate_batch_response(result, params, asynchronous):
    expected = params["orders"]
    if (not isinstance(result, dict) or result.get("execution") != "qmt"
            or result.get("batch_id") != params["batch_id"] or result.get("asynchronous") is not asynchronous
            or result.get("account") != params["account"]
            or not isinstance(result.get("results"), list) or len(result["results"]) != len(expected)):
        raise ValueError("Invalid QMT batch response; update the Web service and QMT bridge")
    for index, (row, order) in enumerate(zip(result["results"], expected)):
        if (not isinstance(row, dict) or row.get("index") != index
                or row.get("stock_code") != order["stock_code"] or row.get("order_remark") != order["order_remark"]
                or row.get("strategy_name") != order["strategy_name"]
                or not {"ok", "seq", "order_id", "error"}.issubset(row)
                or row.get("status") not in ("submitted", "failed", "unknown", "skipped")):
            raise ValueError("Invalid QMT batch row; reconcile orders before retrying")
        if row["ok"] is not {"submitted": True, "failed": False, "unknown": None, "skipped": None}[row["status"]]:
            raise ValueError("QMT batch returned an inconsistent row status")
        if asynchronous and (isinstance(row["seq"], bool) or row["seq"] != params["seqs"][index]):
            raise ValueError("QMT batch returned a different seq")
        if row["status"] == "submitted" and not batch_positive_id(row.get("seq" if asynchronous else "order_id")):
            raise ValueError("QMT batch returned an invalid order ID or seq")
    verified = batch_result(params["account"], params["batch_id"], asynchronous, result["results"])
    if "qmt_submit_ms" in result:
        verified["qmt_submit_ms"] = result["qmt_submit_ms"]
    return verified


def batch_cancel_result_value(result):
    if isinstance(result, Mapping):
        if "cancel_result" in result:
            return result.get("cancel_result")
        if "request_result" in result:
            return batch_cancel_result_value(result.get("request_result"))
    return result


def batch_cancel_accepted(result):
    value = batch_cancel_result_value(result)
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    if isinstance(value, Integral):
        return int(value) >= 0
    text = str(value).strip().lower()
    return bool(text) and text not in ("-1", "false", "none", "null")


def validate_batch_cancel_response(result, params, asynchronous):
    expected = params["cancels"]
    if (not isinstance(result, dict) or result.get("execution") != "qmt"
            or result.get("batch_id") != params["batch_id"] or result.get("asynchronous") is not asynchronous
            or result.get("account") != params["account"]
            or not isinstance(result.get("results"), list) or len(result["results"]) != len(expected)):
        raise ValueError("Invalid QMT batch cancel response; update the Web service and QMT bridge")
    for index, (row, cancel) in enumerate(zip(result["results"], expected)):
        if (not isinstance(row, dict) or row.get("index") != index
                or str(row.get("order_id")) != str(cancel["order_id"])
                or row.get("stock_code", "") != cancel.get("stock_code", "")
                or row.get("market", "") != cancel.get("market", "")
                or not {"ok", "seq", "cancel_result", "error"}.issubset(row)
                or row.get("status") not in ("submitted", "failed", "unknown", "skipped")):
            raise ValueError("Invalid QMT batch cancel row; reconcile orders before retrying")
        if row["ok"] is not {"submitted": True, "failed": False, "unknown": None, "skipped": None}[row["status"]]:
            raise ValueError("QMT batch cancel returned an inconsistent row status")
        if asynchronous and (isinstance(row["seq"], bool) or row["seq"] != params["seqs"][index]):
            raise ValueError("QMT batch cancel returned a different seq")
        if row["status"] == "submitted":
            if asynchronous and not batch_positive_id(row.get("seq")):
                raise ValueError("QMT batch cancel returned an invalid seq")
            if not batch_cancel_accepted(row.get("cancel_result")):
                raise ValueError("QMT batch cancel returned an invalid cancel result")
    verified = batch_result(params["account"], params["batch_id"], asynchronous, result["results"], operation="cancel")
    if "qmt_submit_ms" in result:
        verified["qmt_submit_ms"] = result["qmt_submit_ms"]
    return verified


def execute_qmt_batch(bridge, params, msg, asynchronous):
    orders = prepare_batch_request(params, asynchronous)
    account = params["account"]
    results = batch_result_rows(orders, params.get("seqs") if asynchronous else None)
    # Resolve every operation before submitting anything, including credit/derivative enums.
    account_type = bridge._account_type_name(account.get("account_type"))
    for order in orders:
        bridge._passorder_optype(order, account_type)
    before_ids = None
    if not asynchronous:
        try:
            before_ids = {bridge._order_id_from_detail(row) for row in bridge._query_trade_detail({"account": account}, "order") or []}
        except Exception:
            pass
    unresolved = []
    started = time.perf_counter()
    for index, (order, row) in enumerate(zip(orders, results)):
        request = dict(order, account=account)
        if asynchronous:
            request["seq"] = params["seqs"][index]
        try:
            native = bridge._order_stock(
                request,
                msg,
                resolve_order_id=False,
                capture_previous_id=False,
                trust_request_order_id=not asynchronous,
            )
            row["cfquant_order_remark"] = order_remark_key(native) or order_remark_key(request)
            if bridge._is_failed_order_result(native.get("request_result")):
                row.update(status="failed", ok=False, error="QMT rejected the order request")
            elif asynchronous:
                pending = bridge._async_order_record(request, msg, native)
                bridge._register_pending_async_order(pending)
                row.update(status="submitted", ok=True)
            elif batch_positive_id(native.get("order_id")):
                row.update(status="submitted", ok=True, order_id=native["order_id"])
            else:
                row.update(status="unknown", order_id=-1, error="Order submitted; order ID not yet confirmed")
                unresolved.append(row)
        except Exception as error:
            batch_unknown([row], error)
            break
        if row["status"] == "failed" and params.get("stop_on_error", False):
            break
    submit_ms = round((time.perf_counter() - started) * 1000, 3)
    # Native submission is complete before any polling. Never use the account's
    # last order ID for a batch: several rows can otherwise acquire the same ID.
    if unresolved and before_ids is not None:
        try:
            _resolve_batch_order_ids(bridge, account, unresolved, before_ids)
        except Exception as error:
            batch_unknown(unresolved, "Order ID resolution failed: %s" % error)
    result = batch_result(account, params["batch_id"], asynchronous, results)
    result["qmt_submit_ms"] = submit_ms
    return result


def execute_qmt_cancel_batch(bridge, params, msg, asynchronous):
    cancels = prepare_batch_cancel_request(params, asynchronous)
    account = params["account"]
    results = batch_cancel_result_rows(cancels, params.get("seqs") if asynchronous else None)
    for cancel in cancels:
        validate_connect_market(account.get("account_type"), cancel.get("stock_code"), cancel.get("market"))
    started = time.perf_counter()
    for index, (cancel, row) in enumerate(zip(cancels, results)):
        request = dict(cancel, account=account)
        if asynchronous:
            request["seq"] = params["seqs"][index]
        try:
            native = bridge._cancel_order_stock_async(request, msg) if asynchronous else bridge._cancel_order_stock(request)
            cancel_result = batch_cancel_result_value(native)
            if batch_cancel_accepted(native):
                row.update(status="submitted", ok=True, cancel_result=cancel_result)
            else:
                row.update(status="failed", ok=False, cancel_result=cancel_result,
                           error="QMT rejected the cancel request")
        except Exception as error:
            batch_unknown([row], error)
            break
        if row["status"] == "failed" and params.get("stop_on_error", False):
            break
    result = batch_result(account, params["batch_id"], asynchronous, results, operation="cancel")
    result["qmt_submit_ms"] = round((time.perf_counter() - started) * 1000, 3)
    return result


def _resolve_batch_order_ids(bridge, account, pending, before_ids):
    try:
        wait = max(0.0, float(os.environ.get("CFQUANT_ORDER_ID_WAIT_SECONDS", "2.0")))
    except (TypeError, ValueError):
        wait = 2.0
    if not math.isfinite(wait):
        wait = 2.0
    deadline = time.monotonic() + wait
    while pending:
        try:
            orders = bridge._query_trade_detail({"account": account}, "order") or []
        except Exception:
            return
        matches = {}
        for order in orders:
            order_id = bridge._order_id_from_detail(order)
            if not batch_positive_id(order_id) or order_id in before_ids:
                continue
            code = str(bridge._first_value(order, ("stock_code", "m_strInstrumentID")) or "").upper().split(".", 1)[0]
            remark = order_remark_key(order)
            matches.setdefault((code, remark), set()).add(order_id)
        for row in list(pending):
            ids = matches.get((row["stock_code"].upper().split(".", 1)[0], order_remark_key(row)), set())
            if len(ids) == 1:
                row.update(status="submitted", ok=True, order_id=next(iter(ids)), error="")
                pending.remove(row)
        remaining = deadline - time.monotonic()
        if not pending or remaining <= 0:
            return
        time.sleep(min(0.05, remaining))
# END GENERATED CFTRADER BATCH

CORE_VERSION = "0.2.104"

# BEGIN GENERATED DIAGNOSTIC CONTEXT
"""Version context for cfquant diagnostics without changing application logging."""
import logging

CFQUANT_VERSION = CORE_VERSION


def versioned_message(message):
    text = str(message)
    tag = "[cfquant %s]" % CFQUANT_VERSION
    return text if tag in text else "%s %s" % (text, tag)


class VersionedErrorMixin:
    cfquant_version = CFQUANT_VERSION

    def __str__(self):
        # Keep .args and structured error codes intact for existing callers.
        return versioned_message(super(VersionedErrorMixin, self).__str__())


class _VersionFilter(logging.Filter):
    def filter(self, record):
        record.msg = versioned_message(record.getMessage())
        record.args = ()
        record.cfquant_version = CFQUANT_VERSION
        return True


_VERSION_FILTER = _VersionFilter()


def get_logger(name):
    logger = logging.getLogger(name)
    logger.addFilter(_VERSION_FILTER)
    return logger
# END GENERATED DIAGNOSTIC CONTEXT

LITE_ENTRY_VERSION = "lite_20261014_03"

_CANCELABLE_ORDER_STATUS_VALUES = set([48, 49, 50, 55])
_ORDER_STATUS_FIELD_NAMES = (
    "order_status",
    "m_nOrderStatus",
    "m_nOrderState",
    "m_strOrderStatus",
    "m_strStatus",
)


def _truthy_param(value):
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "y", "on")
    return bool(value)


def _normalize_order_status(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if isinstance(value, bytes):
        try:
            value = value.decode("utf-8")
        except Exception:
            return None
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    try:
        number = float(text)
        if number.is_integer():
            return int(number)
    except Exception:
        pass
    return {
        "ORDER_UNREPORTED": 48,
        "ORDER_WAIT_REPORTING": 49,
        "ORDER_REPORTED": 50,
        "ORDER_PART_SUCC": 55,
    }.get(text.upper())


def _row_value(row, name):
    if hasattr(row, name):
        return getattr(row, name)
    if hasattr(row, "get"):
        return row.get(name)
    return None


def _is_cancelable_order(row):
    for name in _ORDER_STATUS_FIELD_NAMES:
        value = _row_value(row, name)
        if value is not None and value != "":
            return _normalize_order_status(value) in _CANCELABLE_ORDER_STATUS_VALUES
    return False


def _filter_cancelable_orders(rows):
    if rows is None:
        return None
    if isinstance(rows, list):
        return [row for row in rows if _is_cancelable_order(row)]
    return rows if _is_cancelable_order(rows) else None

_LANG_LOCK = threading.RLock()
_LOG_LANGUAGE = ""
_LOG_ENABLED = None


_TRANSLATIONS = [
    ('^\\[trade\\]start trading mode$', '[交易] 交易模式已启动'),
    ('^cfquant lite extreme bridge module loaded$', 'cfquant 极致模式桥接模块已加载'),
    ('^cfquant lite extreme entry version:(?P<version>.+)$', 'cfquant 极致模式入口版本：{version}'),
    ('^cfquant lite bridge id:(?P<bridge_id>[^ ]+) pipe:(?P<pipe>[^ ]+) normal_channel:(?P<normal>[^ ]+) trade_channel:(?P<trade>[^ ]+) callback_channel:(?P<callback>.+)$', 'cfquant 极致模式 桥接ID={bridge_id} pipe={pipe} 普通通道={normal} 交易通道={trade} 回调通道={callback}'),
    ('^cfquant lite trade loop in thread:(?P<thread>[^ ]+) sleep_seconds:(?P<sleep>.+)$', 'cfquant 极致模式 交易循环后台线程={thread} 轮询间隔={sleep}秒'),
    ('^cfquant lite extreme trade loop started in worker thread$', 'cfquant 极致模式交易循环已在后台线程启动'),
    ('^cfquant lite extreme trade loop entering current QMT thread$', 'cfquant 极致模式交易循环进入当前 QMT 线程'),
    ('^cfquant lite extreme trade loop error:(?P<error>.+)$', 'cfquant 极致模式交易循环异常：{error}'),
    ('^cfquant lite extreme trade dispatch error source=(?P<source>[^ ]+) error=(?P<error>.+)$', 'cfquant 极致模式交易请求派发异常 来源={source} 错误={error}'),
    ('^cfquant lite extreme trade timer scheduled key:(?P<key>[^ ]+) interval_ms:(?P<interval>.+)$', 'cfquant 极致模式交易定时器已注册 key={key} 间隔={interval}ms'),
    ('^cfquant lite extreme trade timer schedule failed:(?P<error>.+)$', 'cfquant 极致模式交易定时器注册失败：{error}'),
    ('^cfquant lite normal context ready version:(?P<version>.+)$', 'cfquant 极致模式普通桥 ContextInfo 已就绪 入口版本={version}'),
    ('^cfquant lite extreme trade context ready version:(?P<version>.+)$', 'cfquant 极致模式交易桥 ContextInfo 已就绪 入口版本={version}'),
    ('^cfquant lite extreme trade timer cancel failed:(?P<error>.+)$', 'cfquant 极致模式交易定时器取消失败：{error}'),
    ('^cfquant lite extreme trade bridge stopped$', 'cfquant 极致模式交易桥已停止'),
    ('^cfquant lite normal bridge stopped$', 'cfquant 极致模式普通桥已停止'),
    ('^cfquant lite extreme callback publish failed event=(?P<event>[^ ]+) error=(?P<error>.+)$', 'cfquant 极致模式回调事件发布失败 event={event} 错误={error}'),
    ('^cfquant lite runtime version report sent reason=(?P<reason>[^ ]+) version=(?P<version>[^ ]+) entry_version=(?P<entry>.+)$', 'cfquant 极致模式运行版本已上报 reason={reason} core={version} entry={entry}'),
    ('^cfquant lite runtime version report pending reason=(?P<reason>.+)$', 'cfquant 极致模式运行版本等待管道连接后上报 reason={reason}'),
    ('^cfquant lite runtime version report failed:(?P<error>.+)$', 'cfquant 极致模式运行版本上报失败：{error}'),
    ('^cfquant lite runtime config not found$', 'cfquant 极致模式运行配置未找到，将使用默认配置'),
    ('^cfquant lite runtime config loaded path=(?P<path>[^ ]+) bridge_id=(?P<bridge_id>[^ ]+) pipe=(?P<pipe>.+)$', 'cfquant 极致模式运行配置已加载 path={path} bridge_id={bridge_id} pipe={pipe}'),
    ('^cfquant lite runtime config read failed path=(?P<path>[^ ]+) error=(?P<error>.+)$', 'cfquant 极致模式运行配置读取失败 path={path} 错误={error}'),
    ('^cfquant lite entry executing from (?P<entry>.+) cwd (?P<cwd>.+)$', 'cfquant 极致模式入口执行路径={entry} 当前目录={cwd}'),
    ('^pipe connected pipe=(?P<pipe>[^ ]+) request_channel=(?P<channel>[^ ]+) bridge_id=(?P<bridge_id>.+)$', '命名管道已连接 pipe={pipe} 请求通道={channel} 桥接ID={bridge_id}'),
    ('^pipe connect/read failed: (?P<error>.+)$', '命名管道连接或读取中断：{error}'),
    ('^pipe push failed: (?P<error>.+)$', '命名管道推送失败：{error}'),
    (r"^tx trade bridge reload failed:(?P<error>.+)$", "交易桥模块重载失败：{error}"),
    (r"^normal bridge reload failed:(?P<error>.+)$", "普通桥模块重载失败：{error}"),
    (r"^QMT log output enabled=(?P<enabled>.+)$", "QMT 日志输出已切换 enabled={enabled}"),
    (r"^pipe transport reload failed:(?P<error>.+)$", "Pipe 传输模块重载失败：{error}"),
    (r"^pipe bridge reload failed:(?P<error>.+)$", "Pipe 桥接模块重载失败：{error}"),
    (r"^cfquant normal bridge module loaded$", "cfquant 普通桥模块已加载"),
    (r"^cfquant entry version:(?P<version>.+)$", "cfquant 入口版本：{version}"),
    (
        r"^cfquant bridge id:(?P<bridge_id>[^ ]+) normal_channel:(?P<normal>[^ ]+) callback_channel:(?P<callback>.+)$",
        "cfquant 桥接ID={bridge_id} 普通通道={normal} 回调通道={callback}",
    ),
    (
        r"^cfquant normal bridge pump max_count:(?P<count>[^ ]+) max_ms:(?P<ms>.+)$",
        "cfquant 普通桥泵处理上限 条数={count} 耗时={ms}ms",
    ),
    (
        r"^cfquant normal bridge timer scheduled key:(?P<key>[^ ]+) interval_ms:(?P<interval>.+)$",
        "cfquant 普通桥定时器已注册 key={key} 间隔={interval}ms",
    ),
    (
        r"^cfquant normal bridge timer schedule failed:(?P<error>.+)$",
        "cfquant 普通桥定时器注册失败：{error}",
    ),
    (
        r"^cfquant normal bridge context ready version:(?P<version>.+)$",
        "cfquant 普通桥 ContextInfo 已就绪 版本={version}",
    ),
    (
        r"^cfquant normal bridge timer cancel failed:(?P<error>.+)$",
        "cfquant 普通桥定时器取消失败：{error}",
    ),
    (r"^cfquant normal bridge stopped$", "cfquant 普通桥已停止"),
    (
        r"^cfquant callback publish failed event=(?P<event>[^ ]+) error=(?P<error>.+)$",
        "cfquant 回调事件发布失败 event={event} 错误={error}",
    ),
    (r"^cfquant lowlat trade bridge module loaded$", "cfquant 极速交易桥模块已加载"),
    (r"^cfquant lowlat entry version:(?P<version>.+)$", "cfquant 极速交易入口版本：{version}"),
    (
        r"^cfquant bridge id:(?P<bridge_id>[^ ]+) trade_channel:(?P<trade>.+)$",
        "cfquant 桥接ID={bridge_id} 交易通道={trade}",
    ),
    (
        r"^cfquant lowlat trade context ready version:(?P<version>.+)$",
        "cfquant 极速交易桥 ContextInfo 已就绪 版本={version}",
    ),
    (r"^cfquant lowlat trade bridge stopped$", "cfquant 极速交易桥已停止"),
    (r"^cfquant ctypes all-in-one lowlat bridge module loaded$", "cfquant ctypes 单文件低延迟桥模块已加载"),
    (r"^cfquant ctypes all-in-one lowlat entry version:(?P<version>.+)$", "cfquant ctypes 单文件低延迟入口版本：{version}"),
    (
        r"^cfquant ctypes bridge id:(?P<bridge_id>[^ ]+) pipe:(?P<pipe>[^ ]+) normal_channel:(?P<normal>[^ ]+) trade_channel:(?P<trade>[^ ]+) callback_channel:(?P<callback>.+)$",
        "cfquant ctypes 桥接ID={bridge_id} pipe={pipe} 普通通道={normal} 交易通道={trade} 回调通道={callback}",
    ),
    (
        r"^cfquant ctypes trade loop in thread:(?P<thread>[^ ]+) sleep_seconds:(?P<sleep>.+)$",
        "cfquant ctypes 交易循环后台线程={thread} 轮询间隔={sleep}秒",
    ),
    (
        r"^cfquant ctypes lowlat trade loop error:(?P<error>.+)$",
        "cfquant ctypes 低延迟交易循环异常：{error}",
    ),
    (r"^cfquant ctypes lowlat trade loop started in worker thread$", "cfquant ctypes 低延迟交易循环已在后台线程启动"),
    (r"^cfquant ctypes lowlat trade loop entering current QMT thread$", "cfquant ctypes 低延迟交易循环进入当前 QMT 线程"),
    (
        r"^cfquant ctypes lowlat trade dispatch error source=(?P<source>[^ ]+) error=(?P<error>.+)$",
        "cfquant ctypes 低延迟交易请求派发异常 来源={source} 错误={error}",
    ),
    (
        r"^cfquant ctypes lowlat trade timer scheduled key:(?P<key>[^ ]+) interval_ms:(?P<interval>.+)$",
        "cfquant ctypes 低延迟交易定时器已注册 key={key} 间隔={interval}ms",
    ),
    (
        r"^cfquant ctypes lowlat trade timer schedule failed:(?P<error>.+)$",
        "cfquant ctypes 低延迟交易定时器注册失败：{error}",
    ),
    (
        r"^cfquant ctypes lowlat trade timer cancel failed:(?P<error>.+)$",
        "cfquant ctypes 低延迟交易定时器取消失败：{error}",
    ),
    (
        r"^cfquant ctypes normal context ready version:(?P<version>.+)$",
        "cfquant ctypes 普通桥 ContextInfo 已就绪 版本={version}",
    ),
    (
        r"^cfquant ctypes lowlat trade context ready version:(?P<version>.+)$",
        "cfquant ctypes 低延迟交易桥 ContextInfo 已就绪 版本={version}",
    ),
    (r"^cfquant ctypes lowlat trade bridge stopped$", "cfquant ctypes 低延迟交易桥已停止"),
    (r"^cfquant ctypes normal bridge stopped$", "cfquant ctypes 普通桥已停止"),
    (
        r"^cfquant ctypes lowlat callback publish failed event=(?P<event>[^ ]+) error=(?P<error>.+)$",
        "cfquant ctypes 回调事件发布失败 event={event} 错误={error}",
    ),
    (
        r"^stage=request_dequeued raw=(?P<raw>.+)$",
        "阶段=请求出队 raw={raw}",
    ),
    (
        r"^stage=parse_invalid parse_ms=(?P<parse_ms>[^ ]+) raw=(?P<raw>.+)$",
        "阶段=解析失败 解析耗时={parse_ms}ms raw={raw}",
    ),
    (
        r"^stage=request_enqueued_qmt_thread action=(?P<action>[^ ]+) id=(?P<id>.+)$",
        "阶段=请求转入QMT线程 action={action} id={id}",
    ),
    (
        r"^stage=request_received action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) parse_ms=(?P<parse_ms>[^ ]+) params=(?P<params>.+)$",
        "阶段=收到请求 action={action} id={id} 解析耗时={parse_ms}ms 参数={params}",
    ),
    (
        r"^stage=response_ready action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) dispatch_ms=(?P<dispatch_ms>[^ ]+) result=(?P<result>.+)$",
        "阶段=响应已生成 action={action} id={id} 处理耗时={dispatch_ms}ms 结果={result}",
    ),
    (
        r"^stage=response_sent action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) client_id=(?P<client_id>[^ ]+) total_ms=(?P<ms>.+)$",
        "阶段=响应已发送 action={action} id={id} 客户端={client_id} 总耗时={ms}ms",
    ),
    (r"^tx trade bridge context ready$", "交易桥 ContextInfo 已就绪"),
    (r"^tx trade bridge stopped$", "交易桥已停止"),
    (
        r"^tx trade bridge started TCP=(?P<endpoint>[^ ]+) request_channel=(?P<channel>.+)$",
        "交易桥已启动 TCP={endpoint} 请求通道={channel}",
    ),
    (
        r"^tx trade response_ready action=(?P<action>[^ ]+) id=(?P<id>.+)$",
        "交易请求已生成响应 action={action} id={id}",
    ),
    (
        r"^tx trade request_error action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) error=(?P<error>.+)$",
        "交易请求处理失败 action={action} id={id} 错误={error}",
    ),
    (
        r"^tx trade response_sent action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) client_id=(?P<client_id>[^ ]+) total_ms=(?P<ms>.+)$",
        "交易响应已发送 action={action} id={id} 客户端={client_id} 总耗时={ms}ms",
    ),
    (
        r"^query_trade_detail start account=(?P<account>[^ ]+) account_type=(?P<account_type>[^ ]+) detail_type=(?P<detail_type>.+)$",
        "交易明细查询开始 账号={account} 账号类型={account_type} 明细类型={detail_type}",
    ),
    (
        r"^query_trade_detail call failed account=(?P<account>[^ ]+) detail_type=(?P<detail_type>[^ ]+) error=(?P<error>.+)$",
        "交易明细查询调用失败 账号={account} 明细类型={detail_type} 错误={error}",
    ),
    (
        r"^query_trade_detail format failed detail_type=(?P<detail_type>[^ ]+) index=(?P<index>[^ ]+) type=(?P<type>[^ ]+) error=(?P<error>.+)$",
        "交易明细格式化失败 明细类型={detail_type} 序号={index} 数据类型={type} 错误={error}",
    ),
    (
        r"^query_trade_detail done detail_type=(?P<detail_type>[^ ]+) count=(?P<count>.+)$",
        "交易明细查询完成 明细类型={detail_type} 数量={count}",
    ),
    (
        r"^trade detail getattr failed type=(?P<type>[^ ]+) field=(?P<field>[^ ]+) error=(?P<error>.+)$",
        "交易明细读取属性失败 数据类型={type} 字段={field} 错误={error}",
    ),
    (
        r"^trade detail get failed type=(?P<type>[^ ]+) field=(?P<field>[^ ]+) error=(?P<error>.+)$",
        "交易明细 get 读取失败 数据类型={type} 字段={field} 错误={error}",
    ),
    (
        r"^qmt userdata log cleanup log_dir=(?P<dir>.+) retention_days=(?P<days>[^ ]+) deleted=(?P<deleted>[^ ]+) failed=(?P<failed>[^ ]+) dry_run=(?P<dry_run>.+)$",
        "QMT userdata 日志清理完成 目录={dir} 保留天数={days} 删除={deleted} 失败={failed} dry_run={dry_run}",
    ),
    (
        r"^account subscribed account=(?P<account>[^ ]+) client_id=(?P<client_id>.+)$",
        "账号回调已订阅 账号={account} 客户端={client_id}",
    ),
    (
        r"^account unsubscribed account=(?P<account>[^ ]+) client_id=(?P<client_id>.+)$",
        "账号回调已取消订阅 账号={account} 客户端={client_id}",
    ),
    (
        r"^normal bridge started TCP=(?P<endpoint>[^ ]+) request_channel=(?P<channel>.+)$",
        "普通桥已启动 TCP={endpoint} 请求通道={channel}",
    ),
    (r"^normal bridge worker is released by quote/timer/handlebar callbacks$", "普通桥 worker 由行情/定时器/handlebar 回调唤醒"),
    (r"^normal bridge context ready$", "普通桥 ContextInfo 已就绪"),
    (r"^normal bridge worker thread started in init context$", "普通桥 worker 线程已在 init context 中启动"),
    (
        r"^normal bridge recv error: (?P<error>.+)$",
        "普通桥接收请求异常：{error}",
    ),
    (
        r"^normal bridge request queued action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) queue_size=(?P<size>[^ ]+) coalesced=(?P<coalesced>.+)$",
        "普通桥请求已入队 action={action} id={id} 队列长度={size} 合并查询={coalesced}",
    ),
    (
        r"^normal bridge request queued action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) queue_size=(?P<size>.+)$",
        "普通桥请求已入队 action={action} id={id} 队列长度={size}",
    ),
    (
        r"^normal bridge request coalesced action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) waiters=(?P<waiters>.+)$",
        "普通桥请求已合并 action={action} id={id} 等待方={waiters}",
    ),
    (
        r"^normal bridge quote subscribed id=(?P<id>[^ ]+) kind=(?P<kind>.+)$",
        "行情订阅已建立 id={id} 类型={kind}",
    ),
    (
        r"^normal bridge whole quote publish enabled id=(?P<id>[^ ]+) internal_id=(?P<internal>.+)$",
        "全推行情发布已开启 id={id} 内部订阅={internal}",
    ),
    (
        r"^normal bridge quote unsubscribed id=(?P<id>.+)$",
        "行情订阅已取消 id={id}",
    ),
    (
        r"^normal bridge worker error source=(?P<source>[^ ]+) error=(?P<error>.+)$",
        "普通桥 worker 异常 来源={source} 错误={error}",
    ),
    (
        r"^normal bridge worker response source=(?P<source>[^ ]+) action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) total_ms=(?P<ms>.+)$",
        "普通桥响应完成 来源={source} action={action} id={id} 总耗时={ms}ms",
    ),
    (
        r"^normal bridge worker coalesced_response source=(?P<source>[^ ]+) action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) waiters=(?P<waiters>[^ ]+) total_ms=(?P<ms>.+)$",
        "普通桥合并响应完成 来源={source} action={action} id={id} 等待方={waiters} 总耗时={ms}ms",
    ),
    (
        r"^normal bridge worker coalesced_error source=(?P<source>[^ ]+) action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) waiters=(?P<waiters>[^ ]+) error=(?P<error>.+)$",
        "普通桥合并请求处理失败 来源={source} action={action} id={id} 等待方={waiters} 错误={error}",
    ),
    (
        r"^normal bridge worker request_error source=(?P<source>[^ ]+) action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) error=(?P<error>.+)$",
        "普通桥请求处理失败 来源={source} action={action} id={id} 错误={error}",
    ),
    (
        r"^normal bridge internal whole quote subscribed id=(?P<id>.+)$",
        "普通桥内部全推行情订阅成功 id={id}",
    ),
    (
        r"^normal bridge internal whole quote subscribe failed: (?P<error>.+)$",
        "普通桥内部全推行情订阅失败：{error}",
    ),
    (
        r"^normal bridge timer scheduled key=(?P<key>.+)$",
        "普通桥定时器已注册 key={key}",
    ),
    (
        r"^normal bridge timer schedule failed: (?P<error>.+)$",
        "普通桥定时器注册失败：{error}",
    ),
    (
        r"^normal bridge send_error action=(?P<action>[^ ]+) id=(?P<id>[^ ]+) client_id=(?P<client_id>[^ ]+) error=(?P<error>.+)$",
        "普通桥错误响应已发送 action={action} id={id} 客户端={client_id} 错误={error}",
    ),
    (
        r"^normal bridge callback event sent event=(?P<event>[^ ]+) account=(?P<account>.+)$",
        "普通桥交易回调事件已发送 event={event} 账号={account}",
    ),
    (
        r"^pipe normal bridge started pipe=(?P<pipe>[^ ]+) request_channel=(?P<channel>.+)$",
        "Pipe 普通桥已启动 pipe={pipe} 请求通道={channel}",
    ),
    (r"^pipe normal bridge stopped$", "Pipe 普通桥已停止"),
    (
        r"^pipe trade bridge started pipe=(?P<pipe>[^ ]+) request_channel=(?P<channel>.+)$",
        "Pipe 交易桥已启动 pipe={pipe} 请求通道={channel}",
    ),
    (r"^pipe trade bridge stopped$", "Pipe 交易桥已停止"),
    (
        r"^pipe connected pipe=(?P<pipe>[^ ]+) request_channel=(?P<channel>[^ ]+) bridge_id=(?P<bridge_id>.+)$",
        "Pipe 已连接 pipe={pipe} 请求通道={channel} 桥接ID={bridge_id}",
    ),
    (
        r"^pipe connect/read failed: (?P<error>.+)$",
        "Pipe 连接或读取失败：{error}",
    ),
    (
        r"^pipe push failed: (?P<error>.+)$",
        "Pipe 推送失败：{error}",
    ),
]


def normalize_log_language(value=None):
    value = str(value or "").strip().lower()
    if value in ("en", "english"):
        return "en"
    return "zh"


def normalize_log_enabled(value=None):
    if isinstance(value, bool):
        return value
    if value is None:
        return True
    text = str(value).strip().lower()
    if text in ("0", "false", "no", "off", "disable", "disabled", "closed", "close"):
        return False
    return True


def get_log_language():
    with _LANG_LOCK:
        if _LOG_LANGUAGE:
            return _LOG_LANGUAGE
    return normalize_log_language(os.environ.get("CFQUANT_QMT_LOG_LANGUAGE") or os.environ.get("CFQUANT_LOG_LANGUAGE") or os.environ.get("CFQUANT_LOG_LANG") or "zh")


def set_log_language(value):
    global _LOG_LANGUAGE
    lang = normalize_log_language(value)
    with _LANG_LOCK:
        _LOG_LANGUAGE = lang
    return lang


def get_log_enabled():
    with _LANG_LOCK:
        if _LOG_ENABLED is not None:
            return bool(_LOG_ENABLED)
    return normalize_log_enabled(os.environ.get("CFQUANT_QMT_LOG_ENABLED") or os.environ.get("CFQUANT_LOG_ENABLED") or "1")


def set_log_enabled(value):
    global _LOG_ENABLED
    enabled = normalize_log_enabled(value)
    with _LANG_LOCK:
        _LOG_ENABLED = enabled
    return enabled


def translate_log(message, language=None):
    text = str(message)
    if normalize_log_language(language or get_log_language()) == "en":
        return text
    for pattern, template in _TRANSLATIONS:
        match = re.match(pattern, text)
        if not match:
            continue
        try:
            return template.format(**match.groupdict())
        except Exception:
            return text
    return text


PROTOCOL_VERSION = 1
MESSAGE_PREFIX = "cfquant:"
_pd = None
_pd_loaded = False


def now_ms():
    return int(time.time() * 1000)


def new_id(prefix="req"):
    return "%s_%s_%s" % (prefix, now_ms(), uuid.uuid4().hex[:12])


def normalize_json_value(value, path="message", _active=None):
    """Normalize numeric scalars without guessing the meaning of arbitrary objects."""
    if value is None:
        return None
    if isinstance(value, bool):
        return bool(value)
    if isinstance(value, str):
        return str(value)
    if isinstance(value, int):
        return int(value)
    if isinstance(value, float):
        value = float(value)
        if not math.isfinite(value):
            raise ValueError("%s: NaN and infinity are not valid JSON numbers" % path)
        return value
    value_type = type(value)
    if value_type.__module__.split(".", 1)[0] == "numpy" and getattr(value, "ndim", None) == 0:
        kind = getattr(getattr(value, "dtype", None), "kind", None)
        convert = {"b": bool, "i": int, "u": int, "f": float, "U": str}.get(kind)
        if convert is not None:
            return normalize_json_value(convert(value), path)
    if not isinstance(value, (dict, list, tuple)):
        raise TypeError(
            "%s: unsupported JSON type %s.%s; select a scalar with .at/.iat/.item(), "
            "or explicitly convert a collection to a list/dict for collection-valued parameters"
            % (path, value_type.__module__, value_type.__name__)
        )
    active = set() if _active is None else _active
    identity = id(value)
    if identity in active:
        raise ValueError("%s: circular reference is not valid JSON data" % path)
    active.add(identity)
    try:
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                normalized_key = normalize_json_value(key, "%s.<key>" % path, active)
                if normalized_key is not None and not isinstance(normalized_key, (str, int, float, bool)):
                    raise TypeError("%s: JSON object keys must be strings or scalar numbers" % path)
                item_path = "%s.%s" % (path, normalized_key) if isinstance(normalized_key, str) else "%s[%r]" % (path, normalized_key)
                result[normalized_key] = normalize_json_value(item, item_path, active)
            return result
        return [normalize_json_value(item, "%s[%s]" % (path, index), active) for index, item in enumerate(value)]
    finally:
        active.remove(identity)


def dataframe_numeric_rows(value):
    """Bulk rows for plain numeric frames; None keeps pandas' other semantics."""
    columns = getattr(value, "columns", None)
    dtypes = getattr(value, "dtypes", None)
    if columns is None or not len(columns) or dtypes is None or not getattr(columns, "is_unique", False):
        return None
    # Nullable, object and date-like columns need pandas' scalar boxing rules.
    # Restrict this fast path so callers keep their existing null/date behavior.
    for dtype in dtypes:
        if (type(dtype).__module__.split(".", 1)[0] != "numpy"
                or dtype.kind not in ("b", "i", "u", "f") or dtype.itemsize > 8):
            return None
    # Combining mixed numeric blocks before this cast can round large IDs.
    return value.astype(object, copy=False).values.tolist()


def encode_response_result(result):
    """Freeze one response body for reuse; include all serialization work."""
    started = time.perf_counter()
    encoded = encode_value(result)
    converted = time.perf_counter()
    normalized = normalize_json_value(encoded, "result")
    normalized_at = time.perf_counter()
    body = json.dumps(normalized, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    finished = time.perf_counter()
    return body, {"encode_value_ms": round((converted - started) * 1000, 3),
                  "normalize_ms": round((normalized_at - converted) * 1000, 3),
                  "json_encode_ms": round((finished - normalized_at) * 1000, 3),
                  "encode_ms": round((finished - started) * 1000, 3)}


def is_readonly_request(action):
    # Only known query families. Downloads, subscriptions and all writes retain
    # their existing execution semantics, including on an ambiguous timeout.
    return (str(action).startswith(("xtdata.get_", "xttrader.query_"))
            or action in ("cfquant.ping", "cfquant.status", "cfquant.query_info",
                          "cfquant.account_subscription_status"))


def request_expired(msg, now=None):
    if not is_readonly_request(msg.get("action")):
        return False
    received = msg.get("_received_monotonic")
    timeout = msg.get("timeout")
    if received is None or timeout is None:
        return False
    return (time.perf_counter() if now is None else now) - received >= max(0.0, float(timeout))


class OrderedSender(object):
    """One FIFO writer per connection; overflow/failure closes that connection.

    Capacity includes the in-flight frame. Accepted frames are never coalesced,
    silently evicted, or replayed on a different connection.
    """
    def __init__(self, send, on_error, max_items=65536, max_bytes=256 * 1024 * 1024):
        self.send = send
        self.on_error = on_error
        self.max_items = max(1, int(max_items))
        self.max_bytes = max(1, int(max_bytes))
        self._condition = threading.Condition()
        self._queue = deque()
        self._bytes = 0
        self._inflight = None
        self._closed = False
        self._thread = None
        self._sent = 0
        self._last_queue_ms = 0.0
        self._last_send_ms = 0.0
        self._error = ""
        self._peak_frames = 0
        self._peak_bytes = 0
        self._rejected_frames = 0
        self._discarded_frames = 0

    def submit(self, payload, size=None):
        size = len(payload) if size is None else int(size)
        error = None
        with self._condition:
            if self._closed:
                raise RuntimeError("sender is closed: %s" % self._error)
            count = len(self._queue) + (self._inflight is not None)
            if count >= self.max_items or self._bytes + size > self.max_bytes:
                self._rejected_frames += 1
                oldest = (self._inflight or self._queue[0]) if count else None
                age_ms = (time.monotonic() - oldest[2]) * 1000 if oldest else 0
                limit = "frames" if count >= self.max_items else "bytes"
                error = BufferError(
                    "send backlog exceeded limits (%s frames, %s bytes); "
                    "limit=%s max_frames=%s max_bytes=%s next_bytes=%s oldest_age_ms=%.1f"
                    % (count, self._bytes, limit, self.max_items, self.max_bytes, size, age_ms))
            else:
                self._queue.append((payload, size, time.monotonic()))
                self._bytes += size
                self._peak_frames = max(self._peak_frames, count + 1)
                self._peak_bytes = max(self._peak_bytes, self._bytes)
                if self._thread is None:
                    self._thread = threading.Thread(target=self._run, name="cfquant-ordered-send")
                    self._thread.daemon = True
                    self._thread.start()
                self._condition.notify()
        if error is not None:
            self._fail(error)
            raise error

    def close(self):
        with self._condition:
            self._closed = True
            self._discarded_frames += len(self._queue)
            self._queue.clear()
            self._bytes = self._inflight[1] if self._inflight is not None else 0
            self._condition.notify_all()

    def _fail(self, error):
        with self._condition:
            if self._closed:
                return
            self._error = str(error)
            self.close()
        self.on_error(error)

    def _run(self):
        while True:
            with self._condition:
                while not self._closed and not self._queue:
                    self._condition.wait()
                if self._closed:
                    return
                item = self._queue.popleft()
                self._inflight = item
            started = time.monotonic()
            try:
                self.send(item[0])
            except Exception as error:
                self._fail(error)
                return
            finally:
                with self._condition:
                    self._last_queue_ms = (started - item[2]) * 1000
                    self._last_send_ms = (time.monotonic() - started) * 1000
                    self._bytes -= item[1]
                    self._inflight = None
            with self._condition:
                self._sent += 1

    def status(self):
        with self._condition:
            oldest = self._inflight or (self._queue[0] if self._queue else None)
            return {"queued_frames": len(self._queue), "buffered_bytes": self._bytes,
                    "buffered_frames": len(self._queue) + (self._inflight is not None),
                    "max_frames": self.max_items, "max_bytes": self.max_bytes,
                    "peak_buffered_frames": self._peak_frames, "peak_buffered_bytes": self._peak_bytes,
                    "rejected_frames": self._rejected_frames, "discarded_frames": self._discarded_frames,
                    "sending": self._inflight is not None, "sent_frames": self._sent,
                    "oldest_age_ms": round((time.monotonic() - oldest[2]) * 1000, 3) if oldest else 0,
                    "last_queue_ms": round(self._last_queue_ms, 3),
                    "last_send_ms": round(self._last_send_ms, 3), "error": self._error}


def transport_frame_limit(env_name, value=None):
    """Bound small-message bursts without removing the byte/age budgets."""
    raw = os.environ.get(env_name, "65536") if value is None else value
    try:
        limit = int(str(raw))
        if limit > 0:
            return limit
    except (TypeError, ValueError):
        pass
    raise ValueError("%s must be a positive integer (got %r)" % (env_name, raw))


def dumps_message(payload):
    data = dict(payload)
    data.setdefault("protocol", "cfquant")
    data.setdefault("version", PROTOCOL_VERSION)
    data.setdefault("ts", now_ms())
    return MESSAGE_PREFIX + json.dumps(normalize_json_value(data), ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def loads_message(raw):
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    if not isinstance(raw, str):
        return None
    if not raw.startswith(MESSAGE_PREFIX) and "|" in raw:
        _, raw = raw.split("|", 1)
    if not raw.startswith(MESSAGE_PREFIX):
        return None
    try:
        data = json.loads(raw[len(MESSAGE_PREFIX):])
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("protocol") != "cfquant":
        return None
    return data


def pack_request(action, params=None, reply_channel=None, client_id=None, request_id=None, timeout=None):
    payload = {
        "type": "request",
        "id": request_id or new_id("req"),
        "action": action,
        "params": {} if params is None else params,
        "reply_channel": reply_channel,
        "client_id": client_id,
    }
    if timeout is not None:
        payload["timeout"] = float(timeout)
    return dumps_message(payload)


def pack_response(request_id, ok=True, result=None, error=None, meta=None, encoded_result=None):
    body, encoding_timing = encode_response_result(result) if encoded_result is None else encoded_result
    meta = dict(meta or {})
    timing = meta.get("timing")
    if isinstance(timing, dict) and "center" not in timing and isinstance(timing.get("qmt"), dict):
        timing = dict(timing, qmt=dict(timing["qmt"], encoded_at=time.time(), **encoding_timing))
        meta["timing"] = timing
    header = dumps_message({
        "type": "response",
        "id": request_id,
        "ok": bool(ok),
        "error": encode_error(error),
        "meta": meta,
    })
    return header[:-1] + ',"result":' + body + '}'


def pack_event(event, data=None, client_id=None, subscription_id=None, meta=None):
    return dumps_message({
        "type": "event",
        "event": event,
        "client_id": client_id,
        "subscription_id": subscription_id,
        "data": encode_value(data),
        "meta": meta or {},
    })


def encode_error(error):
    if error is None:
        return None
    if isinstance(error, dict):
        result = dict(error)
    else:
        details = getattr(error, "error_details", None)
        result = dict(details) if isinstance(details, dict) else {}
        result.setdefault("type", type(error).__name__)
        result["message"] = str(error)
    if "message" in result:
        result["message"] = versioned_message(result["message"])
    result.setdefault("cfquant_version", CFQUANT_VERSION)
    return result


def encode_value(value):
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if type(value).__module__.startswith("pandas.") and type(value).__name__ in ("NAType", "NaTType"):
        return None
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    if isinstance(value, bytes):
        return {
            "__cf_type__": "bytes",
            "data": base64.b64encode(value).decode("ascii"),
        }
    if isinstance(value, dict):
        return {str(k): encode_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [encode_value(v) for v in value]
    if type(value).__module__.split(".", 1)[0] == "numpy":
        if type(value).__name__ == "ndarray":
            return _encode_ndarray(value)
        item = getattr(value, "item", None)
        return encode_value(item() if callable(item) else value.tolist())
    if _looks_like_dataframe(value):
        return _encode_dataframe(value)
    if _looks_like_series(value):
        return _encode_series(value)
    pd = _get_pandas()
    if pd is not None and isinstance(value, pd.DataFrame):
        return _encode_dataframe(value)
    if pd is not None and isinstance(value, pd.Series):
        return _encode_series(value)
    if hasattr(value, "__dict__"):
        return {
            "__cf_type__": "object",
            "class": type(value).__name__,
            "attrs": encode_value(vars(value)),
        }
    return str(value)


def _get_pandas():
    return None

def _looks_like_dataframe(value):
    return (
        hasattr(value, "columns")
        and hasattr(value, "index")
        and hasattr(value, "values")
        and hasattr(value, "to_dict")
    )


def _looks_like_series(value):
    return (
        hasattr(value, "index")
        and hasattr(value, "values")
        and hasattr(value, "name")
        and not hasattr(value, "columns")
    )


def _clean_cell(value):
    if value is None:
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return encode_value(value)


def _encode_dataframe(value):
    try:
        # itertuples builds a Series per column, which is expensive for QMT's
        # stock-by-date history frames. Cast BEFORE combining the blocks: using
        # values directly can round int64/uint64 IDs in mixed float/int frames.
        # astype also works with QMT's pandas 0.22 (which has no to_numpy).
        raw_rows = value.astype(object, copy=False).values.tolist() if len(value.columns) else []
    except Exception:
        try:
            raw_rows = list(value.itertuples(index=False, name=None))
        except Exception:
            try:
                raw_rows = value.values.tolist()
            except Exception:
                raw_rows = []
    rows = []
    for row in raw_rows:
        rows.append([_clean_cell(v) for v in row])
    # Thousands of date columns usually share one dtype. Formatting its name
    # repeatedly can cost more than extracting the actual values.
    dtype_flags = {}
    object_columns = []
    for name, dtype in getattr(value, "dtypes", {}).items():
        is_object = dtype_flags.get(dtype)
        if is_object is None:
            dtype_name = str(dtype)
            is_object = dtype_name == "object" or dtype_name.startswith(("Int", "UInt"))
            dtype_flags[dtype] = is_object
        if is_object:
            object_columns.append(_encode_label(name))
    index_name = getattr(getattr(value, "index", None), "name", None)
    return {
        "__cf_type__": "dataframe",
        "columns": [_encode_label(c) for c in getattr(value, "columns", [])],
        "index": [_encode_label(i) for i in getattr(value, "index", [])],
        "data": rows,
        "index_name": _encode_label(index_name) if index_name is not None else None,
        "object_columns": object_columns,
    }


def _encode_label(value):
    if isinstance(value, tuple):
        return {
            "__cf_type__": "tuple",
            "data": [_encode_label(item) for item in value],
        }
    return encode_value(value)


def _encode_ndarray(value):
    dtype = getattr(value, "dtype", None)
    names = getattr(dtype, "names", None)
    payload = {
        "__cf_type__": "ndarray",
        "shape": list(getattr(value, "shape", ())),
        "data": encode_value(value.tolist()),
    }
    if names:
        payload["dtype_descr"] = encode_value(dtype.descr)
    elif dtype is not None:
        payload["dtype"] = str(dtype)
    return payload


def _encode_series(value):
    try:
        raw_values = value.values.tolist()
    except Exception:
        raw_values = []
    return {
        "__cf_type__": "series",
        "index": [_encode_label(i) for i in getattr(value, "index", [])],
        "data": [_clean_cell(v) for v in raw_values],
        "name": _encode_label(value.name) if getattr(value, "name", None) is not None else None,
    }


def decode_value(value):
    if isinstance(value, list):
        return [decode_value(v) for v in value]
    if not isinstance(value, dict):
        return value

    value_type = value.get("__cf_type__")
    if value_type == "bytes":
        return base64.b64decode(value.get("data", ""))
    if value_type == "tuple":
        return tuple(decode_value(item) for item in value.get("data", []))
    if value_type == "dataframe":
        import pandas as pd
        columns = [decode_value(item) for item in value.get("columns", [])]
        rows = [[decode_value(cell) for cell in row] for row in value.get("data", [])]
        object_columns = [decode_value(item) for item in value.get("object_columns", [])]
        if object_columns and columns:
            # Construct columns independently, preserving duplicate field labels too.
            df = pd.concat([pd.Series([row[i] for row in rows], dtype=object if name in object_columns else None)
                            for i, name in enumerate(columns)], axis=1)
            df.columns = columns
        else:
            df = pd.DataFrame(rows, columns=columns)
        index = [decode_value(item) for item in value.get("index", [])]
        if len(index) == len(df):
            df.index = index
        if value.get("index_name") is not None:
            df.index.name = decode_value(value.get("index_name"))
        return df
    if value_type == "series":
        import pandas as pd
        return pd.Series(
            [decode_value(v) for v in value.get("data", [])],
            index=[decode_value(item) for item in value.get("index", [])],
            name=decode_value(value.get("name")),
        )
    if value_type == "ndarray":
        import numpy as np
        data = decode_value(value.get("data"))
        dtype = None
        if value.get("dtype_descr"):
            dtype_descr = []
            for item in value.get("dtype_descr", []):
                parts = list(item)
                if len(parts) >= 3 and isinstance(parts[2], list):
                    parts[2] = tuple(parts[2])
                dtype_descr.append(tuple(parts))
            dtype = np.dtype(dtype_descr)
            # JSON turns each structured record tuple into a list. NumPy
            # treats that list as another array dimension unless restored.
            def record_tuples(items, dimensions):
                if dimensions == 0:
                    return tuple(items)
                return [record_tuples(item, dimensions - 1) for item in items]
            data = record_tuples(data, len(value.get("shape", [len(data)])))
        elif value.get("dtype"):
            try:
                dtype = np.dtype(value.get("dtype"))
            except Exception:
                dtype = None
        result = np.asarray(data, dtype=dtype)
        shape = value.get("shape")
        if shape is not None:
            try:
                result = result.reshape(tuple(shape))
            except Exception:
                pass
        return result
    if value_type == "object":
        return SimpleObject(**decode_value(value.get("attrs", {})))
    return {k: decode_value(v) for k, v in value.items()}


class SimpleObject(object):
    def __init__(self, **kwargs):
        self.__dict__.update(kwargs)

    def __repr__(self):
        return "%s(%s)" % (
            type(self).__name__,
            ", ".join("%s=%r" % item for item in sorted(self.__dict__.items())),
        )

LEGACY_NORMAL_REQUEST_CHANNEL = "cfquant.normal.request"
LEGACY_TRADE_REQUEST_CHANNEL = "cfquant.trade.request"
LEGACY_CALLBACK_EVENT_CHANNEL = "cfquant.callback.event"


def normalize_bridge_id(value=None):
    value = str(value or "").strip()
    if not value:
        return "default"
    value = re.sub(r"[^0-9A-Za-z_.-]+", "_", value)
    return value or "default"


def bridge_id_from_env(default="default"):
    return normalize_bridge_id(os.environ.get("CFQUANT_BRIDGE_ID") or default)


def bridge_env_prefix(bridge_id):
    safe = re.sub(r"[^0-9A-Za-z]+", "_", normalize_bridge_id(bridge_id)).upper()
    return "CFQUANT_BRIDGE_%s_" % safe


def channels_for_bridge(bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or bridge_id_from_env())
    prefix = bridge_env_prefix(bridge_id)
    if bridge_id == "default":
        default_normal = os.environ.get("CFQUANT_NORMAL_REQUEST_CHANNEL", LEGACY_NORMAL_REQUEST_CHANNEL)
        default_trade = os.environ.get("CFQUANT_TRADE_REQUEST_CHANNEL", LEGACY_TRADE_REQUEST_CHANNEL)
        default_callback = os.environ.get("CFQUANT_CALLBACK_EVENT_CHANNEL", LEGACY_CALLBACK_EVENT_CHANNEL)
    else:
        default_normal = "cfquant.%s.normal.request" % bridge_id
        default_trade = "cfquant.%s.trade.request" % bridge_id
        default_callback = "cfquant.%s.callback.event" % bridge_id
    return {
        "normal": os.environ.get(prefix + "NORMAL_REQUEST_CHANNEL", default_normal),
        "trade": os.environ.get(prefix + "TRADE_REQUEST_CHANNEL", default_trade),
        "callback": os.environ.get(prefix + "CALLBACK_EVENT_CHANNEL", default_callback),
    }


def bridge_name(bridge_id):
    bridge_id = normalize_bridge_id(bridge_id)
    prefix = bridge_env_prefix(bridge_id)
    return os.environ.get(prefix + "NAME", bridge_id)


def configured_bridge_ids():
    raw = os.environ.get("CFQUANT_BRIDGE_IDS")
    if raw:
        ids = [normalize_bridge_id(item) for item in raw.split(",") if item.strip()]
    else:
        ids = [bridge_id_from_env()]
    seen = set()
    result = []
    for bridge_id in ids:
        if bridge_id in seen:
            continue
        seen.add(bridge_id)
        result.append(bridge_id)
    return result or ["default"]


def configured_bridges():
    result = {}
    for bridge_id in configured_bridge_ids():
        result[bridge_id] = {
            "id": bridge_id,
            "name": bridge_name(bridge_id),
            "channels": channels_for_bridge(bridge_id),
        }
    return result

# BEGIN GENERATED ACCOUNT ROUTING
# -*- coding: utf-8 -*-


_ACCOUNT_ROUTE_LOCK = threading.RLock()
_ACCOUNT_ROUTE_SUBSCRIBERS = {}
_ACCOUNT_ROUTE_CLIENT_ACCOUNTS = {}


def _account_route_type(account_type):
    value = connect_account_type(account_type or "STOCK")
    mapping = {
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
    return mapping.get(value, value or "STOCK")


def _account_route_key(bridge_id, account_id, account_type=None):
    return (
        str(bridge_id or "default").strip(),
        _account_route_type(account_type),
        str(account_id or "").strip(),
    )


def account_route_subscribe(bridge_id, account_id, client_id, account_type=None):
    bridge_id, account_type, account_id = _account_route_key(bridge_id, account_id, account_type)
    client_id = str(client_id or "").strip()
    if not account_id or not client_id:
        return
    with _ACCOUNT_ROUTE_LOCK:
        _ACCOUNT_ROUTE_SUBSCRIBERS.setdefault((bridge_id, account_type, account_id), set()).add(client_id)
        _ACCOUNT_ROUTE_CLIENT_ACCOUNTS.setdefault((bridge_id, client_id), set()).add((account_type, account_id))


def account_route_unsubscribe(bridge_id, account_id=None, client_id=None, account_type=None):
    bridge_id = str(bridge_id or "default").strip()
    account_type = _account_route_type(account_type) if account_type not in (None, "") else ""
    account_id = str(account_id or "").strip()
    client_id = str(client_id or "").strip()
    with _ACCOUNT_ROUTE_LOCK:
        if account_id and client_id:
            if account_type:
                _account_route_remove_pair(bridge_id, account_id, client_id, account_type)
            else:
                for item_type in _account_route_types_for_account_locked(bridge_id, account_id):
                    _account_route_remove_pair(bridge_id, account_id, client_id, item_type)
            return
        if client_id:
            accounts = _ACCOUNT_ROUTE_CLIENT_ACCOUNTS.pop((bridge_id, client_id), set())
            for item in accounts:
                if isinstance(item, tuple):
                    item_type, item_account_id = item
                else:
                    item_type, item_account_id = "STOCK", item
                subscribers = _ACCOUNT_ROUTE_SUBSCRIBERS.get((bridge_id, item_type, item_account_id))
                if subscribers:
                    subscribers.discard(client_id)
                    if not subscribers:
                        _ACCOUNT_ROUTE_SUBSCRIBERS.pop((bridge_id, item_type, item_account_id), None)
            return
        if account_id:
            types = [account_type] if account_type else _account_route_types_for_account_locked(bridge_id, account_id)
            for item_type in types:
                subscribers = _ACCOUNT_ROUTE_SUBSCRIBERS.pop((bridge_id, item_type, account_id), set())
                for item in subscribers:
                    accounts = _ACCOUNT_ROUTE_CLIENT_ACCOUNTS.get((bridge_id, item))
                    if accounts:
                        accounts.discard((item_type, account_id))
                        accounts.discard(account_id)
                        if not accounts:
                            _ACCOUNT_ROUTE_CLIENT_ACCOUNTS.pop((bridge_id, item), None)


def account_route_client_ids(bridge_id, account_id, account_type=None):
    bridge_id, account_type, account_id = _account_route_key(bridge_id, account_id, account_type)
    if not account_id:
        return []
    with _ACCOUNT_ROUTE_LOCK:
        return sorted(_ACCOUNT_ROUTE_SUBSCRIBERS.get((bridge_id, account_type, account_id), set()))


def account_route_status(bridge_id):
    bridge_id = str(bridge_id or "default").strip()
    with _ACCOUNT_ROUTE_LOCK:
        return dict(
            ("%s:%s" % (account_type, account_id), len(account_route_client_ids))
            for (item_bridge_id, account_type, account_id), account_route_client_ids in _ACCOUNT_ROUTE_SUBSCRIBERS.items()
            if item_bridge_id == bridge_id
        )


def _account_route_types_for_account_locked(bridge_id, account_id):
    return [
        account_type
        for item_bridge_id, account_type, item_account_id in _ACCOUNT_ROUTE_SUBSCRIBERS.keys()
        if item_bridge_id == bridge_id and item_account_id == account_id
    ] or ["STOCK"]


def _account_route_remove_pair(bridge_id, account_id, client_id, account_type="STOCK"):
    account_type = _account_route_type(account_type)
    subscribers = _ACCOUNT_ROUTE_SUBSCRIBERS.get((bridge_id, account_type, account_id))
    if subscribers:
        subscribers.discard(client_id)
        if not subscribers:
            _ACCOUNT_ROUTE_SUBSCRIBERS.pop((bridge_id, account_type, account_id), None)
    accounts = _ACCOUNT_ROUTE_CLIENT_ACCOUNTS.get((bridge_id, client_id))
    if accounts:
        accounts.discard((account_type, account_id))
        accounts.discard(account_id)
        if not accounts:
            _ACCOUNT_ROUTE_CLIENT_ACCOUNTS.pop((bridge_id, client_id), None)
# END GENERATED ACCOUNT ROUTING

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


L2_PERIODS = (
    "l2quote", "l2quoteaux", "l2order", "l2transaction",
    "l2transactioncount", "l2orderqueue",
)


L2_GET_PERIODS = {
    "get_l2_quote": "l2quote",
    "get_l2_order": "l2order",
    "get_l2_transaction": "l2transaction",
}


L2_THOUSAND_SUBSCRIPTIONS = ("subscribe_l2thousand", "subscribe_l2thousand_queue")


KLINE_PERIODS = (
    "1m", "5m", "15m", "30m", "60m", "1h",
    "1d", "1w", "1mon", "1q", "1hy", "1y",
)


def market_data_legacy_shape(result, period, field_list=None, stock_list=None):
    """Restore xtdata.get_market_data's native result layout from get_market_data_ex."""
    if result is None or not isinstance(result, dict):
        return result

    if period in KLINE_PERIODS:
        import pandas as pd

        actual_stocks = list(result)
        stocks = [code for code in (stock_list or []) if code in result]
        stocks.extend(code for code in actual_stocks if code not in stocks)

        available_fields = []
        for code in actual_stocks:
            frame = result.get(code)
            for field in getattr(frame, "columns", []):
                if field not in available_fields:
                    available_fields.append(field)
        requested_fields = field_list or []
        fields = [field for field in requested_fields if field in available_fields]
        fields.extend(field for field in available_fields if field not in fields)

        converted = {}
        for field in fields:
            series = {}
            for code in stocks:
                frame = result.get(code)
                if frame is not None and field in getattr(frame, "columns", []):
                    series[code] = frame[field]
            converted[field] = pd.DataFrame(series).T.reindex(stocks)
        return converted

    import numpy as np

    converted = {}
    for code, value in result.items():
        if hasattr(value, "to_records"):
            value = np.asarray(value.to_records(index=False))
        converted[code] = value
    return converted


def quote_plain(value):
    if type(value).__module__.startswith("pandas.") and type(value).__name__ in ("NAType", "NaTType"):
        return None
    if isinstance(value, dict):
        return {key: quote_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [quote_plain(item) for item in value]
    if hasattr(value, "tolist"):
        return quote_plain(value.tolist())
    if hasattr(value, "item"):
        return quote_plain(value.item())
    return value


def quote_records(value):
    if hasattr(value, "columns") and hasattr(value, "to_dict"):
        rows = dataframe_numeric_rows(value)
        if rows is not None:
            columns = list(value.columns)
            return quote_plain([dict(zip(columns, row)) for row in rows])
        # Keep pandas' scalar boxing for nullable, date-like and object fields.
        return quote_plain(value.to_dict("records"))
    names = getattr(getattr(value, "dtype", None), "names", None)
    if names:
        return [{name: quote_plain(row[name]) for name in names} for row in value]
    if isinstance(value, dict):
        return [quote_plain(value)] if value else []
    if isinstance(value, (list, tuple)):
        if not all(isinstance(row, dict) for row in value):
            raise ValueError("QMT quote rows must be dictionaries")
        return quote_plain(value)
    if value is None:
        return []
    raise ValueError("unsupported QMT quote data type: %s" % type(value).__name__)


def quote_callback_data(data):
    if not isinstance(data, dict):
        raise ValueError("QMT quote callback must be a stock-code dictionary")
    return {code: quote_records(value) for code, value in data.items()}


def require_l2_callable(func, method):
    if not callable(func):
        raise NotImplementedError(
            "xtdata.%s requires the native QMT callable %s; "
            "ordinary Level2 quotes/order queues cannot substitute for this data product"
            % (method, method)
        )
    return func


def thousand_price(params):
    price = params.get("price")
    return tuple(price) if params.get("price_is_range") and price is not None else price


def l2_query(func, period, params):
    if not callable(func):
        raise NotImplementedError("Level2 %s requires QMT get_market_data_ex" % period)

    def bind(field_list=None, stock_code="", start_time="", end_time="", count=-1):
        return field_list or [], stock_code, start_time, end_time, count

    if "args" in params or "kwargs" in params:
        fields, code, start, end, count = bind(*(params.get("args") or []), **(params.get("kwargs") or {}))
    else:
        fields, code, start, end, count = bind(**{key: params[key] for key in
            ("field_list", "stock_code", "start_time", "end_time", "count") if key in params})
    if not isinstance(code, str) or not code:
        raise ValueError("stock_code is required for Level2 queries")
    # Exact period, no forward filling, and no fallback to Level1 data.
    result = func(fields, [code], period, start, end, count, "none", False)
    if result is None or (isinstance(result, dict) and not result):
        return None
    if not isinstance(result, dict):
        raise ValueError("QMT get_market_data_ex must return a stock-code dictionary")
    value = result.get(code)
    if value is None:
        return None
    rows = quote_records(value)
    columns = list(getattr(value, "columns", []))
    if not columns:
        columns = list(getattr(getattr(value, "dtype", None), "names", None) or [])
    if not columns:
        columns = list(dict.fromkeys(name for row in rows for name in row))
    if fields:
        missing = [field for field in fields if columns and field not in columns]
        if missing:
            raise ValueError("QMT Level2 data is missing requested fields: %s" % ", ".join(missing))
        columns = list(fields)
        rows = [{key: row[key] for key in columns if key in row} for row in rows]
    return {"columns": columns, "records": rows}


def _is_zero_time_value(value):
    if value is None or isinstance(value, bool):
        return True
    if isinstance(value, (int, float)):
        return value == 0
    text = str(value).strip()
    if not text:
        return True
    if re.fullmatch(r"[+-]?\d+(?:\.\d+)?", text):
        try:
            return float(text) == 0
        except (TypeError, ValueError):
            return False
    digits = re.sub(r"\D", "", text)
    return bool(digits) and not set(digits) - {"0"}


def market_data_result_needs_fallback(result):
    """Whether a native get_market_data result is unusable for xtdata callers.

    Some QMT builds expose get_market_data but return an empty frame (or a
    scalar latest value) for the xtdata signature.  In that case the extended
    API still contains the requested history and can be converted safely.
    """
    if result is None:
        return True
    if isinstance(result, dict):
        return not result or all(getattr(value, "empty", False) for value in result.values())
    if getattr(result, "empty", False):
        return True
    # xtdata.get_market_data is expected to return a frame/dict, never a
    # scalar.  A scalar indicates the QMT context interpreted the arguments
    # using a different signature.
    return not hasattr(result, "columns") and not hasattr(result, "to_records")

SMT_ASYNC_ARGUMENT_COUNTS = {
    "smt_appointment_order": 4,
    "smt_appointment_cancel": 1,
    "smt_negotiate_order": 6,
    "smt_compact_return": 4,
    "smt_compact_renewal": 5,
}

XTTRADER_TRANSFER_RESULT_METHODS = {
    "bank_transfer_in", "bank_transfer_out", "fund_transfer", "secu_transfer",
    "ctp_transfer_future_to_option", "ctp_transfer_option_to_future",
}


_LITE_CREDIT_FIELD_ALIASES = {
    "detail": {
        "m_nStatus": (), "m_nUpdateTime": (), "m_nCalcConfig": (),
        "m_dFrozenCash": (), "m_dBalance": (), "m_dAvailable": (),
        "m_dPositionProfit": (), "m_dMarketValue": ("m_dInstrumentValue",),
        "m_dFetchBalance": (), "m_dStockValue": (), "m_dFundValue": (),
        "m_dTotalDebt": ("m_dTotalDebit",), "m_dEnableBailBalance": (),
        "m_dPerAssurescaleValue": (), "m_dAssureAsset": (), "m_dFinDebt": (),
        "m_dFinDealAvl": (), "m_dFinFee": (), "m_dSloDebt": (),
        "m_dSloMarketValue": (), "m_dSloFee": (), "m_dOtherFare": (),
        "m_dFinMaxQuota": (), "m_dFinEnableQuota": (), "m_dFinUsedQuota": (),
        "m_dSloMaxQuota": (), "m_dSloEnableQuota": (), "m_dSloUsedQuota": (),
        "m_dSloSellBalance": (), "m_dUsedSloSellBalance": (),
        "m_dSurplusSloSellBalance": (),
    },
    "compact": {
        "compact_type": ("m_eCompactType",), "cashgroup_prop": ("m_eCashgroupProp",),
        "exchange_id": ("m_strExchangeID",), "open_date": ("m_nOpenDate",),
        "business_vol": ("m_nBusinessVol",), "real_compact_vol": ("m_nRealCompactVol",),
        "ret_end_date": ("m_nRetEndDate",), "business_balance": ("m_dBusinessBalance",),
        "businessFare": ("m_dBusinessFare",), "real_compact_balance": ("m_dRealCompactBalance",),
        "real_compact_fare": ("m_dRealCompactFare",), "repaid_fare": ("m_dRepaidFare",),
        "repaid_balance": ("m_dRepaidBalance",), "instrument_id": ("m_strInstrumentID",),
        "compact_id": ("m_strCompactId", "m_strCompactID"), "position_str": ("m_strPositionStr",),
    },
    "subjects": {
        "exchange_id": ("m_strExchangeID",), "instrument_id": ("m_strInstrumentID",),
        "slo_status": ("m_eSloStatus",), "fin_status": ("m_eFinStatus",),
        "slo_ratio": ("m_dSloRatio",), "fin_ratio": ("m_dFinRatio",),
    },
    "assure": {
        "exchange_id": ("m_strExchangeID",), "instrument_id": ("m_strInstrumentID",),
        "assure_status": ("m_eAssureStatus",), "assure_ratio": ("m_dAssureRatio",),
    },
    "slo_code": {
        "exchange_id": ("m_strExchangeID",), "instrument_id": ("m_strInstrumentID",),
        "cashgroup_prop": ("m_eCashgroupProp", "m_eQuerySloType"),
        "enable_amount": ("m_nEnableAmount",),
    },
}

LITE_OBJECT_QUERY_METHODS = {
    "query_account_info", "query_account_infos", "query_account_status",
    "query_secu_account", "query_bank_info", "query_bank_amount",
    "query_bank_transfer_stream",
}

def _quote_json_default(value):
    """Box only uncommon quote scalars; ordinary dict/list traversal stays in JSON's C encoder."""
    if type(value).__module__.startswith("pandas.") and type(value).__name__ in ("NAType", "NaTType"):
        return None
    if hasattr(value, "tolist"):
        return value.tolist()
    if hasattr(value, "item"):
        return value.item()
    raise TypeError("unsupported quote JSON type: %s" % type(value).__name__)

def pack_quote_latency_event(event, data, client_id=None, subscription_id=None):
    """Encode the complete diagnostic snapshot once, without recursive Python preprocessing.

    Nonfinite or unusual payloads raise and use the bridge's existing compatibility
    encoder. The wire format remains ordinary strict JSON, consumable by old receivers.
    """
    started = time.perf_counter()
    quotes_json = json.dumps(data["quotes"], default=_quote_json_default,
                             ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    metadata = {key: value for key, value in data.items() if key != "quotes"}
    metadata["qmt_encode_ms"] = round((time.perf_counter() - started) * 1000.0, 3)
    metadata["qmt_encoding"] = "direct_json"
    metadata.setdefault("qmt_push_at_ms", time.time() * 1000.0)
    header = dumps_message({"type": "event", "event": event, "client_id": client_id,
                           "subscription_id": subscription_id, "meta": {"quote_json_plain": True}})
    details = json.dumps(metadata, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return header[:-1] + ',"data":' + details[:-1] + ',"quotes":' + quotes_json + '}}'

def pack_whole_quote_event(event, data, client_id=None, subscription_id=None):
    """Serialize a whole-quote batch without recursive Python preprocessing.

    Only the event metadata carries the encoding marker; callback data keeps
    its stock-code dictionary shape. Unsupported values require the caller's
    compatibility fallback, just as for diagnostic snapshots.
    """
    quotes_json = json.dumps(data, default=_quote_json_default,
                             ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    header = dumps_message({"type": "event", "event": event, "client_id": client_id,
                           "subscription_id": subscription_id, "meta": {"quote_json_plain": True}})
    return header[:-1] + ',"data":' + quotes_json + '}'


def normalize_market_data_result(result, period, field_list=None, stock_list=None):
    """Normalize native K-lines to field -> stock/time DataFrame.

    None means the native layout is ambiguous and the caller must query the
    extended API instead. Never invent a timestamp for a scalar/snapshot.
    Non-K-line results keep their existing tick/Level2 contract.
    """
    if period not in KLINE_PERIODS:
        return result
    import pandas as pd

    stocks = list(dict.fromkeys(stock_list or []))
    fields = list(field_list or [])
    if isinstance(result, dict):
        if any(code in result for code in stocks):
            if not all(isinstance(frame, pd.DataFrame) for frame in result.values()):
                return None
            return market_data_legacy_shape(result, period, fields, stocks)
        # Already the xtdata field -> DataFrame layout; do not transpose twice.
        if all(isinstance(frame, pd.DataFrame) for frame in result.values()):
            return result
        return None
    if not isinstance(result, pd.DataFrame):
        return None

    columns = list(result.columns)
    if columns and all(isinstance(column, (tuple, list)) and len(column) == 2 for column in columns):
        # QMT uses (stock, field) columns. RPC can restore these as either a
        # MultiIndex or an ordinary Index of tuples; use positions for both.
        frames = {}
        for code, _ in columns:
            if code in frames:
                continue
            if stocks and code not in stocks:
                return None
            positions = [i for i, column in enumerate(columns) if column[0] == code]
            names = [columns[i][1] for i in positions]
            if len(set(names)) != len(names):
                return None
            frame = result.iloc[:, positions].copy()
            frame.columns = names
            frames[code] = frame
        return market_data_legacy_shape(frames, period, fields, stocks)
    if len(stocks) == 1 and not any(code in result.index for code in stocks):
        if not result.columns.is_unique or (fields and not all(field in columns for field in fields)):
            return None
        return market_data_legacy_shape({stocks[0]: result}, period, fields, stocks)
    if len(fields) == 1 and columns and all(code in stocks for code in columns):
        # Single-field, multiple-stock history with time rows and stock columns.
        return {fields[0]: result.T.reindex([code for code in stocks if code in columns])}
    return None

def batch_memory_headroom():
    """Physical bytes available above the 5% reserve, also in standalone QMT."""
    import sys
    if sys.platform == 'win32':
        import ctypes
        class MemoryStatus(ctypes.Structure):
            _fields_ = [
                ('length', ctypes.c_uint32),
                ('memory_load', ctypes.c_uint32),
                ('total_phys', ctypes.c_uint64),
                ('avail_phys', ctypes.c_uint64),
                ('total_page_file', ctypes.c_uint64),
                ('avail_page_file', ctypes.c_uint64),
                ('total_virtual', ctypes.c_uint64),
                ('avail_virtual', ctypes.c_uint64),
                ('avail_extended', ctypes.c_uint64),
            ]
        status = MemoryStatus()
        status.length = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            raise OSError('Cannot read system memory for batch query')
        total, available = status.total_phys, status.avail_phys
    else:
        import psutil
        status = psutil.virtual_memory()
        total, available = status.total, status.available
    return max(0, available - (total + 19) // 20)

def read_xtdata_market_data_ex(read, params, subscriptions):
    """Only read live K-lines and ticks for existing single-symbol subscriptions."""
    codes = params.get("stock_list", [])
    period = params.get("period", "1d")
    fields = params.get("field_list", [])
    options = (period, params.get("start_time", ""), params.get("end_time", ""),
               params.get("count", -1), params.get("dividend_type", "none"),
               False if period in L2_PERIODS else params.get("fill_data", True))
    if period not in KLINE_PERIODS and period not in ("tick", "3m", "10m", "2h", "2d", "3d", "4d", "5d"):
        return read(fields, codes, *options)

    # ContextInfo defaults to subscribe=True, even for an ordinary history read.
    active = {row["stock_code"] for row in subscriptions.values()
              if row.get("kind") == "quote" and row.get("internal_subscribe_id")
              and row.get("period") == period}
    if not active or not codes:
        return read(fields, codes, *options, False)
    if isinstance(codes, str):
        return read(fields, codes, *options, codes in active)

    live = [code for code in codes if code in active]
    if not live or len(live) == len(codes):
        return read(fields, codes, *options, bool(live))

    # The native flag applies to the entire call. Keep the two groups separate.
    local = [code for code in codes if code not in active]
    cached = read(fields, local, *options, False)
    current = read(fields, live, *options, True)
    result = {}
    for code in codes:
        group = current if code in active else cached
        if group is not None and code in group:
            result[code] = group[code]
    return result

# BEGIN CFQUANT INNER API
"""Allowlisted built-in QMT API, grouped like the official innerApi manual.

Keep this module compatible with QMT's Python 3.6. It is also embedded in Lite.
Targets are deliberately explicit: a global function is not a ContextInfo method.
"""

INNER_DOC_ROOT = "https://dict.thinktrader.net/innerApi/"
INNER_CATEGORIES = {
    "system": "system_function.html",
    "market": "data_function.html",
    "trade": "trading_function.html",
    "callbacks": "callback_function.html",
    "reference": "quote_function.html",
}

# (category, native owner, names). 'context_arg' appends the bound ContextInfo.
# Scope: external data/research and live trading. Chart rendering, bar lifecycle,
# backtest orders, model/VBA execution and superseded APIs are not exposed.
_INNER_GROUPS = [
    ("system", "context", "get_stock_name get_open_date schedule_run cancel_schedule_run "
     "set_account set_universe get_universe"),
    ("system", "global", "create_sector create_sector_folder get_sector_list "
     "reset_sector_stock_list remove_stock_from_sector add_stock_to_sector"),
    ("market", "context", "get_market_data_ex get_full_tick subscribe_quote subscribe_whole_quote "
     "unsubscribe_quote get_svol get_bvol get_turnover_rate get_longhubang get_north_finance_change "
     "get_hkt_details get_hkt_statistics get_local_data "
     "get_financial_data get_raw_financial_data get_last_volume get_total_share get_instrument_detail "
     "get_his_st_data get_main_contract get_contract_multiplier get_contract_expire_date "
     "get_his_contract_list get_option_detail_data get_option_list get_option_undl_data bsm_price bsm_iv "
     "get_divid_factors get_weight_in_index get_stock_list_in_sector get_trading_dates"),
    ("market", "global", "download_history_data get_etf_info get_etf_iopv get_st_status"),
    ("trade", "global", "get_smart_algo_param get_basket set_basket get_trade_detail_data "
     "get_history_trade_detail_data get_ipo_data get_new_purchase_limit get_value_by_order_id "
     "get_last_order_id get_assure_contract get_enable_short_contract get_option_subject_position "
     "get_comb_option get_unclosed_compacts get_closed_compacts get_hkt_exchange_rate"),
    ("trade", "context_arg", "passorder algo_passorder smart_algo_passorder cancel cancel_task "
     "pause_task resume_task query_credit_account query_credit_opvolume"),
    ("reference", "context_arg", "ext_data ext_data_rank ext_data_rank_range ext_data_range "
     "get_factor_value get_factor_rank"),
]
INNER_METHODS = {(category, name): owner for category, owner, names in _INNER_GROUPS for name in names.split()}
INNER_CALLBACKS = (
    "account_callback", "task_callback", "order_callback", "deal_callback", "position_callback",
    "orderError_callback", "credit_account_callback", "credit_opvolume_callback",
)
INNER_CONTEXT_ATTRIBUTES = (
    "barpos", "stockcode", "market", "period", "start", "end", "capital", "benchmark",
)


def inner_method_owner(category, name):
    try:
        return INNER_METHODS[(category, name)]
    except KeyError:
        raise ValueError("Undocumented or unsupported built-in QMT method: %s.%s" % (category, name))

"""Native dispatch for QmtInnerApi; no xttrader translations or order retries."""
import datetime as _inner_dt
import threading as _inner_threading


_INNER_STATE_LOCK = _inner_threading.RLock()


def _inner_plain(value):
    """Preserve native QMT fields, including Boost.Python properties without __dict__."""
    if isinstance(value, dict):
        return {key: _inner_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_inner_plain(item) for item in value]
    if value is None or isinstance(value, (str, bytes, int, float, bool)):
        return value
    # Some native QMT types do not expose Python's optional type metadata.
    # Leave pandas/numpy objects to the existing protocol codec.
    try:
        module = type(value).__module__.split('.')[0]
    except (AttributeError, KeyError):
        module = ''
    if module == 'pandas' and type(value).__name__ == 'Panel':
        raise TypeError('Legacy pandas.Panel is not supported over RPC; query one stock or use get_market_data_ex')
    if module in ('pandas', 'numpy'):
        return value
    try:
        attrs = dict(value.__dict__)
    except (AttributeError, KeyError):
        attrs = {}
    try:
        names = dir(value)
    except (AttributeError, KeyError):
        names = set(attrs).union(dir(type(value)))
    for name in names:
        if name.startswith('m_'):
            attrs[name] = getattr(value, name)
    if attrs:
        return {key: _inner_plain(item) for key, item in attrs.items()
                if not key.startswith('_') and not callable(item)}
    raise TypeError("Unsupported native QMT result type: %s" % type(value).__name__)


def _inner_callable(bridge, owner, name):
    if owner == 'context':
        context = bridge.context
        function = getattr(context, name, None)
        if not callable(function):
            function = getattr(getattr(context, 'context', None), name, None)
    else:
        function = bridge.globals_dict.get(name)
    if not callable(function):
        raise NotImplementedError("Built-in QMT %s.%s is not available in this strategy runtime" % (owner, name))
    return function


def _inner_sessions(bridge):
    with _INNER_STATE_LOCK:
        if not hasattr(bridge, '_inner_api_sessions'):
            bridge._inner_api_sessions = {}
        return bridge._inner_api_sessions


def _inner_emit(bridge, session, token, args):
    if not session['active']:
        return
    data = {'token': token, 'args': [_inner_plain(arg) if arg is not bridge.context
                                    else {'__qmt_inner__': 'context'} for arg in args]}
    bridge._send_event(session['client_id'], 'qmt_inner:' + session['id'], data,
                       meta={'inner_client_id': session['external_client_id']})


def publish_inner_callback(bridge, name, *args):
    """Entry scripts call this with the original arguments, before compatibility formatting."""
    for session in list(getattr(bridge, '_inner_api_sessions', {}).values()):
        token = session['callbacks'].get(name)
        if token:
            _inner_emit(bridge, session, token, args)


def _inner_decode(bridge, session, value):
    if isinstance(value, list):
        return [_inner_decode(bridge, session, item) for item in value]
    if not isinstance(value, dict):
        return value
    tag = value.get('__qmt_inner__')
    if tag == 'context':
        return bridge.context
    if tag == 'datetime':
        return _inner_dt.datetime.strptime(value['value'], '%Y%m%d%H%M%S.%f')
    if tag == 'timedelta':
        return _inner_dt.timedelta(seconds=value['seconds'])
    if tag == 'callback':
        token = value['token']
        def callback(*args):
            _inner_emit(bridge, session, token, args)
        return callback
    if tag is not None:
        raise ValueError('Unknown QMT argument marker: %s' % tag)
    return {key: _inner_decode(bridge, session, item) for key, item in value.items()}


def dispatch_inner_api(bridge, action, params, msg):
    """Invoke one allowlisted native function once, in the bridge's dispatch context."""
    session_id = params.get('session_id')
    client_id = msg.get('client_id') or msg.get('reply_channel')
    if not isinstance(session_id, str) or not session_id or not client_id:
        raise ValueError('QmtInnerApi requires a session_id and client_id')
    external_id = params.get('_inner_client_id', client_id)
    sessions = _inner_sessions(bridge)
    key = (client_id, external_id, session_id)
    with _INNER_STATE_LOCK:
        session = sessions.setdefault(key, dict(id=session_id, client_id=client_id,
            external_client_id=external_id, active=True, callbacks={}, resources={}))
    if action == 'qmt_inner.capabilities':
        result = {}
        for (category, name), owner in INNER_METHODS.items():
            try:
                _inner_callable(bridge, owner, name)
                available = True
            except NotImplementedError:
                available = False
            result.setdefault(category, {})[name] = available
        return result
    if action == 'qmt_inner.context':
        name = params.get('name')
        if name not in INNER_CONTEXT_ATTRIBUTES:
            raise ValueError('Unsupported ContextInfo attribute: %s' % name)
        return _inner_plain(getattr(bridge.context, name))
    if action == 'qmt_inner.callbacks':
        name, token = params.get('name'), params.get('token')
        if name not in INNER_CALLBACKS:
            raise ValueError('Unsupported QMT callback: %s' % name)
        if token:
            session['callbacks'][name] = token
        else:
            session['callbacks'].pop(name, None)
        return True
    if action == 'qmt_inner.close':
        # Retain failed cleanup entries so an explicit close() can be retried.
        session['active'] = False
        session['callbacks'].clear()
        for resource, cleanup in list(session['resources'].items()):
            _inner_callable(bridge, cleanup[0], cleanup[1])(resource[1])
            del session['resources'][resource]
        sessions.pop(key, None)
        return True
    if action != 'qmt_inner.call':
        raise ValueError('Unsupported QmtInnerApi action: %s' % action)
    if not session['active']:
        raise RuntimeError('QmtInnerApi session is closing; retry close() to release remaining resources')
    category, name = params.get('category'), params.get('method')
    owner = inner_method_owner(category, name)
    raw_args, raw_kwargs = params.get('args', []), params.get('kwargs', {})
    if not isinstance(raw_args, list) or not isinstance(raw_kwargs, dict):
        raise TypeError('QMT arguments must be an array and a keyword object')
    function = _inner_callable(bridge, owner, name)
    args = _inner_decode(bridge, session, raw_args)
    kwargs = _inner_decode(bridge, session, raw_kwargs)
    if owner == 'context_arg':
        has_context = any(arg is bridge.context for arg in args) or any(arg is bridge.context for arg in kwargs.values())
        if not has_context:
            if kwargs:
                kwargs['ContextInfo'] = bridge.context
            else:
                args.append(bridge.context)
    # Callable timers use schedule_run and are transported via event tokens.
    result = function(*args, **kwargs)
    cleanup = {
        'subscribe_quote': ('context', 'unsubscribe_quote'),
        'subscribe_whole_quote': ('context', 'unsubscribe_quote'),
        'schedule_run': ('context', 'cancel_schedule_run'),
    }.get(name)
    if cleanup and result is not None:
        group = (args[4] if len(args) > 4 else kwargs.get('name', '')) if name == 'schedule_run' else ''
        session['resources'][(cleanup[1], result)] = cleanup + (group,)
    if name in ('unsubscribe_quote', 'cancel_schedule_run') and args:
        session['resources'].pop((name, args[0]), None)
        if name == 'cancel_schedule_run' and isinstance(args[0], str) and result:
            for resource, cleanup in list(session['resources'].items()):
                if cleanup[1] == name and cleanup[2] == args[0]:
                    del session['resources'][resource]
    return _inner_plain(result)

def _publish_inner_callback(name, *args):
    bridge = globals().get('_normal_bridge')
    if globals().get('_LITE_ROLE') == 'trade':
        return
    if bridge is not None:
        pass
        try:
            publish_inner_callback(bridge, name, *args)
        except Exception as error:
            print('cfquant inner callback failed: %s' % error)
# END CFQUANT INNER API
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

    def set_context(self, context):
        self.context = context
        if self.account_id:
            self._set_context_account(self.account_id, self.account_type)
        self._enable_auto_trade_callback()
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
        self.tx.start_tx()
        self.tx.start_txg(self.request_channel)
        self._log(
            "tx trade bridge started TCP=%s:%s request_channel=%s"
            % (self.ip, self.port, self.request_channel)
        )
        self._publish_runtime_report("start")
        return self

    def close(self):
        self.running = False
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
            "entry_version": LITE_ENTRY_VERSION,
            "runtime_entry_version": LITE_ENTRY_VERSION,
            "qmt_runtime_entry_version": LITE_ENTRY_VERSION,
            "qmt_runtime_entry_script": "CFQUANT_LITE_SZ.py",
            "qmt_runtime_mode": "lite_extreme_pipe",
            "qmt_runtime_label": "极致模式",
            "transport": "lite",
            "transport_mode": "lite",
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
        now = time.time()
        entry_file = ""
        try:
            entry_file = str((self.globals_dict or {}).get("__file__") or "")
        except Exception:
            entry_file = ""
        try:
            entry_file = entry_file or str(globals().get("__file__") or "")
        except Exception:
            entry_file = entry_file or ""
        try:
            entry_file_func = globals().get("_entry_file_path")
            if not entry_file and callable(entry_file_func):
                entry_file = str(entry_file_func() or "")
        except Exception:
            pass
        try:
            base_dir_func = globals().get("_entry_base_dir")
            core_dir = str(base_dir_func() or "") if callable(base_dir_func) else ""
        except Exception:
            core_dir = ""
        if not core_dir:
            core_dir = os.path.dirname(os.path.abspath(entry_file)) if entry_file else os.getcwd()
        try:
            market = str(globals().get("QMT_MARKET") or os.environ.get("CFQUANT_MARKET") or RUNTIME_CONFIG.get("market") or "").strip().upper()
        except Exception:
            market = ""
        if market not in ("SH", "SZ"):
            market = ""
        try:
            market_role = str(RUNTIME_CONFIG.get("market_role") or ("trade" if market else "")).strip()
        except Exception:
            market_role = "trade" if market else ""
        try:
            market_parent_bridge_id = str(RUNTIME_CONFIG.get("market_route_parent_bridge_id") or "").strip()
        except Exception:
            market_parent_bridge_id = ""
        return {
            "schema": "cfquant.qmt.runtime",
            "version": CORE_VERSION,
            "core_version": CORE_VERSION,
            "entry_version": LITE_ENTRY_VERSION,
            "runtime_entry_version": LITE_ENTRY_VERSION,
            "qmt_runtime_entry_version": LITE_ENTRY_VERSION,
            "entry_script": "CFQUANT_LITE_SZ.py",
            "runtime_mode": "lite_extreme_pipe",
            "qmt_runtime_mode": "lite_extreme_pipe",
            "runtime_label": "极致模式",
            "transport": "lite",
            "transport_mode": RUNTIME_CONFIG.get("mode", "lite"),
            "qmt_role": globals().get("_LITE_ROLE", "combined"),
            "bridge": type(self).__name__,
            "bridge_id": self.bridge_id,
            "account_id": self.account_id,
            "request_channel": self.request_channel,
            "market": market,
            "market_role": market_role,
            "market_route_parent_bridge_id": market_parent_bridge_id,
            "qmt_runtime_market": market,
            "qmt_runtime_market_role": market_role,
            "qmt_runtime_market_parent_bridge_id": market_parent_bridge_id,
            "pid": os.getpid(),
            "python": sys.executable,
            "core_dir": core_dir,
            "version_file": os.path.join(core_dir, "version.py"),
            "entry_file": entry_file,
            "started_at": self.started_at,
            "started_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(self.started_at)) if self.started_at else "",
            "reported_at": now,
            "reported_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
        }

    def _publish_runtime_report(self, reason):
        tx = self.tx
        if tx is None or not hasattr(tx, "put"):
            return
        try:
            channel_key = "normal" if "normal" in str(self.request_channel or "").lower() else "trade"
            data = self._runtime_info()
            data.update({
                "reason": reason,
                "transport": data.get("transport") or ("lite" if not self.port else "socket"),
                "transport_mode": data.get("transport_mode") or ("lite" if not self.port else "socket"),
                "runtime_mode": data.get("runtime_mode") or ("lite_extreme_pipe" if not self.port else "socket"),
                "channel_key": channel_key,
            })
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
        raise NotImplementedError("QMT file IO is disabled; clean logs from the external Web process.")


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
        query_account_id = self._trade_detail_query_account_id(params, detail_type, account_id)
        self._log(
            "query_trade_detail start account=%s query_account=%s account_type=%s detail_type=%s"
            % (account_id, query_account_id, account_type.lower(), detail_type.lower())
        )
        used_query_account_id = query_account_id
        try:
            rows = self._call_trade_detail_data(func, query_account_id, account_type.lower(), detail_type.lower()) or []
        except Exception as e:
            if query_account_id != account_id:
                self._log(
                    "query_trade_detail query account failed account=%s query_account=%s detail_type=%s error=%s"
                    % (account_id, query_account_id, detail_type, e)
                )
                used_query_account_id = account_id
                rows = self._call_trade_detail_data(func, account_id, account_type.lower(), detail_type.lower()) or []
            else:
                self._log(
                    "query_trade_detail call failed account=%s detail_type=%s error=%s"
                    % (account_id, detail_type, e)
                )
                raise
        if query_account_id != account_id and not rows:
            self._log(
                "query_trade_detail query account empty account=%s query_account=%s detail_type=%s fallback_account=%s"
                % (account_id, query_account_id, detail_type, account_id)
            )
            used_query_account_id = account_id
            rows = self._call_trade_detail_data(func, account_id, account_type.lower(), detail_type.lower()) or []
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
                    if used_query_account_id != account_id:
                        formatted.setdefault("query_account_id", used_query_account_id)
                        if "____" in str(used_query_account_id or ""):
                            formatted.setdefault("query_account_key", used_query_account_id)
                    if detail_type.lower() in ("order", "deal"):
                        self._enrich_order_request_fields(formatted)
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
        result = self._filter_trade_detail_market(result, detail_type)
        if detail_type.lower() == "order" and _truthy_param(params.get("cancelable_only")):
            result = _filter_cancelable_orders(result)
        self._log(
            "query_trade_detail done detail_type=%s count=%s"
            % (detail_type, len(result))
        )
        return result

    def _active_market_route(self):
        market = str(globals().get("QMT_MARKET") or os.environ.get("CFQUANT_MARKET") or "").strip().upper()
        if not market:
            try:
                market = str(RUNTIME_CONFIG.get("market") or "").strip().upper()
            except Exception:
                market = ""
        market = self._market_suffix(market)
        return market if market in ("SH", "SZ") else ""

    def _trade_detail_query_account_id(self, params, detail_type, default_account_id):
        if str(detail_type or "").strip().lower() != "position":
            return default_account_id
        names = (
            "position_account_key",
            "query_account_key",
            "account_unit_key",
            "qmt_account_key",
            "market_account_key",
            "market_position_account_key",
            "market_query_account_key",
            "sub_account_key",
            "child_account_key",
            "position_account_id",
            "query_account_id",
            "account_query_id",
            "market_position_account_id",
            "market_query_account_id",
            "shareholder_account_id",
            "stock_holder_account_id",
            "stockholder_account_id",
            "secu_account",
        )
        sources = []
        if isinstance(params, dict):
            sources.append(params)
            account = params.get("account")
            if isinstance(account, dict):
                sources.append(account)
        for source in sources:
            for name in names:
                value = str(source.get(name) or "").strip()
                if value:
                    return value
        try:
            config = RUNTIME_CONFIG if isinstance(RUNTIME_CONFIG, dict) else {}
        except Exception:
            config = {}
        for name in names:
            value = str(config.get(name) or "").strip()
            if value:
                return value
        market = self._active_market_route()
        for name in (
            "position_account_keys",
            "query_account_keys",
            "account_unit_keys",
            "qmt_account_keys",
            "market_account_keys",
            "market_position_account_keys",
            "market_query_account_keys",
            "position_account_ids",
            "query_account_ids",
            "market_position_account_ids",
            "market_query_account_ids",
            "shareholder_account_ids",
            "stock_holder_account_ids",
        ):
            mapping = config.get(name)
            if isinstance(mapping, dict):
                value = str(mapping.get(market) or mapping.get(str(market).lower()) or "").strip()
                if value:
                    return value
        return default_account_id
    def _stock_code_market(self, value):
        text = str(value or "").strip().upper()
        if not text:
            return ""
        if "." in text:
            return self._market_suffix(text.rsplit(".", 1)[-1])
        code = re.sub(r"\D", "", text)
        if not code:
            return ""
        if code.startswith(("5", "6", "9")):
            return "SH"
        if code.startswith(("0", "1", "2", "3")):
            return "SZ"
        return ""

    def _formatted_trade_detail_market(self, row):
        if isinstance(row, dict):
            for key in ("market", "exchange", "exchange_id", "market_id", "m_nMarket", "m_strExchangeID", "m_strMarket"):
                market = self._market_suffix(row.get(key))
                if market in ("SH", "SZ"):
                    return market
            for key in ("stock_code", "code", "security_code", "m_strInstrumentID", "instrument_id"):
                market = self._stock_code_market(row.get(key))
                if market:
                    return market
        return self._stock_code_market(row)

    def _filter_trade_detail_market(self, rows, detail_type):
        detail = str(detail_type or "").strip().lower()
        if detail not in ("position", "order", "deal"):
            return rows
        market = self._active_market_route()
        if not market or not isinstance(rows, list):
            return rows
        filtered = []
        for row in rows:
            row_market = self._formatted_trade_detail_market(row)
            if row_market and row_market != market:
                continue
            filtered.append(row)
        if len(filtered) != len(rows):
            self._log(
                "query_trade_detail market filter market=%s detail_type=%s before=%s after=%s"
                % (market, detail, len(rows), len(filtered))
            )
        return filtered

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
                params.get("strategy_name", "1"),
                params.get("quick_trade", 2),
                order_remark,
                self.context,
            )
        except Exception:
            if pending_sync_order is not None:
                self._discard_pending_sync_order(pending_sync_order)
            raise
        order_id = self._normalize_order_id(result) if trust_request_order_id else None
        if (
            order_id is not None
            and previous_order_id is not None
            and self._order_reference_key(order_id) == self._order_reference_key(previous_order_id)
        ):
            # Some QMT builds expose the previous get_last_order_id value as
            # passorder's result. Resolve it from detail/callback instead.
            order_id = None
        if not self._is_failed_order_result(result):
            self._remember_order_request(
                account_id,
                params.get("stock_code", params.get("code", "")),
                order_remark,
                strategy_name,
                order_id=order_id,
            )
        if resolve_order_id and order_id is None and not self._is_failed_order_result(result):
            order_id = self._find_order_id(
                account_id,
                account_type,
                order_remark,
                strategy_name,
                previous_order_id,
                params,
                pending_sync_order,
            )
        if not self._is_failed_order_result(result):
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


    def _remember_order_callback_fields(self, order):
        self.order_callback_cache.remember(order, self._account_type_name(order.get("account_type")))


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
            current_order_id = self._normalize_order_id(order.get("order_id"))
            if current_order_id is not None and current_order_id != order_id:
                order["cfquant_callback_order_id"] = order.get("order_id")
                order["cfquant_order_id_reconciled"] = True
            order["order_id"] = order_id
            for name in ("m_nRef", "m_nOrderID"):
                if self._normalize_order_id(order.get(name)) is None:
                    order[name] = order_id
            for name in ("m_strOrderRef", "m_strOrderID"):
                if order.get(name) is None or str(order.get(name)).strip() in ("", "0", "-1"):
                    order[name] = str(order_id)
        self.order_callback_cache.enrich(order, self._account_type_name(order.get("account_type")))
        return restore_order_remark(order)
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

    def _query_account_id(self, params):
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id") or self.account_id
        if not isinstance(account_id, str) or not account_id.strip():
            raise ValueError("account_id must be a non-empty string")
        return account_id


    def _call_trade_detail_data(self, func, account_id, account_type, detail_type):
        variants = [
            ((account_id, account_type, detail_type), {}),
            ((account_id, account_type, detail_type, ""), {}),
        ]
        last_error = None
        for args, kwargs in variants:
            try:
                return func(*args, **kwargs)
            except TypeError as error:
                last_error = error
        if last_error is not None:
            raise last_error
        raise RuntimeError("no available trade detail call variant")


    def _credit_account_id(self, params):
        account_id = self._query_account_id(params)
        account = params.get("account") or {}
        account_type = self._account_type_name(
            account.get("account_type") or params.get("account_type")
        )
        if account_type.upper() != "CREDIT":
            raise ValueError("credit query requires a CREDIT account")
        return account_id


    def _credit_row_data(self, row, aliases):
        if isinstance(row, dict):
            return self._plain_value(row)
        data = {}
        names = {"account_id", "account_type", "m_strAccountID", "m_nAccountType", "m_strAccountType", "m_nBrokerType"}
        names.update(aliases.keys())
        for values in aliases.values():
            names.update(values)
        for name in names:
            value = self._get_value(row, name)
            if value is not None:
                data[name] = value
        if not data:
            try:
                for name in dir(row):
                    if name.startswith("_"):
                        continue
                    value = getattr(row, name)
                    if not callable(value):
                        data[name] = self._plain_value(value)
            except Exception:
                pass
        return data


    def _credit_field_value(self, data, names):
        for name in names:
            if name in data and data.get(name) is not None:
                return data.get(name)
            if name.startswith("m_"):
                compact = name[:1] + name[2:]
                if compact in data and data.get(compact) is not None:
                    return data.get(compact)
        return None


    def _format_credit_rows(self, rows, params, kind, source):
        account_id = self._credit_account_id(params)
        if rows is None:
            return None
        if isinstance(rows, (str, bytes, dict)):
            raise ValueError("%s returned an invalid credit query result" % source)
        aliases = _LITE_CREDIT_FIELD_ALIASES.get(kind, {})
        result = []
        for row in rows:
            data = self._credit_row_data(row, aliases)
            if not data:
                raise ValueError("%s returned an invalid credit account row" % source)
            for name in ("account_id", "m_strAccountID"):
                value = data.get(name)
                if value not in (None, "", account_id):
                    raise ValueError("%s returned a different account" % source)
            for name in ("account_type", "m_nAccountType", "m_strAccountType", "m_nBrokerType"):
                value = data.get(name)
                if value not in (None, "") and str(value).upper() not in ("3", "CREDIT"):
                    raise ValueError("%s returned a non-CREDIT account" % source)
            for target, names in aliases.items():
                value = self._credit_field_value(data, (target,) + tuple(names))
                if value is not None:
                    data[target] = value
            data["account_id"] = account_id
            data["account_type"] = 3
            if kind == "detail" and source == "get_trade_detail_data":
                raw_quotas = {
                    name: data.pop(name)
                    for name in ("m_dFinUsedQuota", "m_dSloUsedQuota")
                    if name in data
                }
                if raw_quotas:
                    data["cfquant_qmt_fields"] = raw_quotas
            data["cfquant_source"] = source
            data["cfquant_missing_fields"] = [
                target for target, names in aliases.items()
                if self._credit_field_value(data, (target,) + tuple(names)) is None
            ]
            result.append(data)
        return result


    def _query_credit_detail(self, params):
        account_id = self._credit_account_id(params)
        func = self._get_callable("get_trade_detail_data")
        if func:
            rows = self._call_trade_detail_data(func, account_id, "credit", "account")
            return self._format_credit_rows(rows, params, "detail", "get_trade_detail_data")
        rows = self._generic_xttrader_call("query_credit_detail", params)
        return self._format_credit_rows(rows, params, "detail", "query_credit_detail")


    def _query_qmt_objects(self, params, kind, source):
        account_id = self._credit_account_id(params)
        func = self._get_callable(source)
        if not func:
            raise NotImplementedError("%s not found" % source)
        rows = func(account_id)
        return self._format_credit_rows(rows, params, kind, source)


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
        return self._format_credit_rows(rows, params, "compact", source)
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
    def _format_transfer_result(self, result, params):
        seq = params.get("seq")
        if isinstance(result, (list, tuple)) and len(result) >= 2:
            return {"seq": seq, "success": self._plain_value(result[0]), "msg": self._plain_value(result[1])}
        data = result if isinstance(result, dict) else self._credit_row_data(result, {})
        if isinstance(data, dict):
            return {
                "seq": seq if seq is not None else self._first_present(data, ("seq", "m_nSeq", "request_id")),
                "success": self._first_present(data, ("success", "m_bSuccess", "ok", "accepted")),
                "msg": self._first_present(data, ("msg", "m_strMsg", "m_strError", "message", "error", "error_msg"), ""),
            }
        return data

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

    def _first_present(self, data, names, default=None):
        for name in names:
            if name in data and data.get(name) is not None:
                return data.get(name)
        return default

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

    def _history_download_batches(cls, stock_list, params):
        if not stock_list:
            return [stock_list]
        size = cls._history_download_batch_size(params)
        return [stock_list[index:index + size] for index in range(0, len(stock_list), size)]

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
        states = {"无效": -1, "正常": 0, "登录成功": 0, "连接中": 1, "登录中": 2, "登陆中": 2,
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

    def _account_record_value(self, row, name):
        # Some standalone QMT builds expose mstrAccountID/mnBrokerType.
        value = self._get_value(row, name)
        if value is None and name.startswith("m_"):
            value = self._get_value(row, "m" + name[2:])
        return value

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
        if method in LITE_OBJECT_QUERY_METHODS:
            rows = self._generic_xttrader_call(method, params)
            return self._format_compat_query_objects(rows, force_list=True)
        if method == "query_position_statistics":
            account_id = self._query_account_id(params)
            account = params.get("account") or {}
            account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
            if account_type.upper() != "FUTURE":
                raise ValueError("query_position_statistics requires a FUTURE account")
            func = self._get_callable("get_trade_detail_data")
            if func:
                rows = self._call_trade_detail_data(func, account_id, "future", "position_statistics")
            else:
                rows = self._generic_xttrader_call(method, params)
            return self._format_compat_query_objects(rows, force_list=True)
        if method == "query_credit_detail":
            return self._query_credit_detail(params)
        if method == "query_stk_compacts":
            return self._query_stk_compacts(params)
        if method in ("query_credit_assure", "query_credit_subjects", "query_credit_slo_code"):
            kind, native = {
                "query_credit_assure": ("assure", "get_assure_contract"),
                "query_credit_subjects": ("subjects", "get_assure_contract"),
                "query_credit_slo_code": ("slo_code", "get_enable_short_contract"),
            }[method]
            self._credit_account_id(params)
            if self._get_callable(native):
                return self._query_qmt_objects(params, kind, native)
            rows = self._generic_xttrader_call(method, params)
            return self._format_credit_rows(rows, params, kind, method)
        if method == "query_position_statistics" and self._get_callable("get_trade_detail_data"):
            account_id = self._query_account_id(params)
            account = params.get("account") or {}
            account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
            if account_type.upper() != "FUTURE":
                raise ValueError("query_position_statistics requires a FUTURE account")
            return self._query_trade_detail(params, "position")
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
        raise NotImplementedError("xtdata.%s is not implemented by cfquant QMT bridge" % method)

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

        def read(*args):
            return self._timed_market_call(timing, "get_market_data_ex", func, *args)

        return read_xtdata_market_data_ex(read, params, getattr(self, "quote_subscriptions", {}))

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
            account_route_subscribe(self.bridge_id, account_id, client_id, account_type=account_type)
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
        account_route_unsubscribe(self.bridge_id, account_id=account_id, client_id=client_id, account_type=account_type if account_id else None)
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
                "market": self._market_suffix(self._first_value(obj, ("m_nMarket", "m_strExchangeID", "m_strMarket"))),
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
                "price_type": self._first_value(obj, ("m_nPriceType", "m_nOrderPriceType")),
                "price": self._first_value(obj, ("m_dLimitPrice", "m_dOrderPrice", "m_dPrice")),
                "traded_price": self._get_value(obj, "m_dTradedPrice"),
                "traded_volume": self._get_value(obj, "m_nVolumeTraded"),
                "trade_amount": self._get_value(obj, "m_dTradeAmount"),
                "order_status": self._get_value(obj, "m_nOrderStatus"),
                "status_msg": self._first_value(obj, ("m_strStatusMsg", "m_strErrorMsg", "m_strCancelInfo", "m_strStatus", "m_strOrderStatus")),
                "strategy_name": self._get_value(obj, "m_strStrategyName"),
                "order_remark": self._first_value(obj, ("m_strRemark", "m_strOrderRemark")),
                "m_strAccountID": self._get_value(obj, "m_strAccountID"),
                "m_strInstrumentID": self._get_value(obj, "m_strInstrumentID"),
                "m_strExchangeID": self._get_value(obj, "m_strExchangeID"),
                "m_nMarket": self._get_value(obj, "m_nMarket"),
                "m_strMarket": self._get_value(obj, "m_strMarket"),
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
                "stock_code": self._stock_code(obj),
                "market": self._market_suffix(self._first_value(obj, ("m_nMarket", "m_strExchangeID", "m_strMarket"))),
                "instrument_name": self._get_value(obj, "m_strInstrumentName"),
                "order_type": self._stock_order_type(obj),
                "order_id": self._first_order_id(obj),
                "order_sysid": self._get_value(obj, "m_strOrderSysID"),
                "traded_id": self._first_value(obj, ("m_strTradeID", "m_strDealID", "m_nTradeID", "m_nDealID")),
                "strategy_name": self._get_value(obj, "m_strStrategyName"),
                "order_remark": self._first_value(obj, ("m_strRemark", "m_strOrderRemark")),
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
                "m_nMarket": self._get_value(obj, "m_nMarket"),
                "m_strMarket": self._get_value(obj, "m_strMarket"),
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
                "market": self._market_suffix(self._first_value(obj, ("m_nMarket", "m_strExchangeID", "m_strMarket"))),
                "instrument_name": self._get_value(obj, "m_strInstrumentName"),
                "exchange_name": self._get_value(obj, "m_strExchangeName"),
                "stock_holder": self._first_value(obj, ("m_strStockHolder", "m_strShareholderID", "m_strShareHolder", "m_strSecuAccount", "m_strSecurityAccount", "m_strStockAccount")),
                "branch_id": self._first_value(obj, ("m_strBranchID", "m_nBranchID", "m_strBranch", "m_nBranch")),
                "branch_name": self._get_value(obj, "m_strBranchName"),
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
                "m_nMarket": self._get_value(obj, "m_nMarket"),
                "m_strMarket": self._get_value(obj, "m_strMarket"),
                "m_strInstrumentName": self._get_value(obj, "m_strInstrumentName"),
                "m_strExchangeName": self._get_value(obj, "m_strExchangeName"),
                "m_strStockHolder": self._get_value(obj, "m_strStockHolder"),
                "m_strShareholderID": self._get_value(obj, "m_strShareholderID"),
                "m_strShareHolder": self._get_value(obj, "m_strShareHolder"),
                "m_strSecuAccount": self._get_value(obj, "m_strSecuAccount"),
                "m_strSecurityAccount": self._get_value(obj, "m_strSecurityAccount"),
                "m_strStockAccount": self._get_value(obj, "m_strStockAccount"),
                "m_strBranchID": self._get_value(obj, "m_strBranchID"),
                "m_strBranchName": self._get_value(obj, "m_strBranchName"),
                "m_nBranchID": self._get_value(obj, "m_nBranchID"),
                "m_strBranch": self._get_value(obj, "m_strBranch"),
                "m_nBranch": self._get_value(obj, "m_nBranch"),
                "m_nOrderType": self._get_value(obj, "m_nOrderType"),
                "m_nBusinessType": self._get_value(obj, "m_nBusinessType"),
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
                "m_dLastPrice": self._get_value(obj, "m_dLastPrice"),
                "m_dProfitRate": self._get_value(obj, "m_dProfitRate"),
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
            "0": "SH", "SH": "SH", "SSE": "SH", "SHSE": "SH",
            "1": "SZ", "SZ": "SZ", "SZSE": "SZ",
            "70": "BJ", "BJ": "BJ", "BSE": "BJ",
            "3": "SF", "SF": "SF", "SHFE": "SF", "SHF": "SF",
            "4": "DF", "DF": "DF", "DCE": "DF", "DLCE": "DF",
            "5": "ZF", "ZF": "ZF", "CZCE": "ZF", "ZCE": "ZF",
            "2": "IF", "IF": "IF", "CFFEX": "IF", "CFX": "IF",
            "6": "INE", "INE": "INE",
            "75": "GF", "GF": "GF", "GFEX": "GF",
            "7": "SHO", "SHO": "SHO", "SSEOPTION": "SHO", "SSE_OPTION": "SHO",
            "67": "SZO", "SZO": "SZO", "SZSEOPTION": "SZO", "SZSE_OPTION": "SZO",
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
        try:
            return self._plain_value(getattr(obj, name))
        except AttributeError:
            pass
        except Exception as e:
            self._log(
                "trade detail getattr failed type=%s field=%s error=%s"
                % (type(obj).__name__, name, e)
            )
        try:
            getter = getattr(obj, "get", None)
            if callable(getter):
                return self._plain_value(getter(name))
        except AttributeError:
            pass
        except Exception as e:
            self._log(
                "trade detail get failed type=%s field=%s error=%s"
                % (type(obj).__name__, name, e)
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
        try:
            if account_type not in (None, ""):
                self.context.set_account(str(account_id).strip(), str(account_type).upper())
            else:
                self.context.set_account(str(account_id).strip())
        except Exception:
            self.context.set_account(str(account_id).strip())

    def _enable_auto_trade_callback(self):
        if self.context is None or self.auto_trade_callback_enabled:
            return
        func = getattr(self.context, "set_auto_trade_callback", None)
        if callable(func):
            try:
                result = func(True)
                self.auto_trade_callback_enabled = True
                self._log("auto trade callback enabled result=%s" % result)
                return
            except Exception as e:
                self._log("auto trade callback enable failed:%s" % e)
                return
        func = self._get_callable("set_auto_trade_callback")
        if not callable(func):
            self._log("auto trade callback enable skipped: set_auto_trade_callback not found")
            return
        try:
            result = func(self.context, True)
            self.auto_trade_callback_enabled = True
            self._log("auto trade callback enabled result=%s" % result)
        except TypeError:
            try:
                result = func(True)
                self.auto_trade_callback_enabled = True
                self._log("auto trade callback enabled result=%s" % result)
            except Exception as e:
                self._log("auto trade callback enable failed:%s" % e)
        except Exception as e:
            self._log("auto trade callback enable failed:%s" % e)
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
            client_ids.update(account_route_client_ids(self.bridge_id, account_id, account_type=account_type))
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
        for account_id, count in account_route_status(self.bridge_id).items():
            status[account_id] = max(status.get(account_id, 0), count)
        return status

    def _send_event(self, client_id, name, data, subscription_id=None, meta=None):
        if not client_id or self.tx is None:
            return
        event = pack_event(name, data=data, client_id=client_id, subscription_id=subscription_id, meta=meta)
        self.tx.push("event", event, client_id)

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
        raise RuntimeError("TCP transport is disabled in CFQUANT_LITE")

    def _default_log_file(self):
        return ""

    def _log(self, msg, force=False):
        if self.show and (force or self._get_log_enabled()):
            print(versioned_message(translate_log(msg)))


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

COALESCED_QUERY_ACTIONS = set([
    "xttrader.query_stock_asset",
    "xttrader.query_stock_positions",
    "xttrader.query_stock_orders",
    "xttrader.query_stock_trades",
    "xttrader.query_credit_detail",
    "xttrader.query_credit_subjects",
    "xttrader.query_credit_slo_code",
    "xttrader.query_credit_assure",
    "xttrader.query_stk_compacts",
])


# BEGIN GENERATED SHARED QUOTES
"""One upstream whole-quote subscription, leased by independent consumers.

The upstream adapter owns routing and reconnect detection. No trading API is
called here. A cache is shared by all leases; callbacks receive private copies.
"""

import copy
try:
    from .diagnostic_context import get_logger
except (ImportError, KeyError, ValueError):
    # The same source is embedded into standalone QMT entries. Those entries
    # already provide the generated diagnostic helper before this block.
    get_logger = globals().get("get_logger")
    if get_logger is None:
        import logging
        get_logger = logging.getLogger
import threading
import time


def quote_scope(codes):
    if isinstance(codes, str):
        codes = codes.replace("\uff0c", ",").split(",")
    if not isinstance(codes, (list, tuple, set)):
        raise ValueError("code_list must be a list of markets or securities")
    result = []
    for code in codes:
        if not isinstance(code, str) or not code.strip():
            raise ValueError("market/security codes must be nonempty strings")
        code = code.strip()
        if code not in result:
            result.append(code)
    return result


def quote_matches(code, scope):
    return not scope or code in scope or code.rsplit(".", 1)[-1] in scope


def quote_scope_union(*scopes):
    result = []
    for scope in scopes:
        for code in scope:
            if code not in result and not ("." in code and code.rsplit(".", 1)[-1] in result):
                result.append(code)
    markets = set(code for code in result if "." not in code)
    return [code for code in result if "." not in code or code.rsplit(".", 1)[-1] not in markets]


class _QuoteListener:
    """One bounded pending batch; a slow callback never blocks ingestion."""

    def __init__(self, callback, asynchronous):
        self.callback = callback
        self.asynchronous = asynchronous
        self._condition = threading.Condition()
        self._pending = {}
        self._closed = False
        self._thread = None

    def push(self, data):
        if not self.callback or not data:
            return
        if not self.asynchronous:
            with self._condition:
                if self._closed:
                    return
            self._call(data)
            return
        with self._condition:
            if self._closed:
                return
            self._pending.update(copy.deepcopy(data))
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name="cfquant-shared-quote", daemon=True)
                self._thread.start()
            self._condition.notify()

    def _call(self, data):
        try:
            self.callback(copy.deepcopy(data))
        except Exception:
            get_logger(__name__).exception("shared quote listener failed")

    def _run(self):
        while True:
            with self._condition:
                while not self._pending and not self._closed:
                    self._condition.wait()
                if self._closed:
                    return
                data, self._pending = self._pending, {}
            self._call(data)

    def close(self):
        with self._condition:
            self._closed = True
            self._pending.clear()
            self._condition.notify_all()


class SharedQuoteFeed:
    """Serialize physical subscription changes and reference-count leases.

    subscribe(scope, callback, generation) returns an opaque upstream handle.
    unsubscribe(handle) must raise on failure. Never acquire the lifecycle lock
    in an upstream callback: native APIs may invoke callbacks before returning.
    """

    def __init__(self, subscribe, unsubscribe, initial_scope=(), idle_seconds=5.0,
                 asynchronous=True, clock=None, cache_latest=True):
        self._subscribe = subscribe
        self._unsubscribe = unsubscribe
        self._base_scope = quote_scope(initial_scope)
        self._idle_seconds = max(0.0, float(idle_seconds))
        self._asynchronous = asynchronous
        self._cache_latest = cache_latest
        self._clock = clock or time.monotonic
        self._lifecycle = threading.RLock()
        self._lock = threading.RLock()
        self._leases = {}
        self._keys = {}
        self._seq = 0
        self._generation = 0
        self._quote_sequence = 0
        self._handle = None
        self._scope = []
        self._cache = {}
        self._pending_initial = {}
        self._state = "idle"
        self._error = ""
        self._timer = None
        self._closed = False
        self._last_received = None
        self.changed = threading.Event()

    def acquire(self, key, codes, callback=None, purpose="user"):
        codes = quote_scope(codes)
        if not key or (callback is not None and not callable(callback)):
            raise ValueError("a lease key and callable callback are required")
        with self._lifecycle:
            with self._lock:
                if self._closed:
                    raise RuntimeError("shared quote feed is closed")
                self._cancel_timer()
                if key in self._keys:
                    lease_id = self._keys[key]
                    if self._leases[lease_id]["codes"] != codes:
                        raise ValueError("lease key already used with another scope")
                    existing = True
                else:
                    self._seq += 1
                    lease_id = self._seq
                    self._leases[lease_id] = dict(key=key, codes=codes, purpose=purpose,
                                                 listener=_QuoteListener(callback, self._asynchronous))
                    self._keys[key] = lease_id
                    existing = False
                wanted = quote_scope_union(self._base_scope, self._scope, *[
                    row["codes"] for row in self._leases.values()])
            try:
                if self._handle is None or wanted != self._scope or self._state != "live":
                    self._replace(wanted)
            except BaseException:
                if not existing:
                    with self._lock:
                        row = self._leases.pop(lease_id)
                        self._keys.pop(key, None)
                        row["listener"].close()
                raise
            return lease_id

    def release(self, lease_id):
        with self._lifecycle:
            with self._lock:
                row = self._leases.get(lease_id)
                if row is None:
                    return False
                last = len(self._leases) == 1
            # For synchronous release, preserve the lease if native unsubscribe
            # fails. A caller can retry without losing the resource handle.
            if last and self._idle_seconds == 0:
                self._stop_upstream()
            with self._lock:
                row = self._leases.pop(lease_id)
                self._keys.pop(row["key"], None)
                row["listener"].close()
                if not self._leases and self._idle_seconds:
                    self._cancel_timer()
                    self._timer = threading.Timer(self._idle_seconds, self.release_idle)
                    self._timer.daemon = True
                    self._timer.start()
            return True

    def release_idle(self):
        with self._lifecycle:
            with self._lock:
                self._cancel_timer()
                if self._leases:
                    return False
            try:
                self._stop_upstream()
                return True
            except Exception as error:
                with self._lock:
                    self._error = str(error)
                    if not self._closed:
                        self._timer = threading.Timer(max(1.0, self._idle_seconds), self.release_idle)
                        self._timer.daemon = True
                        self._timer.start()
                return False

    def reconnect(self):
        """Replace once after a verified upstream session loss, for all leases."""
        with self._lifecycle:
            with self._lock:
                if self._closed or not self._leases:
                    return False
                wanted = quote_scope_union(self._base_scope, self._scope, *[
                    row["codes"] for row in self._leases.values()])
            self._replace(wanted)
            return True

    def upstream_lost(self):
        """Invalidate data immediately; retain the handle until cleanup succeeds."""
        with self._lock:
            self._state = "disconnected"
            self._cache.clear()
            self._pending_initial.clear()
            self.changed.set()

    def _replace(self, scope):
        self._stop_upstream()
        with self._lock:
            self._generation += 1
            generation = self._generation
            self._state = "subscribing"
            self._error = ""
            self._pending_initial.clear()
        try:
            handle = self._subscribe(list(scope), lambda data: self._receive(data, generation), generation)
            if handle is None or handle is False:
                raise RuntimeError("upstream did not acknowledge quote subscription")
        except BaseException as error:
            with self._lock:
                self._state = "error"
                self._error = str(error)
                self._pending_initial.clear()
                self._cache.clear()
                self.changed.set()
            raise
        with self._lock:
            self._handle = handle
            self._scope = list(scope)
            self._state = "live"
            pending, self._pending_initial = self._pending_initial, {}
        if pending:
            self._receive(pending, generation)

    def _stop_upstream(self):
        with self._lock:
            handle = self._handle
            self._state = "stopping" if handle is not None else "idle"
            self._cache.clear()
            self._pending_initial.clear()
            self.changed.set()
        if handle is not None:
            try:
                result = self._unsubscribe(handle)
                if result is False or (isinstance(result, (int, float)) and result < 0):
                    raise RuntimeError("upstream quote unsubscribe failed")
            except BaseException as error:
                with self._lock:
                    self._state = "error"
                    self._error = str(error)
                raise
        with self._lock:
            self._handle = None
            self._state = "idle"
            self._last_received = None

    def _receive(self, data, generation):
        if not isinstance(data, dict):
            return
        with self._lock:
            if self._closed or generation != self._generation:
                return
            if self._state == "subscribing" and self._cache_latest:
                self._pending_initial.update(copy.deepcopy(data))
                return
            if self._state != "live" and not (self._state == "subscribing" and not self._cache_latest):
                return
            now = self._clock()
            self._last_received = now
            listeners = [(row["listener"], row["codes"]) for row in self._leases.values()
                         if row["listener"].callback is not None]
            if not self._cache_latest and not listeners:
                # The bridge-owned subscription still drives the QMT callback,
                # but there is no recipient to copy, filter or encode data for.
                return
            changed = {}
            for code, quote in data.items():
                if not isinstance(code, str) or not isinstance(quote, dict):
                    continue
                previous = self._cache.get(code)
                old = previous["quote"] if previous else {}
                stamp, old_stamp = quote.get("time"), old.get("time")
                try:
                    if stamp is not None and old_stamp is not None and float(stamp) < float(old_stamp):
                        continue
                except (TypeError, ValueError):
                    continue
                merged = dict(old)
                merged.update(copy.deepcopy(quote))
                if self._cache_latest and previous is not None and merged == old:
                    continue
                self._quote_sequence += 1
                if self._cache_latest:
                    self._cache[code] = dict(quote=merged, received_at=time.time(), monotonic_at=now,
                                             generation=generation, sequence=self._quote_sequence)
                changed[code] = merged
            if changed:
                self.changed.set()
        for listener, codes in listeners:
            filtered = {code: quote for code, quote in changed.items() if quote_matches(code, codes)}
            listener.push(filtered)

    def snapshot(self, code, max_age=None):
        with self._lock:
            row = self._cache.get(code)
            if self._state != "live" or row is None:
                return None
            if max_age is not None and self._clock() - row["monotonic_at"] > max_age:
                return None
            return copy.deepcopy(row)

    def status(self):
        with self._lock:
            return dict(state=self._state, scope=list(self._scope), generation=self._generation,
                        consumers=len(self._leases), symbols=len(self._cache), error=self._error,
                        last_received_monotonic=self._last_received,
                        leases=[dict(lease_id=key, purpose=row["purpose"], codes=list(row["codes"]))
                                for key, row in self._leases.items()])

    def _cancel_timer(self):
        timer, self._timer = self._timer, None
        if timer:
            timer.cancel()

    def close(self):
        with self._lifecycle:
            with self._lock:
                self._closed = True
                self._cancel_timer()
                for row in self._leases.values():
                    row["listener"].close()
            self._stop_upstream()
            with self._lock:
                self._leases.clear()
                self._keys.clear()
                self._state = "closed"
# END GENERATED SHARED QUOTES

# BEGIN GENERATED MANAGED SUBSCRIPTIONS
"""Fileless, Python 3.6 compatible subscription ownership in the QMT pump."""
import json as _sub_json
import time as _sub_time
import uuid as _sub_uuid


MANAGED_SUBSCRIPTION_ACTION = 'cfquant.managed_subscription'
_SUB_PREFIX = 'cfq_sub:'
_SUB_QUOTES = ('xtdata.subscribe_quote', 'xtdata.subscribe_whole_quote',
               'xtdata.subscribe_whole_quote_latency', 'xtdata.subscribe_l2thousand',
               'xtdata.subscribe_l2thousand_queue')


def validate_subscription_spec(spec):
    action, params = spec.get('action'), spec.get('params')
    if not isinstance(params, dict):
        raise ValueError('subscription params must be an object')
    allowed = action in _SUB_QUOTES or action == 'xttrader.subscribe'
    if action == 'qmt_inner.call':
        allowed = (params.get('category') == 'market' and
                   params.get('method') in ('subscribe_quote', 'subscribe_whole_quote'))
    if action == 'qmt_inner.callbacks':
        allowed = bool(params.get('token'))
    if not allowed:
        raise ValueError('action is not a recoverable subscription: %s' % action)
    raw = _sub_json.dumps(spec, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(raw.encode('utf-8')) > 65536:
        raise ValueError('subscription specification exceeds 64 KiB')
    return raw


def _subscription_state(bridge):
    state = getattr(bridge, '_managed_subscriptions', None)
    if state is None:
        state = dict(generation=_sub_uuid.uuid4().hex, rows={})
        bridge._managed_subscriptions = state
    return state


def _subscription_release(bridge, key, row):
    row['active'] = False
    action, params = row['spec']['action'], dict(row['spec']['params'])
    msg = {'client_id': _SUB_PREFIX + key}
    if action in _SUB_QUOTES:
        if row['native_id'] is None:
            raise RuntimeError('native subscription result unknown; bridge restart required')
        result = bridge._dispatch('xtdata.unsubscribe_quote', {'subscribe_id': row['native_id']}, msg)
    elif action == 'xttrader.subscribe':
        result = bridge._dispatch('xttrader.unsubscribe', params, msg)
    else:
        result = bridge._dispatch('qmt_inner.close', {'session_id': key}, msg)
    if result is False or (isinstance(result, (int, float)) and result < 0):
        raise RuntimeError('native subscription cleanup failed')


def expire_managed_subscriptions(bridge, close=False):
    state = getattr(bridge, '_managed_subscriptions', None)
    if not state:
        return
    now = _sub_time.monotonic()
    # Bounded cleanup in the QMT request pump; failed cleanup remains fenced.
    for key, row in list(state['rows'].items())[:]:
        if not close and row['deadline'] > now:
            continue
        try:
            _subscription_release(bridge, key, row)
        except Exception as error:
            row['error'] = str(error)
            row['deadline'] = now + 10
        else:
            del state['rows'][key]
        if not close:
            break


def dispatch_managed_subscription(bridge, params, msg):
    state = _subscription_state(bridge)
    op = params.get('op')
    reply = msg.get('client_id') or msg.get('reply_channel')
    if op == 'capabilities':
        return {'version': 1, 'generation': state['generation']}
    epoch = params.get('epoch')
    if type(epoch) is not int or epoch < 1 or not reply:
        raise ValueError('subscription manager epoch and reply channel required')
    if op == 'probe':
        keys = params.get('keys', [])
        if not isinstance(keys, list) or len(keys) > 200:
            raise ValueError('at most 200 subscription keys per probe')
        result = {}
        for key in keys:
            row = state['rows'].get(key)
            if row is None:
                result[key] = {'state': 'missing'}
                continue
            if epoch < row['epoch']:
                raise ValueError('stale subscription manager epoch')
            row['epoch'], row['reply'] = epoch, reply
            if row['active']:
                row['deadline'] = _sub_time.monotonic() + 45
            result[key] = dict(state='active' if row['active'] else 'uncertain',
                               native_id=row.get('native_id'), error=row.get('error', ''))
        return {'generation': state['generation'], 'resources': result}
    key = params.get('key')
    if not isinstance(key, str) or len(key) > 128 or not key:
        raise ValueError('invalid subscription key')
    row = state['rows'].get(key)
    if row and epoch < row['epoch']:
        raise ValueError('stale subscription manager epoch')
    if op == 'release':
        if row:
            _subscription_release(bridge, key, row)
            del state['rows'][key]
        return {'state': 'released', 'generation': state['generation']}
    if op != 'ensure':
        raise ValueError('unsupported subscription operation')
    spec = params.get('spec') or {}
    signature = validate_subscription_spec(spec)
    if row:
        if row['signature'] != signature:
            raise ValueError('subscription key reused with different parameters')
        if not row['active']:
            raise RuntimeError('subscription result uncertain; awaiting resource cleanup')
        row.update(reply=reply, epoch=epoch, deadline=_sub_time.monotonic() + 45)
        return {'state': 'active', 'native_id': row.get('native_id'), 'generation': state['generation']}
    if len(state['rows']) >= 5000:
        raise RuntimeError('bridge managed subscription limit reached')
    row = dict(spec=spec, signature=signature, reply=reply, epoch=epoch, active=True,
               deadline=_sub_time.monotonic() + 45, native_id=None)
    state['rows'][key] = row  # Route synchronous first callbacks before native creation.
    native_params = dict(spec['params'])
    native_params.pop('_managed_recovery', None)
    native_params.pop('lease_timeout', None)  # This registry owns the lease.
    if spec['action'].startswith('qmt_inner.'):
        native_params['session_id'] = key
    try:
        value = bridge._dispatch(spec['action'], native_params, {'client_id': _SUB_PREFIX + key})
        if spec['action'] in _SUB_QUOTES:
            value = value.get('subscribe_id') if isinstance(value, dict) else value
        if spec['action'] in _SUB_QUOTES or spec['action'] == 'qmt_inner.call':
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
                raise RuntimeError('invalid native subscription ID')
        elif value is False or (isinstance(value, (int, float)) and value < 0):
            raise RuntimeError('native subscription rejected')
        row['native_id'] = value
    except Exception as error:
        # Do not re-execute a native call after an ambiguous failure.
        row.update(active=False, error=str(error))
        raise
    return {'state': 'active', 'native_id': value, 'generation': state['generation']}


def push_subscription_event(bridge, payload, client_id):
    """Forward an already encoded event without a second value encoding pass."""
    if not str(client_id).startswith(_SUB_PREFIX):
        return bridge.tx.push('event', payload, client_id)
    key = client_id[len(_SUB_PREFIX):]
    state = getattr(bridge, '_managed_subscriptions', {})
    row = state.get('rows', {}).get(key)
    if not row or not row['active'] or row['deadline'] <= _sub_time.monotonic():
        return
    event = loads_message(payload)
    event['data'] = dict(key=key, generation=state['generation'], epoch=row['epoch'],
                         event=event['event'], payload=event.get('data'))
    event['event'], event['client_id'] = MANAGED_SUBSCRIPTION_ACTION, row['reply']
    return bridge.tx.push('event', dumps_message(event), row['reply'])
# END GENERATED MANAGED SUBSCRIPTIONS

class NormalQmtBridge(TxTradeBridge):
    def __init__(
        self,
        context,
        ip="127.0.0.1",
        port=2049,
        token="cfquant",
        request_channel="cfquant.request",
        callback_event_channel="cfquant.callback.event",
        bridge_id="default",
        account_id="",
        show=True,
        globals_dict=None,
        schedule_timer=True,
        pump_max_count=20,
        pump_max_ms=5,
        dispatch_on_qmt_thread=False,
    ):
        super(NormalQmtBridge, self).__init__(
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
        self.request_queue = queue.Queue(maxsize=10000)
        self.recv_thread = None
        self.worker_thread = None
        self.worker_event = threading.Event()
        self.worker_source = ""
        self.worker_source_lock = threading.Lock()
        self.pump_max_count = int(pump_max_count)
        self.pump_max_ms = float(pump_max_ms)
        self.dispatch_on_qmt_thread = bool(dispatch_on_qmt_thread)
        self.coalesce_lock = threading.RLock()
        self.coalesced_requests = {}
        self.coalesce_join_count = 0
        self.coalesce_dispatch_count = 0
        self.subscription_seq = 0
        self.quote_subscriptions = {}
        self.whole_quote_publish_sub_id = None
        self.whole_quote_publish_enabled = False
        self.whole_quote_sub_id = None
        self.schedule_key = None
        self.callback_event_channel = callback_event_channel
        self.bridge_id = bridge_id or "default"
        self.schedule_timer = bool(schedule_timer)
        self.dispatch_lock = threading.RLock()
        self._telemetry_lock = threading.RLock()
        self._callback_total = 0
        self._callback_counts = {}
        self._quote_callback_batches = 0
        self._quote_callback_symbols = 0
        self._quote_distribution_batches = 0
        self._quote_distribution_symbols = 0
        self._last_callback_at = 0.0
        self._last_quote_callback_at = 0.0
        self._telemetry_started_at = time.time()
        self._request_completed = 0
        self._request_failed = 0
        self._request_total_ms = 0.0
        self._request_max_ms = 0.0
        self._active_request = None
        self._quote_callback_total_ms = 0.0
        self._quote_push_failed = 0

    def start(self):
        if self.running:
            return self
        self.running = True
        SocketTransport = self._transport_factory()
        self.tx = SocketTransport(self.ip, self.port, self.token)
        self.tx.start_tx()
        self.tx.start_txg(self.request_channel)
        self.recv_thread = threading.Thread(target=self._recv_loop)
        self.recv_thread.daemon = True
        self.recv_thread.start()
        self._log(
            "normal bridge started TCP=%s:%s request_channel=%s"
            % (self.ip, self.port, self.request_channel)
        )
        self._publish_runtime_report("start")
        return self

    def set_context(self, context):
        self.context = context
        if self.account_id:
            self._set_context_account(self.account_id, self.account_type)
        self._enable_auto_trade_callback()
        if self.dispatch_on_qmt_thread:
            self._log("normal bridge QMT-thread dispatch enabled")
        else:
            self._start_worker_thread(context)
        if self.schedule_timer:
            self._schedule_timer()
        self._subscribe_internal_whole_quote()
        if self.dispatch_on_qmt_thread:
            dispatch_source = "QMT timer/handlebar callbacks" if self.schedule_timer else "QMT caller thread callbacks"
            self._log("normal bridge requests are consumed by %s" % dispatch_source)
        else:
            self._log("normal bridge worker is released by quote/timer/handlebar callbacks")
        self._log("normal bridge context ready")
        self._publish_runtime_report("context_ready")

    def close(self):
        self.running = False
        self.worker_event.set()
        self._close_quote_subscriptions()
        if self.context is not None and self.schedule_key:
            try:
                self.context.cancel_schedule_run(self.schedule_key)
            except Exception:
                pass
        super(NormalQmtBridge, self).close()

    def _recv_loop(self):
        while self.running:
            try:
                raw = self.tx.Q.get()
                if raw is None:
                    break
                self._handle_raw_from_thread(raw)
            except Exception as e:
                if self.running:
                    self._log("normal bridge recv error: %s" % e)
                time.sleep(0.05)

    def _handle_raw_from_thread(self, raw):
        dequeued_at = time.time()
        msg = loads_message(raw)
        if not msg or msg.get("type") != "request":
            return
        msg["_received_monotonic"] = time.perf_counter()
        msg["_received_at"] = getattr(raw, "received_at", dequeued_at)
        msg["_dequeued_at"] = dequeued_at
        msg["_pipe_received"] = getattr(raw, "received_monotonic", None)
        action = msg.get("action")
        if action == "cfquant.ping":
            self._send_response(msg, {"pong": True, "ts": time.time(), "request_channel": self.request_channel})
            return
        if action == "cfquant.status":
            self._send_response(msg, self._status())
            return
        if action in ("cfquant.strategy.control", "cfquant.account_subscription_status"):
            try:
                self._send_response(msg, self._dispatch(action, msg.get("params") or {}, msg))
            except Exception as error:
                self._send_error(msg, error)
            return
        if self._try_enqueue_coalesced_request(msg):
            return
        try:
            self.request_queue.put_nowait((msg, time.time(), None))
            self._release_worker("enqueue")
            if not (action == "xttrader.subscribe" and (msg.get("params") or {}).get("subscription_renewal") is True):
                self._log(
                    "normal bridge request queued action=%s id=%s queue_size=%s"
                    % (msg.get("action"), msg.get("id"), self.request_queue.qsize())
                )
        except queue.Full as e:
            self._send_error(msg, e)

    def _publish_runtime_report(self, reason):
        super(NormalQmtBridge, self)._publish_runtime_report(reason)
        if self.tx is None or not self.callback_event_channel:
            return
        try:
            data = self._runtime_info()
            data.update({
                "reason": reason,
                "transport": data.get("transport") or ("lite" if not self.port else "socket"),
                "transport_mode": data.get("transport_mode") or ("lite" if not self.port else "socket"),
                "runtime_mode": data.get("runtime_mode") or ("lite_extreme_pipe" if not self.port else "socket"),
                "channel_key": "normal",
                "callback_event_channel": self.callback_event_channel,
            })
            payload = pack_event(
                "cfquant.runtime",
                data=data,
                client_id=self.callback_event_channel,
                meta={
                    "bridge_id": self.bridge_id,
                    "account_id": self.account_id,
                    "source": "qmt_runtime_report",
                },
            )
            result = self.tx.push("event", payload, self.callback_event_channel)
            if isinstance(result, dict):
                try:
                    code = int(result.get("code", 0) or 0)
                except Exception:
                    code = 0
                if code != 0:
                    raise RuntimeError(result.get("msg") or result)
            record_success = globals().get("_record_lite_runtime_report_success")
            if callable(record_success):
                record_success(reason)
            self._log("normal bridge runtime report sent version=%s reason=%s" % (data.get("core_version") or "-", reason))
        except Exception as e:
            record_error = globals().get("_record_lite_runtime_report_error")
            if callable(record_error):
                record_error(reason, e)
            self._log("normal bridge runtime report failed:%s" % e)

    def _start_worker_thread(self, context):
        if self.worker_thread is not None and self.worker_thread.is_alive():
            return
        self.context = context
        self.worker_thread = threading.Thread(target=self._worker_loop, args=(context,))
        self.worker_thread.daemon = True
        self.worker_thread.start()
        self._log("normal bridge worker thread started in init context")

    def _handle_quote_subscribe(self, msg, kind):
        params = msg.get("params") or {}
        if params.get("start_time") or params.get("end_time") or params.get("count", 0) != 0:
            self._get_market_data_ex(dict(params, stock_list=[params.get("stock_code", "")]))
        return self._subscribe_native_quote(msg, kind, "subscribe_quote")

    def _handle_whole_quote_publish_subscribe(self, msg):
        return self._subscribe_native_quote(msg, "whole_quote", "subscribe_whole_quote")

    def _handle_quote_unsubscribe(self, msg):
        params = msg.get("params") or {}
        sub_id = params.get("subscribe_id")
        if params.get("shared_lease_key"):
            matches = [key for key, row in self.quote_subscriptions.items()
                       if row.get("shared_lease_key") == params["shared_lease_key"]]
            if not matches:
                return True
            sub_id = matches[0]
        try:
            sub_id = int(sub_id)
        except (TypeError, ValueError):
            pass
        sub = self.quote_subscriptions.get(sub_id)
        if sub and "internal_subscribe_id" in sub:
            if sub.get("shared_whole"):
                result = self._get_whole_quote_feed().release(sub["shared_lease_id"])
            else:
                result = self._get_callable("unsubscribe_quote")(sub["internal_subscribe_id"])
            if result is False or (isinstance(result, (int, float)) and result < 0):
                raise RuntimeError("QMT unsubscribe_quote failed: %r" % (result,))
        self.quote_subscriptions.pop(sub_id, None)
        whole_ids = [key for key, row in self.quote_subscriptions.items() if row.get("kind") == "whole_quote"]
        self.whole_quote_publish_enabled = bool(whole_ids)
        self.whole_quote_publish_sub_id = whole_ids[-1] if whole_ids else None
        self._log("normal bridge quote unsubscribed id=%s" % sub_id)
        return True


    def _try_enqueue_coalesced_request(self, msg):
        coalesce_key = self._coalesce_key(msg)
        if not coalesce_key:
            return False
        received_at = time.time()
        action = msg.get("action")
        with self.coalesce_lock:
            current = self.coalesced_requests.get(coalesce_key)
            if current is not None:
                current["waiters"].append((msg, received_at))
                self.coalesce_join_count += 1
                self._log(
                    "normal bridge request coalesced action=%s id=%s waiters=%s"
                    % (action, msg.get("id"), len(current["waiters"]))
                )
                return True
            entry = {
                "key": coalesce_key,
                "action": action,
                "primary_id": msg.get("id"),
                "waiters": [(msg, received_at)],
            }
            self.coalesced_requests[coalesce_key] = entry
        try:
            self.request_queue.put_nowait((msg, received_at, coalesce_key))
            self._release_worker("enqueue")
            self._log(
                "normal bridge request queued action=%s id=%s queue_size=%s coalesced=1"
                % (action, msg.get("id"), self.request_queue.qsize())
            )
            return True
        except queue.Full as e:
            with self.coalesce_lock:
                if self.coalesced_requests.get(coalesce_key) is entry:
                    self.coalesced_requests.pop(coalesce_key, None)
            self._send_error(msg, e)
            return True

    def _coalesce_key(self, msg):
        action = msg.get("action")
        if action not in COALESCED_QUERY_ACTIONS:
            return None
        params = msg.get("params") or {}
        try:
            params_key = json.dumps(params, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
        except Exception:
            params_key = repr(params)
        return "%s|%s" % (action, params_key)

    def pump(self):
        if self.dispatch_on_qmt_thread:
            return self._drain_requests("pump")
        self._release_worker("pump")
        return self.request_queue.qsize()

    def on_timer(self, *args, **kwargs):
        if self.dispatch_on_qmt_thread:
            self._drain_requests("timer")
            return
        self._release_worker("timer")

    def _release_worker(self, source):
        with self.worker_source_lock:
            self.worker_source = source
        self.worker_event.set()

    def _worker_loop(self, context=None):
        if context is not None:
            self.context = context
        while self.running:
            self.worker_event.wait(0.5)
            if not self.running:
                break
            if not self.worker_event.is_set():
                continue
            self.worker_event.clear()
            with self.worker_source_lock:
                source = self.worker_source or "unknown"
            try:
                self._drain_requests(source)
                if not self.request_queue.empty():
                    self.worker_event.set()
            except Exception as e:
                self._log("normal bridge worker error source=%s error=%s" % (source, e))


    def _drain_requests(self, source):
        with self.dispatch_lock:
            expire_managed_subscriptions(self)
            self._expire_whole_quote_leases()
            self._poll_sync_order_responses()
            start = time.perf_counter()
            count = 0
            while self.running and count < self.pump_max_count:
                if self.pump_max_ms > 0 and (time.perf_counter() - start) * 1000 >= self.pump_max_ms:
                    break
                try:
                    item = self.request_queue.get_nowait()
                except queue.Empty:
                    break
                msg, received_at, coalesce_key = self._queue_item_parts(item)
                self._active_request = (str(msg.get("action") or ""), time.perf_counter())
                try:
                    if coalesce_key:
                        self._drain_coalesced_request(source, msg, received_at, coalesce_key)
                    else:
                        self._drain_single_request(source, msg, received_at)
                finally:
                    self._active_request = None
                count += 1
            return count

    def _queue_item_parts(self, item):
        try:
            if len(item) == 3:
                return item
        except Exception:
            pass
        msg, received_at = item
        return msg, received_at, None

    def _defer_sync_order_response(self, msg):
        # Keep the RPC open, but return control to QMT so it can process the
        # submitted order and deliver callbacks on this same thread.
        params = dict(msg.get("params") or {})
        account = params.get("account") or {}
        account_id = account.get("account_id") or params.get("account_id") or self.account_id
        account_type = self._account_type_name(account.get("account_type") or params.get("account_type"))
        remark = prepare_order_remark(params, msg.get("id", "tx_order"))
        strategy = params.get("strategy_name", "")
        try:
            wait = max(0.0, float(params.get("find_order_wait", os.environ.get("CFQUANT_ORDER_ID_WAIT_SECONDS", 2.0)) or 0))
        except (TypeError, ValueError):
            wait = 2.0
        record = self._register_pending_sync_order(
            account_id, account_type, params.get("stock_code", params.get("code", "")), remark, strategy, None,
        )
        try:
            result = self._order_stock(params, msg, resolve_order_id=False, trust_request_order_id=False)
            if self._is_failed_order_result(result.get("request_result")):
                self._discard_pending_sync_order(record)
                self._send_response(msg, result)
                return
            record.update({
                "previous_order_id": result.get("previous_order_id"),
                "response_msg": msg,
                "response_result": result,
                "lookup_params": dict(params, find_order_wait=0),
                "deadline": time.monotonic() + wait,
            })
            self._log("sync order awaiting confirmation id=%s; QMT thread released" % msg.get("id"))
        except Exception:
            self._discard_pending_sync_order(record)
            raise

    def _poll_sync_order_responses(self):
        with self.pending_sync_orders_lock:
            pending = [item for item in self.pending_sync_orders if "response_msg" in item]
        for record in pending:
            try:
                if (
                    not record.get("callback_seen_at")
                    and time.monotonic() < record["deadline"]
                ):
                    # Do not query the complete QMT order history until the
                    # matching callback has indicated that the new row exists.
                    continue
                order_id = self._find_order_id(
                    record["account_id"], record["account_type"], record["order_remark"],
                    record["strategy_name"], record.get("previous_order_id"), record["lookup_params"], record,
                )
                if order_id is None and time.monotonic() < record["deadline"]:
                    continue
                result = dict(record["response_result"], order_id=order_id if order_id is not None else -1)
                if order_id is not None:
                    self._remember_order_request(record["account_id"], record["stock_code"],
                                                 record["order_remark"], record["strategy_name"], order_id=order_id)
                else:
                    self._log("sync order confirmation timeout id=%s callback_sysid=%s lookup_error=%s; submission not retried"
                              % (record["response_msg"].get("id"), record.get("callback_order_sysid", ""),
                                 record.get("lookup_error", "")))
                self._discard_pending_sync_order(record)
                self._send_response(record["response_msg"], result)
            except Exception as error:
                self._discard_pending_sync_order(record)
                self._send_error(record["response_msg"], error)

    def _drain_single_request(self, source, msg, received_at):
        try:
            if request_expired(msg):
                self._expired_requests = getattr(self, "_expired_requests", 0) + 1
                self._send_error(msg, TimeoutError("read-only request expired before QMT execution"))
                return
            if self.dispatch_on_qmt_thread and msg.get("action") == "xttrader.order_stock":
                self._defer_sync_order_response(msg)
                return
            result = self._dispatch(msg.get("action"), msg.get("params") or {}, msg)
            self._send_response(msg, result)
            if not (msg.get("action") == "xttrader.subscribe" and (msg.get("params") or {}).get("subscription_renewal") is True):
                self._log(
                    "normal bridge worker response source=%s action=%s id=%s total_ms=%.2f"
                    % (source, msg.get("action"), msg.get("id"), (time.time() - received_at) * 1000)
                )
        except Exception as e:
            self._log(
                "normal bridge worker request_error source=%s action=%s id=%s error=%s"
                % (source, msg.get("action"), msg.get("id"), e)
            )
            self._send_error(msg, e)


    def _drain_coalesced_request(self, source, msg, received_at, coalesce_key):
        def share_timing(waiter):
            if not msg.get("_response_meta") or not str(msg.get("action", "")).startswith("xttrader.query_stock_"):
                return
            # Only execution is shared. Each waiter arrived independently.
            timing = dict(msg["_response_meta"]["timing"]["qmt"])
            timing.update(coalesced_request_id=msg.get("id"), received_at=waiter.get("_received_at"),
                          dequeued_at=waiter.get("_dequeued_at"))
            timing.pop("receive_queue_ms", None)
            received = waiter.get("_received_monotonic")
            if received is not None:
                timing["queue_ms"] = round(max(0.0, dispatch_started - received) * 1000, 3)
                if waiter.get("_pipe_received") is not None:
                    timing["receive_queue_ms"] = round((received - waiter["_pipe_received"]) * 1000, 3)
            waiter["_response_meta"] = {"timing": {"qmt": timing}}

        response_waiters = None
        counted = False
        try:
            with self.coalesce_lock:
                entry = self.coalesced_requests.get(coalesce_key)
                waiters = entry["waiters"] if entry else [(msg, received_at)]
                expired, active = [], []
                for item in waiters:
                    (expired if request_expired(item[0]) else active).append(item)
                if entry is not None:
                    entry["waiters"] = active
                    if not active:
                        self.coalesced_requests.pop(coalesce_key, None)
            for waiter, _ in expired:
                self._expired_requests = getattr(self, "_expired_requests", 0) + 1
                self._send_error(waiter, TimeoutError("read-only request expired before QMT execution"))
            if not active:
                return
            msg = active[0][0]
            dispatch_started = time.perf_counter()
            result = self._dispatch(msg.get("action"), msg.get("params") or {}, msg)
            with self.coalesce_lock:
                entry = self.coalesced_requests.pop(coalesce_key, None)
                self.coalesce_dispatch_count += 1
                counted = True
            waiters = entry.get("waiters", []) if entry else [(msg, received_at)]
            response_waiters = list(waiters)
            encoded_result = encode_response_result(result)
            while response_waiters:
                waiter_msg, _ = response_waiters[0]
                share_timing(waiter_msg)
                self._send_response(waiter_msg, result, encoded_result=encoded_result)
                response_waiters.pop(0)
            self._log(
                "normal bridge worker coalesced_response source=%s action=%s id=%s waiters=%s total_ms=%.2f"
                % (source, msg.get("action"), msg.get("id"), len(waiters), (time.time() - received_at) * 1000)
            )
        except Exception as e:
            with self.coalesce_lock:
                entry = self.coalesced_requests.pop(coalesce_key, None)
                if not counted:
                    self.coalesce_dispatch_count += 1
            waiters = entry.get("waiters", []) if entry else (response_waiters if response_waiters is not None else [(msg, received_at)])
            self._log(
                "normal bridge worker coalesced_error source=%s action=%s id=%s waiters=%s error=%s"
                % (source, msg.get("action"), msg.get("id"), len(waiters), e)
            )
            for waiter_msg, _ in waiters:
                share_timing(waiter_msg)
                self._send_error(waiter_msg, e)


    def _on_whole_quote(self, data):
        callback_at_ms = time.time() * 1000.0
        self._release_worker("whole_quote")
        # Keep QMT's local wake-up callback alive, but freeze/encode only on demand.
        if self.tx is None or not getattr(self.tx, 'quote_demand_active', lambda: False)():
            return
        if self.tx is not None and isinstance(data, dict) and data:
            self._channel_quote_sequence = getattr(self, '_channel_quote_sequence', 0) + 1
            payload = dict(schema='cfquant.quote_latency.v1', quotes=data,
                           bridge_id=self.bridge_id, sequence=self._channel_quote_sequence,
                           generation=str(self.started_at),
                           qmt_callback_at_ms=callback_at_ms)
            try:
                event = pack_quote_latency_event('all_gp_hq', payload, 'all_gp_hq')
            except (TypeError, ValueError):
                payload['quotes'] = quote_plain(data)
                payload['qmt_push_at_ms'] = time.time() * 1000.0
                event = pack_event('all_gp_hq', payload, 'all_gp_hq')
            target = 'all_gp_hq' if hasattr(self.tx, 'pipe_name') else 'cfquant.center.quotes'
            result = self.tx.push('event', event, target)
            if isinstance(result, dict) and result.get('code', 0) < 0:
                self._log('whole quote channel publish failed: %s' % result.get('msg'))


    def _on_timer(self, *args, **kwargs):
        self.on_timer(*args, **kwargs)

    def _subscribe_internal_whole_quote(self):
        if self.context is None or self.whole_quote_sub_id:
            return
        try:
            self.whole_quote_sub_id = self._get_whole_quote_feed().acquire(
                "internal-worker", ["SH", "SZ", "BJ"], purpose="worker")
            self._log("normal bridge internal whole quote subscribed id=%s" % self.whole_quote_sub_id)
        except Exception as e:
            self._log("normal bridge internal whole quote subscribe failed: %s" % e)


    def _schedule_timer(self):
        if self.context is None or self.schedule_key:
            return
        try:
            first_time = dt.datetime.now() + dt.timedelta(seconds=1)
            self.schedule_key = self.context.schedule_run(
                self._on_timer,
                first_time,
                repeat_times=-1,
                interval=dt.timedelta(milliseconds=500),
                name="cfquant_normal_bridge_pump",
            )
            self._log("normal bridge timer scheduled key=%s" % self.schedule_key)
        except Exception as e:
            self._log("normal bridge timer schedule failed: %s" % e)

    def _send_response(self, msg, result, encoded_result=None):
        self._record_request_completed(msg, False)
        client_id = msg.get("client_id") or msg.get("reply_channel")
        if not client_id:
            return
        response = pack_response(msg.get("id"), ok=True, result=result, meta=msg.get("_response_meta"), encoded_result=encoded_result)
        self.tx.push("response", response, client_id)


    def _send_error(self, msg, error):
        self._record_request_completed(msg, True)
        client_id = msg.get("client_id") or msg.get("reply_channel")
        if not client_id:
            return
        if (not msg.get("_response_meta") and str(msg.get("action", "")).startswith("xttrader.query_stock_")
                and str(error) == "read-only request expired before QMT execution"):
            received = msg.get("_received_monotonic")
            msg["_response_meta"] = {"timing": {"qmt": {
                "available": True, "executed": False, "native_ms": 0.0, "execute_ms": 0.0,
                "received_at": msg.get("_received_at"), "dequeued_at": msg.get("_dequeued_at"),
                "queue_ms": round((time.perf_counter() - received) * 1000, 3) if received is not None else None,
            }}}
        self._log(
            "normal bridge send_error action=%s id=%s client_id=%s error=%s"
            % (msg.get("action"), msg.get("id"), client_id, error)
        )
        response = pack_response(msg.get("id"), ok=False, error=error, meta=msg.get("_response_meta"))
        self.tx.push("response", response, client_id)

    def publish_callback_event(self, event_name, obj):
        if self.tx is None:
            return
        if event_name == "trader:on_stock_order":
            data = self._format_trade_detail(obj, "order")
        elif event_name == "trader:on_stock_trade":
            data = self._format_trade_detail(obj, "deal")
        else:
            data = self._callback_object_to_dict(obj)
        cancel = cancel_failure_data(data) if event_name == "trader:on_order_error" else None
        if cancel is not None:
            event_name, data = "trader:on_cancel_error", cancel
        account_id = self._callback_account_id(obj, data)
        account_type = self._callback_account_type(obj, data)
        if account_id:
            data.setdefault("account_id", account_id)
        if account_type:
            data.setdefault("account_type", account_type)
        if cancel is not None:
            self.order_callback_cache.enrich_cancel(data, self._account_type_name(account_type))
            account_type = account_type or data.get("account_type")
        elif event_name in ("trader:on_stock_order", "trader:on_stock_trade", "trader:on_order_error", "trader:on_cancel_error", "trader:on_order_stock_async_response", "trader:on_cancel_order_stock_async_response"):
            self._enrich_order_request_fields(data)
        if event_name == "trader:on_stock_order":
            self._resolve_pending_sync_order_callback(data)
            self._handle_async_order_callback(data)
            self._remember_order_callback_fields(data)
        restore_strategy_name(data)
        payload = {
            "type": "event",
            "event": event_name,
            "account_id": account_id,
            "account_type": account_type,
            "bridge_id": self.bridge_id,
            "source": "CFQUANT",
            "ts": int(time.time() * 1000),
            "data": data,
        }
        self.tx.push("event", json.dumps(payload, ensure_ascii=False), self.callback_event_channel)
        if account_id:
            self._send_trader_event_to_account(account_id, event_name.replace("trader:", "", 1), data, account_type=account_type or None)
        self._log("normal bridge callback event sent event=%s account=%s" % (event_name, account_id or "-"))

    def _callback_object_to_dict(self, obj):
        fields = [
            "account_id",
            "accountID",
            "account_type",
            "m_strAccountID",
            "m_strAccountId",
            "m_strAccount",
            "m_accountID",
            "m_nAccountType",
            "m_strAccountType",
            "fund_account",
            "m_strFundAccount",
            "order_source",
            "source",
            "stock_code",
            "orderCode",
            "code",
            "market",
            "exchange_id",
            "m_strMarket",
            "m_strStockCode",
            "order_id",
            "order_ref",
            "order_sysid",
            "order_type",
            "order_volume",
            "price",
            "price_type",
            "user_order_id",
            "client_order_id",
            "order_remark",
            "remark",
            "strategy_name",
            "strategyName",
            "modelPrice",
            "modelVolume",
            "opType",
            "orderType",
            "prType",
            "trade_id",
            "deal_id",
            "trade_time",
            "deal_time",
            "trade_amount",
            "traded_amount",
            "volume",
            "traded_volume",
            "traded_price",
            "commission",
            "seq",
            "request_id",
            "result",
            "cancel_result",
            "success",
            "apply_id",
            "available",
            "cash",
            "frozen",
            "frozen_cash",
            "frozen_balance",
            "balance",
            "total_asset",
            "fetch_balance",
            "market_value",
            "position_profit",
            "open_price",
            "position_cost",
            "avg_price",
            "can_use_volume",
            "frozen_volume",
            "on_road_volume",
            "yesterday_volume",
            "last_price",
            "profit_rate",
            "stock_holder",
            "secu_account",
            "branch_id",
            "branch_name",
            "error_id",
            "error_code",
            "error_msg",
            "message",
            "msg",
            "error",
            "m_strStatus",
            "m_strInstrumentID",
            "m_strExchangeID",
            "m_strMarket",
            "m_strStockCode",
            "m_nMarket",
            "m_strInstrumentName",
            "m_nOrderType",
            "m_nBusinessType",
            "m_nDirection",
            "m_nOffsetFlag",
            "m_nVolumeTotalOriginal",
            "m_nVolumeTraded",
            "m_nTradedVolume",
            "m_nVolume",
            "m_nPosition",
            "m_nCanUseVolume",
            "m_nAvailableVolume",
            "m_nFrozenVolume",
            "m_nFreezeVolume",
            "m_nOnRoadVolume",
            "m_nUncomeVolume",
            "m_nYesterdayVolume",
            "m_nYdPosition",
            "m_nPriceType",
            "m_nOrderPriceType",
            "m_dLimitPrice",
            "m_dOrderPrice",
            "m_dPrice",
            "m_dTradedPrice",
            "m_dTradeAmount",
            "m_dCommission",
            "m_dComssion",
            "m_dBalance",
            "m_dAssureAsset",
            "m_dEnableBalance",
            "m_dFrozenCash",
            "m_dFrozenBalance",
            "m_dInstrumentValue",
            "m_dMarketValue",
            "m_dStockValue",
            "m_dFetchBalance",
            "m_dTotalDebit",
            "m_dAvailable",
            "m_dPositionProfit",
            "m_dLastPrice",
            "m_dProfitRate",
            "m_dOpenPrice",
            "m_dPositionCost",
            "m_dAvgPrice",
            "m_dAveragePrice",
            "m_strRemark",
            "m_strOrderRemark",
            "m_strStrategyName",
            "m_strTradeID",
            "m_strDealID",
            "m_nTradeID",
            "m_nDealID",
            "m_strTradeTime",
            "m_strDealTime",
            "m_nTradeTime",
            "m_nDealTime",
            "m_strTradeDate",
            "m_strDealDate",
            "m_strOrderSysID",
            "m_strOrderID",
            "m_nOrderID",
            "m_strOrderRef",
            "m_nRef",
            "m_nOrderStatus",
            "m_strOrderStatus",
            "m_nOrderState",
            "m_strStatusMsg",
            "m_nErrorID",
            "m_strErrorMsg",
            "m_strCancelInfo",
            "m_strMsg",
            "m_strError",
            "m_nSeq",
            "m_nCancelResult",
            "m_bSuccess",
            "m_strApplyID",
            "m_strApplyId",
            "m_strStockHolder",
            "m_strShareholderID",
            "m_strShareHolder",
            "m_strSecuAccount",
            "m_strSecurityAccount",
            "m_strStockAccount",
            "m_strBranchID",
            "m_nBranchID",
            "m_strBranch",
            "m_nBranch",
            "m_strBranchName",
            "m_strOrderTime",
            "m_strEntrustTime",
            "m_strInsertTime",
            "m_nOrderTime",
            "m_nEntrustTime",
            "m_nInsertTime",
            "m_strOrderDate",
            "m_strEntrustDate",
            "m_strTradingDay",
        ]
        data = {}
        for field in fields:
            value = self._get_value(obj, field)
            if value is not None:
                data[field] = value
        code = data.get("m_strInstrumentID") or data.get("m_strStockCode") or data.get("code")
        market = (
            data.get("m_strExchangeID")
            or data.get("m_strMarket")
            or data.get("market")
            or data.get("exchange_id")
            or data.get("m_nMarket")
        )
        if code and market and not data.get("stock_code"):
            data["stock_code"] = "%s.%s" % (code, self._callback_market_suffix(market))
        source_text = " ".join(str(item or "") for item in (
            data.get("order_source"),
            data.get("source"),
            data.get("order_remark"),
            data.get("remark"),
            data.get("strategy_name"),
            data.get("m_strRemark"),
            data.get("m_strOrderRemark"),
            data.get("m_strStrategyName"),
        )).strip().lower()
        data["order_source"] = "cfquant" if "cfquant" in source_text else "other"
        return data

    def _callback_market_suffix(self, value):
        text = str(value or "").strip().upper()
        aliases = {
            "0": "SH", "SH": "SH", "SSE": "SH", "SHSE": "SH",
            "1": "SZ", "SZ": "SZ", "SZSE": "SZ",
            "70": "BJ", "BJ": "BJ", "BSE": "BJ",
            "3": "SF", "SF": "SF", "SHFE": "SF", "SHF": "SF",
            "4": "DF", "DF": "DF", "DCE": "DF", "DLCE": "DF",
            "5": "ZF", "ZF": "ZF", "CZCE": "ZF", "ZCE": "ZF",
            "2": "IF", "IF": "IF", "CFFEX": "IF", "CFX": "IF",
            "6": "INE", "INE": "INE",
            "75": "GF", "GF": "GF", "GFEX": "GF",
            "7": "SHO", "SHO": "SHO", "SSEOPTION": "SHO", "SSE_OPTION": "SHO",
            "67": "SZO", "SZO": "SZO", "SZSEOPTION": "SZO", "SZSE_OPTION": "SZO",
        }
        return aliases.get(text, text)
    def _callback_account_id(self, obj, data):
        for key in ("account_id", "m_strAccountID", "m_strAccountId", "m_strAccount", "m_accountID"):
            value = data.get(key)
            if value:
                return str(value).strip()
        for name in ("account_id", "m_strAccountID", "m_strAccountId", "m_strAccount", "m_accountID"):
            value = self._get_value(obj, name)
            if value:
                return str(value).strip()
        return str(self.account_id or "").strip()

    def _callback_account_type(self, obj, data):
        candidates = [
            data.get("account_type") if isinstance(data, dict) else None,
            data.get("m_nAccountType") if isinstance(data, dict) else None,
            data.get("m_strAccountType") if isinstance(data, dict) else None,
            data.get("m_nBrokerType") if isinstance(data, dict) else None,
            self._get_value(obj, "account_type"),
            self._get_value(obj, "m_nAccountType"),
            self._get_value(obj, "m_strAccountType"),
            self._get_value(obj, "m_nBrokerType"),
        ]
        for value in candidates:
            if value in (None, ""):
                continue
            text = connect_account_type(value)
            if text in ("2", "SECURITY", "SECURITY_ACCOUNT", "STOCK_ACCOUNT"):
                return "STOCK"
            if text in ("3", "CREDIT_ACCOUNT", "MARGIN"):
                return "CREDIT"
            if text in ("1", "FUTURE_ACCOUNT"):
                return "FUTURE"
            if text in ("5", "FUTURE_OPTION_ACCOUNT"):
                return "FUTURE_OPTION"
            if text in ("6", "STOCK_OPTION_ACCOUNT", "OPTION"):
                return "STOCK_OPTION"
            return text
        return ""

    def _status_extra(self):
        with self.coalesce_lock:
            coalesced_waiters = sum(len(item.get("waiters", [])) for item in self.coalesced_requests.values())
            coalesced_group_count = len(self.coalesced_requests)
        return {
            "request_queue_size": self.request_queue.qsize(),
            "request_queue_capacity": self.request_queue.maxsize,
            "expired_readonly_requests": getattr(self, "_expired_requests", 0),
            "send_queue": self.tx.send_status() if hasattr(self.tx, "send_status") else None,
            "recv_thread_alive": self.recv_thread.is_alive() if self.recv_thread else False,
            "worker_thread_alive": self.worker_thread.is_alive() if self.worker_thread else False,
            "whole_quote_sub_id": self.whole_quote_sub_id,
            "schedule_key": self.schedule_key,
            "quote_subscription_count": len(self.quote_subscriptions),
            "whole_quote_publish_enabled": self.whole_quote_publish_enabled,
            "whole_quote_publish_sub_id": self.whole_quote_publish_sub_id,
            "schedule_timer": self.schedule_timer,
            "pump_max_count": self.pump_max_count,
            "pump_max_ms": self.pump_max_ms,
            "dispatch_on_qmt_thread": self.dispatch_on_qmt_thread,
            "dispatch_thread": (
                "qmt_timer_or_handlebar"
                if self.dispatch_on_qmt_thread and self.schedule_timer
                else "qmt_caller_thread"
                if self.dispatch_on_qmt_thread
                else "worker"
            ),
            "coalesced_group_count": coalesced_group_count,
            "coalesced_waiter_count": coalesced_waiters,
            "coalesce_join_count": self.coalesce_join_count,
            "coalesce_dispatch_count": self.coalesce_dispatch_count,
            "telemetry": self._telemetry_snapshot(),
        }


    def _dispatch(self, action, params, msg):
        if action == "cfquant.shared_quote_status":
            key = params.get("shared_lease_key")
            for row in self.quote_subscriptions.values():
                if key and row.get("shared_lease_key") == key and row.get("lease_timeout"):
                    row["lease_deadline"] = time.monotonic() + row["lease_timeout"]
            return {"ready": self.context is not None, "lease_keys": [
                row["shared_lease_key"] for row in self.quote_subscriptions.values()
                if row.get("shared_lease_key")]}
        if action == "cfquant.quote_heartbeat":
            touched = []
            for sub_id in params.get("subscribe_ids", []):
                row = self.quote_subscriptions.get(int(sub_id))
                if row and row.get("client_id") == (msg.get("client_id") or msg.get("reply_channel")) and row.get("lease_timeout"):
                    row["lease_deadline"] = time.monotonic() + row["lease_timeout"]
                    touched.append(sub_id)
            return {"subscribe_ids": touched}
        if action == "xtdata.subscribe_whole_quote_latency":
            return self._subscribe_native_quote(dict(msg, params=params), "whole_quote_latency", "subscribe_whole_quote")
        if action in ("xtdata.subscribe_l2thousand", "xtdata.subscribe_l2thousand_queue"):
            return self._subscribe_native_quote(dict(msg, params=params), "thousand", action.split(".", 1)[1])
        if action in ("xtdata.subscribe_whole_quote", "xtdata.subscribe_quote", "xtdata.unsubscribe_quote"):
            msg = dict(msg, params=params)
        if action == "xtdata.subscribe_whole_quote":
            return self._handle_whole_quote_publish_subscribe(msg)
        if action == "xtdata.subscribe_quote":
            return self._handle_quote_subscribe(msg, kind="quote")
        if action == "xtdata.unsubscribe_quote":
            return self._handle_quote_unsubscribe(msg)
        return super(NormalQmtBridge, self)._dispatch(action, params, msg)

    def _close_quote_subscriptions(self):
        with self.dispatch_lock:
            internal_ids = [sub["internal_subscribe_id"] for sub in self.quote_subscriptions.values()
                            if "internal_subscribe_id" in sub and not sub.get("shared_whole")]
            feed = getattr(self, "_shared_whole_feed", None)
            if feed is not None:
                try:
                    feed.close()
                    self._shared_whole_feed = None
                except Exception as error:
                    self._log("normal bridge shared quote cleanup failed: %s" % error)
            self.quote_subscriptions.clear()
            self.whole_quote_publish_enabled = False
            self.whole_quote_publish_sub_id = None
            self.whole_quote_sub_id = None
            for internal_id in internal_ids:
                try:
                    self._get_callable("unsubscribe_quote")(internal_id)
                except Exception as e:
                    self._log("normal bridge quote cleanup failed id=%s error=%s" % (internal_id, e))


    def _subscribe_native_quote(self, msg, kind, method):
        params = msg.get("params") or {}
        # Retrying an acknowledged/lost RPC with the same lease key must not
        # allocate another native or logical subscription.
        lease_key = params.get("shared_lease_key")
        if lease_key and kind in ("whole_quote", "whole_quote_latency"):
            for existing_id, existing in self.quote_subscriptions.items():
                if existing.get("shared_lease_key") == lease_key and existing.get("client_id") == (msg.get("client_id") or msg.get("reply_channel")):
                    if existing.get("code_list") != params.get("code_list", params.get("stock_list", [])) or existing.get("kind") != kind:
                        raise ValueError("shared lease key already used with other subscription parameters")
                    if existing.get("lease_timeout"):
                        existing["lease_deadline"] = time.monotonic() + existing["lease_timeout"]
                    return dict(subscribe_id=existing_id, internal_subscribe_id=existing["internal_subscribe_id"],
                                callback_event=existing["callback_event"], publish_existing=False, shared=True)
        self.subscription_seq += 1
        sub_id = self.subscription_seq
        params = msg.get("params") or {}
        sub = {
            "kind": kind,
            "client_id": msg.get("client_id") or msg.get("reply_channel"),
            "code_list": params.get("code_list", params.get("stock_list", [])),
            "stock_code": params.get("stock_code", ""),
            "period": params.get("period", "1d"),
            "callback_event": params.get("callback_event") or "quote:%s" % sub_id,
            "publish_existing": False,
            "shared_lease_key": lease_key,
            "lease_timeout": 45 if params.get("lease_timeout") and kind in ("whole_quote", "whole_quote_latency") else 0,
        }
        pending = []
        if sub["lease_timeout"]:
            sub["lease_deadline"] = time.monotonic() + sub["lease_timeout"]
        callback_lock = threading.RLock()
        initializing = [True]

        def publish(payload, callback_at_ms):
            client_id = sub.get("client_id")
            if client_id:
                symbols = len(payload) if isinstance(payload, dict) else 0
                if kind == "whole_quote_latency":
                    payload = {
                        "schema": "cfquant.quote_latency.v1",
                        "qmt_callback_at_ms": callback_at_ms,
                        "qmt_push_at_ms": time.time() * 1000.0,
                        "quotes": payload,
                    }
                    try:
                        event = pack_quote_latency_event(sub["callback_event"], payload, client_id, sub_id)
                    except (TypeError, ValueError):
                        # Preserve the existing contract for NaN/Inf and unusual objects.
                        payload["quotes"] = quote_plain(payload["quotes"])
                        payload["qmt_encoding"] = "compatible_json"
                        event = pack_event(sub["callback_event"], data=payload, client_id=client_id, subscription_id=sub_id)
                elif kind == "whole_quote":
                    try:
                        event = pack_whole_quote_event(sub["callback_event"], payload, client_id, sub_id)
                    except (TypeError, ValueError):
                        event = pack_event(sub["callback_event"], data=quote_plain(payload),
                                           client_id=client_id, subscription_id=sub_id)
                else:
                    event = pack_event(sub["callback_event"], data=payload, client_id=client_id, subscription_id=sub_id)
                if initializing[0]:
                    # Freeze the snapshot before returning to native QMT, which may
                    # reuse/mutate callback objects while subscription completes.
                    pending.append((event, symbols))
                else:
                    self._push_quote_event(event, client_id, symbols)

        def callback(data):
            callback_at_ms = time.time() * 1000.0 if kind == "whole_quote_latency" else None
            if kind not in ("whole_quote", "whole_quote_latency"):
                self._record_quote_callback(data)
            with callback_lock:
                self._release_worker("quote")
                if self.quote_subscriptions.get(sub_id) is not sub or self.tx is None:
                    return
                payload = data if kind in ("whole_quote", "whole_quote_latency") else quote_callback_data(data)
                publish(payload, callback_at_ms)

        func = self._get_callable(method)
        if method in L2_THOUSAND_SUBSCRIPTIONS:
            func = require_l2_callable(func, method)
        if not callable(func):
            raise NotImplementedError("QMT %s not found" % method)
        self.quote_subscriptions[sub_id] = sub
        try:
            if kind in ("whole_quote", "whole_quote_latency"):
                feed = self._get_whole_quote_feed()
                sub["shared_lease_id"] = feed.acquire(
                    "native:%s" % sub_id, sub["code_list"], callback, purpose=kind)
                sub["shared_whole"] = True
                internal_id = feed._handle
                for row in self.quote_subscriptions.values():
                    if row.get("shared_whole"):
                        row["internal_subscribe_id"] = internal_id
            elif kind == "quote":
                internal_id = func(sub["stock_code"], sub["period"], params.get("dividend_type") or "none", "dict", callback)
            elif method == "subscribe_l2thousand":
                internal_id = func(sub["stock_code"], gear_num=params.get("gear_num"), callback=callback)
            else:
                if params.get("gear_num") is not None and params.get("price") is not None:
                    raise ValueError("gear_num and price cannot both be specified")
                internal_id = func(sub["stock_code"], callback=callback, gear_num=params.get("gear_num"), price=thousand_price(params))
            if internal_id is None or isinstance(internal_id, bool) or int(internal_id) <= 0:
                raise RuntimeError("QMT %s failed: %r" % (method, internal_id))
            sub["internal_subscribe_id"] = internal_id
        except Exception:
            self.quote_subscriptions.pop(sub_id, None)
            raise
        if kind == "whole_quote":
            self.whole_quote_publish_sub_id = sub_id
            self.whole_quote_publish_enabled = True
        with callback_lock:
            initializing[0] = False
            try:
                for event, symbols in pending:
                    self._push_quote_event(event, sub["client_id"], symbols)
            except Exception:
                self._handle_quote_unsubscribe({"params": {"subscribe_id": sub_id}})
                raise
            finally:
                pending[:] = []
        self._log("normal bridge quote subscribed id=%s kind=%s internal_id=%s" % (sub_id, kind, internal_id))
        return {
            "subscribe_id": sub_id,
            "internal_subscribe_id": internal_id,
            "callback_event": sub["callback_event"],
            "publish_existing": False,
            "shared": bool(sub.get("shared_whole")),
        }


    def _get_whole_quote_feed(self):
        feed = getattr(self, "_shared_whole_feed", None)
        if feed is None:
            feed_type = SharedQuoteFeed

            def subscribe(codes, callback, generation):
                func = self._get_callable("subscribe_whole_quote")
                if not callable(func):
                    raise NotImplementedError("QMT subscribe_whole_quote not found")
                def receive(data):
                    # This callback belongs to the bridge, even with no
                    # external consumers. It must keep waking the worker.
                    started = time.perf_counter()
                    self._record_quote_callback(data)
                    try:
                        self._on_whole_quote(data)
                        callback(data)
                    finally:
                        self._record_quote_callback_duration(started)
                native_id = self._call_variants(func, [
                    ((codes,), {"callback": receive}), ((codes, receive), {}),
                ])
                if native_id is None or isinstance(native_id, bool) or int(native_id) <= 0:
                    raise RuntimeError("QMT subscribe_whole_quote failed: %r" % (native_id,))
                return native_id

            def unsubscribe(native_id):
                result = self._get_callable("unsubscribe_quote")(native_id)
                if result is False or (isinstance(result, (int, float)) and result < 0):
                    raise RuntimeError("QMT unsubscribe_quote failed: %r" % (result,))
                return result

            feed = feed_type(subscribe, unsubscribe,
                             idle_seconds=0, asynchronous=False, cache_latest=False)
            self._shared_whole_feed = feed
        return feed


    def _expire_whole_quote_leases(self):
        now = time.monotonic()
        if now < getattr(self, "_next_quote_expiry_check", 0):
            return
        self._next_quote_expiry_check = now + 1
        expired = [key for key, row in self.quote_subscriptions.items()
                   if row.get("lease_deadline") is not None and row["lease_deadline"] < now]
        for sub_id in expired:
            try:
                self._handle_quote_unsubscribe({"params": {"subscribe_id": sub_id}})
            except Exception as error:
                self._log("expired quote lease cleanup failed: %s" % error)


    def _record_callback(self, event_name):
        name = str(event_name or "unknown")
        now = time.time()
        with self._telemetry_lock:
            self._callback_total += 1
            self._callback_counts[name] = self._callback_counts.get(name, 0) + 1
            self._last_callback_at = now


    def _record_quote_callback(self, data):
        symbols = len(data) if isinstance(data, dict) else 0
        now = time.time()
        with self._telemetry_lock:
            self._quote_callback_batches += 1
            self._quote_callback_symbols += symbols
            self._last_quote_callback_at = now


    def _push_quote_event(self, event, client_id, symbols):
        try:
            result = push_subscription_event(self, event, client_id)
        except Exception:
            with self._telemetry_lock:
                self._quote_push_failed += 1
            raise
        failed = isinstance(result, dict) and result.get("code", 0) < 0
        with self._telemetry_lock:
            if failed:
                self._quote_push_failed += 1
            else:
                self._quote_distribution_batches += 1
                self._quote_distribution_symbols += symbols
        return result


    def _record_quote_callback_duration(self, started):
        elapsed = (time.perf_counter() - started) * 1000
        with self._telemetry_lock:
            self._quote_callback_total_ms += elapsed


    def _record_request_completed(self, msg, failed):
        if msg.get("action") in ("cfquant.status", "cfquant.ping"):
            return
        received = msg.get("_received_monotonic")
        if received is None:
            return
        elapsed = max(0.0, time.perf_counter() - received) * 1000
        with self._telemetry_lock:
            self._request_completed += 1
            self._request_failed += int(failed)
            self._request_total_ms += elapsed
            self._request_max_ms = max(self._request_max_ms, elapsed)


    def _telemetry_snapshot(self):
        with self._telemetry_lock:
            data = {
                "schema": 1,
                "pid": os.getpid(),
                "started_at": self._telemetry_started_at,
                "sampled_at": time.time(),
                "sample_monotonic": time.perf_counter(),
                "callback_total": self._callback_total,
                "callback_counts": dict(self._callback_counts),
                "quote_callback_batches": self._quote_callback_batches,
                "quote_callback_symbols": self._quote_callback_symbols,
                "quote_distribution_batches": self._quote_distribution_batches,
                "quote_distribution_symbols": self._quote_distribution_symbols,
                "last_callback_at": self._last_callback_at,
                "last_quote_callback_at": self._last_quote_callback_at,
                "request_completed": self._request_completed,
                "request_failed": self._request_failed,
                "request_total_ms": self._request_total_ms,
                "request_max_ms": self._request_max_ms,
                "quote_callback_total_ms": self._quote_callback_total_ms,
                "quote_push_failed": self._quote_push_failed,
            }
        # Only in-memory state is read here, including from the Pipe heartbeat
        # thread. Never acquire dispatch_lock or invoke a native QMT API.
        with self.request_queue.mutex:
            data["request_queue_size"] = len(self.request_queue.queue)
            data["request_queue_capacity"] = self.request_queue.maxsize
            first = self.request_queue.queue[0] if self.request_queue.queue else None
        received = first[0].get("_received_monotonic") if first and isinstance(first[0], dict) else None
        data["request_oldest_ms"] = max(0.0, time.perf_counter() - received) * 1000 if received is not None else 0
        active = self._active_request
        data["active_action"] = active[0] if active else ""
        data["active_ms"] = max(0.0, time.perf_counter() - active[1]) * 1000 if active else 0
        tx = self.tx
        data["send_queue"] = tx.send_status() if hasattr(tx, "send_status") else None
        data["quote_subscription_count"] = len(self.quote_subscriptions)
        data["whole_quote_anchor"] = bool(self.whole_quote_sub_id)
        return data


def start_normal_bridge(
    context,
    ip="127.0.0.1",
    port=2049,
    token="cfquant",
    request_channel="cfquant.request",
    callback_event_channel="cfquant.callback.event",
    bridge_id="default",
    account_id="",
    show=True,
    schedule_timer=True,
    pump_max_count=20,
    pump_max_ms=5,
    dispatch_on_qmt_thread=False,
):
    import sys

    try:
        globals_dict = sys._getframe(1).f_globals
    except Exception:
        globals_dict = {}
    return NormalQmtBridge(
        context,
        ip=ip,
        port=port,
        token=token,
        request_channel=request_channel,
        callback_event_channel=callback_event_channel,
        bridge_id=bridge_id,
        account_id=account_id,
        show=show,
        globals_dict=globals_dict,
        schedule_timer=schedule_timer,
        pump_max_count=pump_max_count,
        pump_max_ms=pump_max_ms,
        dispatch_on_qmt_thread=dispatch_on_qmt_thread,
    ).start()

DEFAULT_PIPE_NAME = os.environ.get("CFQUANT_PIPE_NAME", r"\\.\pipe\cfquant_pipe_hub")
PIPE_MESSAGE_PREFIX = "cfpipe:"

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
PIPE_ACCESS_DUPLEX = 0x00000003
PIPE_TYPE_BYTE = 0x00000000
PIPE_READMODE_BYTE = 0x00000000
PIPE_WAIT = 0x00000000
PIPE_UNLIMITED_INSTANCES = 255
NMPWAIT_WAIT_FOREVER = 0xFFFFFFFF

ERROR_FILE_NOT_FOUND = 2
ERROR_ACCESS_DENIED = 5
ERROR_BROKEN_PIPE = 109
ERROR_PIPE_BUSY = 231
ERROR_NO_DATA = 232
ERROR_PIPE_NOT_CONNECTED = 233
ERROR_PIPE_CONNECTED = 535

DEFAULT_BUFFER_SIZE = 65536
DEFAULT_MAX_FRAME_SIZE = 128 * 1024 * 1024


def is_windows():
    return os.name == "nt"


def normalize_pipe_name(pipe_name=None):
    pipe_name = str(pipe_name or DEFAULT_PIPE_NAME)
    if pipe_name.startswith("\\\\.\\pipe\\"):
        return pipe_name
    name = pipe_name.strip("\\/")
    return r"\\.\pipe\%s" % name


def dumps_pipe_message(payload):
    data = dict(payload)
    data.setdefault("protocol", "cfquant_pipe")
    data.setdefault("ts", int(time.time() * 1000))
    return PIPE_MESSAGE_PREFIX + json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def loads_pipe_message(raw):
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    if not isinstance(raw, str) or not raw.startswith(PIPE_MESSAGE_PREFIX):
        return None
    try:
        data = json.loads(raw[len(PIPE_MESSAGE_PREFIX):])
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("protocol") != "cfquant_pipe":
        return None
    return data


class _Kernel32(object):
    def __init__(self):
        if not is_windows():
            raise OSError("named pipe transport requires Windows")
        self.dll = ctypes.WinDLL("kernel32", use_last_error=True)
        self.INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

        self.dll.CreateFileW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        self.dll.CreateFileW.restype = wintypes.HANDLE

        self.dll.CreateNamedPipeW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
        ]
        self.dll.CreateNamedPipeW.restype = wintypes.HANDLE

        self.dll.ConnectNamedPipe.argtypes = [wintypes.HANDLE, wintypes.LPVOID]
        self.dll.ConnectNamedPipe.restype = wintypes.BOOL

        self.dll.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
        self.dll.DisconnectNamedPipe.restype = wintypes.BOOL

        self.dll.ReadFile.argtypes = [
            wintypes.HANDLE,
            wintypes.LPVOID,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            wintypes.LPVOID,
        ]
        self.dll.ReadFile.restype = wintypes.BOOL

        self.dll.WriteFile.argtypes = [
            wintypes.HANDLE,
            wintypes.LPCVOID,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            wintypes.LPVOID,
        ]
        self.dll.WriteFile.restype = wintypes.BOOL

        self.dll.FlushFileBuffers.argtypes = [wintypes.HANDLE]
        self.dll.FlushFileBuffers.restype = wintypes.BOOL

        self.dll.CloseHandle.argtypes = [wintypes.HANDLE]
        self.dll.CloseHandle.restype = wintypes.BOOL

        self.dll.WaitNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
        self.dll.WaitNamedPipeW.restype = wintypes.BOOL

        self.cancel_io_ex = getattr(self.dll, "CancelIoEx", None)
        if self.cancel_io_ex is not None:
            self.cancel_io_ex.argtypes = [wintypes.HANDLE, wintypes.LPVOID]
            self.cancel_io_ex.restype = wintypes.BOOL

    def last_error(self):
        return ctypes.get_last_error()

    def raise_last_error(self, message):
        error = self.last_error()
        raise OSError(error, "%s failed with winerror=%s" % (message, error))

    def invalid_handle(self, handle):
        return handle in (None, 0, self.INVALID_HANDLE_VALUE)


_kernel32 = None
_kernel32_lock = threading.Lock()


def kernel32():
    global _kernel32
    with _kernel32_lock:
        if _kernel32 is None:
            _kernel32 = _Kernel32()
        return _kernel32


class NamedPipeConnection(object):
    def __init__(self, handle, name="", owner_server_side=False, max_frame_size=DEFAULT_MAX_FRAME_SIZE):
        self.handle = handle
        self.name = name
        self.owner_server_side = bool(owner_server_side)
        self.max_frame_size = int(max_frame_size)
        self.write_lock = threading.RLock()
        self.closed = False

    def read_frame(self):
        header = self._read_exact(8)
        if header is None:
            return None
        size = struct.unpack("!Q", header)[0]
        if size > self.max_frame_size:
            raise ValueError("named pipe frame too large: %s > %s" % (size, self.max_frame_size))
        if size == 0:
            return ""
        data = self._read_exact(size)
        if data is None:
            return None
        return data.decode("utf-8", errors="replace")

    def write_frame(self, payload):
        if isinstance(payload, str):
            data = payload.encode("utf-8")
        else:
            data = bytes(payload)
        frame = struct.pack("!Q", len(data)) + data
        self._write_all(frame)

    def close(self):
        if self.closed:
            return
        self.closed = True
        k32 = kernel32()
        try:
            if k32.cancel_io_ex is not None:
                try:
                    k32.cancel_io_ex(self.handle, None)
                except Exception:
                    pass
            if self.owner_server_side:
                try:
                    k32.dll.DisconnectNamedPipe(self.handle)
                except Exception:
                    pass
        finally:
            try:
                k32.dll.CloseHandle(self.handle)
            except Exception:
                pass

    def _read_exact(self, size):
        chunks = []
        remaining = int(size)
        k32 = kernel32()
        while remaining > 0:
            chunk_size = min(remaining, DEFAULT_BUFFER_SIZE)
            buf = ctypes.create_string_buffer(chunk_size)
            read = wintypes.DWORD(0)
            ok = k32.dll.ReadFile(self.handle, buf, chunk_size, ctypes.byref(read), None)
            if not ok:
                error = k32.last_error()
                if error in (ERROR_BROKEN_PIPE, ERROR_NO_DATA, ERROR_PIPE_NOT_CONNECTED):
                    return None
                raise OSError(error, "ReadFile failed with winerror=%s" % error)
            if read.value == 0:
                return None
            chunks.append(buf.raw[:read.value])
            remaining -= read.value
        return b"".join(chunks)

    def _write_all(self, data):
        offset = 0
        total = len(data)
        k32 = kernel32()
        with self.write_lock:
            while offset < total:
                chunk = data[offset:offset + DEFAULT_BUFFER_SIZE]
                buf = ctypes.create_string_buffer(chunk)
                written = wintypes.DWORD(0)
                ok = k32.dll.WriteFile(self.handle, buf, len(chunk), ctypes.byref(written), None)
                if not ok:
                    error = k32.last_error()
                    raise OSError(error, "WriteFile failed with winerror=%s" % error)
                if written.value <= 0:
                    raise OSError("WriteFile wrote zero bytes")
                offset += written.value


def connect_pipe(pipe_name=None, timeout_ms=3000, stop_event=None):
    pipe_name = normalize_pipe_name(pipe_name)
    k32 = kernel32()
    deadline = time.monotonic() + max(float(timeout_ms), 1.0) / 1000.0
    last_error = None
    while True:
        if stop_event is not None and stop_event.is_set():
            raise ConnectionAbortedError("named pipe connection cancelled")
        handle = k32.dll.CreateFileW(
            pipe_name,
            GENERIC_READ | GENERIC_WRITE,
            0,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if not k32.invalid_handle(handle):
            conn = NamedPipeConnection(handle, pipe_name, owner_server_side=False)
            if stop_event is not None and stop_event.is_set():
                conn.close()
                raise ConnectionAbortedError("named pipe connection cancelled")
            return conn
        last_error = k32.last_error()
        if last_error == ERROR_PIPE_BUSY:
            wait_ms = min(50 if stop_event is not None else 250,
                          max(1, int((deadline - time.monotonic()) * 1000)))
            k32.dll.WaitNamedPipeW(pipe_name, wait_ms)
        elif stop_event is not None:
            stop_event.wait(0.05)
        else:
            time.sleep(0.05)
        if stop_event is not None and stop_event.is_set():
            raise ConnectionAbortedError("named pipe connection cancelled")
        if time.monotonic() >= deadline:
            raise OSError(last_error or 0, "connect named pipe timeout pipe=%s winerror=%s" % (pipe_name, last_error))


def create_pipe_instance(pipe_name=None, in_buffer_size=DEFAULT_BUFFER_SIZE, out_buffer_size=DEFAULT_BUFFER_SIZE):
    pipe_name = normalize_pipe_name(pipe_name)
    k32 = kernel32()
    handle = k32.dll.CreateNamedPipeW(
        pipe_name,
        PIPE_ACCESS_DUPLEX,
        PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT,
        PIPE_UNLIMITED_INSTANCES,
        int(out_buffer_size),
        int(in_buffer_size),
        0,
        None,
    )
    if k32.invalid_handle(handle):
        k32.raise_last_error("CreateNamedPipeW")
    return NamedPipeConnection(handle, pipe_name, owner_server_side=True)


def wait_for_pipe_client(connection):
    k32 = kernel32()
    ok = k32.dll.ConnectNamedPipe(connection.handle, None)
    if ok:
        return True
    error = k32.last_error()
    if error == ERROR_PIPE_CONNECTED:
        return True
    raise OSError(error, "ConnectNamedPipe failed with winerror=%s" % error)


class PipeTxClient(object):
    """
    QMT-side tx-like adapter over a named pipe hub.

    It intentionally exposes start_tx/start_txg/push/close so bridge classes can
    reuse the existing channel dispatch code without changing behavior.
    """

    def __init__(
        self,
        pipe_name=None,
        request_channel="cfquant.request",
        request_channels=None,
        bridge_id="default",
        endpoint_name="qmt",
        show=True,
        connect_timeout_ms=3000,
        reconnect_interval=1.0,
        heartbeat_interval=None,
    ):
        self.pipe_name = normalize_pipe_name(pipe_name)
        self.request_channel = request_channel
        self.request_channels = self._normalize_channels(request_channels or [request_channel])
        self.bridge_id = bridge_id or "default"
        self.endpoint_name = endpoint_name or "qmt"
        self.show = show
        self.connect_timeout_ms = int(connect_timeout_ms)
        self.reconnect_interval = float(reconnect_interval)
        if heartbeat_interval is None:
            heartbeat_interval = os.environ.get("CFQUANT_PIPE_HEARTBEAT_SECONDS", "10")
        try:
            self.heartbeat_interval = max(0.0, float(heartbeat_interval))
        except Exception:
            self.heartbeat_interval = 10.0
        self.process_id = os.getpid()
        self.instance_id = os.environ.get("CFQUANT_PIPE_INSTANCE_ID") or "%s.%s.%s.%s" % (
            self.bridge_id,
            self.endpoint_name,
            self.process_id,
            uuid.uuid4().hex[:12],
        )
        self.Q = queue.Queue(maxsize=10000)
        self.running = False
        self.rx_conn = None
        self.tx_conn = None
        self.connection_generation = 0
        self.last_connected_at = 0.0
        self.last_error = ""
        self.conn_lock = threading.RLock()
        self.thread = None
        self.heartbeat_thread = None
        self._sender = None
        self._sender_conn = None
        self._last_send_failure = None
        self._stop_event = threading.Event()
        self._closed = False
        self._connecting_conns = set()
        self.send_max_frames = transport_frame_limit("CFQUANT_PIPE_SEND_MAX_FRAMES")
        self.send_max_bytes = int(os.environ.get("CFQUANT_PIPE_SEND_MAX_BYTES", 256 * 1024 * 1024))
        self.send_timeout = float(os.environ.get("CFQUANT_PIPE_SEND_TIMEOUT", "15"))
        # QMT bridge instances may attach a lightweight status provider.  The
        # provider is included in heartbeat envelopes so the web process can
        # observe callback/quote counters without issuing a request on the
        # already busy QMT thread.
        self.status_provider = None
        self.quote_conn = None
        self._quote_sender = None
        self._quote_thread = None
        self._quote_demand = (None, -1, 0.0)
        self.quote_error = ''

    def start(self):
        with self.conn_lock:
            # A strategy restart creates a new client. Reusing this stop event
            # could reactivate workers still exiting from the previous run.
            if self._closed:
                raise RuntimeError("pipe tx client is closed")
            if self.running:
                return self
            self.running = True
            self.thread = threading.Thread(target=self._connect_loop, name="cfquant-pipe-connect")
            self.thread.daemon = True
            self.thread.start()
            self._quote_thread = threading.Thread(target=self._quote_connect_loop,
                                                   name='cfquant-pipe-quotes', daemon=True)
            self._quote_thread.start()
            if self.heartbeat_interval > 0 or self.send_timeout > 0:
                self.heartbeat_thread = threading.Thread(target=self._heartbeat_loop, name="cfquant-pipe-heartbeat")
                self.heartbeat_thread.daemon = True
                self.heartbeat_thread.start()
        return self

    def start_tx(self):
        return self.start()

    def start_txg(self, request_channel=None):
        if request_channel:
            self.request_channel = request_channel
        return {"code": 0, "msg": "pipe request channel registered"}

    def push(self, key, payload, channel):
        if channel == 'all_gp_hq':
            return self._push_quote(key, payload, channel)
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8", errors="replace")
        conn, generation = self._get_tx_state()
        if conn is None:
            rx_conn, rx_generation = self._get_rx_state()
            if rx_conn is not None:
                self._drop_pair(rx_generation, reason="pipe tx connection missing", conns=(rx_conn,))
            return {"code": -1, "msg": "pipe not connected"}
        try:
            # Strings/bytes are already frozen by the bridge. Never enqueue a
            # mutable native QMT callback object or replay after reconnecting.
            if not isinstance(payload, str):
                raise TypeError("pipe publish payload must be an encoded string")
            with self.conn_lock:
                if self._closed:
                    return {"code": -1, "msg": "pipe tx client is closed"}
                if (self.tx_conn, self.connection_generation) != (conn, generation):
                    raise RuntimeError("pipe connection changed before send")
                if self._sender is None or self._sender_conn is not conn:
                    def send(item):
                        kind, body, target = item
                        envelope = self._pipe_envelope("heartbeat", "qmt_tx") if kind == "__cfquant_heartbeat__" else self._pipe_envelope("publish", "qmt_tx", {
                            "key": kind, "channel": target, "payload": body,
                            "event_passthrough": kind == "event" and body.startswith("cfquant:"),
                        })
                        conn.write_frame(dumps_pipe_message(envelope))
                    self._sender = OrderedSender(send, lambda error: self._drop_pair(
                        generation, reason="pipe sender failed: %s" % error, conns=(conn,)),
                        max_items=self.send_max_frames, max_bytes=self.send_max_bytes)
                    self._sender_conn = conn
                sender = self._sender
            sender.submit((key, payload, channel), size=sys.getsizeof(payload) + 1024)
            return {"code": 0, "msg": "queued"}
        except Exception as e:
            message = "pipe push failed: %s" % e
            self._log(message)
            self._drop_pair(generation, reason=message, conns=(conn,))
            return {"code": -1, "msg": str(e)}

    def close(self):
        with self.conn_lock:
            self._closed = True
            self.running = False
            self._stop_event.set()
            connecting = tuple(self._connecting_conns)
            self._connecting_conns.clear()
            sender = self._sender
            workers = (self.thread, self.heartbeat_thread)
        self._drop_quote()
        workers += (self._quote_thread,)
        # Interrupt ReadFile/WriteFile, including either hello handshake,
        # before joining. Native cleanup and joins must not hold conn_lock.
        self._drop_pair(None, reason="pipe tx client closed", conns=connecting)
        # A concurrent submit may have started the sender just before it was
        # closed. Read its thread only after close prevents further submits.
        workers += (getattr(sender, "_thread", None),)
        try:
            self.Q.put_nowait(None)
        except queue.Full:
            pass
        deadline = time.monotonic() + 1.0
        for worker in workers:
            if worker is not None and worker is not threading.current_thread() and worker.is_alive():
                worker.join(max(0.0, deadline - time.monotonic()))

    def _open_connection(self, role):
        conn = connect_pipe(self.pipe_name, timeout_ms=self.connect_timeout_ms,
                            stop_event=self._stop_event)
        try:
            with self.conn_lock:
                if self._closed:
                    raise ConnectionAbortedError("pipe tx client is closed")
                self._connecting_conns.add(conn)
            conn.write_frame(dumps_pipe_message(self._pipe_envelope("hello", role)))
            if self._stop_event.is_set():
                raise ConnectionAbortedError("pipe tx client is closed")
            return conn
        except BaseException:
            with self.conn_lock:
                self._connecting_conns.discard(conn)
            self._close_conns((conn,))
            raise

    def _connect_loop(self):
        while self.running and not self._stop_event.is_set():
            rx_conn = None
            tx_conn = None
            generation = None
            try:
                rx_conn = self._open_connection("qmt_rx")
                tx_conn = self._open_connection("qmt_tx")
                with self.conn_lock:
                    if self._closed:
                        raise ConnectionAbortedError("pipe tx client is closed")
                    self._connecting_conns.difference_update((rx_conn, tx_conn))
                    self.connection_generation += 1
                    generation = self.connection_generation
                    self.rx_conn = rx_conn
                    self.tx_conn = tx_conn
                    self.last_connected_at = time.time()
                    self.last_error = ""
                self._log(
                    "pipe connected pipe=%s request_channel=%s bridge_id=%s"
                    % (self.pipe_name, self.request_channel, self.bridge_id)
                )
                self._read_loop(rx_conn, generation)
            except Exception as e:
                with self.conn_lock:
                    if self.running and not self._closed:
                        self.last_error = str(e)
                        self._log("pipe connect/read failed: %s" % e)
            finally:
                with self.conn_lock:
                    self._connecting_conns.difference_update((rx_conn, tx_conn))
                if generation is None:
                    self._close_conns((rx_conn, tx_conn))
                else:
                    self._drop_pair(generation, conns=(rx_conn, tx_conn))
            if self._stop_event.wait(max(0.0, self.reconnect_interval)):
                break

    class _TimedRequest(str):
        """Keep the original wire data and the local read time together in Q."""

    def _read_loop(self, conn, generation):
        while self.running and not self._stop_event.is_set() and self._get_rx_state() == (conn, generation):
            raw = conn.read_frame()
            if raw is None:
                break
            received_at = time.time()
            received_monotonic = time.perf_counter()
            envelope = loads_pipe_message(raw)
            if envelope:
                payload = envelope.get("payload")
                if envelope.get("collect_timing") and isinstance(payload, str):
                    payload = self._TimedRequest(payload)
                    payload.received_at = received_at
                    payload.received_monotonic = received_monotonic
                if isinstance(payload, str) and payload.startswith('cfquant.uplink:'):
                    self._set_quote_demand(json.loads(payload[len('cfquant.uplink:'):]))
                    continue
                if payload and not self._queue_received(payload):
                    return
                continue
            if not self._queue_received(raw):
                return

    def _queue_received(self, payload):
        # A stopped bridge no longer drains Q. Never leave the reader blocked
        # forever in put() when its bounded queue is full at shutdown.
        while self.running and not self._stop_event.is_set():
            try:
                self.Q.put(payload, timeout=0.1)
                return True
            except queue.Full:
                pass
        return False

    def _get_rx_conn(self):
        with self.conn_lock:
            return self.rx_conn

    def _get_tx_conn(self):
        with self.conn_lock:
            return self.tx_conn

    def _get_rx_state(self):
        with self.conn_lock:
            return self.rx_conn, self.connection_generation

    def _get_tx_state(self):
        with self.conn_lock:
            return self.tx_conn, self.connection_generation

    def _get_conn(self):
        with self.conn_lock:
            if self.rx_conn is not None and self.tx_conn is not None:
                return self.rx_conn
            return None

    def _get_conns(self):
        with self.conn_lock:
            return self.rx_conn, self.tx_conn

    def _drop_conn(self, conn):
        if conn is None:
            return
        with self.conn_lock:
            generation = self.connection_generation if conn is self.rx_conn or conn is self.tx_conn else None
        if generation is None:
            self._close_conns((conn,))
            return
        self._drop_pair(generation, conns=(conn,))

    def _drop_conns(self, conns):
        self._drop_pair(None, conns=conns)

    def _drop_pair(self, generation=None, reason="", conns=()):
        close_conns = []
        with self.conn_lock:
            if generation is None or self.connection_generation == generation:
                if self._sender is not None:
                    self._sender.close()
                    if reason and not self._closed:
                        self._last_send_failure = dict(self._sender.status(), reason=reason)
                self._sender = None
                self._sender_conn = None
                for conn in (self.rx_conn, self.tx_conn):
                    if conn is not None and conn not in close_conns:
                        close_conns.append(conn)
                self.rx_conn = None
                self.tx_conn = None
                self._quote_demand = (None, -1, 0.0)
                if reason:
                    self.last_error = reason
            for conn in conns or ():
                if conn is None:
                    continue
                if conn not in close_conns:
                    close_conns.append(conn)
        self._close_conns(close_conns)

    def _close_conns(self, conns):
        for conn in conns or ():
            if conn is None:
                continue
            try:
                conn.close()
            except Exception:
                pass

    def _heartbeat_loop(self):
        next_heartbeat = time.monotonic() + self.heartbeat_interval
        while self.running:
            self._stop_event.wait(0.5)
            if not self.running:
                break
            conn, generation = self._get_tx_state()
            if conn is None:
                continue
            sender = self._sender
            if sender is not None and self.send_timeout > 0 and sender.status()["oldest_age_ms"] > self.send_timeout * 1000:
                self._drop_pair(generation, reason="pipe send backlog timed out", conns=(conn,))
                continue
            if self.heartbeat_interval <= 0 or time.monotonic() < next_heartbeat:
                continue
            next_heartbeat = time.monotonic() + self.heartbeat_interval
            try:
                # Queue behind data; the watchdog must never block in WriteFile.
                self.push("__cfquant_heartbeat__", "", "")
            except Exception as e:
                message = "pipe heartbeat failed: %s" % e
                self._log(message)
                self._drop_pair(generation, reason=message, conns=(conn,))

    def _pipe_envelope(self, msg_type, role, extra=None):
        data = {
            "type": msg_type,
            "role": role,
            "bridge_id": self.bridge_id,
            "request_channel": self.request_channel,
            "request_channels": self.request_channels,
            "endpoint_name": self.endpoint_name,
            "instance_id": self.instance_id,
            "process_id": self.process_id,
            "heartbeat_interval": self.heartbeat_interval,
        }
        if msg_type in ("hello", "heartbeat") and callable(self.status_provider):
            try:
                telemetry = self.status_provider()
                if isinstance(telemetry, dict):
                    data["telemetry"] = telemetry.get("telemetry", telemetry)
            except Exception as error:
                data["telemetry_error"] = str(error)
        if extra:
            data.update(extra)
        return data

    def send_status(self):
        sender = self._sender
        result = sender.status() if sender is not None else {"queued_frames": 0, "buffered_bytes": 0, "error": self.last_error}
        result['max_frames'] = self.send_max_frames
        result['max_bytes'] = self.send_max_bytes
        result['last_failure'] = self._last_send_failure
        result['quotes'] = self._quote_sender.status() if self._quote_sender else {'error': self.quote_error}
        result['quote_demand'] = self.quote_demand_active()
        return result

    def _set_quote_demand(self, data):
        epoch, revision = data.get('epoch'), int(data.get('revision', 0))
        with self.conn_lock:
            if self._quote_demand[0] == epoch and revision < self._quote_demand[1]:
                return
            expires = time.monotonic() + min(15, max(0, float(data.get('ttl', 0)))) if data.get('enabled') else 0.0
            self._quote_demand = (epoch, revision, expires)

    def quote_demand_active(self):
        return self.quote_conn is not None and time.monotonic() < self._quote_demand[2]

    def _quote_connect_loop(self):
        # The large uplink has its own connection, FIFO writer and watchdog.
        # Never reconnect or write synchronously inside the native callback.
        while not self._stop_event.is_set():
            conn = None
            try:
                if time.monotonic() >= self._quote_demand[2]:
                    self._stop_event.wait(.1)
                    continue
                conn = self._open_connection('qmt_quote')
                with self.conn_lock:
                    self._connecting_conns.discard(conn)
                    if self._closed:
                        raise ConnectionAbortedError('pipe quote client closed')
                    self._quote_sender = OrderedSender(
                        # This connection's hello fixes source and channel.
                        # Forward the frozen event without a second JSON envelope.
                        lambda item, target=conn: target.write_frame(item[1]),
                        lambda error, target=conn: self._drop_quote(str(error), target),
                        max_items=self.send_max_frames, max_bytes=self.send_max_bytes)
                    self.quote_conn = conn
                while not self._stop_event.wait(.2) and self.quote_conn is conn:
                    sender = self._quote_sender
                    if time.monotonic() >= self._quote_demand[2]:
                        break
                    if sender and self.send_timeout > 0 and sender.status()['oldest_age_ms'] > self.send_timeout * 1000:
                        raise TimeoutError('quote uplink backlog expired')
            except Exception as error:
                self.quote_error = str(error)
            finally:
                if conn is not None:
                    with self.conn_lock:
                        self._connecting_conns.discard(conn)
                    self._drop_quote(conn=conn)
            self._stop_event.wait(self.reconnect_interval)

    def _push_quote(self, key, payload, channel):
        with self.conn_lock:
            sender, conn = self._quote_sender, self.quote_conn
        if sender is None or conn is None:
            return {'code': -1, 'msg': 'quote uplink is not connected'}
        try:
            if not isinstance(payload, str):
                raise TypeError('quote payload must be an encoded string')
            sender.submit((key, payload, channel), size=sys.getsizeof(payload) + 1024)
            return {'code': 0, 'msg': 'queued'}
        except Exception as error:
            self._drop_quote(str(error), conn)
            return {'code': -1, 'msg': str(error)}

    def _drop_quote(self, reason='', conn=None):
        with self.conn_lock:
            target = conn or self.quote_conn
            if conn is None or self.quote_conn is conn:
                if self._quote_sender:
                    self._quote_sender.close()
                self._quote_sender = None
                self.quote_conn = None
                if reason:
                    self.quote_error = reason
        self._close_conns((target,))

    def _log(self, msg):
        if self.show and get_log_enabled():
            print(versioned_message("cfquant pipe tx %s" % translate_log(msg)))

    def _normalize_channels(self, channels):
        result = []
        for channel in channels or []:
            channel = str(channel or "").strip()
            if channel and channel not in result:
                result.append(channel)
        return result or [self.request_channel]


class PipeNormalQmtBridge(NormalQmtBridge):
    def __init__(
        self,
        context,
        pipe_name=None,
        request_channel="cfquant.normal.request",
        request_channels=None,
        callback_event_channel="cfquant.callback.event",
        bridge_id="default",
        account_id="",
        show=True,
        globals_dict=None,
        schedule_timer=True,
        pump_max_count=20,
        pump_max_ms=5,
        dispatch_on_qmt_thread=False,
        connect_timeout_ms=3000,
    ):
        super(PipeNormalQmtBridge, self).__init__(
            context,
            ip="127.0.0.1",
            port=0,
            token="",
            request_channel=request_channel,
            callback_event_channel=callback_event_channel,
            bridge_id=bridge_id,
            account_id=account_id,
            show=show,
            globals_dict=globals_dict,
            schedule_timer=schedule_timer,
            pump_max_count=pump_max_count,
            pump_max_ms=pump_max_ms,
            dispatch_on_qmt_thread=dispatch_on_qmt_thread,
        )
        self.pipe_name = pipe_name or DEFAULT_PIPE_NAME
        self.request_channels = list(request_channels or [request_channel])
        self.connect_timeout_ms = int(connect_timeout_ms)
        self._pipe_lock = threading.RLock()
        self._pipe_closed = False

    def start(self):
        with self._pipe_lock:
            if self._pipe_closed:
                raise RuntimeError("pipe bridge is closed")
            return self._start_transport()

    def close(self):
        self.stop_transport()
        self._close_quote_subscriptions()
        if self.context is not None and self.schedule_key:
            try:
                self.context.cancel_schedule_run(self.schedule_key)
            except Exception:
                pass
        self._log("pipe normal bridge stopped")

    def _status_extra(self):
        data = super(PipeNormalQmtBridge, self)._status_extra()
        data.update({
            "transport": "lite",
            "transport_mode": RUNTIME_CONFIG.get("mode", "lite"),
            "qmt_role": globals().get("_LITE_ROLE", "combined"),
            "pipe_transport": "pipe",
            "pipe_name": self.pipe_name,
            "pipe_request_channels": list(self.request_channels),
            "pipe_connected": self.tx is not None and self.tx._get_conn() is not None,
        })
        return data

    def _start_transport(self):
        runtime = self.globals_dict.get("_managed_runtime")
        if runtime is not None:
            runtime.attach_bridge(self)
        if self.running:
            return self
        self.running = True
        if not self.started_at:
            self.started_at = time.time()
        self.tx = PipeTxClient(
            pipe_name=self.pipe_name,
            request_channel=self.request_channel,
            request_channels=self.request_channels,
            bridge_id=self.bridge_id,
            endpoint_name="normal",
            show=self.show,
            connect_timeout_ms=self.connect_timeout_ms,
        )
        self.tx._log = self._log
        self.tx.status_provider = self._telemetry_snapshot
        self.tx.start()
        self.tx.start_txg(self.request_channel)
        self.recv_thread = threading.Thread(target=self._recv_loop)
        self.recv_thread.daemon = True
        self.recv_thread.start()
        self._log(
            "pipe normal bridge started pipe=%s request_channel=%s"
            % (self.pipe_name, self.request_channel)
        )
        self._publish_runtime_report("start")
        return self

    def stop_transport(self):
        # This phase must not wait for QMT native work or dispatch_lock.
        with self._pipe_lock:
            self._pipe_closed = True
            self.running = False
            tx, self.tx = self.tx, None
        event = getattr(self, "worker_event", None)
        if event is not None:
            event.set()
        if tx is not None:
            tx.close()
        deadline = time.monotonic() + 0.5
        for worker in (getattr(self, "recv_thread", None), getattr(self, "worker_thread", None)):
            if worker is not None and worker is not threading.current_thread() and worker.is_alive():
                worker.join(max(0.0, deadline - time.monotonic()))


class PipeTradeBridge(TxTradeBridge):
    def __init__(
        self,
        context,
        pipe_name=None,
        request_channel="cfquant.trade.request",
        bridge_id="default",
        account_id="",
        show=True,
        globals_dict=None,
        connect_timeout_ms=3000,
    ):
        super(PipeTradeBridge, self).__init__(
            context,
            ip="127.0.0.1",
            port=0,
            token="",
            request_channel=request_channel,
            bridge_id=bridge_id,
            account_id=account_id,
            show=show,
            globals_dict=globals_dict,
        )
        self.pipe_name = pipe_name or DEFAULT_PIPE_NAME
        self.connect_timeout_ms = int(connect_timeout_ms)
        self._pipe_lock = threading.RLock()
        self._pipe_closed = False

    def start(self):
        with self._pipe_lock:
            if self._pipe_closed:
                raise RuntimeError("pipe bridge is closed")
            return self._start_transport()

    def close(self):
        self.stop_transport()
        self._log("pipe trade bridge stopped")

    def poll(self, max_messages=100, timeout=0):
        self.start()
        count = 0
        while self.running and count < max_messages:
            try:
                raw = self.tx.Q.get(timeout=timeout if count == 0 else 0)
            except queue.Empty:
                break
            except Exception:
                break
            if raw is None:
                break
            self._handle_raw(raw)
            count += 1
        return count

    def _status_extra(self):
        return {
            "transport": "lite",
            "transport_mode": RUNTIME_CONFIG.get("mode", "lite"),
            "qmt_role": globals().get("_LITE_ROLE", "combined"),
            "pipe_transport": "pipe",
            "pipe_name": self.pipe_name,
            "pipe_connected": self.tx is not None and self.tx._get_conn() is not None,
        }

    def _start_transport(self):
        runtime = self.globals_dict.get("_managed_runtime")
        if runtime is not None:
            runtime.attach_bridge(self)
        if self.running:
            return self
        self.running = True
        if not self.started_at:
            self.started_at = time.time()
        self.tx = PipeTxClient(
            pipe_name=self.pipe_name,
            request_channel=self.request_channel,
            bridge_id=self.bridge_id,
            endpoint_name="trade",
            show=self.show,
            connect_timeout_ms=self.connect_timeout_ms,
        )
        self.tx._log = self._log
        self.tx.start()
        self.tx.start_txg(self.request_channel)
        self._log(
            "pipe trade bridge started pipe=%s request_channel=%s"
            % (self.pipe_name, self.request_channel)
        )
        self._publish_runtime_report("start")
        return self

    def stop_transport(self):
        PipeNormalQmtBridge.stop_transport(self)


def start_pipe_normal_bridge(
    context,
    pipe_name=None,
        request_channel="cfquant.normal.request",
        request_channels=None,
        callback_event_channel="cfquant.callback.event",
    bridge_id="default",
    account_id="",
    show=True,
    schedule_timer=True,
    pump_max_count=20,
    pump_max_ms=5,
    dispatch_on_qmt_thread=False,
    connect_timeout_ms=3000,
):
    import sys

    try:
        globals_dict = sys._getframe(1).f_globals
    except Exception:
        globals_dict = {}
    return PipeNormalQmtBridge(
        context,
        pipe_name=pipe_name,
        request_channel=request_channel,
        request_channels=request_channels,
        callback_event_channel=callback_event_channel,
        bridge_id=bridge_id,
        account_id=account_id,
        show=show,
        globals_dict=globals_dict,
        schedule_timer=schedule_timer,
        pump_max_count=pump_max_count,
        pump_max_ms=pump_max_ms,
        dispatch_on_qmt_thread=dispatch_on_qmt_thread,
        connect_timeout_ms=connect_timeout_ms,
    ).start()


def start_pipe_trade_bridge(
    context,
    pipe_name=None,
    request_channel="cfquant.trade.request",
    bridge_id="default",
    account_id="",
    show=True,
    connect_timeout_ms=3000,
):
    import sys

    try:
        globals_dict = sys._getframe(1).f_globals
    except Exception:
        globals_dict = {}
    return PipeTradeBridge(
        context,
        pipe_name=pipe_name,
        request_channel=request_channel,
        bridge_id=bridge_id,
        account_id=account_id,
        show=show,
        globals_dict=globals_dict,
        connect_timeout_ms=connect_timeout_ms,
    ).start()

_normal_bridge = None
_trade_bridge = None
_trade_thread = None
_trade_request_queue = queue.Queue(maxsize=10000)
_trade_timer_key = None
_trade_loop_started_at = 0
_trade_loop_error = ""
_trade_recv_count = 0
_trade_dispatch_count = 0
_trade_direct_dispatch_count = 0
_trade_reroute_count = 0
_trade_queue_full_count = 0
_trade_last_recv_at = 0
_trade_last_dispatch_at = 0
_runtime_report_sent_at = 0.0
_runtime_report_last_attempt_at = 0.0
_runtime_report_pending_log_at = 0.0
_runtime_report_count = 0
_runtime_report_last_error = ""
_runtime_report_retry_until = 0.0
DEFAULT_ACCOUNT_ID = ""
DEFAULT_ACCOUNT_TYPE = str(os.environ.get("CFQUANT_ACCOUNT_TYPE") or "STOCK").strip().upper()
USER_BRIDGE_ID = "default"
BRIDGE_ID = os.environ.get("CFQUANT_BRIDGE_ID", USER_BRIDGE_ID)
PIPE_NAME = os.environ.get("CFQUANT_PIPE_NAME", r"\\.\pipe\cfquant_pipe_hub")
RUNTIME_CONFIG_PATH = ""
EMBEDDED_RUNTIME_CONFIG = {}
RUNTIME_CONFIG = {}
RUNTIME_CHANNELS = {}
QMT_MARKET = os.environ.get("CFQUANT_MARKET", "").strip().upper()
PIPE_CONNECT_TIMEOUT_MS = int(os.environ.get("CFQUANT_PIPE_CONNECT_TIMEOUT_MS", "3000"))
TRADE_LOOP_IN_THREAD = os.environ.get("CFQUANT_CTYPE_TRADE_THREAD", "1").strip().lower() in ("1", "true", "yes", "on")
NORMAL_PUMP_MAX_COUNT = int(os.environ.get("CFQUANT_CTYPE_NORMAL_PUMP_MAX_COUNT", "100"))
NORMAL_PUMP_MAX_MS = float(os.environ.get("CFQUANT_CTYPE_NORMAL_PUMP_MAX_MS", "5"))
TRADE_SLEEP_SECONDS = float(os.environ.get("CFQUANT_CTYPE_TRADE_SLEEP_SECONDS", "0.001"))
TRADE_PUMP_MAX_COUNT = int(os.environ.get("CFQUANT_CTYPE_TRADE_PUMP_MAX_COUNT", "100"))
TRADE_PUMP_MAX_MS = float(os.environ.get("CFQUANT_CTYPE_TRADE_PUMP_MAX_MS", "5"))
TRADE_TIMER_INTERVAL_MS = int(os.environ.get("CFQUANT_CTYPE_TRADE_TIMER_INTERVAL_MS", "1"))


def _entry_file_path():
    path = globals().get("__file__") or ""
    path = str(path or "").strip()
    if path and not path.startswith("<"):
        try:
            return os.path.abspath(path)
        except Exception:
            return path
    return ""


def _entry_base_dir():
    entry = _entry_file_path()
    if entry:
        return os.path.dirname(entry)
    return (os.environ.get("CFQUANT_QMT_SCRIPT_DIR") or os.environ.get("CFQUANT_SCRIPT_DIR")
            or os.environ.get("CFQUANT_ENTRY_DIR") or os.getcwd())


def _write_runtime_log(message):
    enabled = globals().get("get_log_enabled")
    if not callable(enabled) or enabled():
        print(versioned_message(message))


def _ensure_path():
    base = _entry_base_dir()
    parent = os.path.dirname(base)
    candidates = [p for p in os.environ.get("CFQUANT_PYTHONPATH", "").split(os.pathsep) if p]
    candidates += [base, os.path.join(parent, "bin.x64"), parent]
    for path in reversed(candidates):
        if path and path not in sys.path:
            sys.path.insert(0, path)


def _load_runtime_config():
    if EMBEDDED_RUNTIME_CONFIG:
        return "embedded", dict(EMBEDDED_RUNTIME_CONFIG)
    text = os.environ.get("CFQUANT_RUNTIME_CONFIG_JSON", "").strip()
    if text:
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("CFQUANT_RUNTIME_CONFIG_JSON must be a JSON object")
        return "environment", data
    return "", {}


def _config_bool(value, default=True):
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    text = str(value).strip().lower()
    if text in ("0", "false", "no", "off", "disable", "disabled", "closed", "close"):
        return False
    if text in ("1", "true", "yes", "on", "enable", "enabled", "open"):
        return True
    return default


def _env_allows_runtime_override(name, default_value=""):
    if EMBEDDED_RUNTIME_CONFIG:
        return True
    value = str(os.environ.get(name) or "").strip()
    if not value:
        return True
    if str(os.environ.get("%s_SOURCE" % name) or "").strip() == "cfquant_entry":
        return True
    return bool(default_value and value == default_value)


def _apply_runtime_config():
    global TRADE_TIMER_INTERVAL_MS
    global BRIDGE_ID, PIPE_NAME, RUNTIME_CONFIG_PATH, RUNTIME_CONFIG, RUNTIME_CHANNELS, QMT_MARKET, DEFAULT_ACCOUNT_ID, DEFAULT_ACCOUNT_TYPE

    path, data = _load_runtime_config()
    RUNTIME_CONFIG_PATH = path
    RUNTIME_CONFIG = data
    TRADE_TIMER_INTERVAL_MS = _qmt_timer_interval(data)
    if not data:
        _write_runtime_log("cfquant lite runtime config not found")
        return
    if data.get("account_id") and (EMBEDDED_RUNTIME_CONFIG or not DEFAULT_ACCOUNT_ID):
        DEFAULT_ACCOUNT_ID = str(data.get("account_id") or "").strip()
    if data.get("account_type"):
        DEFAULT_ACCOUNT_TYPE = str(data.get("account_type") or DEFAULT_ACCOUNT_TYPE or "STOCK").strip().upper()
    if data.get("bridge_id") and _env_allows_runtime_override("CFQUANT_BRIDGE_ID", USER_BRIDGE_ID):
        BRIDGE_ID = data.get("bridge_id")
    if data.get("market"):
        market = str(data.get("market") or "").strip().upper()
        if market in ("SH", "SZ"):
            QMT_MARKET = market
            source = str(os.environ.get("CFQUANT_MARKET_SOURCE") or "").strip()
            if not os.environ.get("CFQUANT_MARKET") or source in ("cfquant_market_entry", "cfquant_entry"):
                os.environ["CFQUANT_MARKET"] = market
                os.environ["CFQUANT_MARKET_SOURCE"] = "cfquant_entry"
    if data.get("pipe_name") and _env_allows_runtime_override("CFQUANT_PIPE_NAME", r"\\.\pipe\cfquant_pipe_hub"):
        PIPE_NAME = data.get("pipe_name")
    channels = data.get("channels") or {}
    if isinstance(channels, dict):
        RUNTIME_CHANNELS = channels
    if not os.environ.get("CFQUANT_QMT_LOG_LANGUAGE") and data.get("qmt_log_language"):
        os.environ["CFQUANT_QMT_LOG_LANGUAGE"] = str(data.get("qmt_log_language") or "zh")
    _write_runtime_log(
        "cfquant lite runtime config loaded path=%s bridge_id=%s pipe=%s"
        % (path, BRIDGE_ID, PIPE_NAME)
    )


def _print_log(message):
    if get_log_enabled():
        print(versioned_message(translate_log(message)))


# BEGIN GENERATED BINDING SETTINGS
_QMT_BOUND_LOG_ENABLED = None


def get_log_enabled():
    if _QMT_BOUND_LOG_ENABLED is not None:
        return _QMT_BOUND_LOG_ENABLED
    value = RUNTIME_CONFIG.get("qmt_log_enabled", os.environ.get("CFQUANT_QMT_LOG_ENABLED", "1"))
    return _config_bool(value, True)


def set_log_enabled(value):
    global _QMT_BOUND_LOG_ENABLED
    _QMT_BOUND_LOG_ENABLED = _config_bool(value, True)
    return _QMT_BOUND_LOG_ENABLED


def _qmt_timer_interval(data):
    value = data.get("qmt_timer_interval_ms", os.environ.get("CFQUANT_CTYPE_TRADE_TIMER_INTERVAL_MS", "1"))
    try:
        if isinstance(value, bool) or str(value).strip() != str(int(value)):
            return 1
        value = int(value)
        return value if 1 <= value <= 1000 else 1
    except (TypeError, ValueError, OverflowError):
        return 1
# END GENERATED BINDING SETTINGS

_apply_runtime_config()
_write_runtime_log("cfquant lite entry executing from {} cwd {}".format(_entry_file_path() or "<string>", os.getcwd()))

_ENTRY_VERSION = LITE_ENTRY_VERSION
BRIDGE_ID = normalize_bridge_id(BRIDGE_ID)
if not os.environ.get("CFQUANT_BRIDGE_ID"):
    os.environ["CFQUANT_BRIDGE_ID"] = BRIDGE_ID
    os.environ["CFQUANT_BRIDGE_ID_SOURCE"] = "cfquant_entry"
if PIPE_NAME and not os.environ.get("CFQUANT_PIPE_NAME"):
    os.environ["CFQUANT_PIPE_NAME"] = PIPE_NAME
    os.environ["CFQUANT_PIPE_NAME_SOURCE"] = "cfquant_entry"
BRIDGE_CHANNELS = channels_for_bridge(BRIDGE_ID)
for _channel_key in ("normal", "trade", "callback"):
    _channel_value = RUNTIME_CHANNELS.get(_channel_key) or RUNTIME_CONFIG.get("%s_channel" % _channel_key)
    if _channel_value:
        BRIDGE_CHANNELS[_channel_key] = str(_channel_value).strip()


# BEGIN GENERATED PIPE RUNTIME
"""In-memory managed strategy control over the existing Pipe connection (QMT 3.6+)."""

CFQUANT_VERSION = CORE_VERSION
def versioned_message(message):
    text = str(message)
    tag = "[cfquant %s]" % CFQUANT_VERSION
    return text if tag in text else "%s %s" % (text, tag)
class VersionedErrorMixin:
    cfquant_version = CFQUANT_VERSION
    def __str__(self):
        return versioned_message(super(VersionedErrorMixin, self).__str__())

import functools as _cq_functools
import os as _cq_os
import sys as _cq_sys
import threading as _cq_threading
import time as _cq_time
import uuid as _cq_uuid


class ManagedStrategyError(VersionedErrorMixin, RuntimeError):
    """A rejection made before entering any QMT business dispatcher."""

    def __init__(self, message, code, runtime_instance_id, retry_when=""):
        super(ManagedStrategyError, self).__init__(message)
        self.error_details = dict(code=code, stage="before_dispatch", dispatched=False,
                                  safe_to_retry=bool(retry_when), retry_when=retry_when,
                                  runtime_instance_id=runtime_instance_id)


class ManagedPipeRuntime(object):
    def __init__(self, descriptor=None):
        self.descriptor = dict(descriptor or {})
        self.runtime_instance_id = _cq_uuid.uuid4().hex
        self.active = False
        self.approved = False
        self.revoked = False
        self.namespace = {}
        self.original_stop = None
        self.failure = ""
        self.calls = 0
        self.bridges_closed = False
        self.closing = False
        self.attached_bridges = []
        self.mutex = _cq_threading.RLock()

    def acquire(self):
        if not self.descriptor:
            self.active = True
            return self
        # sys survives strategy namespace reloads inside one QMT process.
        # Across processes the Pipe hub arbitrates ownership of request channels.
        registry = _cq_sys.__dict__.setdefault("_cfquant_pipe_strategies", {})
        lock = _cq_sys.__dict__.setdefault("_cfquant_pipe_strategies_lock", _cq_threading.RLock())
        with lock:
            key = (self.descriptor["runtime_key"], self.descriptor["role"])
            incompatible = any(scope[0] == key[0] and (
                owner.descriptor.get("mode") != self.descriptor["mode"]
                or owner.descriptor.get("generation") != self.descriptor["generation"])
                for scope, owner in registry.items())
            if key in registry or incompatible:
                raise RuntimeError("Another cfquant strategy still owns this QMT account role.")
            registry[key] = self
            self.active = True
        return self

    def status(self):
        bridges = [self.namespace.get(name) for name in ("_normal_bridge", "_trade_bridge")
                   if self.namespace.get(name) is not None]
        ready = bool(bridges) and all(getattr(bridge, "running", False)
                                     and getattr(bridge, "context", None) is not None for bridge in bridges)
        state = "error" if self.failure else ("stopped" if not self.active or self.revoked
                                              else ("running" if ready and self.approved else "loaded"))
        return dict(self.descriptor, state=state, error=self.failure,
                    pid=_cq_os.getpid(), updated_at=_cq_time.time(),
                    runtime_instance_id=self.runtime_instance_id)

    def control(self, desired):
        if desired.get("runtime_key") != self.descriptor.get("runtime_key"):
            raise ValueError("Managed strategy account scope mismatch")
        accepted = desired.get("accepted_generations") or []
        if not isinstance(accepted, (tuple, list)):
            accepted = []
        allowed = (desired.get("enabled") is True
                   and desired.get("mode") == self.descriptor["mode"]
                   and self.descriptor["generation"] in [desired.get("generation")] + accepted)
        with self.mutex:
            self.approved = allowed and self.active and not self.revoked
            if not allowed and not self.revoked:
                self.revoked = True
                # Block requests immediately; let the control response leave before closing Pipe.
                worker = _cq_threading.Timer(0.1, self.close)
                worker.daemon = True
                worker.start()
        return self.status()

    def dispatch(self, function):
        dispatch_request = self.wrap(function, reject=True)
        @_cq_functools.wraps(function)
        def guarded(action, params, msg):
            if action == "cfquant.strategy.control":
                return self.control(params or {})
            if action == "cfquant.status":
                return function(action, params, msg)
            with self.mutex:
                if not self.active or self.revoked:
                    raise ManagedStrategyError("The account's cfquant strategy mode has changed.",
                                               "STRATEGY_MODE_CHANGED", self.runtime_instance_id)
                if not self.approved:
                    raise ManagedStrategyError(
                        "Managed strategy is awaiting account mode confirmation from cfquant Web.",
                        "ACCOUNT_MODE_UNCONFIRMED", self.runtime_instance_id, "account_ready")
            result = dispatch_request(action, params, msg)
            if action == "cfquant.ping" and isinstance(result, dict):
                result = dict(result, managed_runtime=self.status())
            return result
        return guarded

    def wrap(self, function, reject=False):
        @_cq_functools.wraps(function)
        def guarded(*args, **kwargs):
            with self.mutex:
                if not self.active or self.revoked:
                    if reject:
                        raise ManagedStrategyError("The account's cfquant strategy mode has changed.",
                                                   "STRATEGY_MODE_CHANGED", self.runtime_instance_id)
                    return None
                self.calls += 1
            try:
                return function(*args, **kwargs)
            except Exception as error:
                if function.__name__ == "init":
                    self.failure = str(error)
                    self.close()
                raise
            finally:
                with self.mutex:
                    self.calls -= 1
                    self.release_if_idle()
        return guarded

    def bind(self, namespace):
        self.namespace = namespace
        self.original_stop = namespace.get("stop")
        for name, value in list(namespace.items()):
            if (name in ("init", "after_init", "handlebar", "cfquant_normal_timer", "cfquant_ctype_trade_timer")
                    or name.endswith("_callback")) and callable(value):
                namespace[name] = self.wrap(value)
        for name in ("_normal_bridge", "_trade_bridge"):
            bridge = namespace.get(name)
            if bridge is not None:
                self.attach_bridge(bridge)
        namespace["stop"] = self.close

    def attach_bridge(self, bridge):
        if bridge not in self.attached_bridges:
            self.attached_bridges.append(bridge)
        if not self.descriptor or getattr(bridge, "managed_runtime", None) is self:
            return
        bridge.managed_runtime = self
        bridge._dispatch = self.dispatch(bridge._dispatch)
        for method in ("start", "poll", "pump"):
            function = getattr(bridge, method, None)
            if callable(function):
                setattr(bridge, method, self.wrap(function))

    def release_if_idle(self):
        if self.bridges_closed and self.calls == 0:
            registry = _cq_sys.__dict__.get("_cfquant_pipe_strategies", {})
            key = (self.descriptor.get("runtime_key"), self.descriptor.get("role"))
            lock = _cq_sys.__dict__.setdefault("_cfquant_pipe_strategies_lock", _cq_threading.RLock())
            with lock:
                if registry.get(key) is self:
                    registry.pop(key, None)

    def close(self, context=None):
        with self.mutex:
            if self.closing or self.bridges_closed:
                return
            self.closing = True
            self.active = False
            self.approved = False
        errors = []
        completed = False
        bridges = list(self.attached_bridges)
        for name in ("_normal_bridge", "_trade_bridge"):
            bridge = self.namespace.get(name)
            if bridge is not None and bridge not in bridges:
                bridges.append(bridge)
        try:
            # Stop ALL Pipe workers before the entry cancels QMT timers or
            # unsubscribes quotes. Either native operation may block or fail.
            for bridge in bridges:
                stop_transport = getattr(bridge, "stop_transport", None)
                if callable(stop_transport):
                    try:
                        stop_transport()
                    except Exception as error:
                        errors.append(str(error))
            original_failed = False
            if self.original_stop is not None:
                try:
                    self.original_stop(context)
                except Exception as error:
                    original_failed = True
                    errors.append(str(error))
            if self.original_stop is None or original_failed:
                for bridge in bridges:
                    try:
                        bridge.close()
                    except Exception as error:
                        errors.append(str(error))
            worker = self.namespace.get("_trade_thread")
            if worker is not None and worker is not _cq_threading.current_thread() and worker.is_alive():
                worker.join(0.5)
            completed = True
        finally:
            with self.mutex:
                self.closing = False
                self.bridges_closed = completed and not errors
                if self.bridges_closed:
                    self.release_if_idle()
        if errors:
            self.failure = "; ".join(errors)
            print(versioned_message("cfquant strategy shutdown failed: %s" % self.failure))
# END GENERATED PIPE RUNTIME

def lite_role_settings(config, channels):
    """A split deployment owns one request channel per QMT process."""
    advanced = config.get("mode") == "lite_advanced"
    role = str(config.get("qmt_role") or "normal") if advanced else "combined"
    if advanced and role not in ("normal", "trade"):
        raise ValueError("invalid ctypes advanced QMT role: %s" % role)
    return role, channels["trade" if role == "trade" else "normal"]


def configure_lite_role_callbacks(bridge, role):
    if role != "trade":
        return

    def local_trade_callback(event_name, obj):
        # The trade process still resolves its own pending requests. Only the
        # normal process publishes account callbacks to external subscribers.
        if event_name == "trader:on_stock_order":
            data = bridge._format_trade_detail(obj, "order")
            bridge._enrich_order_request_fields(data)
            bridge._resolve_pending_sync_order_callback(data)
            bridge._handle_async_order_callback(data)
            bridge._remember_order_callback_fields(data)

    bridge.publish_callback_event = local_trade_callback


_LITE_ROLE, _LITE_REQUEST_CHANNEL = lite_role_settings(RUNTIME_CONFIG, BRIDGE_CHANNELS)
_managed_runtime = ManagedPipeRuntime(RUNTIME_CONFIG.get("managed_strategy")).acquire()
_managed_runtime.namespace = globals()
try:
    _normal_bridge = start_pipe_normal_bridge(
        None,
        pipe_name=PIPE_NAME,
        request_channel=_LITE_REQUEST_CHANNEL,
        request_channels=[_LITE_REQUEST_CHANNEL],
        callback_event_channel=BRIDGE_CHANNELS["callback"],
        bridge_id=BRIDGE_ID,
        account_id=DEFAULT_ACCOUNT_ID,
        show=True,
        schedule_timer=False,
        pump_max_count=NORMAL_PUMP_MAX_COUNT,
        pump_max_ms=NORMAL_PUMP_MAX_MS,
        dispatch_on_qmt_thread=True,
        connect_timeout_ms=PIPE_CONNECT_TIMEOUT_MS,
    )

    _trade_bridge = start_pipe_trade_bridge(
        None,
        pipe_name=PIPE_NAME,
        request_channel=BRIDGE_CHANNELS["trade"],
        bridge_id=BRIDGE_ID,
        account_id=DEFAULT_ACCOUNT_ID,
        show=True,
        connect_timeout_ms=PIPE_CONNECT_TIMEOUT_MS,
    ) if _LITE_ROLE == "combined" else None
    configure_lite_role_callbacks(_normal_bridge, _LITE_ROLE)
    for _account_bridge in (_normal_bridge, _trade_bridge):
        if _account_bridge is not None:
            _account_bridge.account_type = DEFAULT_ACCOUNT_TYPE
except BaseException:
    _managed_runtime.close()
    raise

_print_log("cfquant lite extreme bridge module loaded")
_print_log("cfquant lite extreme entry version:%s" % _ENTRY_VERSION)
_print_log("cfquant lite bridge id:%s pipe:%s normal_channel:%s trade_channel:%s callback_channel:%s" % (
    BRIDGE_ID,
    PIPE_NAME,
    BRIDGE_CHANNELS["normal"],
    BRIDGE_CHANNELS["trade"],
    BRIDGE_CHANNELS["callback"],
))
if QMT_MARKET:
    _print_log("cfquant lite market route market:%s bridge_id:%s" % (QMT_MARKET, BRIDGE_ID))
_print_log("cfquant lite trade loop in thread:%s sleep_seconds:%s" % (TRADE_LOOP_IN_THREAD, TRADE_SLEEP_SECONDS))


def _record_lite_runtime_report_success(reason):
    global _runtime_report_sent_at, _runtime_report_count, _runtime_report_last_error

    _runtime_report_sent_at = time.time()
    _runtime_report_count += 1
    _runtime_report_last_error = ""


def _record_lite_runtime_report_error(reason, error):
    global _runtime_report_last_error

    _runtime_report_last_error = "%s:%s" % (type(error).__name__, error)


def _publish_lite_runtime_report(reason="startup", force=False):
    global _runtime_report_last_attempt_at, _runtime_report_pending_log_at, _runtime_report_last_error

    now = time.time()
    if not force and now - _runtime_report_last_attempt_at < 1.0:
        return False
    _runtime_report_last_attempt_at = now
    if not _normal_bridge:
        return False
    try:
        tx = getattr(_normal_bridge, "tx", None)
        if tx is None:
            raise RuntimeError("normal bridge tx not ready")
        get_tx_conn = getattr(tx, "_get_tx_conn", None)
        if callable(get_tx_conn) and get_tx_conn() is None:
            if now - _runtime_report_pending_log_at >= 30.0:
                _runtime_report_pending_log_at = now
                _print_log("cfquant lite runtime version report pending reason=%s" % reason)
            return False
        _normal_bridge._publish_runtime_report(reason)
        if _runtime_report_last_error:
            return False
        _print_log(
            "cfquant lite runtime version report sent reason=%s version=%s entry_version=%s"
            % (reason, CORE_VERSION, LITE_ENTRY_VERSION)
        )
        return True
    except Exception as e:
        _record_lite_runtime_report_error(reason, e)
        _print_log("cfquant lite runtime version report failed:%s" % _runtime_report_last_error)
        return False


def _attach_normal_status_extra():
    if not _normal_bridge:
        return
    original_status_extra = _normal_bridge._status_extra

    def status_extra_with_trade():
        data = original_status_extra()
        data.update({
            "transport": "lite",
            "transport_mode": RUNTIME_CONFIG.get("mode", "lite"),
            "qmt_role": globals().get("_LITE_ROLE", "combined"),
            "qmt_runtime_mode": "lite_extreme_pipe",
            "qmt_runtime_label": "极致模式",
            "qmt_runtime_core_version": CORE_VERSION,
            "qmt_runtime_entry_version": LITE_ENTRY_VERSION,
            "qmt_runtime_entry_script": "CFQUANT_LITE_SZ.py",
            "qmt_runtime_report_sent_at": _runtime_report_sent_at,
            "qmt_runtime_report_count": _runtime_report_count,
            "qmt_runtime_report_last_error": _runtime_report_last_error,
            "qmt_runtime_module_file": _entry_file_path() or "<string>",
            "qmt_runtime_entry_file": _entry_file_path() or "<string>",
            "qmt_runtime_market": QMT_MARKET,
            "qmt_runtime_market_role": RUNTIME_CONFIG.get("market_role") or ("trade" if QMT_MARKET else ""),
            "qmt_runtime_market_parent_bridge_id": RUNTIME_CONFIG.get("market_route_parent_bridge_id") or "",
            "ctype_trade_bridge_running": bool(_trade_bridge and _trade_bridge.running),
            "ctype_trade_thread_alive": bool(_trade_thread and _trade_thread.is_alive()),
            "ctype_trade_queue_size": _trade_request_queue.qsize(),
            "ctype_trade_timer_key": _trade_timer_key,
            "ctype_trade_loop_started_at": _trade_loop_started_at,
            "ctype_trade_loop_error": _trade_loop_error,
            "ctype_trade_recv_count": _trade_recv_count,
            "ctype_trade_dispatch_count": _trade_dispatch_count,
            "ctype_trade_direct_dispatch_count": _trade_direct_dispatch_count,
            "ctype_trade_reroute_count": _trade_reroute_count,
            "ctype_trade_queue_full_count": _trade_queue_full_count,
            "ctype_trade_last_recv_at": _trade_last_recv_at,
            "ctype_trade_last_dispatch_at": _trade_last_dispatch_at,
            "ctype_trade_request_channel": BRIDGE_CHANNELS["trade"],
            "ctype_trade_loop_in_thread": TRADE_LOOP_IN_THREAD,
            "ctype_trade_sleep_seconds": TRADE_SLEEP_SECONDS,
            "ctype_trade_pump_max_count": TRADE_PUMP_MAX_COUNT,
            "ctype_trade_pump_max_ms": TRADE_PUMP_MAX_MS,
            "ctype_trade_timer_interval_ms": TRADE_TIMER_INTERVAL_MS,
            "ctype_trade_dispatch_thread": "qmt_timer_or_handlebar",
            "ctype_trade_route_mode": "xttrader_to_normal_qmt_timer",
        })
        return data

    _normal_bridge._status_extra = status_extra_with_trade


def _run_trade_loop():
    global _trade_loop_error, _trade_recv_count, _trade_queue_full_count, _trade_last_recv_at

    while _trade_bridge and _trade_bridge.running:
        try:
            tx = _trade_bridge.tx
            if tx is None:
                time.sleep(0.05)
                continue
            raw = tx.Q.get(timeout=TRADE_SLEEP_SECONDS)
            if raw is None:
                continue
            _trade_request_queue.put_nowait(raw)
            _trade_recv_count += 1
            _trade_last_recv_at = time.time()
        except Exception as e:
            if isinstance(e, queue.Empty):
                continue
            if isinstance(e, queue.Full):
                _trade_queue_full_count += 1
                _trade_loop_error = "trade request queue full"
            else:
                _trade_loop_error = "%s:%s" % (type(e).__name__, e)
            _print_log("cfquant lite extreme trade loop error:%s" % _trade_loop_error)
            try:
                time.sleep(0.05)
            except Exception:
                pass


def _drain_trade_requests(source):
    global _trade_dispatch_count, _trade_last_dispatch_at, _trade_loop_error

    if not _trade_bridge:
        return 0
    start = time.perf_counter()
    count = 0
    while count < TRADE_PUMP_MAX_COUNT:
        if TRADE_PUMP_MAX_MS > 0 and (time.perf_counter() - start) * 1000 >= TRADE_PUMP_MAX_MS:
            break
        try:
            raw = _trade_request_queue.get_nowait()
        except queue.Empty:
            break
        try:
            _handle_trade_raw(raw)
            _trade_dispatch_count += 1
            _trade_last_dispatch_at = time.time()
        except Exception as e:
            _trade_loop_error = "%s:%s" % (type(e).__name__, e)
            _print_log("cfquant lite extreme trade dispatch error source=%s error=%s" % (source, _trade_loop_error))
        count += 1
    return count


def _handle_trade_raw(raw):
    if _should_reroute_trade_raw(raw) and _normal_bridge:
        return _reroute_trade_raw_to_normal(raw)
    _handle_trade_raw_direct(raw)


def _should_reroute_trade_raw(raw):
    msg = loads_message(raw)
    if not msg or msg.get("type") != "request":
        return False
    action = str(msg.get("action") or "")
    return action.startswith("xttrader.") or action == "cfquant.query_info"


def _reroute_trade_raw_to_normal(raw):
    global _trade_reroute_count

    _normal_bridge._handle_raw_from_thread(raw)
    _trade_reroute_count += 1


def _handle_trade_raw_direct(raw):
    global _trade_direct_dispatch_count

    _trade_bridge._handle_raw(raw)
    _trade_direct_dispatch_count += 1


def _start_trade_loop():
    global _trade_thread, _trade_loop_started_at, _trade_loop_error

    if not _trade_bridge:
        return
    if _trade_thread is not None and _trade_thread.is_alive():
        return
    if TRADE_LOOP_IN_THREAD:
        _trade_loop_error = ""
        _trade_loop_started_at = time.time()
        _trade_thread = threading.Thread(target=_run_trade_loop)
        _trade_thread.daemon = True
        _trade_thread.start()
        _print_log("cfquant lite extreme trade loop started in worker thread")
        return
    _print_log("cfquant lite extreme trade loop entering current QMT thread")
    _run_trade_loop()


def _bind_dispatch_context(ContextInfo):
    if ContextInfo is None:
        return
    if _normal_bridge:
        _normal_bridge.context = ContextInfo
    if _trade_bridge:
        _trade_bridge.context = ContextInfo


def cfquant_ctype_trade_timer(*args, **kwargs):
    context = args[0] if args else kwargs.get("ContextInfo") or kwargs.get("context")
    _bind_dispatch_context(context)
    _drain_trade_requests("timer")
    if _normal_bridge:
        try:
            _normal_bridge.pump()
        except Exception as e:
            _print_log("cfquant lite normal bridge pump failed source=trade_timer error:%s" % e)


def _schedule_trade_timer(ContextInfo):
    global _trade_timer_key

    if _trade_timer_key or ContextInfo is None:
        return
    try:
        first_time = dt.datetime.now() + dt.timedelta(seconds=1)
        _trade_timer_key = ContextInfo.schedule_run(
            cfquant_ctype_trade_timer,
            first_time,
            repeat_times=-1,
            interval=dt.timedelta(milliseconds=TRADE_TIMER_INTERVAL_MS),
            name="cfquant_lite_trade_bridge_pump",
        )
        _print_log("cfquant lite extreme trade timer scheduled key:%s interval_ms:%s" % (_trade_timer_key, TRADE_TIMER_INTERVAL_MS))
    except Exception as e:
        _print_log("cfquant lite extreme trade timer schedule failed:%s" % e)


_attach_normal_status_extra()
_runtime_report_retry_until = time.time() + 60.0
_publish_lite_runtime_report("module_loaded")
if TRADE_LOOP_IN_THREAD:
    _start_trade_loop()


_QMT_TRADE_CALLBACK_REGISTERED = False


def _register_qmt_trade_callback(ContextInfo, stage):
    global _QMT_TRADE_CALLBACK_REGISTERED

    if ContextInfo is None or _QMT_TRADE_CALLBACK_REGISTERED:
        return
    func = getattr(ContextInfo, "register_callback", None)
    if not callable(func):
        _print_log("cfquant lite qmt trade callback register skipped stage=%s reason=missing register_callback" % stage)
        return
    try:
        func(0)
        _QMT_TRADE_CALLBACK_REGISTERED = True
        _print_log("cfquant lite qmt trade callback registered stage=%s" % stage)
    except Exception as e:
        _print_log("cfquant lite qmt trade callback register failed stage=%s error=%s" % (stage, e))


def _refresh_auto_trade_callback(stage):
    for bridge_name, bridge in (("normal", _normal_bridge), ("trade", _trade_bridge)):
        if bridge is None or not hasattr(bridge, "_enable_auto_trade_callback"):
            continue
        try:
            bridge.auto_trade_callback_enabled = False
            bridge._enable_auto_trade_callback()
            _print_log("cfquant lite auto trade callback refreshed stage=%s bridge=%s" % (stage, bridge_name))
        except Exception as e:
            _print_log("cfquant lite auto trade callback refresh failed stage=%s bridge=%s error=%s" % (stage, bridge_name, e))


def _callback_brief(obj):
    try:
        parts = []
        for name in ("account_id", "m_strAccountID", "m_strInstrumentID", "m_strExchangeID", "m_strOrderSysID", "m_nOrderID", "m_strRemark"):
            value = getattr(obj, name, None)
            if value is None and hasattr(obj, "get"):
                value = obj.get(name)
            if value not in (None, ""):
                parts.append("%s=%s" % (name, value))
        return " ".join(parts) or type(obj).__name__
    except Exception:
        return type(obj).__name__


def _object_to_callback_dict(obj):
    if hasattr(obj, "items"):
        return dict(obj)
    fields = (
        "account_id", "account_type", "m_strAccountID", "m_strAccountId",
        "m_strAccount", "m_accountID", "accountID", "m_nAccountType", "m_strAccountType",
        "stock_code", "code", "market", "exchange_id",
        "m_strInstrumentID", "m_strExchangeID", "orderCode", "m_nMarket",
        "order_id", "order_ref", "order_sysid",
        "m_nRef", "m_nOrderID", "m_strOrderRef", "m_strOrderID", "m_strOrderSysID",
        "order_remark", "remark", "strategy_name", "strategyName",
        "m_strRemark", "m_strOrderRemark", "m_strStrategyName",
        "order_type", "m_nOrderType", "m_nBusinessType",
        "order_volume", "m_nVolumeTotalOriginal", "m_nOrderVolume", "m_nVolume",
        "price", "modelPrice", "modelVolume", "opType", "orderType", "prType",
        "m_dLimitPrice", "m_dOrderPrice", "m_dPrice",
        "error_id", "error_code", "m_nErrorID",
        "error_msg", "message", "msg", "m_strErrorMsg",
    )
    data = {}
    getter = getattr(obj, "get", None)
    for name in fields:
        try:
            value = getattr(obj, name)
        except Exception:
            value = None
        if value is None and callable(getter):
            try:
                value = getter(name)
            except Exception:
                value = None
        if value is not None:
            data[name] = value
    if data:
        return data
    if hasattr(obj, "__dict__"):
        return dict(vars(obj))
    return {"value": str(obj)}

def init(ContextInfo):
    global _runtime_report_retry_until

    _register_qmt_trade_callback(ContextInfo, "init")
    if _normal_bridge:
        _normal_bridge.set_context(ContextInfo)
        _print_log("cfquant lite normal context ready version:%s" % _ENTRY_VERSION)
    if _trade_bridge:
        _trade_bridge.set_context(ContextInfo)
        _print_log("cfquant lite extreme trade context ready version:%s" % _ENTRY_VERSION)
    _start_trade_loop()
    _schedule_trade_timer(ContextInfo)
    _runtime_report_retry_until = time.time() + 60.0
    if not _runtime_report_sent_at:
        _publish_lite_runtime_report("context_ready", force=True)


def after_init(ContextInfo):
    _register_qmt_trade_callback(ContextInfo, "after_init")
    _refresh_auto_trade_callback("after_init")


def handlebar(ContextInfo):
    _bind_dispatch_context(ContextInfo)
    if TRADE_LOOP_IN_THREAD:
        _start_trade_loop()
    _drain_trade_requests("handlebar")
    if not _runtime_report_sent_at and time.time() <= _runtime_report_retry_until:
        _publish_lite_runtime_report("startup_retry")
    if _normal_bridge:
        _normal_bridge.pump()


def stop(ContextInfo):
    global _normal_bridge, _trade_bridge, _trade_timer_key

    if ContextInfo is not None and _trade_timer_key:
        try:
            ContextInfo.cancel_schedule_run(_trade_timer_key)
        except Exception as e:
            _print_log("cfquant lite extreme trade timer cancel failed:%s" % e)
        _trade_timer_key = None

    if _trade_bridge:
        _trade_bridge.close()
        _trade_bridge = None
        _print_log("cfquant lite extreme trade bridge stopped")
    if _normal_bridge:
        _normal_bridge.close()
        _normal_bridge = None
        _print_log("cfquant lite normal bridge stopped")


def _publish_callback(event_name, obj):
    try:
        if get_log_enabled():
            _print_log("cfquant lite raw qmt callback received event=%s %s" % (event_name, _callback_brief(obj)))
        if _normal_bridge:
            _normal_bridge.publish_callback_event(event_name, obj)
        # The low-latency trade bridge is a separate bridge instance. Forward
        # stock-order callbacks to it so synchronous order-id resolution can
        # wake without waiting for the timeout.
        if event_name == "trader:on_stock_order" and _trade_bridge:
            data = _normal_bridge._format_trade_detail(obj, "order") if _normal_bridge else obj
            _trade_bridge._resolve_pending_sync_order_callback(data)
    except Exception as e:
        _print_log("cfquant lite extreme callback publish failed event=%s error=%s" % (event_name, e))


def account_callback(ContextInfo, accountInfo):
    _publish_inner_callback('account_callback', ContextInfo, accountInfo)
    _publish_callback("trader:on_stock_asset", accountInfo)


def order_callback(ContextInfo, orderInfo):
    _publish_inner_callback('order_callback', ContextInfo, orderInfo)
    _publish_callback("trader:on_stock_order", orderInfo)


def deal_callback(ContextInfo, dealInfo):
    _publish_inner_callback('deal_callback', ContextInfo, dealInfo)
    _publish_callback("trader:on_stock_trade", dealInfo)


def trade_callback(ContextInfo, tradeInfo):
    _publish_callback("trader:on_stock_trade", tradeInfo)


def position_callback(ContextInfo, positionInfo):
    _publish_inner_callback('position_callback', ContextInfo, positionInfo)
    _publish_callback("trader:on_stock_position", positionInfo)


def order_error_callback(ContextInfo, orderError):
    _publish_callback("trader:on_order_error", orderError)


def orderError_callback(ContextInfo, passOrderInfo, msg):
    _publish_inner_callback('orderError_callback', ContextInfo, passOrderInfo, msg)
    data = _object_to_callback_dict(passOrderInfo)
    data["error_msg"] = msg
    _publish_callback("trader:on_order_error", data)


def cancel_error_callback(ContextInfo, cancelError):
    _publish_callback("trader:on_cancel_error", cancelError)


def cancelError_callback(ContextInfo, cancelError):
    _publish_callback("trader:on_cancel_error", cancelError)


def order_stock_async_response_callback(ContextInfo, response):
    _publish_callback("trader:on_order_stock_async_response", response)


def cancel_order_stock_async_response_callback(ContextInfo, response):
    _publish_callback("trader:on_cancel_order_stock_async_response", response)

_managed_runtime.bind(globals())


def task_callback(ContextInfo, taskInfo):
    _publish_inner_callback('task_callback', ContextInfo, taskInfo)


def credit_account_callback(ContextInfo, seq, result):
    _publish_inner_callback('credit_account_callback', ContextInfo, seq, result)


def credit_opvolume_callback(ContextInfo, accid, seq, ret, result):
    _publish_inner_callback('credit_opvolume_callback', ContextInfo, accid, seq, ret, result)
