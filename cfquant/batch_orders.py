"""Batch wire contract and QMT execution, compatible with embedded Python 3.6."""

import math
import os
import re
import time
from collections.abc import Mapping
from numbers import Integral, Real
from .stock_connect import normalize_connect_code, validate_connect_market
from .order_identity import prepare_order_remark, order_remark_key, restore_order_remark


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
