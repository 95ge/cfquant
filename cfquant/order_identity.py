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
