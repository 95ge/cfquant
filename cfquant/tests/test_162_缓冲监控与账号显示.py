"""Buffer budgets and display-only edits use isolated runtime files."""
import copy
import pytest

from cfquant.tests.test_067_QMT策略网页配置接口 import web_config
from cfquant.buffer_settings import load_settings, save_settings, system_performance, DEFAULTS
from cfquant.trading_monitor import TradingMonitor


def test_budgets_validate_persist_and_survive_failed_save(tmp_path, monkeypatch):
    monkeypatch.setenv('CFQUANT_RUNTIME_DIR', str(tmp_path))
    monkeypatch.delenv('CFQUANT_SOCKET_MAX_FRAMES', raising=False)
    monkeypatch.delenv('CFQUANT_PIPE_SEND_MAX_FRAMES', raising=False)
    monkeypatch.delenv('CFQUANT_PIPE_SEND_MAX_BYTES', raising=False)
    assert load_settings() == DEFAULTS
    expected = dict(DEFAULTS, tcp_frames=256, pipe_mib=64)
    save_settings(expected)
    monkeypatch.setenv('CFQUANT_SOCKET_MAX_FRAMES', '999')
    assert load_settings() == expected
    for value in [0, -1, 1048577, True, 1.5, 'invalid']:
        with pytest.raises(ValueError):
            save_settings(dict(expected, tcp_frames=value))
    assert load_settings() == expected


def test_system_buffers_capacity_and_history_outside_account_scope(tmp_path):
    perf = system_performance({'status': {'center': {'tcp': {
        'max_frames': 10, 'max_bytes': 100, 'ingress_bytes': 90,
        'max_peer_buffered_bytes': 100, 'max_peer_buffered_frames': 5, 'failures': 2},
        'requests': {'queued_requests': 8, 'max_pending': 10, 'rejected_requests': 3}},
        'send_queues': [{'buffered_bytes': 40, 'max_bytes': 50, 'buffered_frames': 2, 'max_frames': 8}]}},
        {'queue_size': 1, 'queue_capacity': 20000, 'dropped': 0})
    assert perf['buffers']['tcp_ingress']['state'] == 'warning'
    assert perf['buffers']['tcp_send']['state'] == 'full'
    assert perf['buffers']['requests']['rejected'] == 3
    monitor = TradingMonitor(tmp_path / 'monitor.sqlite3')
    monitor.start()
    try:
        monitor._scope = (frozenset(), frozenset())
        monitor.record_system_snapshot(perf)
        assert monitor.flush()
        result = monitor.query_runtime(bridge_id='__system__', mode='system', minutes=1440)
        assert result['samples'][0]['normal']['buffers'] == perf['buffers']
        assert monitor.query()['nodes'][0]['collecting'] is True
    finally:
        monitor.close()


def test_display_save_only_changes_display_fields_and_rolls_back(web_config, tmp_path, monkeypatch):
    web, config = web_config
    row = config.save_account_config('paper', bridge_id='one', qmt_dir=str(tmp_path / 'QMT'),
        display_name='原名称', qmt_auto_login={'enabled': False})
    before = copy.deepcopy(config.account_configs())
    key = row['account_key']
    for function in ['qmt_process_preflight', 'auto_deploy_qmt_core_for_account', 'write_qmt_bridge_identity', 'ensure_account_runtime']:
        monkeypatch.setattr(web, function, lambda *a, **kw: pytest.fail('display edit touched QMT'))
    config.save_account_display(key, '新的显示名称')
    after = config.account_configs()[key]
    for field, value in before[key].items():
        if field not in ('display_name', 'updated_at'):
            assert after[field] == value
    assert after['display_name'] == '新的显示名称'
    assert config.account_pairs()[key]['display_name'] == '新的显示名称'
    loaded = web.WebRuntimeConfig(config.path, config.settings_db_path)
    assert loaded.account_configs()[key]['display_name'] == '新的显示名称'
    monkeypatch.setattr(config, '_save_locked', lambda: (_ for _ in ()).throw(OSError('disk full')))
    with pytest.raises(OSError):
        config.save_account_display(key, 'failed')
    assert config.account_configs()[key]['display_name'] == '新的显示名称'
    assert config.account_pairs()[key]['display_name'] == '新的显示名称'


def test_http_display_and_buffer_validation(web_config, tmp_path, monkeypatch):
    from urllib.parse import urlparse
    web, config = web_config
    row = config.save_account_config('paper', bridge_id='one', qmt_dir=str(tmp_path / 'QMT'),
                                     qmt_auto_login={'enabled': False})
    monkeypatch.setattr(web, 'refresh_monitor_accounts', lambda *args: None)
    monkeypatch.setattr(web, 'pipe_hub_info', lambda: {})
    handler = object.__new__(web.CfquantWebHandler)
    written = []
    handler._request_allowed = lambda: True
    handler._authorized = lambda parsed: False
    handler._write_json = lambda payload, status=200: written.append((status, payload))
    handler.path = '/api/account-config/display'
    body = {'account_key':row['account_key'], 'display_name':'网页显示名'}
    handler._read_json_body = lambda: body
    handler.do_POST()
    assert written[-1][0] == 401
    handler._authorized = lambda parsed: True
    handler.do_POST()
    assert written[-1][0] == 200, written[-1]
    assert written[-1][1]['data']['account']['display_name'] == '网页显示名'
    body['qmt_dir'] = 'unexpected'
    handler.do_POST()
    assert written[-1][0] == 400
    handler.path = '/api/monitor/buffers'
    body = dict(DEFAULTS, tcp_mib=256)
    handler.do_POST()
    assert written[-1][0] == 200
    assert written[-1][1]['data']['restart_required'] is True
    body['tcp_mib'] = 0
    handler.do_POST()
    assert written[-1][0] == 400
    handler._handle_api_get(urlparse('/api/monitor/buffers'))
    assert written[-1][1]['data']['configured']['tcp_mib'] == 256
