"""Regression coverage for QMT reporting a failed cancel as an order error."""

import ast
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from cfquant.order_identity import OrderCallbackCache, cancel_failure_data
from cfquant.tests.test_112_交易回调策略信息与时间转换 import bridge, publish, raw
from cfquant.xttrader import XtQuantTrader, XtQuantTraderCallback
from cfquant.xttype import XtCancelError, XtOrderError


MESSAGE = "委托 [001234] 撤单失败，原因：当前委托状态[已成]不可撤"
SCRIPTS = Path(__file__).resolve().parents[2] / "qmt_scripts"


def failure(**extra):
    return dict({"account_id": "TEST_ONLY", "account_type": "STOCK", "error_msg": MESSAGE}, **extra)


def events(bridge):
    return [json.loads(call[1]) for call in bridge.tx.pushes if call[0] == "event"]


@pytest.mark.parametrize("path", sorted(SCRIPTS.rglob("CFQUANT_LITE*.py")) +
                         sorted(SCRIPTS.rglob("CFQUANT_CTYPE_ALL_LOWLAT*.py")) +
                         [SCRIPTS / "CFQUANT.py"], ids=lambda p: p.stem)
def test_native_order_error_keeps_aliases_before_routing(path):
    tree = ast.parse(path.read_text(encoding="gbk"), feature_version=(3, 6))
    emitted = []
    namespace = {"_publish_inner_callback": lambda *args: None,
                 "_publish_callback": lambda name, data: emitted.append((name, data))}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and
             n.name in ("_object_to_callback_dict", "orderError_callback")]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), namespace)
    args = SimpleNamespace(accountID="TEST_ONLY", orderCode="SZ000001", strategyName="alpha",
                           m_nAccountType=2, m_nErrorID=512)
    namespace["orderError_callback"](None, args, MESSAGE)
    (name, data), = emitted
    assert name == "trader:on_order_error"
    assert data == dict(vars(args), error_msg=MESSAGE)


def test_cancel_failure_never_queues_for_the_next_order(bridge):
    bridge.publish_callback_event("trader:on_order_error", failure())
    publish(bridge, "order", raw(m_nRef=222, m_strOrderSysID="OTHER"))
    assert not bridge.pending_order_errors
    first, second = events(bridge)
    assert first["event"] == "trader:on_cancel_error"
    assert second["event"] == "trader:on_stock_order"
    error = XtCancelError.from_any(first["data"])
    assert (error.order_sysid, error.order_id, error.error_id) == ("001234", -1, None)
    assert error.error_msg == MESSAGE


@pytest.mark.parametrize("source", ["callback", "query"])
def test_cancel_recovers_unique_order_without_strategy_or_remark(bridge, source):
    row = raw(m_strOrderSysID="001234")
    if source == "query":
        bridge.globals_dict["get_trade_detail_data"] = lambda *args: [row]
        bridge._query_trade_detail({"account": {"account_id": "TEST_ONLY", "account_type": "STOCK"}}, "order")
    else:
        publish(bridge, "order", row)
    bridge.globals_dict["get_trade_detail_data"] = lambda *args: pytest.fail("blocking query in callback")
    bridge.publish_callback_event("trader:on_order_error", failure())
    last = events(bridge)[-1]
    assert last["event"] == "trader:on_cancel_error"
    error = XtCancelError.from_any(last["data"])
    assert (error.order_id, error.order_sysid) == (700009, "001234")
    assert (error.stock_code, error.market, error.error_id) == ("000001.SZ", 1, None)


def test_cancel_preserves_structured_fields_on_conflict(bridge):
    publish(bridge, "order", raw(m_strOrderSysID="001234", m_strStrategyName="other"))
    bridge.publish_callback_event("trader:on_order_error", failure(
        order_id=123, stock_code="600000.SH", error_id=7001, strategy_name="alpha", order_remark="tag"))
    last = events(bridge)[-1]
    assert last["event"] == "trader:on_cancel_error"
    error = XtCancelError.from_any(last["data"])
    assert (error.order_id, error.stock_code, error.error_id) == (123, "600000.SH", 7001)
    assert (error.strategy_name, error.order_remark, error.error_msg) == ("alpha", "tag", MESSAGE)


def test_callback_aliases_and_public_strategy_metadata(bridge):
    publish(bridge, "order", raw(m_strOrderSysID="001234", m_strStrategyName="alpha",
                                 m_strRemark="tag__cfq_" + "a" * 32))
    bridge.publish_callback_event("trader:on_order_error", dict(
        accountID="TEST_ONLY", orderCode="SZ000001", m_nAccountType=2, m_strErrorMsg=MESSAGE, m_nErrorID=512))
    last = events(bridge)[-1]
    assert (last["event"], last["account_id"]) == ("trader:on_cancel_error", "TEST_ONLY")
    error = XtCancelError.from_any(last["data"])
    assert (error.order_id, error.stock_code, error.error_id) == (700009, "000001.SZ", 512)
    assert (error.strategy_name, error.order_remark) == ("alpha", "tag")
    assert error.cfquant_child_id == "a" * 32 + ":700009"


def remember(cache, order_id, stock="000001.SZ", account_type="stock", **fields):
    row = dict(account_id="TEST_ONLY", stock_code=stock, order_id=order_id, order_sysid="001234")
    row.update(fields)
    cache.remember(row, account_type)


def lookup(cache, **extra):
    return XtCancelError.from_any(cache.enrich_cancel(cancel_failure_data(failure(**extra)), "STOCK"))


def test_scoped_lookup_distinguishes_broker_ids_and_markets():
    cache = OrderCallbackCache()
    remember(cache, 111, strategy_name="alpha")
    remember(cache, 222, account_id="other")
    remember(cache, 333, account_type="CREDIT")
    remember(cache, 1234, order_sysid="other")
    assert lookup(cache).order_id == 111
    remember(cache, 444, "600000.SH")
    assert lookup(cache).order_id == -1
    assert lookup(cache, market=0).order_id == 444
    assert lookup(cache, m_nMarket=1).order_id == 111
    assert lookup(cache, stock_code="600000.SH", market="SZ").order_id == -1
    assert lookup(cache, stock_code="000001.SZ", order_id=999).strategy_name == ""
    remember(cache, 555, strategy_name="beta")
    assert lookup(cache, market="SZ").order_id == -1
    assert lookup(cache, order_id=555, market="SZ").order_id == 555


def test_historical_rows_eviction_and_day_rollover():
    cache = OrderCallbackCache(max_orders=1)
    remember(cache, 123, order_date="19990101")
    assert lookup(cache).order_id == -1
    remember(cache, 111)
    assert lookup(cache).order_id == 111
    remember(cache, 222, order_sysid="OTHER")
    assert lookup(cache).order_id == -1
    remember(cache, 333)
    assert lookup(cache).order_id == 333
    cache.day = "19990101"
    assert lookup(cache).order_id == -1
    assert not cache.records and not cache.by_ref


def test_missing_account_type_requires_unique_order_within_account(bridge):
    publish(bridge, "order", raw(m_strOrderSysID="001234", m_nAccountType=3))
    msg = dict(accountID="TEST_ONLY", error_msg=MESSAGE)
    bridge.publish_callback_event("trader:on_order_error", msg)
    event = events(bridge)[-1]
    assert event["account_type"] == "CREDIT"
    assert XtCancelError.from_any(event["data"]).order_id == 700009
    publish(bridge, "order", raw(m_strOrderSysID="001234", m_nAccountType=2, m_nRef=700010))
    bridge.publish_callback_event("trader:on_order_error", msg)
    assert XtCancelError.from_any(events(bridge)[-1]["data"]).order_id == -1


@pytest.mark.parametrize("name", ["on_order_error", "on_cancel_error"])
@pytest.mark.parametrize("legacy", [False, True])
def test_sdk_dispatches_once_for_old_and_new_bridges(name, legacy):
    received = []

    class Listener(XtQuantTraderCallback):
        def on_order_error(self, error):
            received.append(("order", error))

    callback = Listener()
    if not legacy:
        callback.on_cancel_error = lambda error: received.append(("cancel", error))
    trader = XtQuantTrader(callback=callback)
    try:
        data = failure(order_id=123, order_remark="tag")
        if name == "on_order_error":
            data["error_id"] = 1234  # Old bridge extracted the bracketed contract as an int.
        else:
            data["order_sysid"] = "001234"
        trader._make_trader_handler(name)(data)
        (kind, error), = received
        assert kind == ("order" if legacy else "cancel")
        assert isinstance(error, XtOrderError if legacy else XtCancelError)
        assert (error.order_id, error.order_sysid, error.error_id, error.order_remark) == (123, "001234", None, "tag")
    finally:
        trader.stop()


def test_async_ack_error_and_ordinary_rejection_stay_distinct():
    callback = XtQuantTraderCallback()
    received = []
    callback.on_order_error = callback.on_cancel_error = received.append
    callback.on_cancel_order_stock_async_response = received.append
    trader = XtQuantTrader(callback=callback)
    try:
        ack = trader._make_trader_handler("on_cancel_order_stock_async_response")
        order_error = trader._make_trader_handler("on_order_error")
        trader._register_pending_async_cancel(42)
        ack(dict(seq=42, cancel_result=0))
        order_error(failure(seq=42, m_nErrorID=725))
        ack(dict(seq=42, cancel_result=0))
        order_error(failure(error_msg="[251005] 报单失败"))
        response, cancel, order = received
        assert response.seq == 42 and response.cancel_result == 0
        assert isinstance(cancel, XtCancelError) and cancel.error_id == 725
        assert isinstance(order, XtOrderError) and order.error_id == 251005
    finally:
        trader.stop()


def test_old_bridge_mismatched_next_order_is_not_the_cancel_target():
    callback = XtQuantTraderCallback()
    received = []
    callback.on_cancel_error = received.append
    trader = XtQuantTrader(callback=callback)
    try:
        raw_error = failure(order_id=222, m_nOrderID=222, m_nRef=222, order_sysid="OTHER",
                            stock_code="600000.SH", strategy_name="other", order_remark="other", error_id=1234)
        trader._make_trader_handler("on_order_error")(raw_error)
        error, = received
        assert (error.order_id, error.order_sysid, error.error_id) == (-1, "001234", None)
        assert not (error.stock_code or error.strategy_name or error.order_remark)
        assert error.cfquant_conflicting_order["order_id"] == 222
        assert error.cfquant_conflicting_order["order_sysid"] == "OTHER"
        assert raw_error["order_id"] == 222
    finally:
        trader.stop()


def test_sdk_preserves_native_id_and_real_error_code_even_when_code_equals_sysid():
    raw_error = failure(m_nOrderID=123, m_nErrorID=1234, error_id=1234, m_strRemark="test")
    error = XtCancelError.from_any(cancel_failure_data(raw_error, legacy=True))
    assert (error.order_id, error.error_id, error.order_sysid, error.order_remark) == (123, 1234, "001234", "test")
