"""独立中心路由与转发的自动化回归测试。"""

import json
import os
from pathlib import Path
import queue
import socket
import subprocess
import sys
import threading
import time
from types import SimpleNamespace
import uuid

import pytest

from cfquant.bridge_center import BridgeCenter, CenterRoutes, account_channel
from cfquant.market_channel import ChannelSubscription
from cfquant.protocol import loads_message, pack_request, pack_quote_latency_event, pack_response, pack_event


def eventually(predicate, timeout=8):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.02)
    assert predicate()


@pytest.mark.parametrize('numeric_type', ['python', 'int64', 'uint64'])
def test_whole_quote_numpy_id_unsubscribes_locally(monkeypatch, numeric_type):
    import numpy as np
    from cfquant import xtdata, market_channel

    sid = (1 << 52) + 123
    closed = []
    monkeypatch.setattr(market_channel, '_subscriptions', {sid: SimpleNamespace(close=lambda: closed.append(sid))})
    monkeypatch.setattr(xtdata, 'get_client', lambda: pytest.fail('whole-quote unsubscribe made an RPC'))
    key = sid if numeric_type == 'python' else getattr(np, numeric_type)(sid)
    assert xtdata.unsubscribe_quote(key) is True
    assert closed == [sid] and market_channel._subscriptions == {}


@pytest.mark.parametrize('subscribe', ['subscribe_quote', 'subscribe_quote2'])
def test_sdk_single_quote_initializes_center_store_and_unsubscribes(tmp_path, monkeypatch, subscribe):
    from cfquant import xtdata
    from cfquant.center_client import CenterRpcClient
    from cfquant.client import CfquantError, SocketRpcClient
    from cfquant.tests.test_090_订阅意图持久化与恢复 import Adapter

    runtime = tmp_path / '中文 runtime'
    monkeypatch.setenv('CFQUANT_RUNTIME_DIR', str(runtime))
    center = BridgeCenter(SimpleNamespace(), routes=CenterRoutes(tmp_path / 'absent.json'))
    native = Adapter()
    monkeypatch.setattr(center._subscription_adapter, 'control', native.control)
    replies, actions = [], []
    monkeypatch.setattr(center, 'publish', lambda key, raw, channel: replies.append(loads_message(raw)))
    wire_lock = threading.Lock()

    # Replace only TCP transport IO. SDK negotiation, center dispatch, SQLite,
    # lease reconciliation and native cancellation all use their real code.
    def request(client, action, params=None, **kwargs):
        actions.append((action, dict(params or {})))
        with wire_lock:
            center.handle(loads_message(pack_request(action, params, client_id=client.client_id,
                                                    reply_channel=client.client_id)))
            reply = replies.pop()
        if not reply['ok']:
            raise CfquantError(reply['error']['message'])
        return reply['result']

    monkeypatch.setattr(SocketRpcClient, 'request', request)
    client = CenterRpcClient(registry={'center_request_channel': 'test-center'}, timeout=3)
    monkeypatch.setattr(xtdata, 'get_client', lambda: client)
    try:
        sid = getattr(xtdata, subscribe)('000001.SZ', 'tick')
        assert sid > 0
        assert actions[0] == ('cfquant.subscriptions', {'op': 'capabilities'})
        assert (runtime / 'db/center-subscriptions.sqlite3').is_file()
        assert len(native.native) == 1
        rows = center.subscription_manager().store.rows()
        assert rows[0]['spec']['params']['period'] == 'tick'
        assert xtdata.unsubscribe_quote(sid) is True
        eventually(lambda: not native.native)
        assert center.subscription_manager().store.rows()[0]['desired'] == 0
    finally:
        client.close()
        center.close()


def test_route_reload_ambiguity_and_secret_free_registry(tmp_path):
    path = tmp_path / 'routes.json'
    path.write_text(json.dumps(dict(account_configs={'one': dict(account_id='100', bridge_id='b', password='secret')})))
    routes = CenterRoutes(path)
    assert routes.resolve('xttrader.subscribe', {'account_id': '100'})['bridge_id'] == 'b'
    center = BridgeCenter(SimpleNamespace(), routes=routes)
    assert 'secret' not in json.dumps(center.registry())
    path.write_text(json.dumps(dict(account_configs={
        'one': dict(account_id='100', bridge_id='b'), 'two': dict(account_id='200', bridge_id='c')})))
    with pytest.raises(ValueError, match='ambiguous'):
        routes.quote_source()
    assert routes.resolve('xttrader.query_stock_asset', {'account_id': '200'})['bridge_id'] == 'c'
    assert account_channel('b', '100', 'STOCK') != account_channel('b', '100', 'CREDIT')
    center.close()


@pytest.mark.parametrize('provider, expected', [('', 'second'), ('first', 'first')])
def test_shared_quote_defaults_to_enabled_default_account(tmp_path, monkeypatch, provider, expected):
    monkeypatch.delenv('CFQUANT_QUOTE_BRIDGE_ID', raising=False)
    path = tmp_path / 'routes.json'
    path.write_text(json.dumps(dict(default_account_key='second', data_provider_account_key=provider,
                                    account_configs={'first': dict(account_id='100', bridge_id='b'),
                                                     'second': dict(account_id='200', bridge_id='c')})))
    routes = CenterRoutes(path)
    route = routes.quote_route()
    assert route['account_key'] == expected
    assert routes.quote_source() == route['bridge_id']


def test_routes_preserve_market_account_mode_and_provider(tmp_path, monkeypatch):
    path = tmp_path / 'routes.json'
    path.write_text(json.dumps(dict(data_provider_account_key='one', account_configs={
        'one': dict(account_id='100', account_type='CREDIT', bridge_id='parent', mode='lite_advanced',
                    market_routing_enabled=True, market_bridges={
                        'SH': dict(bridge_id='sh'), 'SZ': dict(bridge_id='sz')})})))
    routes = CenterRoutes(path)
    assert routes.resolve('qmt_inner.get_full_tick', {})['bridge_id'] == 'parent'
    params = dict(account_id='100', account_type=3)
    assert routes.resolve('xttrader.subscribe', params)['request_channel'] == 'cfquant.parent.normal.request'
    assert routes.resolve('xttrader.order_stock', dict(params, stock_code='600000.SH'))['bridge_id'] == 'sh'
    assert routes.resolve('xtdata.get_instrument_detail', dict(params, stock_code='600000.SH'))['bridge_id'] == 'parent'
    assert routes.resolve('xttrader.cancel_order_stock_sysid', dict(params, market=0))['bridge_id'] == 'sh'
    assert routes.resolve('xttrader.query_stock_asset', dict(params, bridge_id='sz'))['bridge_id'] == 'sz'
    assert routes.resolve('xttrader.subscribe', dict(params, _center_transport_mode='ctypes'))['mode'] == 'ctypes'
    monkeypatch.setenv('CFQUANT_QUOTE_BRIDGE_ID', 'sz')
    assert routes.quote_source() == routes.quote_route()['bridge_id'] == 'sz'


@pytest.mark.parametrize('mode', ['ctypes', 'lite', 'lite_advanced'])
@pytest.mark.parametrize('action', ['xttrader.subscribe', 'xttrader.unsubscribe', 'cfquant.account_subscription_status'])
def test_account_control_uses_native_callback_owner(tmp_path, mode, action):
    path = tmp_path / 'routes.json'
    path.write_text(json.dumps(dict(account_configs={
        'test': dict(account_id='TEST', account_type='STOCK', bridge_id='b', mode=mode)})))
    route = CenterRoutes(path).resolve(action, dict(account_id='TEST', _center_request_channel='cfquant.b.trade.request'))
    assert route['request_channel'] == 'cfquant.b.normal.request'


def test_sdk_probe_uses_callback_owner_with_older_center(monkeypatch):
    from cfquant.center_client import CenterRpcClient
    from cfquant.client import ChannelRpcClient
    calls = []
    def request(self, action, params=None, **kwargs):
        calls.append((action, params))
        if action == 'cfquant.center.route':
            return dict(mode='lite', request_channel='cfquant.b.trade.request', event_channel='account-test')
        return dict(subscribed=params['_center_request_channel'] == 'normal')
    monkeypatch.setattr(ChannelRpcClient, 'request', request)
    client = CenterRpcClient(request_channel='cfquant.b.trade.request')
    try:
        assert client.request('cfquant.account_subscription_status', {'account_id': 'TEST'}) == {'subscribed': True}
        assert len(calls) == 2
    finally:
        client.close()


@pytest.mark.parametrize('asynchronous', [False, True])
def test_center_batches_route_in_order_and_do_not_retry_unknown_writes(asynchronous):
    from cfquant.center_batch import route_batch
    from cfquant.batch_orders import prepare_batch_orders, batch_result_rows, batch_result
    from cfquant.client import CfquantTimeout
    params = dict(account=dict(account_id='TEST', account_type='STOCK'), batch_id='test',
                  orders=prepare_batch_orders([dict(stock_code=code, order_type=23, order_volume=100,
                                                    price_type=11, price=10.0)
                    for code in ('600000.SH', '000001.SZ', '600001.SH')], 'test'),
                  seqs=[10, 11, 12] if asynchronous else [])
    calls = []
    def request(action, body, timeout):
        calls.append(body)
        rows = batch_result_rows(body['orders'], body['seqs'] if asynchronous else None)
        for row in rows:
            row.update(status='submitted', ok=True, order_id=None if asynchronous else 1000 + len(calls))
        return batch_result(body['account'], body['batch_id'], asynchronous, rows)
    routes = dict(SH=dict(bridge_id='sh'), SZ=dict(bridge_id='sz'))
    action = 'cftrader.order_stock_batch' + ('_async' if asynchronous else '')
    result = route_batch(action, params, routes, request, 10)
    assert result['submitted'] == 3
    assert [body['bridge_id'] for body in calls] == ['sh', 'sz', 'sh']
    assert [row['index'] for row in result['results']] == [0, 1, 2]
    if asynchronous:
        assert [body['seqs'] for body in calls] == [[10], [11], [12]]
    calls.clear()
    def uncertain(*args):
        calls.append(args)
        raise CfquantTimeout('response lost')
    result = route_batch(action, params, routes, uncertain, 10)
    assert len(calls) == 1 and result['unknown'] == 1 and result['skipped'] == 2


def test_web_default_callback_listener_uses_only_tcp(monkeypatch):
    from cfquant import runtime_services as web
    from cfquant.tests.test_089_回调通道断线恢复 import MemoryTx
    tx = MemoryTx()
    monkeypatch.setattr(web, 'tcp_server_reachable', lambda: True)
    monkeypatch.setattr(web, 'SocketTransport', lambda *a, **kw: tx)
    store = web.CallbackEventStore(['cfquant.test.callback.event'], retry_interval=.02)
    monkeypatch.setattr(store, '_start_pipe_clients', lambda *a: pytest.fail('Web connected directly to QMT pipe'))
    rows = []
    monkeypatch.setattr(store, '_append', lambda event, source='client': rows.append(event))
    try:
        store.start()
        eventually(lambda: tx.channels is not None)
        tx.Q.put(pack_event('trader:on_stock_asset', {'account_id': 'TEST'}))
        eventually(lambda: len(rows) == 1)
        assert store._pipe_clients == {} and store._mode == 'socket'
    finally:
        store.close()


class FakeTx:
    def __init__(self, *args, **kwargs):
        self.Q = queue.Queue()
    def start_txg(self, channel):
        self.channel = channel
    def close(self):
        self.Q.put(None)


def batch(number):
    return pack_quote_latency_event('all_gp_hq', dict(schema='cfquant.quote_latency.v1',
        qmt_callback_at_ms=number, quotes={'000001.SZ': {'time': number}, '600000.SH': {'time': number}}), 'all_gp_hq')


def test_callbacks_independent_ordered_and_never_spooled(monkeypatch):
    import tempfile
    monkeypatch.setattr(tempfile, 'TemporaryFile', lambda *a, **kw: pytest.fail('market data spooled'))
    blocked, entered = threading.Event(), threading.Event()
    slow_rows, fast_rows, trade_rows = [], [], []
    def slow(data):
        entered.set()
        blocked.wait(3)
        slow_rows.append(data['000001.SZ']['time'])
    slow_sub = ChannelSubscription(slow, ['SZ'], factory=FakeTx).start()
    fast_sub = ChannelSubscription(lambda d: fast_rows.append(d['600000.SH']['time']), ['SH'], factory=FakeTx).start()
    trade = ChannelSubscription(trade_rows.append, channel='account-test', event=True, factory=FakeTx).start()
    try:
        for n in range(50):
            slow_sub.tx.Q.put(batch(n))
            fast_sub.tx.Q.put(batch(n))
        assert entered.wait(1)
        trade.tx.Q.put(pack_event('trader:on_stock_order', {'order_id': 'fixture'}))
        eventually(lambda: len(fast_rows) == 50 and len(trade_rows) == 1)
        assert fast_rows == list(range(50))
        assert not slow_rows
        assert slow_sub.status()['queued_callbacks'] == 49
        assert slow_sub.status()['estimated_memory_bytes'] > 0
        assert slow_sub.status()['oldest_age_ms'] > 0
        assert slow_sub.status()['spooled_bytes'] == 0
        blocked.set()
        eventually(lambda: len(slow_rows) == 50)
        assert slow_rows == list(range(50))
    finally:
        blocked.set()
        for sub in (slow_sub, fast_sub, trade):
            sub.close()
            assert sub.status()['queued_callbacks'] == 0


def test_center_source_filter_and_account_recovery(tmp_path):
    routes = CenterRoutes(tmp_path / 'absent.json')
    center = BridgeCenter(SimpleNamespace(), routes=routes)
    publications = []
    center.publish = lambda *args: publications.append(args)
    try:
        assert center.on_publish(dict(key='event', channel='all_gp_hq', bridge_id='other', payload=batch(0)))
        assert publications == []
        payload = batch(1)
        assert center.on_publish(dict(key='event', channel='all_gp_hq', bridge_id='default', payload=payload))
        channel = account_channel('default', 'TEST', 'STOCK')
        # Registrations in QMT survive A restarting; no SDK RPC is necessary to publish.
        assert center.on_publish(dict(key='event', channel=channel, payload='account-event'))
        assert publications == [('quote', payload, 'all_gp_hq'), ('event', 'account-event', channel)]
    finally:
        center.close()


@pytest.mark.parametrize('transport', ['auto', 'center', 'tcp', 'socket'])
def test_sdk_routes_to_center_without_registry_or_web_fallback(monkeypatch, transport):
    from cfquant import client
    from cfquant.center_client import CenterRpcClient
    # Missing, stale or concurrently changing registries must not change the
    # SDK's request destination while services are starting/reconnecting.
    monkeypatch.setattr(client, 'load_tcp_registry', lambda *a, **kw: pytest.fail('SDK consulted a legacy registry'))
    rpc = client.create_rpc_client(transport=transport)
    assert isinstance(rpc, CenterRpcClient)
    assert rpc.request_channel == 'cfquant.center.request'
    rpc.close()


def test_pipe_transport_remains_explicit_diagnostic_option(monkeypatch):
    from cfquant import client
    from cfquant.pipe_client import PipeRpcClient
    monkeypatch.setattr(client, 'load_tcp_registry', lambda *a, **kw: pytest.fail('unexpected discovery'))
    rpc = client.create_rpc_client(transport='ctypes')
    assert isinstance(rpc, PipeRpcClient)
    rpc.close()


def test_qmt_keeps_local_callback_but_publishes_only_on_demand():
    from cfquant.qmt_bridge import CfquantQmtBridge
    native, sent = [], []
    def subscribe(codes, callback):
        native.append((codes, callback))
        return 10
    bridge = CfquantQmtBridge(SimpleNamespace(subscribe_whole_quote=subscribe), show=False)
    bridge.bridge_id = 'legacy-source'
    bridge._log = lambda *args: None
    demand = [False]
    bridge.tx = SimpleNamespace(push=lambda *args: sent.append(args), quote_demand_active=lambda: demand[0])
    try:
        bridge.poll()
        assert len(native) == 1
        native[0][1]({'000001.SZ': {'lastPrice': 1}})
        assert sent == []
        demand[0] = True
        native[0][1]({'000001.SZ': {'lastPrice': 1}})
        assert sent[0][2] == 'cfquant.center.quotes'
        assert loads_message(sent[0][1])['data']['bridge_id'] == 'legacy-source'
        bridge.poll()
        assert len(native) == 1
    finally:
        bridge.close()


@pytest.fixture
def broker(tmp_path, monkeypatch):
    # Reserve an isolated endpoint configuration. A itself owns the listener.
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    from cfquant.config import _config
    monkeypatch.setitem(_config, 'port', port)
    monkeypatch.setitem(_config, 'host', '127.0.0.1')
    monkeypatch.setitem(_config, 'token', 'cfquant')
    yield port


@pytest.mark.skipif(os.name != 'nt', reason='Windows named pipes')
def test_real_pipe_center_tcp_fanout_requests_and_trade(broker, tmp_path, monkeypatch):
    from cfquant.tx_trade_bridge import TxTradeBridge
    from cfquant.xttrader import XtQuantTrader
    from cfquant.xttype import StockAccount
    from cfquant.pipe_hub import CfquantPipeHub
    from cfquant.pipe_transport import PipeTxClient
    from cfquant.center_client import CenterRpcClient
    from cfquant.client import _transport_factory
    monkeypatch.setenv('CFQUANT_RUNTIME_DIR', str(tmp_path))
    pipe = r'\\.\pipe\cfquant-center-test-' + uuid.uuid4().hex
    hub = CfquantPipeHub(pipe_name=pipe, show=False)
    hub_thread = threading.Thread(target=hub.start, daemon=True)
    hub_thread.start()
    qmt = PipeTxClient(pipe_name=pipe, request_channels=['cfquant.normal.request', 'cfquant.trade.request'],
                       bridge_id='default', show=False)
    stop = threading.Event()
    from cfquant.client import create_rpc_client
    # SDKs may start before A publishes a registry, and must use this same
    # center connection once it is ready. No Web process is started here.
    client1 = create_rpc_client(transport='auto', client_id='fixture-one')
    client2 = create_rpc_client(transport='center', client_id='fixture-two')
    assert type(client1) is type(client2) is CenterRpcClient
    quotes1, quotes2, events1, events2, registrations = [], [], [], [], set()
    raw_tx = _transport_factory()('127.0.0.1', broker, 'cfquant', show=False)
    sub1 = sub2 = None
    try:
        qmt.start()
        eventually(lambda: hub.center is not None and hub.center.tx is not None)
        # Probe through TCP; no Web module/process participates.
        eventually(lambda: bool(hub.center.tx.running))
        assert hub.center.status()['connected']
        bridge = TxTradeBridge(SimpleNamespace(get_trade_detail_data=lambda *args: []),
                               show=False, order_meta_enabled=False)
        bridge.tx = qmt
        def respond():
            while not stop.is_set():
                try:
                    raw = qmt.Q.get(timeout=.1)
                except queue.Empty:
                    continue
                msg = loads_message(raw)
                if not msg:
                    continue
                if msg['action'] == 'xttrader.subscribe':
                    registrations.add(msg['client_id'])
                if msg['action'] == 'xttrader.query_stock_positions':
                    bridge._handle_raw(raw)
                    continue
                if msg['action'] == 'xtdata.get_market_data_ex':
                    result = {code: [1, 2] for code in msg['params']['stock_list']}
                    qmt.push('response', pack_response(msg['id'], result=result), msg['client_id'])
                    continue
                qmt.push('response', pack_response(msg['id'], result=0 if msg['action'] == 'xttrader.subscribe' else {'ok': True}), msg['client_id'])
        threading.Thread(target=respond, daemon=True).start()
        client1.add_callback('__event__', events1.append)
        client2.add_callback('__event__', events2.append)
        assert client1.request('xttrader.subscribe', {'account_id': 'TEST'}) == 0
        assert client2.request('xttrader.subscribe', {'account_id': 'TEST'}) == 0
        assert len(registrations) == 1
        sub1 = ChannelSubscription(quotes1.append).start()
        sub2 = ChannelSubscription(quotes2.append).start()
        assert sub1.status()['connected'] and sub2.status()['connected']
        raw_tx.start_txg('all_gp_hq')
        eventually(qmt.quote_demand_active)
        for n in range(10):
            qmt.push('event', batch(n), 'all_gp_hq')
        channel = next(iter(registrations))
        qmt.push('event', pack_event('trader:on_stock_order', {'order_id': 'fixture'}, channel), channel)
        eventually(lambda: len(quotes1) == len(quotes2) == 10 and len(events1) == len(events2) == 1)
        assert [row['000001.SZ']['time'] for row in quotes1] == list(range(10))
        assert [loads_message(raw_tx.Q.get(timeout=3))['data']['quotes']['000001.SZ']['time']
                for _ in range(10)] == list(range(10))
        assert client1.request('xtdata.get_full_tick', {}) == {'ok': True}
        codes = ['%06d.SZ' % index for index in range(13)]
        history_meta = {}
        assert client1.request('xtdata.get_market_data_ex', {'stock_list': codes}, response_meta=history_meta) == {
            code: [1, 2] for code in codes}
        assert history_meta['center']['history_batches'] >= 3
        trader = XtQuantTrader()
        monkeypatch.setattr(trader, '_get_client', lambda *args: client1)
        timing = {}
        assert trader.query_stock_positions(StockAccount('TEST'), response_meta=timing) == []
        center, qmt_time = timing['center'], timing['qmt']
        assert center['queue_ms'] >= 0 and center['roundtrip_ms'] >= 0
        assert qmt_time['receive_queue_ms'] >= 0
        native = qmt_time['native_calls'][0]
        stamps = [timing['sdk']['started_at'], center['received_at'], center['dispatch_at'],
                  center['forward_at'], qmt_time['received_at'], qmt_time['dequeued_at'],
                  qmt_time['dispatch_at'], native['started_at'], native['finished_at'],
                  qmt_time['finished_at'], qmt_time['encoded_at'], center['response_received_at'],
                  center['reply_at'], timing['rpc']['received_at'], timing['sdk']['finished_at']]
        assert stamps == sorted(stamps)
        client1.request('xttrader.unsubscribe', {'account_id': 'TEST'})
        qmt.push('event', pack_event('trader:on_stock_trade', {'trade_id': 'fixture'}, channel), channel)
        eventually(lambda: len(events2) == 2)
        assert len(events1) == 1
    finally:
        stop.set()
        for item in (sub1, sub2, raw_tx, client1, client2, qmt, hub):
            if item:
                item.close()
        hub_thread.join(timeout=2)


@pytest.mark.skipif(os.name != 'nt', reason='Windows center singleton')
def test_duplicate_center_rejected_and_guard_released(broker):
    from cfquant.bridge_center import _CenterGuard
    first, second = _CenterGuard(), _CenterGuard()
    try:
        first.acquire()
        with pytest.raises(RuntimeError, match='another bridge center'):
            second.acquire()
        first.close()
        second.acquire()
    finally:
        first.close()
        second.close()
