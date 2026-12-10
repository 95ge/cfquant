"""SDK独立中心路由的自动化回归测试。"""

import json
import queue
import threading
from types import SimpleNamespace

import pytest

from cfquant import client, config
from cfquant.center_client import CenterRpcClient
from cfquant.management import RuntimeManager
from cfquant.protocol import loads_message, pack_response
from cfquant.qmt_inner import QmtInnerApi
from cfquant.xttrader import XtQuantTrader


@pytest.fixture
def wire(monkeypatch):
    sent = []
    respond = [True]

    class MemoryTx:
        def __init__(self, *args, **kwargs):
            self.Q = queue.Queue()
        def start_tx(self):
            pass
        def start_txg(self, channel):
            pass
        def push(self, key, raw, channel):
            msg = loads_message(raw)
            sent.append((channel, msg))
            if respond[0]:
                self.Q.put(pack_response(msg['id'], result={'ok': True}))
        def close(self):
            self.Q.put(None)

    monkeypatch.setattr(client, '_transport_factory', lambda: MemoryTx)
    return sent, respond


@pytest.mark.parametrize('transport', ['auto', 'center', 'tcp', 'socket'])
def test_request_timeout_keeps_same_center_when_it_later_recovers(monkeypatch, wire, transport):
    sent, respond = wire
    registry_reads = []
    def registry(cfg=None, key=None):
        registry_reads.append(key)
        return {} if key else {'web_request_channel': 'old.web.request'}
    monkeypatch.setattr(client, 'load_tcp_registry', registry)
    rpc = client.create_rpc_client(transport=transport, timeout=.05)
    try:
        respond[0] = False
        with pytest.raises(client.CfquantTimeout):
            rpc.request('xtdata.get_full_tick', {'stock_list': ['000001.SZ']})
        respond[0] = True
        assert rpc.request('xtdata.get_full_tick', {'stock_list': ['000001.SZ']}) == {'ok': True}
        assert [channel for channel, _ in sent] == ['cfquant.center.request'] * 2
        assert not registry_reads
    finally:
        rpc.close()


def test_management_configures_center_then_trader_uses_center(monkeypatch, wire):
    import cfquant
    for key in list(config._config):
        monkeypatch.setitem(config._config, key, config._config[key])
    monkeypatch.setattr(cfquant, 'configure', config.configure)
    runtime = RuntimeManager(base_url='http://offline.invalid')
    monkeypatch.setattr(runtime, 'status', lambda: {'socket_host': '127.0.0.1', 'socket_port': 12049})
    runtime.configure_client()
    assert config.get_config()['transport'] == 'center'
    trader = XtQuantTrader()
    try:
        rpc = trader._get_client()
        assert type(rpc) is CenterRpcClient
        assert (rpc.host, rpc.port) == ('127.0.0.1', 12049)
        assert rpc.request('xttrader.query_account_infos') == {'ok': True}
        assert wire[0][0][0] == 'cfquant.center.request'
        assert wire[0][0][1]['params']['_center_request_channel'] == 'trade'
    finally:
        trader.stop()


@pytest.mark.parametrize('transport', ['auto', 'center', 'tcp', 'socket'])
def test_default_market_client_uses_center_without_web(monkeypatch, wire, transport):
    monkeypatch.setattr(client, '_default_client', None)
    monkeypatch.setitem(config._config, 'transport', transport)
    monkeypatch.setitem(config._config, 'web_request_channel', 'old.web.request')
    try:
        rpc = client.get_client()
        assert type(rpc) is CenterRpcClient
        rpc.request('xtdata.get_full_tick', {})
        assert wire[0][0][0] == 'cfquant.center.request'
    finally:
        client.close_client()


@pytest.mark.parametrize('action', ['cftrader.order_algo', 'cftrader.order_condition', 'cfquant.notify.send'])
def test_application_services_use_center_without_web_discovery(monkeypatch, wire, action):
    monkeypatch.setattr(client, 'load_tcp_registry', lambda cfg=None, key=None:
                        {'web_request_channel': 'application.web.request'})
    rpc = client.create_rpc_client(transport='center')
    try:
        assert rpc.request(action, {}) == {'ok': True}
        assert [channel for channel, _ in wire[0]] == ['cfquant.center.request']
    finally:
        rpc.close()


@pytest.mark.parametrize('transport', ['auto', 'center'])
def test_inner_api_preserves_account_and_normal_route_through_center(wire, transport):
    with QmtInnerApi(account_id='TEST', transport=transport, recovery='lease') as api:
        assert type(api._client) is CenterRpcClient
        assert api.capabilities() == {'ok': True}
        channel, request = wire[0][0]
        assert channel == 'cfquant.center.request'
        assert request['action'] == 'qmt_inner.capabilities'
        assert request['params']['account_id'] == 'TEST'
        assert request['params']['_center_request_channel'] == 'normal'


@pytest.mark.parametrize('method', ['query_account_infos', 'query_account_status', 'query_ipo_data'])
@pytest.mark.parametrize('asynchronous', [False, True])
def test_bound_trader_no_argument_queries_stay_on_its_account(monkeypatch, wire, method, asynchronous):
    from cfquant.bridge_center import CenterRoutes
    from cfquant.xttype import StockAccount

    routes = CenterRoutes()
    monkeypatch.setattr(routes, 'read', lambda: {
        'default_account_key': 'other',
        'account_configs': {
            'other': dict(account_id='OTHER', account_type='STOCK', bridge_id='other', mode='lite'),
            'target': dict(account_id='TARGET', account_type='STOCK', bridge_id='target', mode='lite'),
        },
    })
    account = StockAccount('TARGET', 'STOCK')
    account.bridge_id, account.account_key = 'target', 'target'
    trader = XtQuantTrader(account=account)
    try:
        if asynchronous:
            received = threading.Event()
            getattr(trader, method + '_async')(lambda value: received.set())
            assert received.wait(1)
        else:
            getattr(trader, method)()
        _, request = wire[0][-1]
        route = routes.resolve(request['action'], request['params'])
        assert route['account_id'] == 'TARGET'
        assert route['bridge_id'] == 'target'
        assert route['request_channel'] == 'cfquant.target.trade.request'
    finally:
        trader.stop()


@pytest.mark.parametrize('explicit', [
    {'account': {'account_id': 'OTHER', 'account_type': 'STOCK', 'bridge_id': 'other'}},
    {'account_id': 'OTHER'}, {'account_key': 'other'}, {'bridge_id': 'other'},
])
def test_bound_trader_preserves_explicit_request_identity_and_input(wire, explicit):
    import copy
    from cfquant.xttype import StockAccount

    trader = XtQuantTrader(account=StockAccount('TARGET', 'STOCK'))
    original = copy.deepcopy(explicit)
    try:
        trader._trade_request('xttrader.query_account_infos', explicit)
        _, request = wire[0][-1]
        params = dict(request['params'])
        params.pop('_center_request_channel')
        assert params == original
        assert explicit == original
    finally:
        trader.stop()


@pytest.fixture
def stale_account_routes(tmp_path, monkeypatch):
    from cfquant import xttrader
    from cfquant.bridge_center import CenterRoutes

    local = tmp_path / 'cfquant_web_config.json'
    local.write_text(json.dumps({'account_configs': {'old': {
        'account_id': 'TEST_CREDIT', 'account_type': 'CREDIT',
        'bridge_id': 'old-local', 'enabled': True,
    }}}), encoding='utf-8')
    monkeypatch.setattr(xttrader, '_account_bridge_config_paths', lambda: [str(local)])
    monkeypatch.setattr(xttrader, '_account_bridge_cache', {})
    monkeypatch.setitem(config._config, 'transport', 'center')
    monkeypatch.setitem(config._config, 'host', '192.0.2.1')
    monkeypatch.setitem(config._config, 'bridge_id', 'default')
    rows = {'remote': dict(account_id='TEST_CREDIT', account_type='CREDIT',
                           bridge_id='default', enabled=True, mode='lite')}
    routes = CenterRoutes()
    monkeypatch.setattr(routes, 'read', lambda: {'account_configs': rows})
    sent, resolved, receivers = [], [], {}

    class MemoryTx:
        def __init__(self, *args, **kwargs):
            self.Q = queue.Queue()
        def start_tx(self):
            pass
        def start_txg(self, channel):
            receivers[channel] = self
        def push(self, key, raw, channel):
            assert channel == 'cfquant.center.request'
            msg = loads_message(raw)
            sent.append(msg)
            action, params = msg['action'], msg['params']
            try:
                route = routes.resolve(params.get('action', action), params)
            except ValueError as error:
                self.Q.put(pack_response(msg['id'], ok=False, error=error))
                return
            resolved.append(route)
            if action == 'cfquant.center.route':
                result = route
            elif action == 'xttrader.query_stock_asset':
                result = {'cash': 123.0}
            elif action == 'xttrader.query_stock_positions':
                result = [{'stock_code': '000001.SZ', 'volume': 100}]
            elif action == 'cfquant.account_subscription_status':
                result = {'subscribed': True}
            else:
                assert action in ('xttrader.subscribe', 'xttrader.unsubscribe')
                result = 0
            self.Q.put(pack_response(msg['id'], result=result))
        def close(self):
            self.Q.put(None)

    monkeypatch.setattr(client, '_transport_factory', lambda: MemoryTx)
    return SimpleNamespace(rows=rows, sent=sent, resolved=resolved, receivers=receivers)


@pytest.mark.parametrize('transport', ['auto', 'center', 'tcp', 'socket'])
@pytest.mark.parametrize('warm_cache', [False, True])
@pytest.mark.parametrize('remote_bridge', ['default', 'server-bridge'])
def test_center_ignores_stale_local_mapping_through_account_lifecycle(
        monkeypatch, stale_account_routes, transport, warm_cache, remote_bridge):
    from cfquant import xttrader
    from cfquant.bridge_center import account_channel
    from cfquant.protocol import pack_event
    from cfquant.xttype import StockAccount

    env = stale_account_routes
    env.rows['remote']['bridge_id'] = remote_bridge
    monkeypatch.setitem(config._config, 'transport', transport)
    if warm_cache:
        assert xttrader._account_bridge_pairs()['TEST_CREDIT'] == 'old-local'
    # Center routing must not even read a leftover deployment file.
    monkeypatch.setattr(xttrader, '_account_bridge_pairs',
                        lambda: pytest.fail('center SDK consulted local account mappings'))
    account = StockAccount('TEST_CREDIT', 'CREDIT')
    trader = XtQuantTrader(account=account)
    trader._subscription_interval = 60
    received, assets = threading.Event(), []
    def on_asset(asset):
        assets.append(asset.cash)
        received.set()
    trader.callback.on_stock_asset = on_asset
    try:
        trader.start()
        assert trader.query_stock_asset(account).cash == 123.0
        assert trader.query_stock_positions(account)[0].volume == 100
        channel = account_channel(remote_bridge, 'TEST_CREDIT', 'CREDIT')
        env.receivers[channel].Q.put(pack_event('trader:on_stock_asset', {
            'account_id': 'TEST_CREDIT', 'account_type': 3, 'cash': 456.0,
        }))
        assert received.wait(2)
        assert assets == [456.0]
        subscription_key, payload = next(iter(trader._subscribed_accounts.items()))
        assert trader._renew_account_subscription(trader._get_client(), payload,
                   subscription_key, threading.Event(), {}) == 0
        assert all(route['bridge_id'] == remote_bridge for route in env.resolved)
        assert all('bridge_id' not in msg['params']['account'] for msg in env.sent)
        trader.stop()
        trader.start()
        assert trader.query_stock_asset(account).cash == 123.0
    finally:
        trader.stop()


@pytest.mark.parametrize('explicit_bridge', ['default', 'wrong-bridge'])
def test_center_preserves_explicit_account_bridge(stale_account_routes, explicit_bridge):
    from cfquant.xttype import StockAccount

    env = stale_account_routes
    account = StockAccount('TEST_CREDIT', 'CREDIT', bridge_id=explicit_bridge)
    trader = XtQuantTrader(account=account)
    try:
        if explicit_bridge == 'default':
            trader.start()
            assert trader.query_stock_asset(account).cash == 123.0
        else:
            with pytest.raises(client.CfquantError, match='no enabled account matches'):
                trader.start()
            assert len(env.sent) == 1  # Never retry with a different identity.
        assert all(msg['params']['account']['bridge_id'] == explicit_bridge for msg in env.sent)
    finally:
        trader.stop()


def test_center_rejects_ambiguous_account_instead_of_using_local_mapping(stale_account_routes):
    from cfquant.xttype import StockAccount

    env = stale_account_routes
    env.rows['other'] = dict(env.rows['remote'], bridge_id='old-local')
    trader = XtQuantTrader(account=StockAccount('TEST_CREDIT', 'CREDIT'))
    try:
        with pytest.raises(client.CfquantError, match='ambiguous account route'):
            trader.start()
        assert len(env.sent) == 1
    finally:
        trader.stop()


@pytest.mark.parametrize('transport', ['pipe', 'ctypes', 'named_pipe', 'named-pipe', 'direct_tcp'])
def test_direct_transport_keeps_local_account_mapping(monkeypatch, stale_account_routes, transport):
    from cfquant.xttrader import _account_payload
    from cfquant.xttype import StockAccount

    monkeypatch.setitem(config._config, 'transport', transport)
    assert _account_payload(StockAccount('TEST_CREDIT', 'CREDIT'))['bridge_id'] == 'old-local'
    explicit = StockAccount('TEST_CREDIT', 'CREDIT', bridge_id='explicit')
    assert _account_payload(explicit)['bridge_id'] == 'explicit'
