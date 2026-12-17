"""行情与账户查询分阶段耗时的自动化回归测试。"""

import ast
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
import time
import pandas as pd
import pytest
from cfquant import runtime_services as web
from cfquant import protocol
from cfquant import tx_trade_bridge as core
from cfquant import normal_bridge
from cfquant.client import CfquantError
from cfquant.client import CfquantTimeout
from cfquant.client import SocketRpcClient
from cfquant.pipe_client import PipeRpcClient
from cfquant.tests.test_075_极致模式请求派发 import lite
from cfquant.tests.test_075_极致模式请求派发 import enqueue


ROOT = Path(__file__).resolve().parents[2]
LITE_PATHS = sorted((ROOT / "qmt_scripts").rglob("CFQUANT_LITE*.py"))
TIMED_METHODS = {"_dispatch", "_handle_raw", "_dispatch_timed_market_data", "_timed_market_call",
                 "_legacy_market_result", "_get_market_data", "_get_market_data_ex", "_dispatch_timed_account_query"}


class Clock:
    def __init__(self):
        self.now = 10.0

    def perf_counter(self):
        return self.now

    def advance(self, milliseconds):
        self.now += milliseconds / 1000


@pytest.fixture(params=[None] + LITE_PATHS, ids=["core"] + [p.stem for p in LITE_PATHS])
def implementation(request, monkeypatch):
    clock = Clock()
    fake_time = SimpleNamespace(**dict(vars(time), perf_counter=clock.perf_counter))
    if request.param is None:
        monkeypatch.setattr(core, "time", fake_time)
        return core.TxTradeBridge, core.__dict__, clock
    tree = ast.parse(request.param.read_text(encoding="gbk"), feature_version=(3, 6))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "TxTradeBridge")
    cls.bases = [ast.Name(id="Base", ctx=ast.Load())]
    cls.body = [n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name in TIMED_METHODS]
    namespace = dict(vars(core), Base=core.TxTradeBridge, time=fake_time)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), str(request.param), "exec"), namespace)
    return namespace["TxTradeBridge"], namespace, clock


def test_native_fallback_conversion_and_encoding_are_separate(implementation, monkeypatch):
    cls, namespace, clock = implementation
    frames = {"000001.SZ": pd.DataFrame({"close": [11.2, 11.3]})}

    def legacy(*args):
        clock.advance(20)
        return pd.DataFrame()

    def extended(*args):
        clock.advance(30)
        return frames

    original_convert = core.market_data_legacy_shape
    def convert(*args):
        clock.advance(5)
        return original_convert(*args)

    monkeypatch.setitem(namespace, "market_data_legacy_shape", convert)
    bridge = cls(SimpleNamespace(get_market_data=legacy, get_market_data_ex=extended), show=False)
    msg = {"id": "offline-fallback", "_received_monotonic": clock.now - .25}
    result = bridge._dispatch("xtdata.get_market_data", {
        "field_list": ["close"], "stock_list": ["000001.SZ"], "count": 2,
    }, msg)
    assert result["close"].loc["000001.SZ"].tolist() == [11.2, 11.3]
    timing = msg["_response_meta"]["timing"]["qmt"]
    assert (timing["queue_ms"], timing["native_ms"], timing["convert_ms"], timing["execute_ms"]) == (250, 50, 5, 55)
    assert timing["fallback_used"] is True
    assert [(x["method"], x["elapsed_ms"]) for x in timing["native_calls"]] == [("get_market_data", 20), ("get_market_data_ex", 30)]

    original_encode = protocol.encode_value
    def encode(value):
        # Advance once, not once per recursively encoded cell.
        monkeypatch.setattr(protocol, "encode_value", original_encode)
        clock.advance(8)
        return original_encode(value)

    monkeypatch.setattr(protocol, "time", SimpleNamespace(perf_counter=clock.perf_counter, time=time.time))
    monkeypatch.setattr(protocol, "encode_value", encode)
    response = protocol.loads_message(protocol.pack_response(msg["id"], result=result, meta=msg["_response_meta"]))
    assert response["meta"]["timing"]["qmt"]["encode_ms"] == 8
    pd.testing.assert_frame_equal(protocol.decode_value(response["result"])["close"], result["close"])


def test_native_error_retains_execution_timing(implementation):
    cls, _, clock = implementation
    def tick(codes):
        clock.advance(73)
        raise ValueError("QMT unavailable")

    sent = []
    bridge = cls(SimpleNamespace(get_full_tick=tick), show=False)
    bridge.tx = SimpleNamespace(push=lambda kind, raw, client: sent.append(protocol.loads_message(raw)))
    bridge._handle_raw(protocol.pack_request("xtdata.get_full_tick", {"code_list": ["000001.SZ"]}, client_id="offline"))
    response = sent[0]
    assert response["ok"] is False
    qmt = response["meta"]["timing"]["qmt"]
    assert qmt["native_ms"] == qmt["execute_ms"] == 73
    assert qmt["native_calls"][0]["ok"] is False


def test_normal_queue_delay_is_not_native_time(monkeypatch):
    clock = Clock()
    fake_time = SimpleNamespace(**dict(vars(time), perf_counter=clock.perf_counter))
    monkeypatch.setattr(core, "time", fake_time)
    monkeypatch.setattr(normal_bridge, "time", fake_time)
    def tick(codes):
        clock.advance(7)
        return {codes[0]: {"lastPrice": 11.3}}

    bridge = normal_bridge.NormalQmtBridge(SimpleNamespace(get_full_tick=tick), show=False, order_meta_enabled=False)
    sent = []
    bridge.tx = SimpleNamespace(push=lambda kind, raw, client: sent.append(protocol.loads_message(raw)))
    bridge._handle_raw_from_thread(protocol.pack_request("xtdata.get_full_tick", {"code_list": ["000001.SZ"]}, client_id="offline"))
    clock.advance(4000)
    msg, received, _ = bridge.request_queue.get_nowait()
    bridge._drain_single_request("test", msg, received)
    qmt = sent[0]["meta"]["timing"]["qmt"]
    assert qmt["queue_ms"] == 4000
    assert qmt["native_ms"] == qmt["execute_ms"] == 7


@pytest.fixture(params=[PipeRpcClient, SocketRpcClient], ids=["pipe", "socket"])
def rpc(request, monkeypatch):
    client = request.param(client_id="offline-timing", timeout=.001)
    state = SimpleNamespace(client=client, respond=True, old=False, error=False)
    monkeypatch.setattr(client, "start", lambda: None)

    def send(raw, channel):
        msg = protocol.loads_message(raw)
        if not state.respond:
            return
        value = msg["params"].get("value", 11)
        meta = {} if state.old else {"timing": {"qmt": {"available": True, "native_ms": value}}}
        response = protocol.pack_response(msg["id"], result={"value": value},
                                          ok=not state.error, error=ValueError("native failure") if state.error else None, meta=meta)
        client._pending[msg["id"]].put(protocol.loads_message(response))

    if request.param is PipeRpcClient:
        monkeypatch.setattr(client, "_send_request", send)
    else:
        monkeypatch.setattr(client, "_push", lambda kind, raw, channel: send(raw, channel))
    return state


def test_rpc_concurrent_requests_keep_data_and_timings_isolated(rpc):
    def run(value):
        meta = {}
        result = rpc.client.request("xtdata.get_full_tick", {"value": value}, response_meta=meta)
        return result, meta
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(run, range(12)))
    for value, (result, meta) in enumerate(rows):
        assert result == {"value": value}
        assert meta["qmt"]["native_ms"] == value
        assert meta["rpc"]["total_ms"] >= meta["rpc"]["wait_ms"] >= 0
        assert meta["rpc"]["decode_ms"] >= 0
    assert len({meta["request_id"] for _, meta in rows}) == 12
    assert rpc.client.request("xtdata.get_full_tick", {"value": 22}) == {"value": 22}


def test_public_query_keeps_return_type_and_clears_old_timing(rpc, monkeypatch):
    from cfquant import xtdata
    monkeypatch.setattr(xtdata, 'get_client', lambda: rpc.client)
    meta = {"stale": True}
    assert xtdata.get_full_tick(["000001.SZ"], response_meta=meta) == {"value": 11}
    assert "stale" not in meta and meta["qmt"]["native_ms"] == 11
    assert meta["sdk"]["total_ms"] >= meta["rpc"]["total_ms"]
    assert meta["center"] == {"available": False, "reason": "center_timing_unavailable"}
    first_id = meta["request_id"]
    rpc.respond = False
    with pytest.raises(CfquantTimeout):
        xtdata.get_market_data_ex(response_meta=meta)
    assert meta["request_id"] != first_id and meta["sdk"]["total_ms"] >= 0
    assert meta["center"]["reason"] == meta["qmt"]["reason"] == "no_response"
    with pytest.raises(TypeError, match="response_meta"):
        xtdata.get_full_tick([], response_meta=[])


def test_public_trade_queries_and_callback(monkeypatch):
    from cfquant.xttrader import XtQuantTrader
    from cfquant.xttype import StockAccount, XtPosition
    from queue import Queue
    trader = XtQuantTrader()
    account = StockAccount("TEST")
    seen = []

    def request(action, params, timeout=None, **options):
        seen.append(options)
        assert "response_meta" not in params
        if options:
            options["response_meta"]["request_id"] = action
        return [{"stock_code": "000001.SZ", "order_id": 27}]

    monkeypatch.setattr(trader, "_get_client", lambda *args: SimpleNamespace(request=request))
    monkeypatch.setattr(trader, "_register_trader_events", lambda *args: None)
    meta = {}
    try:
        assert isinstance(trader.query_stock_positions(account)[0], XtPosition)
        assert seen == [{}]
        for method, args, rpc_name in (
            (trader.query_stock_position, ("000001.SZ",), "query_stock_positions"),
            (trader.query_stock_order, (27,), "query_stock_orders"),
            (trader.query_stock_trades, (), "query_stock_trades"),
            (trader.query_stock_asset, (), "query_stock_asset"),
        ):
            assert method(account, *args, response_meta=meta) is not None
            assert meta["request_id"] == "xttrader." + rpc_name
            assert meta["sdk"]["total_ms"] >= 0
        results = Queue()
        trader.query_stock_positions_async(account, lambda rows: results.put((rows, dict(meta))),
                                           response_meta=meta)
        rows, measured = results.get(timeout=3)
        assert isinstance(rows[0], XtPosition) and measured["request_id"] == "xttrader.query_stock_positions"
        assert "sdk" in measured
    finally:
        trader.stop()


def test_center_preserves_encoded_result_without_reencoding(monkeypatch):
    raw = protocol.pack_response("id", result={"data": [1.25, {"center_timing": "original"}]},
                                 meta={"timing": {"qmt": {"available": True}}})
    msg = protocol.loads_message(raw)
    monkeypatch.setattr(protocol, "dumps_message", lambda *args: pytest.fail("encoded the response again"))
    forwarded = protocol.attach_center_timing(raw, msg, {"available": True})
    assert protocol.loads_message(forwarded) == dict(msg, center_timing={"available": True})


def test_whole_quote_updates_metadata_before_original_callback(monkeypatch):
    from cfquant import diagnostics, market_channel, xtdata
    data = {"000001.SZ": {"lastPrice": 12}}
    meta, batches = {}, []

    def subscribe(codes, callback, diagnostic):
        assert diagnostic
        callback(dict(schema=diagnostics.SCHEMA, quotes=data, qmt_callback_at_ms=1700000000000,
                      qmt_push_at_ms=1700000000002))
        callback(dict(quotes=data))
        return 123

    monkeypatch.setattr(market_channel, "subscribe", subscribe)
    sub = xtdata.subscribe_whole_quote(list(data), lambda quotes: batches.append((quotes, dict(meta))),
                                       response_meta=meta)
    assert sub == 123 and [quotes for quotes, _ in batches] == [data, data]
    assert batches[0][1]["qmt_prepare_ms"] == 2 and batches[0][1]["available"]
    assert not batches[1][1]["available"] and "qmt_prepare_ms" not in meta


def test_market_legacy_fallback_keeps_both_requests(monkeypatch):
    from cfquant import xtdata
    def request(action, params, response_meta):
        response_meta["request_id"] = action
        return {}

    monkeypatch.setattr(xtdata, "get_client", lambda: SimpleNamespace(request=request))
    monkeypatch.setattr(xtdata, "normalize_market_data_result", lambda *args: None)
    monkeypatch.setattr(xtdata, "market_data_legacy_shape", lambda *args: "normalized")
    meta = {}
    assert xtdata.get_market_data(response_meta=meta) == "normalized"
    assert meta["first_request"]["request_id"] == "xtdata.get_market_data"
    assert meta["request_id"] == "xtdata.get_market_data_ex"


def test_rpc_old_bridge_and_timeout_do_not_invent_qmt_measurements(rpc):
    rpc.old = True
    old = {}
    rpc.client.request("xtdata.get_full_tick", response_meta=old)
    assert old["qmt"] == {"available": False, "reason": "bridge_timing_unavailable"}
    rpc.respond = False
    timeout = {}
    with pytest.raises(CfquantTimeout):
        rpc.client.request("xtdata.get_full_tick", response_meta=timeout)
    assert timeout["qmt"] == {"available": False, "reason": "no_response"}
    assert timeout["rpc"]["wait_ms"] > 0
    assert timeout["rpc"]["response_received"] is False
    assert "decode_ms" not in timeout["rpc"]


def test_web_keeps_timings_across_error_wrapping_and_clears_context(rpc, monkeypatch):
    clients = web.GlobalTxClient()
    monkeypatch.setattr(clients, "_get_client", lambda mode: rpc.client)
    monkeypatch.setattr(web, "bridge_channels", lambda bridge_id: {"normal": "offline.normal", "trade": "offline.trade"})

    @web.with_market_timing
    def route(body, action):
        try:
            result = clients.request("offline", "normal", action, {}, mode="lite", timeout=.001)
        except Exception as error:
            raise RuntimeError("provider failed: %s" % error) from error
        return {"result": result}

    rpc.error = True
    with pytest.raises(RuntimeError) as caught:
        route({}, "xtdata.get_full_tick")
    failure = web.fail(caught.value)
    assert failure["timing"]["qmt"].get("native_ms") == 11, failure
    assert failure["timing"]["rpc"]["response_ok"] is False
    assert web._market_timing_attempts.get() is None
    rpc.error = False
    rpc.respond = False
    with pytest.raises(RuntimeError) as caught:
        route({}, "xtdata.get_full_tick")
    assert web.fail(caught.value)["timing"]["qmt"]["reason"] == "no_response"
    assert web._market_timing_attempts.get() is None


def test_web_conversion_is_measured_after_rpc_and_preserves_result():
    data = {"result": {"000001.SZ": pd.DataFrame({"close": [11.3]})},
            "timing": {"qmt": {"available": True, "native_ms": 73}, "web": {"route_ms": 100}}}
    response = web.ok(data)
    assert response["data"]["result"] == {"000001.SZ": {"0": {"close": 11.3}}}
    assert response["data"]["timing"]["web"]["result_convert_ms"] >= 0
    assert response["data"]["timing"]["qmt"]["native_ms"] == 73
    assert "result_convert_ms" not in data["timing"]["web"]


def test_shipped_lite_timing_methods_and_protocol_match_shared_code():
    def methods(path, encoding, class_name=None):
        body = ast.parse(path.read_text(encoding=encoding)).body
        if class_name:
            body = next(n.body for n in body if isinstance(n, ast.ClassDef) and n.name == class_name)
        return {n.name: ast.dump(n, include_attributes=False) for n in body if isinstance(n, ast.FunctionDef)}

    for path in LITE_PATHS:
        for source, cls, names in [(ROOT / "cfquant/tx_trade_bridge.py", "TxTradeBridge", TIMED_METHODS),
                                    (ROOT / "cfquant/normal_bridge.py", "NormalQmtBridge", {"_send_response", "_send_error"}),
                                    (ROOT / "cfquant/protocol.py", None, {"pack_response"})]:
            embedded, shared = methods(path, "gbk", cls), methods(source, "utf-8", cls)
            for name in names:
                assert embedded[name] == shared[name], (path, name)


@pytest.mark.parametrize("detail,action", [("account", "asset"), ("position", "positions")])
def test_account_native_time_excludes_queue_and_formatting(implementation, monkeypatch, detail, action):
    cls, _, clock = implementation
    native_calls = []

    def native(*args):
        native_calls.append(args)
        clock.advance(20)
        return [{"available": 100}]

    def format_row(row, kind):
        assert kind == detail
        clock.advance(7)
        return dict(row)

    bridge = cls(SimpleNamespace(get_trade_detail_data=native), show=False)
    monkeypatch.setattr(bridge, "_format_trade_detail", format_row)
    msg = {"id": "timed-account", "_received_monotonic": clock.now - .2}
    result = bridge._dispatch("xttrader.query_stock_" + action, {"account_id": "paper"}, msg)
    qmt = msg["_response_meta"]["timing"]["qmt"]
    assert native_calls == [("paper", "stock", detail)]
    assert (qmt["queue_ms"], qmt["native_ms"], qmt["execute_ms"]) == (200, 20, 27)
    assert result[0]["available"] == 100 and result[0]["account_id"] == "paper"


def test_account_native_error_keeps_timing_and_request_log(implementation, monkeypatch):
    cls, _, clock = implementation
    logs, responses = [], []

    def native(*args):
        clock.advance(73)
        raise ValueError("native offline")

    bridge = cls(SimpleNamespace(get_trade_detail_data=native), show=False)
    monkeypatch.setattr(bridge, "_log", logs.append)
    bridge.tx = SimpleNamespace(push=lambda kind, raw, client: responses.append(protocol.loads_message(raw)))
    bridge._handle_raw(protocol.pack_request("xttrader.query_stock_asset", {"account_id": "paper"},
                                            client_id="offline", request_id="native-error"))
    row = responses[0]
    assert not row["ok"]
    assert row["meta"]["timing"]["qmt"]["native_ms"] == 73
    assert any("account_query_start" in line and "native-error" in line for line in logs)
    assert any("account_query_done" in line and "native-error" in line for line in logs)


def test_lite_embedded_account_query_has_native_diagnostics(lite):
    enqueue(lite, "xttrader.query_stock_asset", params={"account_id": "TEST_ONLY"})
    lite.ns["cfquant_ctype_trade_timer"](lite.context)
    response = lite.tx.responses[0]
    assert response["ok"] is True
    qmt = response["meta"]["timing"]["qmt"]
    assert qmt["queue_ms"] >= 0 and qmt["execute_ms"] >= qmt["native_ms"] >= 0
    assert qmt["native_calls"][0]["method"] == "get_trade_detail_data"


@pytest.mark.parametrize("error", [False, True])
def test_coalesced_queries_keep_individual_ids_and_queue_times(monkeypatch, error):
    clock = Clock()
    fake_time = SimpleNamespace(**dict(vars(time), perf_counter=clock.perf_counter))
    monkeypatch.setattr(core, "time", fake_time)
    monkeypatch.setattr(normal_bridge, "time", fake_time)
    calls, sent = [], []

    def native(*args):
        calls.append(args)
        clock.advance(7)
        if error:
            raise ValueError("native failed")
        return []

    bridge = normal_bridge.NormalQmtBridge(SimpleNamespace(get_trade_detail_data=native), show=False, order_meta_enabled=False)
    bridge.tx = SimpleNamespace(push=lambda kind, raw, client: sent.append(protocol.loads_message(raw)))
    fake_time.time = lambda: 1700000000 + clock.perf_counter()
    for name in ("first", "second"):
        bridge._handle_raw_from_thread(protocol.pack_request("xttrader.query_stock_asset", {"account_id": "paper"},
                                                             client_id="offline", request_id=name))
        clock.advance(100)
    msg, received, key = bridge.request_queue.get_nowait()
    bridge._drain_coalesced_request("test", msg, received, key)
    assert len(calls) == 1 and len(sent) == 2
    assert [row["id"] for row in sent] == ["first", "second"]
    assert [row["meta"]["timing"]["qmt"]["queue_ms"] for row in sent] == [200, 100]
    stamps = [row["meta"]["timing"]["qmt"]["received_at"] for row in sent]
    assert stamps[1] - stamps[0] == pytest.approx(0.1, abs=1e-6)
    assert all(row["meta"]["timing"]["qmt"]["native_ms"] == 7 for row in sent)
    assert all(row["ok"] is not error for row in sent)


def test_web_retains_failure_request_id_and_logs_without_inventing_qmt_time(rpc, monkeypatch):
    clients = web.GlobalTxClient()
    monkeypatch.setattr(clients, "_get_client", lambda mode: rpc.client)
    monkeypatch.setattr(web, "bridge_channels", lambda bridge_id: {"normal": "offline.normal"})
    logs = []
    monkeypatch.setattr(web, "safe_print", logs.append)

    def request(account_id, bridge_id, channel, action, params, **kwargs):
        try:
            value = clients.request(bridge_id, channel, action, params, mode="lite", timeout=.001)
        except Exception as error:
            raise RuntimeError("wrapped asset failure: %s" % error) from error
        return {"result": value, "mode": "lite", "channel": channel, "fallback": False, "fallback_reason": ""}

    monkeypatch.setattr(web, "account_request", request)
    rpc.respond = False
    failed = web.query_account_live("offline", "normal", "paper", ["asset", "positions"], account_key="paper:STOCK")
    ids = []
    for name in ("asset", "positions"):
        row = failed[name]
        assert row["ok"] is False
        timing = row["request_timings"][0]
        ids.append(timing["request_id"])
        assert timing["qmt"] == {"available": False, "reason": "no_response"}
        assert timing["rpc"]["response_received"] is False and timing["started_at"] > 0
        assert timing["rpc"]["sent_at"] >= timing["started_at"]
        assert timing["rpc"]["response_wait_ms"] > 0
        assert any(timing["request_id"] in line and "account_query_timing" in line for line in logs)
    assert len(set(ids)) == 2 and web._account_timing_attempts.get() is None
    rpc.respond = True
    rpc.old = True
    row = web.query_account_live("offline", "normal", "paper", ["asset"], account_key="paper:STOCK")["asset"]
    assert row["ok"] is True
    assert row["request_timings"][0]["qmt"]["reason"] == "bridge_timing_unavailable"


def test_configured_pipe_account_fails_fast_when_channel_is_not_ready(monkeypatch):
    config = SimpleNamespace(
        account_config=lambda **kwargs: {
            "account_key": "acct:STOCK:paper",
            "account_id": "paper",
            "account_type": "STOCK",
            "bridge_id": "acct",
            "mode": "ctypes",
            "enabled": True,
        },
    )
    monkeypatch.setattr(web, "WEB_CONFIG", config)
    monkeypatch.setattr(web, "resolve_account_mode", lambda *args, **kwargs: "ctypes")
    monkeypatch.setattr(web, "bridge_channels", lambda bridge_id: {
        "normal": "cfquant.acct.normal.request",
        "trade": "cfquant.acct.trade.request",
    })
    monkeypatch.setattr(web, "PIPE_HUB", SimpleNamespace(status=lambda: {
        "status": {"qmt_ready_channels": [], "qmt_channel_states": {}},
    }))

    def unexpected_request(*args, **kwargs):
        raise AssertionError("offline account must not reach the RPC client")

    monkeypatch.setattr(web, "account_request", unexpected_request)
    row = web.query_account_live(
        "acct",
        "normal",
        "paper",
        ["asset"],
        account_key="acct:STOCK:paper",
    )["asset"]

    assert row["ok"] is False
    assert row["error_code"] == "QMT_BRIDGE_NOT_CONNECTED"
    assert row["bridge_ready"] is False
    assert row["request_timings"][0]["qmt"]["reason"] == "bridge_not_ready"
    assert row["refresh_latency_ms"] < 100
