"""Offline checks for MiniQMT history reads through the QMT bridges."""

from types import SimpleNamespace

import pandas as pd
import pytest

from cfquant import xtdata
from cfquant.normal_bridge import NormalQmtBridge
from cfquant.qmt_bridge import CfquantQmtBridge
from cfquant.tx_trade_bridge import TxTradeBridge
from cfquant.tests.test_075_极致模式请求派发 import lite, enqueue


A, B = "600000.SH", "000001.SZ"


class Market:
    def __init__(self):
        self.calls = []
        self.subscriptions = {}
        self.seq = 0

    def get_market_data_ex(self, fields, codes, period, start, end, count, dividend, fill, subscribe=True):
        self.calls.append((fields, codes, period, start, end, count, dividend, fill, subscribe))
        return {code: pd.DataFrame({"close": [20 if subscribe else 10]}) for code in codes}

    def subscribe_quote(self, code, period, dividend, result, callback):
        self.seq += 1
        self.subscriptions[self.seq] = (code, period)
        return self.seq

    def unsubscribe_quote(self, seq):
        self.subscriptions.pop(seq)
        return 0


def dispatch(bridge, action, **params):
    return bridge._dispatch("xtdata." + action, params, {"client_id": "test", "params": params})


@pytest.fixture(params=[NormalQmtBridge, CfquantQmtBridge])
def bridge(request):
    instance = request.param(Market(), show=False)
    instance.tx = SimpleNamespace(push=lambda *args: None, close=lambda: None)
    instance._log = lambda *args: None
    yield instance
    instance.close()


def test_sdk_reading_six_periods_does_not_subscribe(monkeypatch, bridge):
    def request(action, params):
        return bridge._dispatch(action, params, {"client_id": "test.bulk"})

    monkeypatch.setattr(xtdata, "get_client", lambda: SimpleNamespace(request=request))
    codes = ["%06d.SZ" % i for i in range(1, 101)]
    for period in ("1m", "5m", "15m", "30m", "60m", "1d"):
        result = xtdata.get_market_data_ex([], codes, period, count=80, dividend_type="front")
        assert list(result) == codes
        assert bridge.context.calls[-1] == ([], codes, period, "", "", 80, "front", True, False)
    assert len(bridge.context.calls) == 6
    assert not bridge.context.subscriptions


def check_mixed_reads(instance, market):
    sub = dispatch(instance, "subscribe_quote", stock_code=A, period="5m", count=-1)
    assert list(market.subscriptions.values()) == [(A, "5m")]
    market.calls.clear()
    result = dispatch(instance, "get_market_data_ex", stock_list=[B, A], period="5m",
                      field_list=["close"], start_time="20260101", end_time="20260131",
                      count=12, dividend_type="front", fill_data=False)
    assert list(result) == [B, A]
    assert [result[code].close.iloc[0] for code in (B, A)] == [10, 20]
    assert len(market.calls) == 2
    for args in market.calls:
        assert args[0] == ["close"] and args[2:8] == ("5m", "20260101", "20260131", 12, "front", False)
        assert args[1] == ([A] if args[8] else [B])
    dispatch(instance, "get_market_data_ex", stock_list=[A], period="1m")
    assert market.calls[-1][-1] is False
    dispatch(instance, "unsubscribe_quote", subscribe_id=sub["subscribe_id"])
    dispatch(instance, "get_market_data_ex", stock_list=[A], period="5m")
    assert market.calls[-1][-1] is False
    assert not market.subscriptions


def test_explicit_subscriptions_are_scoped_by_code_and_period(bridge):
    check_mixed_reads(bridge, bridge.context)


def test_trade_bridge_plain_history_is_local():
    market = Market()
    bridge = TxTradeBridge(market, show=False)
    dispatch(bridge, "get_market_data_ex", stock_list=[A], count=1)
    assert market.calls == [([], [A], "1d", "", "", 1, "none", True, False)]


def test_standalone_lite_does_not_subscribe_for_history(lite):
    enqueue(lite)
    lite.ns["cfquant_ctype_trade_timer"](lite.context)
    assert lite.tx.responses[0]["ok"]
    args, = [args for method, _, args in lite.context.calls if method == "market_ex"]
    assert args == (["close", "volume"], [A], "1d", "", "", 2, "none", True, False)


def test_standalone_lite_mixed_and_unsubscribe(lite):
    market = Market()
    lite.bridge.context = market
    check_mixed_reads(lite.bridge, market)
