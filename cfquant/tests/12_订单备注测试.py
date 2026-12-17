import json
import sys
import threading
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from cfquant import runtime_services as web
from cfquant import order_meta
from cfquant import xtconstant
from cfquant.order_identity import original_order_remark
from cfquant.pipe_bridge import PipeNormalQmtBridge, PipeTradeBridge
from cfquant.qmt_bridge import CfquantQmtBridge
from cfquant.normal_bridge import NormalQmtBridge
from cfquant.tx_trade_bridge import TxTradeBridge
from cfquant.xttype import XtTrade


class DummyContext(object):
    pass


def _wire_remark(text):
    # Stable native echo for these single-submission fixtures.
    return text + "__cfq_0123456789abcdef0123456789abcdef"


def _base_order_params(**overrides):
    params = {
        "account": {"account_id": "A123", "account_type": "STOCK"},
        "stock_code": "000001.SZ",
        "order_type": 23,
        "order_volume": 100,
        "price_type": 11,
        "price": 10.0,
    }
    params.update(overrides)
    original = next((params[name] for name in ("order_remark", "remark", "strategy_name") if params.get(name)), "")
    if original:
        params["cfquant_order_remark"] = _wire_remark(original)
    return params


def _recording_passorder(calls):
    def passorder(*args):
        calls.append(args)
        return "ORDER-1"

    return passorder


def _recording_cancel(calls):
    def cancel(*args):
        calls.append(args)
        return True

    return cancel


class RecordingTx(object):
    def __init__(self):
        self.pushes = []
        self.store = {}

    def push(self, *args):
        self.pushes.append(args)
        return 0

    def get(self, key):
        return self.store.get(key)

    def put(self, key, value):
        self.store[key] = value
        return 0

    def dict_change(self, var, key, value):
        bucket = self.store.setdefault(var, {})
        bucket[key] = value
        return 0


def test_qmt_bridge_uses_strategy_name_as_default_remark():
    calls = []
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(_base_order_params(strategy_name="strategy-a"))

    assert result["order_remark"] == "strategy-a"
    assert calls[0][7].split("&&&", 1)[0] == "strategy-a"
    assert original_order_remark(calls[0][9]) == "strategy-a"


def test_qmt_bridge_remark_alias_precedes_strategy_name():
    calls = []
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(_base_order_params(remark="remark-a", strategy_name="strategy-a"))

    assert result["order_remark"] == "remark-a"
    assert original_order_remark(calls[0][9]) == "remark-a"


def test_qmt_bridge_query_trade_restores_strategy_name_from_submitted_remark():
    raw_trade = {
        "m_strAccountID": "A123",
        "m_nRef": 700002,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_strRemark": _wire_remark('remark-a'),
        "m_strStrategyName": "",
        "m_dPrice": 10.0,
        "m_nVolume": 100,
    }
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 700002,
            "get_trade_detail_data": lambda *args: [raw_trade],
        },
    )

    bridge._order_stock(_base_order_params(order_remark="remark-a", strategy_name="strategy-a"))
    rows = bridge._query_trade_detail(
        {"account": {"account_id": "A123", "account_type": "STOCK"}},
        "DEAL",
    )
    trade = XtTrade.from_any(rows[0])

    assert rows[0]["strategy_name"] == "strategy-a"
    assert rows[0]["m_strStrategyName"] == "strategy-a"
    assert trade.strategy_name == "strategy-a"
    assert trade.order_remark == "remark-a"


def test_tx_trade_bridge_order_remark_precedes_strategy_name():
    calls = []
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(
        _base_order_params(order_remark="remark-a", strategy_name="strategy-a"),
        {"id": "request-1"},
    )

    assert result["order_remark"] == "remark-a"
    assert calls[0][7].split("&&&", 1)[0] == "strategy-a"
    assert original_order_remark(calls[0][9]) == "remark-a"


def test_tx_trade_bridge_resolves_zero_passorder_result_from_matching_detail():
    calls = []

    def get_last_order_id(*args):
        calls.append(args)
        return "900001"

    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": get_last_order_id,
            "get_trade_detail_data": lambda *args: [{
                "m_nRef": 700002, "m_strOrderSysID": "900002", "m_strRemark": _wire_remark('remark'),
                "m_strInstrumentID": "000001", "m_strExchangeID": "SZ",
            }],
        },
    )

    result = bridge._order_stock(
        _base_order_params(strategy_name="hxy", order_remark="remark"),
        {"id": "request-1"},
    )

    assert result["request_result"] == 0
    assert result["order_id"] == 700002
    assert calls == [
        ("A123", "stock", "order", "hxy"),
    ]


def test_qmt_bridge_resolves_zero_passorder_result_from_matching_detail():
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": lambda *args: "900001",
            "get_trade_detail_data": lambda *args: [{
                "m_nRef": 800002, "m_strOrderSysID": "900002", "m_strRemark": _wire_remark('remark'),
                "m_strInstrumentID": "000001", "m_strExchangeID": "SZ",
            }],
        },
    )

    result = bridge._order_stock(
        _base_order_params(strategy_name="hxy", order_remark="remark"),
    )

    assert result["request_result"] == 0
    assert result["order_id"] == 800002


def test_qmt_bridge_waits_for_delayed_internal_id_instead_of_returning_sysid():
    last_ids = iter(("898", "899"))
    snapshots = iter(([], [{
        "m_nRef": 1082130604, "m_strOrderSysID": "899", "m_strRemark": _wire_remark('remark'),
        "m_strInstrumentID": "000001", "m_strExchangeID": "SZ",
    }]))
    bridge = CfquantQmtBridge(
        DummyContext(), show=False, globals_dict={
            "passorder": lambda *args: None,
            "get_last_order_id": lambda *args: next(last_ids),
            "get_trade_detail_data": lambda *args: next(snapshots),
        },
    )
    result = bridge._order_stock(_base_order_params(order_remark="remark"))
    assert result["order_id"] == 1082130604


def test_qmt_bridge_missing_detail_does_not_expose_latest_sysid_as_order_id():
    last_ids = iter(("898", "899"))
    bridge = CfquantQmtBridge(
        DummyContext(), show=False, globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": lambda *args: next(last_ids),
            "get_trade_detail_data": lambda *args: [],
        },
    )
    result = bridge._order_stock(_base_order_params(order_remark="remark", find_order_wait=0))
    assert result["order_id"] == -1
    assert result["request_result"] == 0


def test_tx_trade_bridge_async_zero_is_accepted_without_sync_order_lookup():
    last_order_id_calls = []
    detail_calls = []
    events = []

    def get_last_order_id(*args):
        last_order_id_calls.append(args)
        return "700001"

    def get_trade_detail_data(*args):
        detail_calls.append(args)
        return []

    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": get_last_order_id,
            "get_trade_detail_data": get_trade_detail_data,
        },
    )
    bridge._send_trader_event = lambda client_id, name, data: events.append((client_id, name, data))

    result = bridge._order_stock_async(
        _base_order_params(strategy_name="hxy", order_remark="remark", seq=21),
        {"id": "request-1", "client_id": "client-1"},
    )

    assert result == {"seq": 21, "accepted": True, "request_result": 0}
    assert len(last_order_id_calls) == 1
    assert detail_calls == []
    assert events == []
    assert len(bridge.pending_async_orders) == 1

    assert bridge._handle_async_order_callback({
        "m_strAccountID": "A123",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 700002,
        "m_strRemark": _wire_remark('other-remark'),
    }) is False
    assert bridge._handle_async_order_callback({
        "m_strAccountID": "A123",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 700002,
        "m_strRemark": _wire_remark('remark'),
        "m_strStrategyName": "hxy",
    }) is True
    assert events == [("client-1", "on_order_stock_async_response", {
        "account_type": "STOCK",
        "account_id": "A123",
        "order_id": 700002,
        "strategy_name": "hxy",
        "order_remark": "remark",
        "seq": 21,
        "cfquant_order_remark": _wire_remark("remark"),
        "cfquant_submission_id": "0123456789abcdef0123456789abcdef",
        "cfquant_child_id": "0123456789abcdef0123456789abcdef:700002",
    })]
    assert bridge.pending_async_orders == []


def test_qmt_bridge_async_zero_waits_for_matching_order_callback():
    events = []
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": lambda *args: "800001",
        },
    )
    bridge._send_trader_event = lambda client_id, name, data: events.append((client_id, name, data))

    result = bridge._order_stock_async(
        _base_order_params(strategy_name="hxy", order_remark="remark", seq=22),
        {"id": "request-2", "client_id": "client-2"},
    )

    assert result == {"seq": 22, "accepted": True, "request_result": 0}
    assert events == []
    assert bridge._handle_async_order_callback({
        "account_id": "A123",
        "stock_code": "000001.SZ",
        "order_id": 800002,
        "order_remark": _wire_remark('remark'),
    }) is True
    assert events[0][2] == {
        "account_type": "STOCK",
        "account_id": "A123",
        "order_id": 800002,
        "strategy_name": "hxy",
        "order_remark": "remark",
        "seq": 22,
        "cfquant_order_remark": _wire_remark("remark"),
        "cfquant_submission_id": "0123456789abcdef0123456789abcdef",
        "cfquant_child_id": "0123456789abcdef0123456789abcdef:800002",
    }


def test_qmt_bridge_async_positive_request_result_waits_for_real_order_callback():
    events = []
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 635082606,
            "get_last_order_id": lambda *args: "635082605",
        },
    )
    bridge._send_trader_event = lambda client_id, name, data: events.append((client_id, name, data))

    result = bridge._order_stock_async(
        _base_order_params(strategy_name="hxy", order_remark="remark", seq=25),
        {"id": "request-5", "client_id": "client-5"},
    )

    assert result == {"seq": 25, "accepted": True, "request_result": 635082606}
    assert events == []
    assert len(bridge.pending_async_orders) == 1
    assert bridge._handle_async_order_callback({
        "account_id": "A123",
        "stock_code": "000001.SZ",
        "m_nRef": 700025,
        "m_strOrderSysID": "635082606",
        "order_remark": _wire_remark('remark'),
    }) is True
    assert events[0][2]["order_id"] == 700025


def test_tx_trade_bridge_async_positive_request_result_waits_for_real_order_callback():
    events = []
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 635082606,
            "get_last_order_id": lambda *args: "635082605",
        },
    )
    bridge._send_trader_event = lambda client_id, name, data: events.append((client_id, name, data))

    result = bridge._order_stock_async(
        _base_order_params(strategy_name="hxy", order_remark="remark", seq=26),
        {"id": "request-6", "client_id": "client-6"},
    )

    record = bridge.order_meta_cache.by_user[("default", "STOCK", "A123", _wire_remark("remark"))]
    assert result == {"seq": 26, "accepted": True, "request_result": 635082606}
    assert order_meta.canonical_order_id_from_record(record) is None
    assert events == []
    assert len(bridge.pending_async_orders) == 1
    assert bridge._handle_async_order_callback({
        "m_strAccountID": "A123",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 700026,
        "m_strOrderSysID": "635082606",
        "m_strRemark": _wire_remark('remark'),
    }) is True
    assert events[0][2]["order_id"] == 700026


def test_tx_trade_bridge_async_explicit_failure_is_not_registered():
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": lambda *args: -1},
    )

    result = bridge._order_stock_async(
        _base_order_params(seq=23),
        {"id": "request-3", "client_id": "client-3"},
    )

    assert result == {"seq": -1, "accepted": False, "request_result": -1}
    assert bridge.pending_async_orders == []


def test_normal_bridge_turns_real_order_callback_into_xtorderresponse():
    events = []
    bridge = NormalQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: None,
            "get_last_order_id": lambda *args: "700001",
        },
    )
    bridge.tx = RecordingTx()
    bridge._send_trader_event = lambda client_id, name, data: events.append((client_id, name, data))
    bridge._order_stock_async(
        _base_order_params(strategy_name="hxy", order_remark="remark", seq=24),
        {"id": "request-4", "client_id": "client-4"},
    )

    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "A123",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 700002,
        "m_strOrderRef": "700002",
        "m_strOrderSysID": "SYS-2",
        "m_strRemark": _wire_remark("remark"),
        "m_strStrategyName": "",
    })

    response_events = [item for item in events if item[1] == "on_order_stock_async_response"]
    assert response_events == [("client-4", "on_order_stock_async_response", {
        "account_type": "STOCK",
        "account_id": "A123",
        "order_id": 700002,
        "strategy_name": "hxy",
        "order_remark": "remark",
        "seq": 24,
        "cfquant_order_remark": _wire_remark("remark"),
        "cfquant_submission_id": "0123456789abcdef0123456789abcdef",
        "cfquant_child_id": "0123456789abcdef0123456789abcdef:700002",
    })]
    callback_pushes = [item for item in bridge.tx.pushes if item[0] == "event"]
    callback_payload = json.loads(callback_pushes[0][1])
    assert callback_payload["data"]["order_remark"] == "remark"
    assert callback_payload["data"]["strategy_name"] == "hxy"


def test_normal_bridge_trade_callback_restores_strategy_name_from_submitted_remark():
    bridge = NormalQmtBridge(
        DummyContext(),
        show=False,
        schedule_timer=False,
        order_meta_enabled=False,
    )
    bridge.tx = RecordingTx()
    bridge._remember_order_request("A123", "000001.SZ", "remark", "hxy")

    bridge.publish_callback_event("trader:on_stock_trade", {
        "m_strAccountID": "A123",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 700009,
        "m_strRemark": "remark",
        "m_strStrategyName": "",
        "m_dPrice": 10.0,
        "m_nVolume": 100,
    })

    callback_payload = json.loads([item for item in bridge.tx.pushes if item[0] == "event"][-1][1])
    data = callback_payload["data"]
    trade = XtTrade.from_any(data)
    assert data["strategy_name"] == "hxy"
    assert data["m_strStrategyName"] == "hxy"
    assert trade.strategy_name == "hxy"
    assert trade.order_remark == "remark"


def test_tx_trade_bridge_pushes_order_meta_before_passorder_and_persists_account_store():
    calls = []
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={},
    )
    bridge.tx = RecordingTx()

    def passorder(*args):
        calls.append((args, list(bridge.tx.pushes), dict(bridge.tx.store)))
        return 700010

    bridge.globals_dict["passorder"] = passorder

    result = bridge._order_stock(
        _base_order_params(order_remark="user-001", strategy_name="fast-strategy", find_order_wait=0),
        {"id": "request-meta-1"},
    )

    expected_channel = order_meta.account_meta_channel("default", "STOCK", "A123")
    store_key = order_meta.account_store_key("default", "STOCK", "A123")
    assert result["order_id"] == 700010
    assert calls[0][1][0][0] == order_meta.ORDER_META_PUSH_KEY
    assert calls[0][1][0][2] == expected_channel
    assert order_meta.store_user_key(result["cfquant_order_remark"]) in calls[0][2][store_key]
    assert order_meta.store_order_ref_key("700010") in bridge.tx.store[store_key]


def test_normal_bridge_receives_order_meta_push_and_fills_cross_qmt_order_callback():
    bridge = NormalQmtBridge(DummyContext(), show=False, schedule_timer=False)
    bridge.tx = RecordingTx()
    record = order_meta.normalize_record({
        "bridge_id": "default",
        "account_id": "A123",
        "account_type": "STOCK",
        "stock_code": "000001.SZ",
        "order_type": 23,
        "price_type": 11,
        "price": 10.0,
        "order_volume": 100,
        "strategy_name": "fast-strategy",
        "order_remark": "user-001",
        "user_order_id": "user-001",
    })

    assert bridge._handle_order_meta_raw(
        "%s|%s" % (order_meta.ORDER_META_PUSH_KEY, order_meta.encode_record(record))
    ) is True
    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "A123",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 9001,
        "m_strOrderRef": "9001",
        "m_strRemark": None,
        "m_strStrategyName": None,
    })

    callback_payload = json.loads([item for item in bridge.tx.pushes if item[0] == "event"][-1][1])
    data = callback_payload["data"]
    store_key = order_meta.account_store_key("default", "STOCK", "A123")
    assert data["strategy_name"] == "fast-strategy"
    assert data["order_remark"] == "user-001"
    assert data["cfquant_order_meta_hit"] is True
    assert data["cfquant_order_meta_match"] == "pending_fifo"
    assert order_meta.store_user_key("user-001") in bridge.tx.store[store_key]
    assert order_meta.store_order_ref_key("9001") in bridge.tx.store[store_key]


def test_normal_bridge_order_meta_store_fallback_is_account_scoped():
    bridge = NormalQmtBridge(DummyContext(), show=False, schedule_timer=False)
    bridge.tx = RecordingTx()
    store_key = order_meta.account_store_key("default", "STOCK", "A123")
    record = order_meta.normalize_record({
        "bridge_id": "default",
        "account_id": "A123",
        "account_type": "STOCK",
        "stock_code": "000001.SZ",
        "strategy_name": "strategy-a",
        "order_remark": "user-a",
        "user_order_id": "user-a",
    })
    bridge.tx.put(store_key, {
        order_meta.store_user_key("user-a"): order_meta.encode_record(record),
    })

    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "A123",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 9002,
        "m_strOrderRef": "9002",
        "m_strRemark": "",
        "m_strStrategyName": "",
    })
    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "B123",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 9003,
        "m_strOrderRef": "9003",
        "m_strRemark": "",
        "m_strStrategyName": "",
    })

    callback_payloads = [json.loads(item[1]) for item in bridge.tx.pushes if item[0] == "event"]
    assert callback_payloads[-2]["data"]["strategy_name"] == "strategy-a"
    assert callback_payloads[-2]["data"]["order_remark"] == "user-a"
    assert callback_payloads[-1]["data"]["strategy_name"] == ""
    assert callback_payloads[-1]["data"]["order_remark"] == ""
    assert "cfquant_order_meta_hit" not in callback_payloads[-1]["data"]


def test_normal_bridge_keeps_bound_meta_pending_until_real_callback_ref_arrives():
    bridge = NormalQmtBridge(DummyContext(), show=False, schedule_timer=False)
    bridge.tx = RecordingTx()
    strategy = "\u7b56\u7565\u540d\u79f0\u7b2c6\u6b21"
    record = order_meta.normalize_record({
        "bridge_id": "default",
        "account_id": "8885060548",
        "account_type": "STOCK",
        "stock_code": "000001.SZ",
        "order_type": 23,
        "price_type": 11,
        "price": 11.5,
        "order_volume": 100,
        "strategy_name": strategy,
        "order_remark": "666666666",
        "user_order_id": "666666666",
        "status": "bound",
        "order_ref": "1090571181",
        "m_strOrderRef": "1090571181",
    })

    bridge.order_meta_cache.upsert(record)
    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "8885060548",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 1090571185,
        "m_nOrderID": 1090571185,
        "m_strOrderRef": "1602193470259167414",
        "m_strOrderID": "1602193470259167414",
        "m_strOrderSysID": "635082606",
        "m_nOrderType": 23,
        "m_nOrderPriceType": 50,
        "m_dLimitPrice": 11.5,
        "m_nVolumeTotalOriginal": 100,
        "m_strRemark": "",
        "m_strOrderRemark": "",
        "m_strStrategyName": "",
    })

    callback_payload = json.loads([item for item in bridge.tx.pushes if item[0] == "event"][-1][1])
    data = callback_payload["data"]
    assert data["strategy_name"] == strategy
    assert data["order_remark"] == "666666666"
    assert data["order_id"] == 1090571181
    assert data["cfquant_callback_order_id"] == 1090571185
    assert data["cfquant_order_id_reconciled"] is True
    assert data["cfquant_order_meta_hit"] is True
    assert data["cfquant_order_meta_match"] == "pending_fifo"

    query_row = bridge._format_trade_detail({
        "m_strAccountID": "8885060548",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 1090571181,
        "m_nOrderID": 1090571181,
        "m_strOrderSysID": "635082606",
        "m_nOrderType": 23,
        "m_dLimitPrice": 11.5,
        "m_nVolumeTotalOriginal": 100,
    }, "order")
    bridge._enrich_query_order_meta_fields(query_row, "8885060548", "STOCK")
    assert query_row["order_id"] == data["order_id"]

    store_key = order_meta.account_store_key("default", "STOCK", "8885060548")
    assert order_meta.store_order_ref_key("1602193470259167414") in bridge.tx.store[store_key]
    assert order_meta.store_order_ref_key("1090571185") in bridge.tx.store[store_key]
    assert order_meta.store_order_ref_key("635082606") in bridge.tx.store[store_key]
    assert bridge.order_meta_cache.pending == []


def test_query_binds_canonical_order_id_after_callback_arrives_first():
    bridge = NormalQmtBridge(DummyContext(), show=False, schedule_timer=False)
    bridge.tx = RecordingTx()
    record = order_meta.normalize_record({
        "bridge_id": "default",
        "account_id": "A123",
        "account_type": "STOCK",
        "stock_code": "000001.SZ",
        "order_type": 23,
        "price": 10.0,
        "order_volume": 100,
        "order_remark": "async-001",
        "user_order_id": "async-001",
        "status": "pending",
    })
    bridge.order_meta_cache.upsert(record)

    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "A123",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 700021,
        "m_nOrderID": 700021,
        "m_strOrderSysID": "SYS-21",
        "m_nOrderType": 23,
        "m_dLimitPrice": 10.0,
        "m_nVolumeTotalOriginal": 100,
        "m_strRemark": "",
        "m_strStrategyName": "",
    })
    callback_data = json.loads(bridge.tx.pushes[-1][1])["data"]
    assert callback_data["order_id"] == 700021

    query_row = bridge._format_trade_detail({
        "m_strAccountID": "A123",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 700020,
        "m_nOrderID": 700020,
        "m_strOrderSysID": "SYS-21",
        "m_nOrderType": 23,
        "m_dLimitPrice": 10.0,
        "m_nVolumeTotalOriginal": 100,
    }, "order")
    bridge._enrich_query_order_meta_fields(query_row, "A123", "STOCK")

    assert query_row["order_id"] == 700020
    assert bridge.order_meta_cache.by_user[
        ("default", "STOCK", "A123", "async-001")
    ]["canonical_order_id"] == 700020


def test_normal_bridge_fills_manual_cancel_callback_from_bound_order_ref():
    bridge = NormalQmtBridge(DummyContext(), show=False, schedule_timer=False)
    bridge.tx = RecordingTx()
    strategy = "\u7b56\u7565\u540d\u79f0\u7b2c9\u6b21"
    record = order_meta.normalize_record({
        "bridge_id": "default",
        "account_id": "8885060548",
        "account_type": "STOCK",
        "stock_code": "000001.SZ",
        "order_type": 23,
        "price": 11.5,
        "order_volume": 100,
        "strategy_name": strategy,
        "order_remark": "666666666",
        "user_order_id": "666666666",
        "status": "callback_bound",
        "order_ref": "1602193470259168823",
        "order_refs": ["1602193470259168823", "1090571219", "635082868"],
    })

    bridge.order_meta_cache.upsert(record)
    assert bridge.order_meta_cache.pending == []
    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "8885060548",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_strOrderSysID": "635082868",
        "m_nOrderStatus": xtconstant.ORDER_CANCELED,
        "m_nOffsetFlag": 48,
        "m_nOrderPriceType": 50,
        "m_dLimitPrice": 11.5,
        "m_nVolumeTotalOriginal": 100,
        "m_strRemark": "",
        "m_strOrderRemark": "",
        "m_strStrategyName": "",
    })

    callback_payload = json.loads([item for item in bridge.tx.pushes if item[0] == "event"][-1][1])
    data = callback_payload["data"]
    assert data["strategy_name"] == strategy
    assert data["order_remark"] == "666666666"
    assert data["cfquant_order_meta_hit"] is True
    assert data["cfquant_order_meta_match"] == "order_ref"


def test_normal_bridge_fills_manual_cancel_callback_from_unique_bound_context_without_ref():
    bridge = NormalQmtBridge(DummyContext(), show=False, schedule_timer=False)
    bridge.tx = RecordingTx()
    strategy = "\u7b56\u7565\u540d\u79f0\u7b2c10\u6b21"
    record = order_meta.normalize_record({
        "bridge_id": "default",
        "account_id": "8885060548",
        "account_type": "STOCK",
        "stock_code": "000001.SZ",
        "order_type": 23,
        "price": 11.5,
        "order_volume": 100,
        "strategy_name": strategy,
        "order_remark": "manual-cancel-unique",
        "user_order_id": "manual-cancel-unique",
        "status": "callback_bound",
        "order_ref": "1602193470259169001",
        "order_refs": ["1602193470259169001", "1090571301", "635083001"],
    })

    bridge.order_meta_cache.upsert(record)
    assert bridge.order_meta_cache.pending == []
    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "8885060548",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nOrderStatus": xtconstant.ORDER_CANCELED,
        "m_nOffsetFlag": 48,
        "m_nOrderPriceType": 50,
        "m_dLimitPrice": 11.5,
        "m_nVolumeTotalOriginal": 100,
        "m_strRemark": "",
        "m_strOrderRemark": "",
        "m_strStrategyName": "",
    })

    callback_payload = json.loads([item for item in bridge.tx.pushes if item[0] == "event"][-1][1])
    data = callback_payload["data"]
    assert data["strategy_name"] == strategy
    assert data["order_remark"] == "manual-cancel-unique"
    assert data["cfquant_order_meta_hit"] is True
    assert data["cfquant_order_meta_match"] == "record_context"


def test_normal_bridge_does_not_fill_manual_cancel_callback_when_bound_context_is_ambiguous():
    bridge = NormalQmtBridge(DummyContext(), show=False, schedule_timer=False)
    bridge.tx = RecordingTx()
    for index in range(2):
        bridge.order_meta_cache.upsert(order_meta.normalize_record({
            "bridge_id": "default",
            "account_id": "8885060548",
            "account_type": "STOCK",
            "stock_code": "000001.SZ",
            "order_type": 23,
            "price": 11.5,
            "order_volume": 100,
            "strategy_name": "strategy-%s" % index,
            "order_remark": "remark-%s" % index,
            "user_order_id": "remark-%s" % index,
            "status": "callback_bound",
            "order_ref": "16021934702591691%s" % index,
        }))

    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "8885060548",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nOrderStatus": xtconstant.ORDER_CANCELED,
        "m_nOffsetFlag": 48,
        "m_nOrderPriceType": 50,
        "m_dLimitPrice": 11.5,
        "m_nVolumeTotalOriginal": 100,
        "m_strRemark": "",
        "m_strOrderRemark": "",
        "m_strStrategyName": "",
    })

    callback_payload = json.loads([item for item in bridge.tx.pushes if item[0] == "event"][-1][1])
    data = callback_payload["data"]
    assert data["strategy_name"] == ""
    assert data["order_remark"] == ""
    assert "cfquant_order_meta_hit" not in data


def test_pipe_normal_bridge_order_meta_is_disabled_and_does_not_open_tcp():
    bridge = PipeNormalQmtBridge(
        DummyContext(),
        show=False,
        account_id="A123",
        request_channel="cfquant.normal.request",
        request_channels=["cfquant.normal.request"],
        schedule_timer=False,
    )
    bridge.running = True
    bridge.tx = RecordingTx()
    bridge._transport_factory = lambda: (_ for _ in ()).throw(AssertionError("pipe bridge must not load TCP"))

    assert bridge.order_meta_enabled is False
    assert bridge._ensure_order_meta_account_subscription("A123", "STOCK") is False

    channel = order_meta.account_meta_channel("default", "STOCK", "A123")
    assert channel not in bridge.request_channels
    assert bridge.order_meta_accounts == set()


def test_pipe_trade_bridge_does_not_transfer_order_meta_in_ctypes_mode():
    calls = []
    bridge = PipeTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={},
    )
    bridge.tx = RecordingTx()

    def passorder(*args):
        calls.append((args, list(bridge.tx.pushes), dict(bridge.tx.store)))
        return 700011

    bridge.globals_dict["passorder"] = passorder

    result = bridge._order_stock(
        _base_order_params(order_remark="user-ctype", strategy_name="ctype-strategy", find_order_wait=0),
        {"id": "request-ctype-meta"},
    )

    assert bridge.order_meta_enabled is False
    assert result["order_id"] == 700011
    assert calls[0][1] == []
    assert calls[0][2] == {}
    assert bridge.tx.pushes == []
    assert bridge.tx.store == {}


def test_tx_trade_bridge_never_exposes_zero_as_order_id_when_lookup_is_stale():
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": lambda *args: "700001",
        },
    )

    result = bridge._order_stock(
        _base_order_params(find_order_wait=0),
        {"id": "request-1"},
    )

    assert result["order_id"] == -1


def test_tx_trade_bridge_falls_back_to_matching_order_detail_for_zero_result():
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_trade_detail_data": lambda *args: [{
                "m_nRef": 700003,
                "m_strInstrumentID": "000001",
                "m_strExchangeID": "SZ",
                "m_strRemark": _wire_remark('remark'),
            }],
        },
    )

    result = bridge._order_stock(
        _base_order_params(order_remark="remark", find_order_wait=0),
        {"id": "request-1"},
    )

    assert result["order_id"] == 700003


def test_tx_trade_bridge_ignores_system_order_id_when_resolving_sync_order():
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": lambda *args: "xt700003",
            "get_trade_detail_data": lambda *args: [{
                "m_nRef": 700003,
                "m_strOrderSysID": "xt700003",
                "m_strInstrumentID": "000001",
                "m_strExchangeID": "SZ",
                "m_strRemark": _wire_remark('remark'),
            }],
        },
    )

    result = bridge._order_stock(
        _base_order_params(order_remark="remark", find_order_wait=0),
        {"id": "request-1"},
    )

    assert result["order_id"] == 700003
    assert isinstance(result["order_id"], int)


def test_sync_lookup_uses_raw_reference_when_metadata_contains_previous_id():
    rows = [
        {
            "m_nRef": 700001,
            "m_strOrderSysID": "900001",
            "m_strInstrumentID": "000001",
            "m_strExchangeID": "SZ",
            "m_strRemark": _wire_remark('remark'),
        },
        {
            # The metadata reconciler can leave a previous canonical id in
            # order_id. It must not hide this row's raw QMT reference.
            "order_id": 700001,
            "m_nRef": 700002,
            "m_strOrderSysID": "900002",
            "m_strInstrumentID": "000001",
            "m_strExchangeID": "SZ",
            "m_strRemark": _wire_remark('remark'),
        },
    ]
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": lambda *args: "700001",
            "get_trade_detail_data": lambda *args: rows,
        },
    )

    result = bridge._order_stock(
        _base_order_params(order_remark="remark", find_order_wait=0),
        {"id": "request-raw-reference"},
    )

    assert result["order_id"] == 700002


def test_qmt_sync_lookup_uses_raw_reference_when_metadata_contains_previous_id():
    rows = [{
        "order_id": 800001,
        "m_nRef": 800002,
        "m_strOrderSysID": "900002",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_strRemark": _wire_remark('remark'),
    }]
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": lambda *args: "800001",
            "get_trade_detail_data": lambda *args: rows,
        },
    )

    result = bridge._order_stock(
        _base_order_params(order_remark="remark", find_order_wait=0),
    )

    assert result["order_id"] == 800002


def test_sync_order_does_not_trust_stale_passorder_result():
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: "900001",
            "get_last_order_id": lambda *args: "900001",
            "get_trade_detail_data": lambda *args: [{
                "m_nRef": 700002,
                "m_strOrderSysID": "900002",
                "m_strInstrumentID": "000001",
                "m_strExchangeID": "SZ",
                "m_strRemark": _wire_remark('remark'),
            }],
        },
    )

    result = bridge._order_stock(
        _base_order_params(order_remark="remark", find_order_wait=0),
        {"id": "request-stale-result"},
    )

    assert result["request_result"] == "900001"
    assert result["order_id"] == 700002


def test_qmt_order_does_not_trust_stale_passorder_result():
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: "900001",
            "get_last_order_id": lambda *args: "900001",
            "get_trade_detail_data": lambda *args: [{
                "m_nRef": 800002,
                "m_strOrderSysID": "900002",
                "m_strInstrumentID": "000001",
                "m_strExchangeID": "SZ",
                "m_strRemark": _wire_remark('remark'),
            }],
        },
    )

    result = bridge._order_stock(
        _base_order_params(order_remark="remark", find_order_wait=0),
    )

    assert result["request_result"] == "900001"
    assert result["order_id"] == 800002


def test_normal_bridge_callback_wakes_pending_sync_order_lookup():
    state = {"callback_seen": False}

    def get_trade_detail_data(*args):
        if not state["callback_seen"]:
            return []
        return [{
            "m_nRef": 700002,
            "m_strOrderSysID": "900002",
            "m_strInstrumentID": "000001",
            "m_strExchangeID": "SZ",
            "m_strRemark": _wire_remark('remark'),
        }, {
            "m_nRef": 700000,
            "m_strOrderSysID": "900000",
            "m_strInstrumentID": "000001",
            "m_strExchangeID": "SZ",
            "m_strRemark": _wire_remark('remark'),
        }]

    bridge = NormalQmtBridge(
        DummyContext(),
        show=False,
        schedule_timer=False,
        order_meta_enabled=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_last_order_id": lambda *args: "900001",
            "get_trade_detail_data": get_trade_detail_data,
        },
    )
    bridge.tx = RecordingTx()
    result_box = []

    def submit():
        result_box.append(bridge._order_stock(
            _base_order_params(order_remark="remark", find_order_wait=1),
            {"id": "request-callback-wakeup"},
        ))

    worker = threading.Thread(target=submit)
    worker.start()
    deadline = time.time() + 1
    while time.time() < deadline and not bridge.pending_sync_orders:
        time.sleep(0.01)
    assert bridge.pending_sync_orders

    state["callback_seen"] = True
    bridge.publish_callback_event("trader:on_stock_order", {
        "m_strAccountID": "A123",
        "m_nAccountType": 2,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_nRef": 700002,
        "m_strOrderSysID": "900002",
        "m_strRemark": _wire_remark('remark'),
    })
    worker.join(2)

    assert not worker.is_alive()
    assert result_box and result_box[0]["order_id"] == 700002
    assert bridge.pending_sync_orders == []


def test_query_order_restores_strategy_name_from_submitted_remark():
    raw_order = {
        "m_strAccountID": "A123",
        "m_nRef": 700004,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_strRemark": _wire_remark('remark'),
        "m_strStrategyName": "",
    }
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 0,
            "get_trade_detail_data": lambda *args: [raw_order],
        },
    )

    bridge._order_stock(
        _base_order_params(strategy_name="hxy", order_remark="remark", find_order_wait=0),
        {"id": "request-1"},
    )
    orders = bridge._query_trade_detail(
        {"account": {"account_id": "A123", "account_type": "STOCK"}},
        "order",
    )

    assert orders[0]["strategy_name"] == "hxy"
    assert orders[0]["m_strStrategyName"] == "hxy"


def test_query_trade_restores_strategy_name_from_submitted_remark():
    raw_trade = {
        "m_strAccountID": "A123",
        "m_nRef": 700005,
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_strRemark": _wire_remark('remark'),
        "m_strStrategyName": "",
        "m_dPrice": 10.0,
        "m_nVolume": 100,
    }
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "passorder": lambda *args: 700005,
            "get_trade_detail_data": lambda *args: [raw_trade],
        },
    )

    bridge._order_stock(
        _base_order_params(strategy_name="hxy", order_remark="remark", find_order_wait=0),
        {"id": "request-1"},
    )
    trades = bridge._query_trade_detail(
        {"account": {"account_id": "A123", "account_type": "STOCK"}},
        "deal",
    )
    trade = XtTrade.from_any(trades[0])

    assert trades[0]["strategy_name"] == "hxy"
    assert trades[0]["m_strStrategyName"] == "hxy"
    assert trade.strategy_name == "hxy"
    assert trade.order_remark == "remark"


def test_query_trade_restores_strategy_name_from_order_meta_ref():
    raw_trade = {
        "m_strAccountID": "A123",
        "m_nRef": 700006,
        "m_strOrderRef": "700006",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_strRemark": "",
        "m_strStrategyName": "",
        "m_dPrice": 10.0,
        "m_nVolume": 100,
    }
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"get_trade_detail_data": lambda *args: [raw_trade]},
    )
    bridge.order_meta_cache.upsert(order_meta.normalize_record({
        "bridge_id": "default",
        "account_id": "A123",
        "account_type": "STOCK",
        "stock_code": "000001.SZ",
        "strategy_name": "meta-strategy",
        "order_remark": "meta-remark",
        "user_order_id": "meta-remark",
        "order_ref": "700006",
    }))

    trades = bridge._query_trade_detail(
        {"account": {"account_id": "A123", "account_type": "STOCK"}},
        "deal",
    )
    trade = XtTrade.from_any(trades[0])

    assert trades[0]["strategy_name"] == "meta-strategy"
    assert trades[0]["order_remark"] == "meta-remark"
    assert trade.strategy_name == "meta-strategy"
    assert trade.order_remark == "meta-remark"


def test_query_trade_order_meta_does_not_use_context_only_match():
    raw_trade = {
        "m_strAccountID": "A123",
        "m_nRef": 700007,
        "m_strOrderRef": "700007",
        "m_strInstrumentID": "000001",
        "m_strExchangeID": "SZ",
        "m_strRemark": "",
        "m_strStrategyName": "",
        "m_nOrderType": 23,
        "m_dPrice": 10.0,
        "m_nVolume": 100,
    }
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"get_trade_detail_data": lambda *args: [raw_trade]},
    )
    bridge.order_meta_cache.upsert(order_meta.normalize_record({
        "bridge_id": "default",
        "account_id": "A123",
        "account_type": "STOCK",
        "stock_code": "000001.SZ",
        "order_type": 23,
        "price": 10.0,
        "strategy_name": "other-strategy",
        "order_remark": "other-remark",
        "user_order_id": "other-remark",
        "order_ref": "another-ref",
        "status": "callback_bound",
    }))

    trades = bridge._query_trade_detail(
        {"account": {"account_id": "A123", "account_type": "STOCK"}},
        "deal",
    )

    assert trades[0]["strategy_name"] == ""
    assert trades[0]["order_remark"] in (None, "")


def test_big_qmt_order_fields_map_to_miniqmt_shape_and_json_primitives():
    class ScalarBytes(object):
        def __init__(self, value):
            self.value = value

        def item(self):
            return self.value

    class BigQmtOrder(object):
        m_strAccountID = b"A123"
        m_strInstrumentID = b"000001"
        m_strExchangeID = b"SZ"
        m_strInstrumentName = "平安银行".encode("gbk")
        m_nRef = 719000001
        m_strOrderRef = b"719000001"
        m_strOrderSysID = ScalarBytes(b"SYS-1")
        m_nOrderPriceType = 11
        m_nOrderType = 0
        m_nOffsetFlag = 49
        m_dLimitPrice = 10.5
        m_nVolumeTotalOriginal = 100
        m_nVolumeTraded = 0
        m_nOrderStatus = 50
        m_strErrorMsg = "已报".encode("gbk")
        m_strInsertDate = b"20260906"
        m_strInsertTime = b"09:35:01"
        m_strRemark = b"remark"

    order = BigQmtOrder()
    tx_row = TxTradeBridge(DummyContext(), show=False, globals_dict={})._format_trade_detail(order, "order")
    qmt_row = CfquantQmtBridge(DummyContext(), show=False, globals_dict={})._format_trade_detail(order, "ORDER")

    for row in (tx_row, qmt_row):
        assert row["order_id"] == 719000001
        assert row["m_nOrderID"] == 719000001
        assert row["m_strOrderID"] == "719000001"
        assert row["order_sysid"] == "SYS-1"
        assert row["order_type"] == xtconstant.STOCK_SELL
        assert row["instrument_name"] == "平安银行"
        assert row["status_msg"] == "已报"
        assert json.loads(json.dumps(row, ensure_ascii=False))["order_id"] == 719000001


def test_big_qmt_deal_keeps_linked_order_and_trade_fields():
    class BigQmtDeal(object):
        m_strAccountID = "A123"
        m_strInstrumentID = "600877"
        m_strExchangeID = "SH"
        m_strInstrumentName = "电科芯片"
        m_nRef = 1209008141
        m_strOrderRef = "1209008141"
        m_strOrderSysID = "24500"
        m_strTradeID = "13"
        m_nOrderType = None
        m_nBusinessType = None
        m_nDirection = 48
        m_nOffsetFlag = 49
        m_dPrice = 12.1
        m_nVolume = 500
        m_dTradeAmount = 6050.0
        m_dCommission = 4.2955
        m_strStrategyName = "strategy-a"
        m_strRemark = "remark-a"

    raw = BigQmtDeal()
    tx_row = TxTradeBridge(DummyContext(), show=False, globals_dict={})._format_trade_detail(raw, "deal")
    qmt_row = CfquantQmtBridge(DummyContext(), show=False, globals_dict={})._format_trade_detail(raw, "DEAL")

    for row in (tx_row, qmt_row):
        trade = XtTrade.from_any(row)
        assert trade.order_id == 1209008141
        assert trade.order_sysid == "24500"
        assert trade.traded_id == "13"
        assert trade.order_type == xtconstant.STOCK_SELL
        assert trade.strategy_name == "strategy-a"
        assert trade.order_remark == "remark-a"
        assert json.loads(json.dumps(row, ensure_ascii=False))["order_id"] == 1209008141


def test_tx_trade_bridge_batch_keeps_row_strategy_name_as_remark():
    calls = []
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock_batch(
        {
            "account": {"account_id": "A123", "account_type": "STOCK"},
            "orders": [
                _base_order_params(strategy_name="strategy-a"),
            ],
        },
        {"id": "batch-1"},
    )

    assert result["submitted"] == 1
    assert calls[0][7].split("&&&", 1)[0] == "strategy-a"
    assert original_order_remark(calls[0][9]) == "strategy-a"


def test_qmt_bridge_maps_credit_stock_buy_to_big_qmt_collateral_buy():
    calls = []
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(
        _base_order_params(
            account={"account_id": "C123", "account_type": "CREDIT"},
            order_type=xtconstant.CREDIT_BUY,
        )
    )

    assert calls[0][0] == xtconstant.QMT_CREDIT_BUY
    assert result["order_type"] == xtconstant.QMT_CREDIT_BUY
    assert result["account_type"] == "CREDIT"


def test_tx_trade_bridge_credit_action_precedes_order_type():
    calls = []
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(
        _base_order_params(
            account={"account_id": "C123", "account_type": xtconstant.CREDIT_ACCOUNT},
            order_type=xtconstant.CREDIT_BUY,
            credit_action="credit_fin_buy",
        ),
        {"id": "request-1"},
    )

    assert calls[0][0] == xtconstant.CREDIT_FIN_BUY
    assert result["order_type"] == xtconstant.CREDIT_FIN_BUY
    assert result["account_type"] == "CREDIT"


def test_tx_trade_bridge_maps_miniqmt_credit_special_to_big_qmt_optype():
    calls = []
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(
        _base_order_params(
            account={"account_id": "C123", "account_type": "CREDIT"},
            order_type=xtconstant.CREDIT_FIN_BUY_SPECIAL,
        ),
        {"id": "request-1"},
    )

    assert calls[0][0] == xtconstant.QMT_CREDIT_FIN_BUY_SPECIAL
    assert result["order_type"] == xtconstant.QMT_CREDIT_FIN_BUY_SPECIAL


def test_web_credit_order_action_resolution_and_confirmation():
    action = web.resolve_order_action("CREDIT", "buy", credit_action="credit_slo_sell")
    assert action["side"] == "sell"
    assert action["order_type"] == web.CREDIT_SLO_SELL
    assert action["credit_action"] == "credit_slo_sell"

    legacy = web.resolve_order_action("CREDIT", "buy", explicit_order_type=40)
    assert legacy["order_type"] == web.CREDIT_FIN_BUY_SPECIAL
    assert legacy["credit_action"] == "credit_fin_buy_special"

    assert web.order_confirmation_options(
        "CREDIT",
        "buy",
        "000001.SZ",
        100,
        10,
        credit_action="credit_fin_buy",
    ) == ["CREDIT_FIN_BUY 000001.SZ 100 @ 10.000"]


def test_web_submit_credit_order_passes_credit_action(monkeypatch):
    captured = {}

    monkeypatch.setattr(web, "resolve_bridge_id", lambda **kwargs: "default")
    monkeypatch.setattr(web, "bridge_config", lambda bridge_id: {"name": bridge_id})

    def fake_account_request(account_id, bridge_id, channel, action, params, **kwargs):
        captured.update({
            "account_id": account_id,
            "bridge_id": bridge_id,
            "channel": channel,
            "action": action,
            "params": params,
            "kwargs": kwargs,
        })
        return {
            "bridge_id": bridge_id,
            "channel": "trade",
            "mode": "ctypes",
            "fallback": False,
            "fallback_reason": "",
            "result": {"order_id": "ORDER-1"},
        }

    monkeypatch.setattr(web, "account_request", fake_account_request)

    result = web.submit_credit_order({
        "account_id": "C123",
        "stock_code": "000001.SZ",
        "price": 10,
        "volume": 100,
        "credit_action": "credit_fin_buy",
        "confirm_text": "CREDIT_FIN_BUY 000001.SZ 100 @ 10.000",
    })

    assert result["account_type"] == "CREDIT"
    assert result["order_type"] == web.CREDIT_FIN_BUY
    assert result["credit_action"] == "credit_fin_buy"
    assert captured["action"] == "xttrader.order_stock"
    assert captured["params"]["order_type"] == web.CREDIT_FIN_BUY
    assert captured["params"]["credit_action"] == "credit_fin_buy"


def test_web_submit_credit_batch_order_maps_default_and_row_actions(monkeypatch):
    captured = {}

    monkeypatch.setattr(web, "resolve_bridge_id", lambda **kwargs: "default")
    monkeypatch.setattr(web, "bridge_config", lambda bridge_id: {"name": bridge_id})

    def fake_batch_request(account_id, bridge_id, channel, params, **kwargs):
        captured.update({
            "account_id": account_id,
            "bridge_id": bridge_id,
            "channel": channel,
            "params": params,
            "kwargs": kwargs,
        })
        return {
            "bridge_id": bridge_id,
            "channel": "trade",
            "mode": "ctypes",
            "fallback": False,
            "fallback_reason": "",
            "result": {"submitted": 2},
        }

    monkeypatch.setattr(web, "account_batch_order_request", fake_batch_request)

    result = web.submit_credit_batch_orders({
        "account_id": "C123",
        "credit_action": "credit_fin_buy",
        "confirm_text": "BATCH 2",
        "orders": [
            {"stock_code": "000001.SZ", "price": 10, "volume": 100},
            {"stock_code": "600000.SH", "price": 8.5, "volume": 200, "credit_action": "credit_slo_sell"},
        ],
    })

    orders = captured["params"]["orders"]
    assert result["account_type"] == "CREDIT"
    assert orders[0]["order_type"] == web.CREDIT_FIN_BUY
    assert orders[0]["credit_action"] == "credit_fin_buy"
    assert orders[0]["side"] == "buy"
    assert orders[1]["order_type"] == web.CREDIT_SLO_SELL
    assert orders[1]["credit_action"] == "credit_slo_sell"
    assert orders[1]["side"] == "sell"


def test_tx_trade_bridge_future_order_keeps_miniqmt_optype():
    calls = []
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(
        _base_order_params(
            account={"account_id": "F123", "account_type": xtconstant.FUTURE_ACCOUNT},
            stock_code="IF2601.IF",
            order_type=xtconstant.FUTURE_OPEN_SHORT,
            order_volume=1,
        ),
        {"id": "request-1"},
    )

    assert calls[0][0] == xtconstant.FUTURE_OPEN_SHORT
    assert result["order_type"] == xtconstant.FUTURE_OPEN_SHORT
    assert result["account_type"] == "FUTURE"


def test_qmt_bridge_stock_option_maps_miniqmt_to_big_qmt_optype():
    calls = []
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(
        _base_order_params(
            account={"account_id": "O123", "account_type": xtconstant.STOCK_OPTION_ACCOUNT},
            stock_code="10000001.SH",
            order_type=xtconstant.STOCK_OPTION_SELL_OPEN,
            order_volume=1,
        )
    )

    assert calls[0][0] == xtconstant.QMT_STOCK_OPTION_SELL_OPEN
    assert result["order_type"] == xtconstant.QMT_STOCK_OPTION_SELL_OPEN
    assert result["account_type"] == "STOCK_OPTION"


def test_tx_trade_bridge_stock_option_action_maps_to_big_qmt_optype():
    calls = []
    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"passorder": _recording_passorder(calls)},
    )

    result = bridge._order_stock(
        _base_order_params(
            account={"account_id": "O123", "account_type": "STOCK_OPTION"},
            stock_code="10000001.SH",
            order_action="stock_option_buy_close",
            order_volume=1,
        ),
        {"id": "request-1"},
    )

    assert calls[0][0] == xtconstant.QMT_STOCK_OPTION_BUY_CLOSE
    assert result["order_type"] == xtconstant.QMT_STOCK_OPTION_BUY_CLOSE


def test_qmt_bridge_cancel_uses_derivative_account_type():
    calls = []
    bridge = CfquantQmtBridge(
        DummyContext(),
        show=False,
        globals_dict={"cancel": _recording_cancel(calls)},
    )

    result = bridge._cancel_order_stock({
        "account": {"account_id": "F123", "account_type": xtconstant.FUTURE_ACCOUNT},
        "order_id": "ORDER-1",
    })

    assert calls[0][1] == "F123"
    assert calls[0][2] == "FUTURE"
    assert result["account_type"] == "FUTURE"


def test_web_derivative_account_type_and_order_action_resolution():
    assert web.normalize_account_type("FUTURE_ACCOUNT") == "FUTURE"
    assert web.normalize_account_type("OPTION") == "STOCK_OPTION"

    future_action = web.resolve_order_action("FUTURE", "sell", order_action="future_open_short")
    assert future_action["side"] == "sell"
    assert future_action["order_type"] == xtconstant.FUTURE_OPEN_SHORT
    assert future_action["order_action"] == "future_open_short"

    option_action = web.resolve_order_action(
        "STOCK_OPTION",
        "sell",
        explicit_order_type=xtconstant.STOCK_OPTION_SELL_OPEN,
    )
    assert option_action["side"] == "sell"
    assert option_action["order_type"] == xtconstant.STOCK_OPTION_SELL_OPEN
    assert option_action["order_action"] == "stock_option_sell_open"

    assert web.order_confirmation_options(
        "STOCK_OPTION",
        "sell",
        "10000001.SH",
        1,
        0,
        order_action="stock_option_sell_open",
    ) == ["STOCK_OPTION_SELL_OPEN 10000001.SH 1 @ 0.000"]


def test_web_submit_stock_option_order_passes_order_action(monkeypatch):
    captured = {}

    monkeypatch.setattr(web, "resolve_bridge_id", lambda **kwargs: "default")
    monkeypatch.setattr(web, "bridge_config", lambda bridge_id: {"name": bridge_id})

    def fake_account_request(account_id, bridge_id, channel, action, params, **kwargs):
        captured.update({
            "account_id": account_id,
            "bridge_id": bridge_id,
            "channel": channel,
            "action": action,
            "params": params,
            "kwargs": kwargs,
        })
        return {
            "bridge_id": bridge_id,
            "channel": "trade",
            "mode": "ctypes",
            "fallback": False,
            "fallback_reason": "",
            "result": {"order_id": "ORDER-1"},
        }

    monkeypatch.setattr(web, "account_request", fake_account_request)

    result = web.submit_stock_option_order({
        "account_id": "O123",
        "stock_code": "10000001.SH",
        "price_type": xtconstant.LATEST_PRICE,
        "price": 0,
        "volume": 1,
        "order_action": "stock_option_sell_open",
        "confirm_text": "STOCK_OPTION_SELL_OPEN 10000001.SH 1 @ 0.000",
    })

    assert result["account_type"] == "STOCK_OPTION"
    assert result["order_type"] == xtconstant.STOCK_OPTION_SELL_OPEN
    assert result["order_action"] == "stock_option_sell_open"
    assert captured["action"] == "xttrader.order_stock"
    assert captured["params"]["price_type"] == xtconstant.LATEST_PRICE
    assert captured["params"]["order_type"] == xtconstant.STOCK_OPTION_SELL_OPEN
    assert captured["params"]["order_action"] == "stock_option_sell_open"


def test_web_submit_future_batch_orders_maps_default_and_row_actions(monkeypatch):
    captured = {}

    monkeypatch.setattr(web, "resolve_bridge_id", lambda **kwargs: "default")
    monkeypatch.setattr(web, "bridge_config", lambda bridge_id: {"name": bridge_id})

    def fake_batch_request(account_id, bridge_id, channel, params, **kwargs):
        captured.update({
            "account_id": account_id,
            "bridge_id": bridge_id,
            "channel": channel,
            "params": params,
            "kwargs": kwargs,
        })
        return {
            "bridge_id": bridge_id,
            "channel": "trade",
            "mode": "ctypes",
            "fallback": False,
            "fallback_reason": "",
            "result": {"submitted": 2},
        }

    monkeypatch.setattr(web, "account_batch_order_request", fake_batch_request)

    result = web.submit_future_batch_orders({
        "account_id": "F123",
        "order_action": "future_open_long",
        "confirm_text": "BATCH 2",
        "orders": [
            {"stock_code": "IF2601.IF", "price": 4200, "volume": 1},
            {"stock_code": "IF2601.IF", "price": 4200, "volume": 1, "order_action": "future_open_short"},
        ],
    })

    orders = captured["params"]["orders"]
    assert result["account_type"] == "FUTURE"
    assert orders[0]["order_type"] == xtconstant.FUTURE_OPEN_LONG
    assert orders[0]["order_action"] == "future_open_long"
    assert orders[0]["side"] == "buy"
    assert orders[1]["order_type"] == xtconstant.FUTURE_OPEN_SHORT
    assert orders[1]["order_action"] == "future_open_short"
    assert orders[1]["side"] == "sell"


def test_tx_trade_bridge_instrument_detail_uses_native_two_arg_signature():
    calls = []

    def get_instrument_detail(*args):
        calls.append(args)
        return {"native": True}

    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"get_instrument_detail": get_instrument_detail},
    )

    result = bridge._get_instrument_detail({"stock_code": "000001.SZ", "iscomplete": True})

    assert result == {"native": True}
    assert calls == [("000001.SZ", True)]


def test_tx_trade_bridge_instrument_detail_falls_back_to_one_arg_native_signature():
    calls = []

    def get_instrument_detail(stock_code):
        calls.append(stock_code)
        return {"stock_code": stock_code, "native": True}

    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={"get_instrument_detail": get_instrument_detail},
    )

    result = bridge._get_instrument_detail({"stock_code": "000001.SZ", "iscomplete": True})

    assert result == {"stock_code": "000001.SZ", "native": True}
    assert calls == ["000001.SZ"]


def test_tx_trade_bridge_instrument_detail_synthesizes_when_native_missing():
    calls = []

    def record(method, values):
        def inner(stock_code):
            calls.append((method, stock_code))
            return values.get(stock_code, "")

        return inner

    bridge = TxTradeBridge(
        DummyContext(),
        show=False,
        globals_dict={
            "get_stock_name": record("name", {"000001.SZ": "PINGAN BANK"}),
            "get_stock_type": record("type", {"000001.SZ": 0}),
            "get_open_date": record("open", {"000001.SZ": 19910403}),
            "is_stock": record("is_stock", {"000001.SZ": True}),
            "is_fund": record("is_fund", {"000001.SZ": False}),
        },
    )

    result = bridge._get_instrument_detail({"stock_code": "000001.SZ"})

    assert result["cfquant_detail_fallback"] is True
    assert result["cfquant_detail_partial"] is True
    assert result["InstrumentName"] == "PINGAN BANK"
    assert result["ExchangeID"] == "SZ"
    assert result["InstrumentID"] == "000001"
    assert result["OpenDate"] == 19910403
    assert result["StockType"] == 0
    assert result["IsStock"] is True
    assert result["IsFund"] is False
    assert result["ProductID"] == "STOCK"
    assert ("name", "000001.SZ") in calls


def test_tx_trade_bridge_instrument_detail_minimal_fallback_keeps_code_fields():
    bridge = TxTradeBridge(DummyContext(), show=False, globals_dict={})

    result = bridge._get_instrument_detail({"stock_code": "688600.SH"})

    assert result["cfquant_detail_fallback"] is True
    assert result["ExchangeID"] == "SH"
    assert result["InstrumentID"] == "688600"
    assert result["StockCode"] == "688600.SH"
    assert result["ProductID"] == "STOCK"
