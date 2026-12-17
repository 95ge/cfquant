"""TCP通信与订阅隔离的自动化回归测试。"""

import queue
import socket
import threading
import time

import pytest

from cfquant.tcp_server import TcpServer
from cfquant.tcp_transport import SocketTransport
from cfquant.tcp_wire import FrameReader, frame


@pytest.fixture
def endpoint():
    server = TcpServer('127.0.0.1', 0, 'test-secret').start()
    clients = []
    def connect(**kwargs):
        client = SocketTransport('127.0.0.1', server.port, 'test-secret', **kwargs)
        clients.append(client)
        return client
    yield server, connect
    for client in clients:
        client.close()
    server.close()


def eventually(check, seconds=3):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if check():
            return
        time.sleep(.01)
    assert check()


def test_direct_topics_order_and_metadata(endpoint):
    server, connect = endpoint
    a, b, other, publisher = (connect() for _ in range(4))
    a.start_txg('quotes')
    b.start_txg('quotes')
    other.start_txg('orders')
    assert server.subscriber_count('quotes') == 2
    publisher.put('discovery', {'a': 123, 'unicode': '\u884c\u60c5'})
    assert publisher.get('discovery') == {'a': 123, 'unicode': '\u884c\u60c5'}
    for i in range(1000):
        assert publisher.push('tick', str(i), 'quotes')['code'] == 0
    publisher.push('order', b'filled', 'orders')
    assert other.Q.get(timeout=3) == b'filled'
    for sub in (a, b):
        assert [sub.Q.get(timeout=5) for _ in range(1000)] == [str(i) for i in range(1000)]
    a.close()
    eventually(lambda: server.subscriber_count('quotes') == 1)
    b.close()
    eventually(lambda: server.subscriber_count('quotes') == 0)


def test_account_burst_survives_paused_server_and_sdk_consumer(endpoint):
    server, connect = endpoint
    sub = connect()
    sub.start_txg('account-events')
    payloads = [str(i) for i in range(32768)]
    done, errors = threading.Event(), []
    def burst():
        # One loop turn: the peer writer cannot drain until all callbacks arrive.
        try:
            for payload in payloads:
                server.publish('event', payload, 'account-events')
        except Exception as error:
            errors.append(error)
        finally:
            done.set()
    server.loop.call_soon_threadsafe(burst)
    assert done.wait(3) and not errors
    # Delay SDK consumption too, exercising the receive budget independently.
    eventually(lambda: sub.Q.qsize() == len(payloads), seconds=5)
    assert sub.run_on and server.failures == 0
    assert [sub.Q.get_nowait() for _ in payloads] == payloads


def test_socket_frame_budget_is_configurable_and_counts_inflight(monkeypatch):
    import asyncio
    from cfquant.tcp_server import _Peer
    from cfquant.tcp_transport import ReceiveQueue
    from cfquant.market_channel import MemoryChannelQueue
    monkeypatch.setenv('CFQUANT_SOCKET_MAX_FRAMES', '2')
    server = TcpServer('127.0.0.1', 0, 'test-secret')
    client = SocketTransport()
    assert client.max_frames == client.Q.maxsize == MemoryChannelQueue().maxsize == 2
    client.close()
    explicit = SocketTransport(max_frames=5)
    assert explicit.max_frames == explicit.Q.maxsize == 5
    explicit.close()
    receive = ReceiveQueue()
    receive.put_nowait('a')
    receive.put_nowait('b')
    with pytest.raises(queue.Full):
        receive.put_nowait('c')

    async def check():
        entered, release = asyncio.Event(), asyncio.Event()
        class Writer:
            closed = False
            def write(self, data):
                entered.set()
            async def drain(self):
                await release.wait()
            def close(self):
                self.closed = True
        writer = Writer()
        peer = _Peer(server, None, writer)
        assert peer.offer(b'a')
        peer.sender = asyncio.create_task(peer.send())
        await asyncio.wait_for(entered.wait(), 2)
        assert peer.offer(b'b')
        assert not peer.offer(b'c')
        await peer.sender
        assert writer.closed
        assert 'buffered_frames=2 max_frames=2' in server.last_error
    asyncio.run(check())


@pytest.mark.parametrize('value', ['0', '-1', 'invalid', '1.5', ''])
def test_socket_rejects_invalid_frame_limit(value, monkeypatch):
    monkeypatch.setenv('CFQUANT_SOCKET_MAX_FRAMES', value)
    with pytest.raises(ValueError, match='CFQUANT_SOCKET_MAX_FRAMES must be a positive integer'):
        SocketTransport()
    with pytest.raises(ValueError, match='CFQUANT_SOCKET_MAX_FRAMES must be a positive integer'):
        TcpServer('127.0.0.1', 0, 'test-secret')


def test_large_binary_and_unicode_frames(endpoint):
    server, connect = endpoint
    subscriber, publisher = connect(), connect()
    subscriber.start_txg('large')
    values = [b'', '\u4e2d\u6587\U0001f680' * 100000, bytes(range(256)) * 20000,
              {'nested': [1, True, None, {'a': 'b'}]}]
    for value in values:
        assert publisher.push('data', value, 'large')['code'] == 0
        assert subscriber.Q.get(timeout=5) == value


def test_fragmented_coalesced_frames_and_bad_auth(endpoint):
    server, connect = endpoint
    subscriber = connect()
    subscriber.start_txg('raw')
    with socket.create_connection(('127.0.0.1', server.port)) as sock:
        reader = FrameReader(sock)
        hello = frame({'op': 'hello', 'token': 'test-secret'})
        for byte in hello:
            sock.sendall(bytes([byte]))
        assert reader.read()[0]['op'] == 'ready'
        sock.sendall(b''.join(frame(dict(op='publish', channel='raw', encoding='text'), str(i).encode())
                              for i in range(20)))
        assert [subscriber.Q.get(timeout=3) for _ in range(20)] == [str(i) for i in range(20)]
    bad = SocketTransport('127.0.0.1', server.port, 'wrong')
    try:
        with pytest.raises(PermissionError):
            bad.start_tx()
    finally:
        bad.close()


def test_demand_revision_and_expiration(endpoint):
    server, connect = endpoint
    source = connect()
    source.register_quote_source('b1', 'normal')
    assert not source.quote_demand_active()
    server.demand('b1', dict(epoch='e1', revision=2, enabled=True, ttl=.2))
    eventually(source.quote_demand_active)
    server.demand('b1', dict(epoch='e1', revision=1, enabled=False, ttl=5))
    assert source.quote_demand_active()
    eventually(lambda: not source.quote_demand_active())
    server.demand('b1', dict(epoch='e2', revision=1, enabled=True, ttl=2))
    eventually(source.quote_demand_active)
    server.demand('b2', dict(epoch='e2', revision=2, enabled=True, ttl=2))
    eventually(lambda: not source.quote_demand_active())


def test_slow_subscriber_fails_without_blocking_other_topics(endpoint):
    server, connect = endpoint
    slow, fast, publisher = connect(max_bytes=10000), connect(), connect()
    slow.start_txg('all_gp_hq')
    fast.start_txg('orders')
    for _ in range(20):
        publisher.push('quote', 'x' * 2000, 'all_gp_hq')
    eventually(lambda: not slow.run_on)
    publisher.push('order', 'ok', 'orders')
    assert fast.Q.get(timeout=2) == 'ok'
    assert fast.run_on
    assert 'backlog' in slow.last_error


def test_disconnect_wakes_rpc_without_replaying(endpoint):
    from cfquant.client import SocketRpcClient
    server, _ = endpoint
    client = SocketRpcClient(host='127.0.0.1', port=server.port, token='test-secret', timeout=20)
    errors = []
    def request():
        try:
            client.request('xttrader.order_stock')
        except Exception as error:
            errors.append(error)
    worker = threading.Thread(target=request)
    worker.start()
    eventually(lambda: bool(client._pending))
    server.close()
    worker.join(3)
    client.close()
    assert not worker.is_alive()
    assert errors


def test_close_interrupts_authentication_wait():
    listener = socket.socket()
    listener.bind(('127.0.0.1', 0))
    listener.listen()
    client = SocketTransport('127.0.0.1', listener.getsockname()[1], 'test')
    errors = []
    def connect():
        try:
            client.start_tx()
        except Exception as error:
            errors.append(error)
    worker = threading.Thread(target=connect)
    worker.start()
    peer, _ = listener.accept()
    try:
        eventually(lambda: bool(client._connecting))
        client.close()
        worker.join(1)
        assert not worker.is_alive()
        assert errors
    finally:
        peer.close()
        listener.close()
        client.close()


def test_algorithm_lease_is_a_real_external_quote_consumer(endpoint, tmp_path):
    from cfquant.algo import AlgoEngine, AlgoStore
    from cfquant.shared_quotes import SharedQuoteFeed
    from cfquant.market_channel import ChannelSubscription
    from cfquant.tests.test_116_算法交易调度与恢复 import Broker, ACCOUNT, CODE
    server, connect = endpoint
    source = connect()
    source.register_quote_source('default', 'normal')
    revision = [0]
    def reconcile():
        revision[0] += 1
        server.demand('default', dict(epoch='algorithm-test', revision=revision[0], ttl=5,
                                     enabled=server.subscriber_count('all_gp_hq') > 0))
    server.on_demand = reconcile
    def subscribe(codes, callback, generation):
        return ChannelSubscription(callback, codes,
            config=dict(host='127.0.0.1', port=server.port, token='test-secret')).start()
    feed = SharedQuoteFeed(subscribe, lambda sub: sub.close(), idle_seconds=0)
    broker = Broker()
    now = 1793691000.0
    engine = AlgoEngine(feed, broker, AlgoStore(str(tmp_path / 'tasks.db')), clock=lambda: now)
    try:
        assert not source.quote_demand_active()
        task = engine.submit(dict(account=ACCOUNT, stock_code=CODE, order_type=23, order_volume=1000,
                                  limit_price=10.05, algo='TWAP', duration_seconds=100, interval_seconds=10))
        engine.step(task)
        eventually(source.quote_demand_active)
        assert server.subscriber_count('all_gp_hq') == 1
        assert broker.sent == []  # No quote, so even the fake broker has no order.
    finally:
        engine.close()
        feed.close()
    eventually(lambda: server.subscriber_count('all_gp_hq') == 0)
    eventually(lambda: not source.quote_demand_active())


def test_bulk_query_retains_callbacks_and_isolates_reply_connection(endpoint):
    from cfquant.center_client import CenterRpcClient
    from cfquant.protocol import loads_message, pack_event, pack_response
    server, _ = endpoint
    callbacks, lanes = [], []
    def respond(meta, body):
        msg = loads_message(body)
        if not msg or msg.get('type') != 'request':
            return False
        lanes.append(msg['client_id'])
        if msg['action'] == 'xtdata.download_history_data2':
            server.publish('event', pack_event('download:progress', {'done': 1}), msg['reply_channel'])
        server.publish('response', pack_response(msg['id'], result=True), msg['reply_channel'])
        return True
    server.on_message = respond
    client = CenterRpcClient(host='127.0.0.1', port=server.port, token='test-secret')
    client.add_callback('download:progress', callbacks.append)
    try:
        assert client.request('xtdata.download_history_data2') is True
        eventually(lambda: callbacks == [{'done': 1}])
        assert client.request('xtdata.get_full_tick') is True
        assert client.request('xttrader.query_stock_asset') is True
        assert len(set(lanes)) == 3
    finally:
        client.close()


@pytest.mark.parametrize('transport', ['auto', 'center', 'tcp', 'socket'])
def test_sdk_connects_with_all_legacy_transport_imports_blocked(transport):
    """A fresh SDK process must work even if no LTtx/tx module can be imported."""
    import subprocess
    import sys
    code = '''
import importlib.abc
import sys
blocked = []
class NoLegacyTransport(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname in ('tx', 'cfquant.tx') or fullname.split('.')[0] == 'LTtx':
            blocked.append(fullname)
            raise AssertionError('legacy transport import: ' + fullname)
sys.meta_path.insert(0, NoLegacyTransport())
from cfquant import configure, xtdata
from cfquant import client
from cfquant.protocol import loads_message, pack_response
from cfquant.tcp_server import TcpServer
from cfquant.tcp_transport import SocketTransport
assert not hasattr(client, 'LTtxRpcClient')
assert not hasattr(client, 'WebLttxRpcClient')
def respond(meta, body):
    message = loads_message(body)
    assert message['action'] == 'xtdata.get_full_tick'
    server.publish('response', pack_response(message['id'], result={'000001.SZ': {'lastPrice': 12.5}}),
                   message['reply_channel'])
    return True
server = TcpServer('127.0.0.1', 0, 'isolated-sdk', on_message=respond).start()
try:
    configure(host='127.0.0.1', port=server.port, token='isolated-sdk', transport=sys.argv[1])
    assert xtdata.get_full_tick(['000001.SZ']) == {'000001.SZ': {'lastPrice': 12.5}}
    query = client.get_client()._query_clients['query']
    assert isinstance(query._tx, SocketTransport)
    assert not blocked
finally:
    client.close_client()
    server.close()
print('SDK direct TCP verified without legacy modules')
'''
    result = subprocess.run([sys.executable, '-c', code, transport], capture_output=True, text=True,
                            timeout=20, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'SDK direct TCP verified without legacy modules' in result.stdout
