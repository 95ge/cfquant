"""Account metadata from real QMT detail rows, across packaged and Lite bridges."""
import ast
import threading
from types import SimpleNamespace

import pytest

from cfquant import config
from cfquant.normal_bridge import NormalQmtBridge
from cfquant.pipe_bridge import PipeNormalQmtBridge, PipeTradeBridge
from cfquant.protocol import decode_value, loads_message, pack_request, pack_response
from cfquant.tests.test_077_极致模式接口兼容 import LITE_PATHS, _lite_bridge_class
from cfquant.tx_trade_bridge import TxTradeBridge
from cfquant.xttrader import XtQuantTrader
from cfquant.xttype import StockAccount, XtAccountInfo, XtAccountStatus


BRIDGES = [TxTradeBridge, NormalQmtBridge, PipeTradeBridge, PipeNormalQmtBridge] + [
    _lite_bridge_class(path) for path in LITE_PATHS]
BRIDGE_NAMES = ['tcp-trade', 'tcp-normal', 'pipe-trade', 'pipe-normal'] + [p.stem for p in LITE_PATHS]
METHODS = ['query_account_info', 'query_account_infos', 'query_account_status']


@pytest.fixture(params=BRIDGES, ids=BRIDGE_NAMES)
def wire(request):
    traders = []
    def create(functions, account=None, context=None):
        bridge = request.param(context or object(), globals_dict=functions, account_id='DEFAULT', show=False)
        bridge._log = lambda *args: None
        trader = XtQuantTrader(account=account or StockAccount('TARGET', 'CREDIT'))
        traders.append(trader)
        # Keep SDK bound-account injection and async execution, replacing only IO.
        def rpc(action, params, timeout=None):
            msg = loads_message(pack_request(action, params, client_id='test'))
            result = bridge._dispatch(action, msg['params'], msg)
            return decode_value(loads_message(pack_response(msg['id'], result=result))['result'])
        trader._get_client = lambda *args: SimpleNamespace(request=rpc)
        trader._register_trader_events = lambda *args: None
        return bridge, trader
    yield create
    for trader in traders:
        trader.stop()


@pytest.mark.parametrize('method', METHODS)
def test_fallback_returns_typed_real_metadata_and_keeps_bound_account(wire, method):
    calls = []
    class Native:
        __slots__ = ()
        m_strAccountID = b'TARGET'
        m_nBrokerType = 3
        m_nPlatformID = 0
        m_nAccountClassification = 0
        m_strStatus = '正常'.encode('gbk')
        password = 'never-export-native-credentials'
    def detail(aid, atype, kind, strategy):
        calls.append((aid, atype, kind, strategy))
        return [Native()]
    _, trader = wire({'get_trade_detail_data': detail})
    row = getattr(trader, method)()[0]
    assert calls == [('TARGET', 'credit', 'account', '')]
    assert row.account_id == 'TARGET' and row.account_type == 3
    assert row.cfquant_source == 'get_trade_detail_data' and row.cfquant_missing_fields == []
    assert not hasattr(row, 'password')
    if method == 'query_account_status':
        assert isinstance(row, XtAccountStatus) and row.status == 0
    else:
        assert isinstance(row, XtAccountInfo) and row.login_status == 0
        assert row.platform_id == row.account_classification == 0 and row.broker_type == 3


@pytest.mark.parametrize('account_type, expected', [('STOCK', 2), ('CREDIT', 3), ('FUTURE', 1),
                                                  ('HUGANGTONG', 7), ('SHENGANGANG', None)])
def test_account_type_is_explicit_and_compact_native_fields_work(wire, account_type, expected):
    if expected is None:
        bridge, _ = wire({'get_trade_detail_data': lambda *args: pytest.fail('invalid type dispatched')})
        with pytest.raises(ValueError, match='unsupported account type'):
            bridge._dispatch('xttrader.query_account_info', {'account_id': 'TARGET', 'account_type': account_type}, {})
        return
    calls = []
    def detail(*args):
        calls.append(args)
        return [{'mstrAccountID': 'TARGET', 'mnBrokerType': expected, 'mnLoginStatus': 6}]
    _, trader = wire({}, StockAccount('TARGET', account_type), SimpleNamespace(get_trade_detail_data=detail))
    row = trader.query_account_info()[0]
    assert calls == [('TARGET', account_type.lower(), 'account')]
    assert row.account_type == row.broker_type == expected and row.login_status == 6


@pytest.mark.parametrize('status, expected', [(0, 0), (1, 1), (-1, -1), ('登录中', 2), ('失败', 3),
                                            ('登录成功', 0), ('未登录成功', None),
                                            ('准备登录', None), ('未知状态', None), (None, None),
                                            (False, None), ('99', None)])
def test_unknown_or_missing_status_is_never_reported_as_logged_in(wire, status, expected):
    raw = dict(m_strAccountID='TARGET', m_nBrokerType=3, m_strStatus=status, m_dBalance=12345)
    _, trader = wire({'get_trade_detail_data': lambda *args: [raw]})
    info = trader.query_account_info()[0]
    state = trader.query_account_status()[0]
    assert info.login_status == state.status == expected
    assert info.platform_id is None and info.account_classification is None
    assert ('login_status' in info.cfquant_missing_fields) == (expected is None)
    assert ('status' in state.cfquant_missing_fields) == (expected is None)


@pytest.mark.parametrize('numeric, text, expected', [(99, '正常', None), (3, '登录成功', 3)])
def test_numeric_status_takes_precedence_over_text_status(wire, numeric, text, expected):
    _, trader = wire({'get_trade_detail_data': lambda *args: [dict(m_strAccountID='TARGET',
                        m_nBrokerType=3, m_nLoginStatus=numeric, m_strStatus=text)]})
    assert trader.query_account_info()[0].login_status == expected
    assert trader.query_account_status()[0].status == expected


@pytest.mark.parametrize('rows', [None, []])
def test_no_native_account_rows_means_empty_list(wire, rows):
    _, trader = wire({'get_trade_detail_data': lambda *args: rows})
    assert trader.query_account_info() == trader.query_account_infos() == trader.query_account_status() == []


@pytest.mark.parametrize('row, message', [
    ({'m_strAccountID': 'OTHER', 'm_nBrokerType': 3}, 'different account'),
    ({'m_strAccountID': 'TARGET', 'm_nBrokerType': 2}, 'different account type'),
    ({'m_strAccountID': 'TARGET', 'account_id': 'OTHER'}, 'different account'),
    ({'m_strAccountID': 'TARGET', 'm_nBrokerType': 999}, 'unsupported account type'),
    ({'m_dBalance': 123}, 'without account_id'),
    ({}, 'without account_id'),
])
def test_wrong_or_malformed_account_rows_fail_explicitly(wire, row, message):
    _, trader = wire({'get_trade_detail_data': lambda *args: [row]})
    with pytest.raises(ValueError, match=message):
        trader.query_account_info()


@pytest.mark.parametrize('rows', ['invalid', {'m_strAccountID': 'TARGET'}])
def test_malformed_result_does_not_become_account_metadata(wire, rows):
    _, trader = wire({'get_trade_detail_data': lambda *args: rows})
    with pytest.raises(ValueError, match='invalid account query result'):
        trader.query_account_info()


@pytest.mark.parametrize('method', METHODS)
def test_native_function_wins_and_its_failures_are_not_hidden(wire, method):
    def forbidden(*args):
        pytest.fail('native account API must not fall back to cached assets')
    _, trader = wire({method: lambda: [dict(account_id='NATIVE', account_type=2, login_status=0, status=0)],
                      'get_trade_detail_data': forbidden})
    assert getattr(trader, method)()[0].account_id == 'NATIVE'
    def native_error(*args):
        raise RuntimeError('native query failed')
    _, trader = wire({method: native_error, 'get_trade_detail_data': forbidden})
    with pytest.raises(RuntimeError, match='native query failed'):
        getattr(trader, method)()


def test_plural_native_alias_is_available_to_singular_sdk_method(wire):
    _, trader = wire({'query_account_infos': lambda: [dict(account_id='TARGET', account_type=3)]})
    assert trader.query_account_info()[0].account_id == 'TARGET'


def test_unavailable_native_capabilities_and_native_detail_failures_remain_errors(wire):
    _, trader = wire({})
    with pytest.raises(NotImplementedError, match='get_trade_detail_data'):
        trader.query_account_info()
    def failed(*args):
        raise RuntimeError('account is not logged in')
    _, trader = wire({'get_trade_detail_data': failed})
    with pytest.raises(RuntimeError, match='not logged in'):
        trader.query_account_info()


@pytest.mark.parametrize('method', ['query_account_infos_async', 'query_account_status_async'])
def test_async_queries_share_fallback_and_bound_account(wire, method):
    _, trader = wire({'get_trade_detail_data': lambda aid, *args: [dict(m_strAccountID=aid, m_nBrokerType=3)]})
    done, received = threading.Event(), []
    seq = getattr(trader, method)(lambda rows: (received.extend(rows), done.set()))
    assert seq > 0 and done.wait(3)
    assert received[0].account_id == 'TARGET'
    assert isinstance(received[0], XtAccountStatus if 'status' in method else XtAccountInfo)


def test_lite_scripts_embed_the_fallback_with_python36_syntax():
    expected = {'_generic_xttrader_call', '_query_account_records', '_account_record_type',
                '_account_record_status', '_account_record_value'}
    for path in LITE_PATHS:
        tree = ast.parse(path.read_bytes().decode('gbk'), feature_version=(3, 6))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'TxTradeBridge')
        assert expected <= {n.name for n in cls.body if isinstance(n, ast.FunctionDef)}, path


def test_real_tcp_center_query_uses_custom_port_and_bound_account(tmp_path, monkeypatch):
    from cfquant.bridge_center import BridgeCenter, CenterRoutes
    from cfquant.tcp_server import TcpServer
    routes = CenterRoutes(tmp_path / 'routes.json')
    monkeypatch.setattr(routes, 'read', lambda: dict(default_account_key='other', account_configs={
        'other': dict(account_id='OTHER', account_type='STOCK', bridge_id='other', mode='lite'),
        'target': dict(account_id='TARGET', account_type='CREDIT', bridge_id='target', mode='lite')}))
    hub = SimpleNamespace(_remember_client=lambda *args, **kwargs: None)
    center = BridgeCenter(hub, routes=routes)
    server = TcpServer('127.0.0.1', 0, 'account-test-token', on_message=center._on_tcp_message)
    center.tx = server
    calls = []
    bridge = TxTradeBridge(object(), show=False, globals_dict={'get_trade_detail_data':
        lambda aid, atype, kind: calls.append((aid, atype, kind)) or [dict(m_strAccountID=aid, m_nBrokerType=3)]})
    bridge._log = lambda *args: None
    def forward(endpoint, envelope):
        assert envelope['request_channel'] == 'cfquant.target.trade.request'
        message = loads_message(envelope['payload'])
        center._reply(message, result=bridge._dispatch(message['action'], message['params'], message))
    hub._handle_api_request = forward
    server.start()
    for key, value in dict(host='127.0.0.1', port=server.port, token='account-test-token', transport='center').items():
        monkeypatch.setitem(config._config, key, value)
    trader = XtQuantTrader(account=StockAccount('TARGET', 'CREDIT'))
    try:
        assert server.port != 2049
        assert trader.query_account_info()[0].account_id == 'TARGET'
        assert trader._get_client().port == server.port
        assert calls == [('TARGET', 'credit', 'account')]
    finally:
        trader.stop()
        center.close()
        server.close()
