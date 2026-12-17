import threading
from types import SimpleNamespace

import pytest

from cfquant import bridge_center, runtime_services as web


def test_probe_retry_and_download_isolation(monkeypatch):
    monitor = web.ChannelStatusMonitor()
    monitor._observe_channel(('default', 'socket', 'normal'), True)
    monkeypatch.setattr(web.PIPE_HUB, 'status', lambda: {})
    calls = []

    def request(*args, **kwargs):
        calls.append(kwargs)
        raise web.CfquantTimeout('timeout')

    monkeypatch.setattr(web.CLIENTS, 'request', request)
    for expected in (True, True, False):
        row = web.probe_bridge_channel_status('default', 'normal', 'normal', mode='socket')
        monitor._confirm_socket_status('default', {'normal': row})
        assert row['online'] is expected
    assert len(calls) == 3 and not any(call['mark_offline_on_timeout'] for call in calls)
    monitor._confirm_socket_status('default', {'normal': {'online': True}})
    assert not monitor._socket_timeouts
    clients = web.GlobalTxClient()
    monkeypatch.setattr(clients, '_get_client', lambda mode: SimpleNamespace(request=request))
    with pytest.raises(web.CfquantTimeout):
        clients.request('default', 'normal', 'xtdata.download_history_data', mode='socket', mark_offline_on_timeout=True)
    assert len(calls) == 4 and not clients._cooldown_until


@pytest.mark.parametrize('nested', [True, False])
def test_socket_progress_is_scoped_monotonic_and_expires(monkeypatch, nested):
    center = object.__new__(bridge_center.BridgeCenter)
    center.lock = threading.RLock()
    center.download_activity = {}
    sent = []
    center.publish = lambda *args: sent.append(args)
    clock = [100.0]
    for module in (web, bridge_center):
        monkeypatch.setattr(module, 'time', SimpleNamespace(monotonic=lambda: clock[0]))
    monitor = web.ChannelStatusMonitor()
    for name in ('normal', 'trade'):
        monitor._observe_channel(('default', 'socket', name), True)

    def status():
        progress = {key: dict(bridge_id=value[3], at=value[2]) for key, value in center.download_activity.items()}
        data = dict(center=dict(connected=True, socket_download_progress=progress))
        return dict(running=True, status=data) if nested else dict(running=True, **data)

    monkeypatch.setattr(web.PIPE_HUB, 'status', status)

    def event(stage, finished):
        center._forward_socket_event('client', 'normal', dict(meta=dict(download=True, bridge_id='default',
            job_id='test', stage=stage), data=dict(finished=finished, total=10)))

    def probe():
        snapshot = {name: dict(channel=name, online=False, probe_timeout=True) for name in ('normal', 'trade')}
        monitor._confirm_socket_status('default', snapshot)
        return snapshot

    event('submitted', 1)
    assert not center.download_activity
    event('progress', 1)
    clock[0] += 20
    event('progress', 1)
    assert probe()['normal']['download_progress_age_seconds'] == 20
    clock[0] += 10
    assert probe()['normal']['consecutive_probe_timeouts'] == 1
    event('batch_done', 2)
    snapshot = probe()
    assert snapshot['normal']['probe_state'] == 'download_active'
    assert not snapshot['trade']['online']
    disconnected = {'normal': dict(channel='normal', online=False)}
    monitor._confirm_socket_status('default', disconnected)
    assert not disconnected['normal']['online']
    event('request_done', 2)
    assert not center.download_activity and len(sent) == 5


def test_tcp_probes_bypass_blocked_daily_download(monkeypatch):
    from cfquant.protocol import loads_message, pack_request
    from cfquant.tcp_server import TcpServer
    from cfquant.tcp_transport import SocketTransport
    from cfquant.tx_trade_bridge import TxTradeBridge

    entered, release = threading.Event(), threading.Event()

    def download(*args):
        entered.set()
        assert release.wait(10)
        return True

    server = TcpServer('127.0.0.1', 0, 'probe-test')
    server.start()
    client = SocketTransport(port=server.port, token='probe-test')
    bridge = TxTradeBridge(object(), port=server.port, token='probe-test', show=False,
                           globals_dict={'download_history_data': download})
    monkeypatch.setattr(bridge, '_publish_runtime_report', lambda *args: None)
    monkeypatch.setattr(bridge, '_log', lambda *args: None)
    worker = threading.Thread(target=bridge.poll, kwargs={'timeout': 2, 'max_messages': 1}, daemon=True)

    def send(action):
        raw = pack_request(action, {'period': '1d', 'stock_code': '600000.SH'}, client_id='reply', request_id=action)
        assert client.push('request', raw, bridge.request_channel)['code'] == 0

    try:
        client.start_txg('reply')
        bridge.start()
        worker.start()
        send('xtdata.download_history_data')
        assert entered.wait(2)
        for action in ('cfquant.status', 'cfquant.ping') * 3:
            send(action)
            reply = loads_message(client.Q.get(timeout=1))
            assert reply['id'] == action and reply['ok'] and worker.is_alive()
        release.set()
        assert loads_message(client.Q.get(timeout=2))['id'] == 'xtdata.download_history_data'
    finally:
        release.set()
        if worker.ident is not None:
            worker.join(2)
        bridge.close()
        client.close()
        server.close()
