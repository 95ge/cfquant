"""Saved configuration migration and rejection of retired runtime interfaces."""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from cfquant.transport_config import migrate_transport_config, load_transport_config, TransportConfigMigrationError


def old_configuration():
    return {
        'account_configs': {
            'a': {'account_id': '00123', 'mode': 'lttx', 'enabled': False,
                  'qmt_auto_login': {'enabled': False}, 'notification_webhook': {'token': 'LTtx'}},
            'b': {'account_id': '00456', 'mode': 'lite_advanced', 'qmt_trade_dir': 'separate-trade'},
        },
        'default_account_key': 'a', 'data_provider_account_key': 'b',
        'socket_token': 'custom-token', 'api_key': 'unchanged-api-key',
        'launch': {'env': {'CFQUANT_LTTX_PORT': '2200', 'CFQUANT_LTTX_TOKEN': 'custom-token'},
                   'resources': {'lttx_port': 2200, 'pipe': 'isolated-pipe'}},
    }


def test_migration_preserves_accounts_preferences_and_custom_tokens():
    original = old_configuration()
    updated = migrate_transport_config(original)
    assert original['account_configs']['a']['mode'] == 'lttx'
    assert updated['account_configs']['a']['mode'] == 'socket'
    expected = dict(original['account_configs']['a'], mode='socket')
    assert updated['account_configs']['a'] == expected
    assert updated['account_configs']['b'] == original['account_configs']['b']
    assert updated['socket_token'] == original['socket_token']
    assert updated['api_key'] == original['api_key']
    assert updated['launch']['env'] == {'CFQUANT_SOCKET_PORT': '2200', 'CFQUANT_SOCKET_TOKEN': 'custom-token'}
    assert updated['launch']['resources'] == {'socket_port': 2200, 'pipe': 'isolated-pipe'}
    assert migrate_transport_config(updated) is updated


def test_current_fields_win_over_retired_fields_and_only_default_token_changes():
    updated = migrate_transport_config({'lttx_port': 2000, 'socket_port': 3000,
                                       'socket_token': 'LTtx', 'token': 'opaque-custom-value'})
    assert updated == {'socket_port': 3000, 'socket_token': 'cfquant', 'token': 'opaque-custom-value'}


def test_json_migration_backs_up_exact_bytes_and_does_not_rewrite_twice(tmp_path):
    path = tmp_path / '配置.json'
    original = ('\ufeff' + json.dumps(old_configuration(), ensure_ascii=False)).encode('utf-8')
    path.write_bytes(original)
    updated = load_transport_config(path)
    assert json.loads(path.read_text(encoding='utf-8')) == updated
    assert Path(str(path) + '.before-socket-config.bak').read_bytes() == original
    stamp = path.stat().st_mtime_ns
    assert load_transport_config(path) == updated
    assert path.stat().st_mtime_ns == stamp


def test_failed_migration_keeps_original_configuration(tmp_path, monkeypatch):
    path = tmp_path / 'settings.json'
    original = json.dumps(old_configuration()).encode('utf-8')
    path.write_bytes(original)
    def denied(*args):
        raise PermissionError('configuration is locked')
    monkeypatch.setattr(os, 'replace', denied)
    with pytest.raises(TransportConfigMigrationError, match='configuration is locked'):
        load_transport_config(path)
    assert path.read_bytes() == original
    assert Path(str(path) + '.before-socket-config.bak').read_bytes() == original
    assert not list(tmp_path.glob('.socket-config-*.tmp'))


def test_center_routes_read_and_persist_old_binding_as_socket(tmp_path):
    from cfquant.bridge_center import CenterRoutes
    path = tmp_path / 'settings.json'
    path.write_text(json.dumps({'account_configs': {
        'paper': {'account_id': '00123', 'account_type': 'STOCK', 'bridge_id': 'one', 'mode': 'lttx'},
    }}), encoding='utf-8')
    routes = CenterRoutes(path)
    result = routes.resolve('xttrader.query_stock_asset', {'account_id': '00123'})
    assert (result['mode'], result['account_id'], result['request_channel']) == ('socket', '00123', 'cfquant.one.trade.request')
    assert json.loads(path.read_text())['account_configs']['paper']['mode'] == 'socket'


def test_web_sqlite_mode_is_migrated_with_backup(tmp_path):
    from cfquant.runtime_services import WebRuntimeConfig
    path, database = tmp_path / 'settings.json', tmp_path / 'settings.db'
    path.write_text(json.dumps(old_configuration()), encoding='utf-8')
    with sqlite3.connect(database) as conn:
        conn.execute('create table settings (key text primary key, value text, updated_at real)')
        conn.execute('insert into settings values (?, ?, ?)', ('transport_mode', 'lttx', 0))
    config = WebRuntimeConfig(path, database)
    assert config.transport_mode() == 'socket'
    assert config.account_configs()['a']['mode'] == 'socket'
    assert config.account_configs()['a']['enabled'] is False
    with sqlite3.connect(database) as conn:
        assert conn.execute("select value from settings where key='transport_mode'").fetchone()[0] == 'socket'
    with sqlite3.connect(str(database) + '.before-socket-config.bak') as conn:
        assert conn.execute("select value from settings where key='transport_mode'").fetchone()[0] == 'lttx'


def test_saved_qmt_deployment_migrates_mode_and_preserves_retirement_identity(tmp_path):
    from cfquant.qmt_strategy_deploy import QmtStrategyManager
    path = tmp_path / 'deployments.json'
    job = {'mode': 'lttx', 'enabled': False, 'roles': [
        {'name': 'CFQ_TEST_LTTX', 'identity': {'socket_token': 'custom-token', 'mode': 'lttx'}}]}
    original = json.dumps({'version': 1, 'jobs': {'test': job}, 'errors': {}}).encode('utf-8')
    path.write_bytes(original)
    manager = QmtStrategyManager(path, tmp_path)
    migrated = manager.jobs['test']
    assert migrated['mode'] == migrated['roles'][0]['identity']['mode'] == 'socket'
    assert migrated['enabled'] is False
    # Existing QMT slots must retain their identity so replacement can retire them.
    assert migrated['roles'][0]['name'] == 'CFQ_TEST_LTTX'
    assert migrated['roles'][0]['identity']['socket_token'] == 'custom-token'
    assert Path(str(path) + '.before-socket-config.bak').read_bytes() == original


@pytest.mark.parametrize('mode', ['lttx', 'web', 'web_lttx', 'lttx_web', 'web-lttx', 'lttx-web', 'typo'])
def test_sdk_rejects_retired_and_unknown_transports_before_connecting(mode):
    from cfquant.client import create_rpc_client
    with pytest.raises(ValueError, match='unknown transport'):
        create_rpc_client(transport=mode)


def test_removed_runtime_arguments_are_not_aliases(tmp_path):
    from cfquant.management import RuntimeManager
    from cfquant.cli import _serve_parser
    from cfquant.runtime_services import normalize_transport_mode
    with pytest.raises(TypeError):
        RuntimeManager(tmp_path, lttx_port=2049)
    with pytest.raises(SystemExit):
        _serve_parser('cfquant').parse_args(['--lttx-port', '2049'])
    with pytest.raises(ValueError, match='unknown transport mode'):
        normalize_transport_mode('lttx')


def test_only_current_socket_environment_changes_defaults():
    root = Path(__file__).resolve().parents[2]
    env = {k: v for k, v in os.environ.items() if not k.startswith('CFQUANT_')}
    env.update(CFQUANT_LTTX_PORT='9', CFQUANT_LTTX_TOKEN='retired', PYTHONIOENCODING='utf-8')
    code = 'from cfquant.config import get_config; c=get_config(); print(c["port"], c["token"])'
    result = subprocess.run([sys.executable, '-c', code], cwd=root, env=env, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == '2049 cfquant'
    env.update(CFQUANT_SOCKET_PORT='2400', CFQUANT_SOCKET_TOKEN='custom')
    result = subprocess.run([sys.executable, '-c', code], cwd=root, env=env, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == '2400 custom'


def test_empty_socket_environment_preserves_defaults_and_explicit_config():
    root = Path(__file__).resolve().parents[2]
    env = {k: v for k, v in os.environ.items() if not k.startswith('CFQUANT_')}
    env.update(CFQUANT_SOCKET_HOST='', CFQUANT_SOCKET_PORT='', CFQUANT_SOCKET_TOKEN='',
               CFQUANT_PIPE_NAME='', PYTHONIOENCODING='utf-8')
    code = '''from cfquant.config import get_config, configure
from cfquant.center_services import configure_center_transport
assert (get_config()['host'], get_config()['port'], get_config()['token']) == ('127.0.0.1', 2049, 'cfquant')
configure(host='custom-host', port=23456, token='custom-token', pipe_name='custom-pipe')
configure_center_transport()
assert (get_config()['host'], get_config()['port'], get_config()['token'], get_config()['pipe_name']) == ('custom-host', 23456, 'custom-token', 'custom-pipe')
'''
    result = subprocess.run([sys.executable, '-c', code], cwd=root, env=env, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr


def test_default_authentication_sends_payload_and_rejects_retired_token():
    from cfquant.tcp_server import TcpServer
    from cfquant.tcp_transport import SocketTransport
    server = TcpServer('127.0.0.1', 0, 'cfquant').start()
    subscriber = SocketTransport('127.0.0.1', server.port)
    publisher = SocketTransport('127.0.0.1', server.port)
    retired = SocketTransport('127.0.0.1', server.port, 'LTtx')
    try:
        subscriber.start_txg('migration-check')
        publisher.push('event', {'account': 'TEST', 'value': 123}, 'migration-check')
        assert subscriber.Q.get(timeout=3) == {'account': 'TEST', 'value': 123}
        with pytest.raises(PermissionError):
            retired.start_tx()
    finally:
        retired.close()
        publisher.close()
        subscriber.close()
        server.close()
