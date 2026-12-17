import os
import threading

from cfquant.channel_load import ChannelLoad, load_report, request_group
from cfquant.pipe_hub import CfquantPipeHub
from cfquant.protocol import loads_message, pack_request


def test_concurrent_rpc_window_and_privacy():
    clock = [10.5]
    metric = ChannelLoad(lambda: clock[0])
    def run():
        for action in ['xtdata.get_full_tick', 'xtdata.get_full_tick', 'xttrader.query_stock_orders',
                       'xttrader.order_stock', 'xttrader.cancel_order_stock', 'cfquant.ping']:
            msg = loads_message(pack_request(action, {'password': 'do-not-record'}, client_id='sdk'))
            metric.record(msg, action, request_group(action))
    workers = [threading.Thread(target=run) for _ in range(8)]
    for t in workers:
        t.start()
    for t in workers:
        t.join()
    assert not metric.snapshot()['counts']
    clock[0] += 1
    result = metric.snapshot()
    assert result['counts'] == {'market': 16, 'account': 8, 'trade': 16, 'other': 8}
    assert result['top'] == [dict(client='sdk', pid=os.getpid(), count=48,
                                  action='xtdata.get_full_tick', action_count=16)]
    assert 'do-not-record' not in str(result)
    clock[0] += 5
    assert not metric.snapshot()['top']


def test_rank_bounded_and_old_clients_supported():
    clock = [1]
    metric = ChannelLoad(lambda: clock[0])
    for i in range(600):
        metric.record(dict(client_id=str(i)), 'xtdata.get_full_tick', 'market')
    clock[0] += 1
    result = metric.snapshot()
    assert result['counts'] == {'market': 600}
    assert result['omitted'] == 600 - metric.max_keys
    assert len(result['top']) == 10 and result['top'][0]['pid'] is None


def test_load_report_rejects_old_parent_and_tracks_pressure():
    state = dict(pid=23, running=True, sampled_at=10, center=dict(
        connected=True, channel_load=ChannelLoad().snapshot(),
        requests={'oldest_age_ms': 25}, trade_requests={'oldest_age_ms': 8},
        tcp=dict(clients=4, max_peer_buffered_bytes=90, max_bytes=100)),
        send_queues=[dict(buffered_frames=9, max_frames=10, oldest_age_ms=3)])
    assert not load_report(state, 22)['available']
    result = load_report(state, 23, now=11)
    assert result['available'] and not result['stale']
    assert result['max_wait_ms'] == 25 and result['send_wait_ms'] == 3
    assert result['pipe_pressure'] == result['tcp_pressure'] == .9
    assert load_report(state, 23, now=22)['stale']


def test_reconnection_counter_counts_pairs_not_hellos_or_heartbeats(monkeypatch, tmp_path):
    monkeypatch.setenv('CFQUANT_PIPE_HUB_STATUS_FILE', str(tmp_path / 'hub.json'))
    hub = CfquantPipeHub(show=False)
    monkeypatch.setattr(hub, '_write_status', lambda: None)
    class Conn:
        def close(self):
            pass
    def connect():
        rx, tx = Conn(), Conn()
        for role, conn in [('qmt_rx', rx), ('qmt_tx', tx), ('qmt_tx', tx)]:
            hub._handle_hello(conn, dict(role=role, channels=['test.trade.request'],
                                         instance_id='test', process_id=123), role)
        hub._handle_qmt_heartbeat(tx, dict(type='heartbeat'))
        return tx
    try:
        tx = connect()
        row = hub.status()['channel_activity'][0]
        assert row['reconnects'] == 0 and row['last_heartbeat'] and row['status'] == 'ready'
        hub._drop_conn(tx)
        assert hub.status()['channel_activity'][0]['status'] != 'ready'
        connect()
        assert hub.status()['channel_activity'][0]['reconnects'] == 1
    finally:
        hub.close()
