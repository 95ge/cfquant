"""行情数据编码与兼容回退的自动化回归测试。"""

import ast
import json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pandas as pd
import pytest
from cfquant import protocol
from cfquant.level2 import KLINE_PERIODS, market_data_legacy_shape, normalize_market_data_result
from cfquant.tx_trade_bridge import TxTradeBridge
from cfquant.qmt_bridge import CfquantQmtBridge


ROOT = Path(__file__).resolve().parents[2]
LITE_PATHS = sorted((ROOT / "qmt_scripts").rglob("CFQUANT_LITE*.py"))
BIG_ID = 2**60 + 37


@pytest.fixture(params=[None] + LITE_PATHS, ids=["core"] + [p.stem for p in LITE_PATHS])
def wire(request):
    if request.param is None:
        return protocol
    source = request.param.read_bytes().decode("gbk")
    tree = ast.parse(source, feature_version=(3, 6))
    shared = ast.parse((ROOT / "cfquant/protocol.py").read_text(encoding="utf-8"))
    names = {node.name for node in shared.body if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    tree.body = [node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names]
    namespace = dict(vars(protocol))
    exec(compile(tree, str(request.param), "exec"), namespace)
    return SimpleNamespace(**namespace)


def roundtrip(wire, value):
    response = protocol.loads_message(wire.pack_response("encoding-contract", result=value))
    assert response["ok"] and response["version"] == 1
    return protocol.decode_value(response["result"])


def test_mixed_numeric_values_keep_integer_precision_and_scalar_types(wire):
    frame = pd.DataFrame({
        "orderNo": pd.Series([BIG_ID, BIG_ID + 1], dtype="int64"),
        "unsignedNo": pd.Series([2**64 - 1, 2**63 + 17], dtype="uint64"),
        "price": [11.6, 11.7], "enabled": [True, False],
    })
    packet = json.loads(json.dumps(wire.encode_value(frame)))
    assert packet["data"] == [
        [BIG_ID, 2**64 - 1, 11.6, True],
        [BIG_ID + 1, 2**63 + 17, 11.7, False],
    ]
    assert type(packet["data"][0][0]) is int
    assert type(packet["data"][0][1]) is int
    assert type(packet["data"][0][2]) is float
    assert type(packet["data"][0][3]) is bool
    pd.testing.assert_frame_equal(roundtrip(wire, frame), frame)


def test_nullable_and_object_ids_do_not_round_or_become_strings(wire):
    frame = pd.DataFrame({
        "orderNo": pd.Series([BIG_ID, pd.NA], dtype="Int64"),
        "unsignedNo": pd.Series([2**64 - 1, pd.NA], dtype="UInt64"),
        "objectNo": pd.Series([BIG_ID + 1, None], dtype=object),
        "price": [11.6, np.nan],
    })
    packet = wire.encode_value(frame)
    assert packet["object_columns"] == ["orderNo", "unsignedNo", "objectNo"]
    assert packet["data"] == [[BIG_ID, 2**64 - 1, BIG_ID + 1, 11.6], [None, None, None, None]]
    restored = roundtrip(wire, frame)
    for field, value in [("orderNo", BIG_ID), ("unsignedNo", 2**64 - 1), ("objectNo", BIG_ID + 1)]:
        assert restored[field].tolist() == [value, None]
        assert restored[field].dtype == object


def test_object_cells_nested_depth_and_nonfinite_values_keep_wire_contract(wire):
    frame = pd.DataFrame({
        "depth": [np.array([100, 200], dtype="int64"), [300, 400], {"bid": [500]}],
        "payload": [b"abc", "行情", None],
        "price": [np.nan, np.inf, -np.inf],
    })
    packet = wire.encode_value(frame)
    assert packet["data"] == [
        [{"__cf_type__": "ndarray", "shape": [2], "data": [100, 200], "dtype": "int64"},
         {"__cf_type__": "bytes", "data": "YWJj"}, None],
        [[300, 400], "行情", None],
        [{"bid": [500]}, None, None],
    ]
    restored = roundtrip(wire, frame)
    np.testing.assert_array_equal(restored["depth"].iloc[0], np.array([100, 200], dtype="int64"))
    assert restored["depth"].iloc[1:].tolist() == [[300, 400], {"bid": [500]}]
    assert restored["payload"].tolist() == [b"abc", "行情", None]


def test_duplicate_labels_order_and_index_name_survive(wire):
    frame = pd.concat([pd.Series([BIG_ID, None], dtype=object), pd.Series([[1, 2], [3, 4]], dtype=object)], axis=1)
    frame.columns = ["value", "value"]
    frame.index = pd.Index(["same", "same"], name="stock")
    pd.testing.assert_frame_equal(roundtrip(wire, frame), frame)


def test_tuple_labels_keep_existing_tagged_format(wire):
    frame = pd.DataFrame([[1]], index=pd.MultiIndex.from_tuples([("stock", 1)]),
                         columns=pd.MultiIndex.from_tuples([("close", 2)]))
    packet = wire.encode_value(frame)
    assert packet["index"] == [{"__cf_type__": "tuple", "data": ["stock", 1]}]
    assert packet["columns"] == [{"__cf_type__": "tuple", "data": ["close", 2]}]
    assert packet["data"] == [[1]]


@pytest.mark.parametrize("frame", [pd.DataFrame(), pd.DataFrame(columns=["open", "close"]),
                                   pd.DataFrame(index=["stock1", "stock2"])])
def test_empty_shapes_keep_existing_wire_format(wire, frame):
    packet = wire.encode_value(frame)
    assert packet["data"] == []
    assert packet["columns"] == list(frame.columns)
    assert packet["index"] == list(frame.index)


def test_legacy_market_fallback_keeps_xtquant_field_stock_date_layout(wire):
    stocks = ["600000.SH", "000001.SZ"]
    dates = ["20261012", "20261013"]
    native = {code: pd.DataFrame({"close": [11.2, 11.3], "volume": [100, 200]}, index=dates) for code in stocks}
    bridge = TxTradeBridge(SimpleNamespace(get_market_data=lambda *args: pd.DataFrame(),
                                          get_market_data_ex=lambda *args: native), show=False)
    result = bridge._get_market_data({"field_list": ["volume", "close"], "stock_list": stocks,
                                      "period": "1d", "count": -1})
    decoded = roundtrip(wire, result)
    assert list(decoded) == ["volume", "close"]
    for field, values in [("volume", [100, 200]), ("close", [11.2, 11.3])]:
        expected = pd.DataFrame([values, values], index=stocks, columns=dates)
        pd.testing.assert_frame_equal(decoded[field], expected)


def test_extended_market_keeps_stock_frame_and_field_order(wire):
    frame = pd.DataFrame({"volume": [100, 200], "close": [11.2, 11.3]}, index=["20261012", "20261013"])
    native = {"000001.SZ": frame}
    restored = roundtrip(wire, native)
    assert list(restored) == ["000001.SZ"]
    pd.testing.assert_frame_equal(restored["000001.SZ"], frame)


def test_pipe_characters_inside_data_are_not_transport_prefixes(wire):
    frame = pd.DataFrame({"label|field": ["text|value"]}, index=["stock|date"])
    raw = wire.pack_response("pipe-character", result=frame)
    for message in (raw, "reply-channel|" + raw):
        packet = wire.loads_message(message)
        assert packet is not None
        pd.testing.assert_frame_equal(protocol.decode_value(packet["result"]), frame)


@pytest.mark.parametrize("shape", [(), (1,), (1, 1), (0,), (2, 0)])
def test_structured_arrays_preserve_shapes_fields_and_integer_ids(wire, shape):
    dtype = np.dtype([("orderNo", "u8"), ("price", "f8"), ("depth", "i8", (2,))])
    value = np.zeros(shape, dtype=dtype)
    value["orderNo"] = 2**64 - 1
    value["price"] = 11.6
    value["depth"] = [100, 200]
    decoded = roundtrip(wire, value)
    assert decoded.dtype == dtype and decoded.shape == shape
    np.testing.assert_array_equal(decoded, value)


def test_level2_record_object_depth_survives_json_and_sdk(wire):
    value = np.array([(BIG_ID, 11.6, np.array([11.5, 11.4]), [100, 200])],
                     dtype=[("orderNo", "i8"), ("price", "f8"), ("bidPrice", object), ("bidVol", object)])
    decoded = roundtrip(wire, {"000001.SZ": value})["000001.SZ"]
    assert decoded.dtype == value.dtype and decoded.shape == value.shape
    assert decoded["orderNo"].tolist() == [BIG_ID]
    np.testing.assert_array_equal(decoded["bidPrice"][0], value["bidPrice"][0])
    assert decoded["bidVol"].tolist() == [[100, 200]]


def test_wide_history_keeps_all_stocks_dates_and_values(wire):
    dates = [str(i) for i in range(5668)]
    native = {"000001.SZ": pd.DataFrame({"close": np.arange(5668, dtype=float),
                                        "volume": np.arange(5668, dtype="int64")}, index=dates)}
    expected = market_data_legacy_shape(native, "1d", ["close", "volume"], ["000001.SZ"])
    restored = roundtrip(wire, expected)
    assert list(restored) == ["close", "volume"]
    for field in expected:
        pd.testing.assert_frame_equal(restored[field], expected[field])


def test_standalone_encoder_matches_shared_source():
    core = ast.parse((ROOT / "cfquant/protocol.py").read_text(encoding="utf-8"))
    expected = ast.dump(next(n for n in core.body if isinstance(n, ast.FunctionDef) and n.name == "_encode_dataframe"))
    for path in LITE_PATHS:
        raw = path.read_bytes()
        assert b"\n" not in raw.replace(b"\r\n", b""), path
        tree = ast.parse(raw.decode("gbk"), feature_version=(3, 6))
        actual = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_encode_dataframe")
        assert ast.dump(actual) == expected, path


class EmptyNativeContext:
    def __init__(self, native_result):
        self.native_result = native_result
        self.calls = []

    def get_market_data(self, *args):
        self.calls.append(("native", args))
        return self.native_result

    def get_market_data_ex(self, *args):
        self.calls.append(("extended", args))
        return {"000001.SZ": pd.DataFrame({"close": [11.2, 11.3]})}


def test_empty_native_market_data_falls_back_to_extended_qmt():
    context = EmptyNativeContext(pd.DataFrame())
    bridge = CfquantQmtBridge(context, show=False)

    result = bridge._get_market_data({
        "field_list": ["close"],
        "stock_list": ["000001.SZ"],
        "period": "1d",
        "count": 2,
    })

    assert list(result) == ["close"]
    assert result["close"].loc["000001.SZ"].tolist() == [11.2, 11.3]
    assert [kind for kind, _ in context.calls] == ["native", "extended"]


def test_scalar_native_market_data_falls_back_in_trade_bridge():
    context = EmptyNativeContext(11.3)
    bridge = TxTradeBridge(object(), globals_dict={
        "get_market_data": context.get_market_data,
        "get_market_data_ex": context.get_market_data_ex,
    }, show=False)

    result = bridge._get_market_data({
        "field_list": ["close"],
        "stock_list": ["000001.SZ"],
        "period": "1d",
        "count": 2,
    })

    assert result["close"].loc["000001.SZ"].tolist() == [11.2, 11.3]
    assert [kind for kind, _ in context.calls] == ["native", "extended"]


@pytest.fixture(params=['trade', 'common'] + LITE_PATHS, ids=['trade', 'common'] + [p.stem for p in LITE_PATHS])
def market_bridge(request):
    if request.param == 'trade':
        return TxTradeBridge
    if request.param == 'common':
        return CfquantQmtBridge
    tree = ast.parse(request.param.read_bytes().decode('gbk'), feature_version=(3, 6))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'TxTradeBridge')
    cls.bases = [ast.Name(id='Base', ctx=ast.Load())]
    cls.body = [n for n in cls.body if isinstance(n, ast.FunctionDef)
                and n.name in {'_get_market_data', '_get_market_data_ex', '_legacy_market_result'}]
    helpers = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in {
        'normalize_market_data_result', 'market_data_legacy_shape', 'market_data_result_needs_fallback'}]
    from cfquant import tx_trade_bridge as core
    namespace = dict(vars(core), Base=TxTradeBridge, KLINE_PERIODS=KLINE_PERIODS)
    exec(compile(ast.fix_missing_locations(ast.Module(body=helpers + [cls], type_ignores=[])),
                 str(request.param), 'exec'), namespace)
    return namespace['TxTradeBridge']


def native_history(shape):
    stocks = ['000001.SZ', '000001.SH'] if shape != 'single' else ['000001.SZ']
    times = ['20261211093000', '20261211093100']
    frames = {code: pd.DataFrame({'close': [12.1 + i, 12.2 + i],
                                  'volume': [BIG_ID + i, BIG_ID + i + 1]}, index=times)
              for i, code in enumerate(stocks)}
    fields = ['volume', 'close']
    expected = market_data_legacy_shape(frames, '1m', fields, stocks)
    if shape == 'single':
        native = frames[stocks[0]]
    elif shape in ('multi_index', 'tuple_columns'):
        native = pd.concat(frames, axis=1)
        if shape == 'tuple_columns':
            native.columns = pd.Index(list(native.columns), tupleize_cols=False)
    elif shape == 'stock_dict':
        native = frames
    elif shape == 'field_dict':
        native = expected
    elif shape == 'one_field':
        fields = ['volume']
        expected = {'volume': expected['volume']}
        native = pd.DataFrame({code: frame['volume'] for code, frame in frames.items()})
    return stocks, fields, native, expected


@pytest.mark.parametrize('shape', ['single', 'multi_index', 'tuple_columns', 'stock_dict', 'field_dict', 'one_field'])
def test_native_history_always_supports_field_stock_time_access(market_bridge, shape):
    stocks, fields, native, expected = native_history(shape)
    original = native.copy() if isinstance(native, pd.DataFrame) else None
    calls = []
    def legacy(*args):
        calls.append(args)
        return native
    bridge = market_bridge(SimpleNamespace(get_market_data=legacy), show=False)
    result = bridge._get_market_data(dict(field_list=fields, stock_list=stocks,
                                         period='1m', count=5, fill_data=False))
    assert len(calls) == 1  # Converting populated history must not fetch again.
    assert list(result) == fields
    for field in fields:
        pd.testing.assert_frame_equal(result[field], expected[field])
        assert result[field].loc[stocks[0]].index.tolist() == ['20261211093000', '20261211093100']
    assert result['volume'].loc[stocks[0]].iloc[0] == BIG_ID
    if original is not None:
        pd.testing.assert_frame_equal(native, original)


def test_snapshot_without_time_falls_back_without_inventing_kline_timestamp(market_bridge):
    snapshot = pd.DataFrame({'close': [12.1, 13.1]}, index=['000001.SZ', '000001.SH'])
    calls = []
    times = ['20261211093000', '20261211093100']
    def extended(*args):
        calls.append(args)
        return {'000001.SZ': pd.DataFrame({'close': [12.1, 12.2]}, index=times)}
    bridge = market_bridge(SimpleNamespace(get_market_data=lambda *args: snapshot,
                                         get_market_data_ex=extended), show=False)
    result = bridge._get_market_data(dict(field_list=['close'], stock_list=['000001.SZ', '000001.SH'],
                                         period='1m', count=2, fill_data=False))
    assert result['close'].loc['000001.SZ'].tolist() == [12.1, 12.2]
    assert result['close'].columns.tolist() == times
    assert calls[0][2] == '1m' and calls[0][5] == 2 and calls[0][7] is False


@pytest.mark.parametrize('shape', ['single', 'tuple_columns', 'stock_dict', 'field_dict', 'one_field'])
def test_sdk_normalizes_old_running_bridges_without_second_rpc(monkeypatch, shape):
    from cfquant import xtdata
    stocks, fields, native, expected = native_history(shape)
    calls = []
    def request(action, params):
        calls.append((action, params))
        return native
    monkeypatch.setattr(xtdata, 'get_client', lambda: SimpleNamespace(request=request))
    result = xtdata.get_market_data(fields, stocks, period='1m', count=5, fill_data=False)
    assert len(calls) == 1 and calls[0][0] == 'xtdata.get_market_data'
    assert calls[0][1]['fill_data'] is False
    for field in fields:
        pd.testing.assert_frame_equal(result[field], expected[field])


def test_sdk_ambiguous_old_bridge_result_uses_extended_query_with_same_parameters(monkeypatch):
    from cfquant import xtdata
    calls = []
    def request(action, params):
        calls.append((action, params))
        if action == 'xtdata.get_market_data':
            return 12.1
        return {'000001.SZ': pd.DataFrame({'close': [12.1]}, index=['20261211093100'])}
    monkeypatch.setattr(xtdata, 'get_client', lambda: SimpleNamespace(request=request))
    result = xtdata.get_market_data(['close'], ['000001.SZ'], '1m', '20261211093000',
                                   '20261211100000', 5, 'front', False)
    assert result['close'].loc['000001.SZ'].tolist() == [12.1]
    assert [call[0] for call in calls] == ['xtdata.get_market_data', 'xtdata.get_market_data_ex']
    assert calls[0][1] == calls[1][1]
    assert calls[1][1]['dividend_type'] == 'front'


@pytest.mark.parametrize('period', ['tick', 'l2quote', 'l2transaction'])
def test_sdk_keeps_non_kline_result_contract(monkeypatch, period):
    from cfquant import xtdata
    native = {'000001.SZ': np.array([(BIG_ID, 12.1)], dtype=[('id', 'i8'), ('price', 'f8')])}
    monkeypatch.setattr(xtdata, 'get_client', lambda: SimpleNamespace(request=lambda *args: native))
    assert xtdata.get_market_data([], ['000001.SZ'], period=period) is native


def test_normalized_history_preserves_missing_bars_without_forward_fill():
    frames = {'000001.SZ': pd.DataFrame({'close': [12.1, 12.2]}, index=['093000', '093100']),
              '000001.SH': pd.DataFrame({'close': [3600.]}, index=['093100'])}
    result = normalize_market_data_result(frames, '1m', ['close'], ['000001.SH', '000001.SZ'])
    assert result['close'].index.tolist() == ['000001.SH', '000001.SZ']
    assert pd.isna(result['close'].loc['000001.SH', '093000'])
    assert result['close'].loc['000001.SH', '093100'] == 3600.
    empty = normalize_market_data_result(pd.DataFrame(columns=['close']), '1m', ['close'], ['000001.SZ'])
    assert list(empty) == ['close'] and empty['close'].shape == (1, 0)
