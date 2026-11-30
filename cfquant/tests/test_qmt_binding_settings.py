"""Binding settings round-trip, isolation and deployment payload regressions."""
import ast
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from cfquant import runtime_services as web
from cfquant.qmt_binding_settings import normalize_qmt_runtime_settings, qmt_runtime_identity
from cfquant.pipe_bridge import PipeNormalQmtBridge
from cfquant.diagnostic_context import versioned_message
from cfquant.tests.test_lite_deployment_paths import web_deployment, assert_lite_package, package_source
from cfquant.tests.test_qmt_strategy_deploy import deployment


@pytest.fixture
def config(tmp_path):
    return web.WebRuntimeConfig(str(tmp_path / 'settings.json'), str(tmp_path / 'settings.db'))


def save(config, account='TEST', **changes):
    args = dict(account_id=account, qmt_strategy={'enabled': False}, qmt_auto_login={'enabled': False})
    args.update(changes)
    return config.save_account_config(**args)


@pytest.mark.parametrize('legacy', [False, True])
def test_config_path_objects_save_reload_and_migrate(tmp_path, legacy):
    from cfquant.tests.test_qmt_binding_defaults import legacy_config

    directory = tmp_path / '中文 配置'
    directory.mkdir()
    path, db = directory / 'settings.json', directory / 'settings.db'
    if legacy:
        path.write_text(json.dumps(legacy_config()), encoding='utf-8')
        original = path.read_bytes()
    config = web.WebRuntimeConfig(path, db)
    row = save(config, display_name='Path 回归测试')
    restored = web.WebRuntimeConfig(path, db)
    assert restored.account_configs()[row['account_key']]['display_name'] == 'Path 回归测试'
    assert not path.with_name(path.name + '.tmp').exists()
    assert not path.with_name(path.name + '.automation.tmp').exists()
    if legacy:
        assert path.with_name(path.name + '.before-qmt-automation-0.2.59.bak').read_bytes() == original


def test_binding_settings_preserve_partial_edits_and_reload(config):
    assert config.setup_info()['default_mode'] == 'lite'
    default = save(config)
    assert default['mode'] == 'lite'
    assert default['qmt_runtime'] == {'timer_interval_ms': 1, 'log_enabled': None}
    changed = save(config, qmt_runtime={'timer_interval_ms': 5, 'log_enabled': False})
    assert save(config)['qmt_runtime'] == changed['qmt_runtime']
    assert save(config, qmt_runtime={'timer_interval_ms': 10})['qmt_runtime'] == {
        'timer_interval_ms': 10, 'log_enabled': False}
    save(config, 'SECOND', qmt_runtime={'timer_interval_ms': 60, 'log_enabled': True})
    restored = web.WebRuntimeConfig(config.path, config.settings_db_path)
    values = {row['account_id']: row['qmt_runtime'] for row in restored.account_configs().values()}
    assert values['TEST'] == {'timer_interval_ms': 10, 'log_enabled': False}
    assert values['SECOND'] == {'timer_interval_ms': 60, 'log_enabled': True}
    assert save(config, qmt_runtime={'log_enabled': None})['qmt_runtime']['log_enabled'] is None


def test_proxy_settings_round_trip_and_public_secret_shape(config):
    row = save(config, qmt_proxy={
        'enabled': True, 'type': 'socks5', 'host': '127.0.0.1', 'port': 1080,
        'bypass': ['broker.example.com'], 'udp_policy': 'direct',
    })
    assert row['qmt_proxy']['type'] == 'socks5'
    assert 'password' not in row['qmt_proxy']
    restored = web.WebRuntimeConfig(config.path, config.settings_db_path)
    saved = next(iter(restored.account_configs().values()))['qmt_proxy']
    assert saved['host'] == '127.0.0.1'
    assert '127.0.0.1' in saved['bypass']


@pytest.mark.parametrize('mode', ['ctypes', 'socket', 'lite'])
def test_edit_without_mode_keeps_existing_binding_mode(config, tmp_path, mode):
    paths = dict(qmt_dir=str(tmp_path / 'normal'), qmt_trade_dir=str(tmp_path / 'trade'))
    original = save(config, mode=mode, **paths)
    changed = save(config, display_name='Renamed binding', **paths)
    assert changed['account_key'] == original['account_key']
    assert changed['mode'] == mode
    assert config.setup_info()['default_mode'] == mode
    restored = web.WebRuntimeConfig(config.path, config.settings_db_path)
    assert restored.account_configs()[original['account_key']]['mode'] == mode


@pytest.mark.parametrize('value', [0, -1, 1001, 1.5, True, None, '', 'nan', '1e3'])
def test_reject_invalid_timer_without_changing_saved_binding(config, value):
    row = save(config, qmt_runtime={'timer_interval_ms': 5, 'log_enabled': False})
    with pytest.raises(ValueError, match='1.*1000'):
        save(config, qmt_runtime={'timer_interval_ms': value})
    assert config.account_configs()[row['account_key']]['qmt_runtime'] == row['qmt_runtime']


@pytest.mark.parametrize('value', ['off', 0, 1, [], {}])
def test_reject_invalid_log_choice(value):
    with pytest.raises(ValueError):
        normalize_qmt_runtime_settings({'log_enabled': value}, strict=True)


@pytest.mark.parametrize('choice', [None, True, False])
@pytest.mark.parametrize('global_value', [True, False])
def test_identity_uses_binding_override_and_global_fallback(choice, global_value):
    assert qmt_runtime_identity({'qmt_runtime': {'timer_interval_ms': 5, 'log_enabled': choice}}, global_value) == {
        'qmt_timer_interval_ms': 5, 'qmt_log_enabled': global_value if choice is None else choice}


def test_saved_binding_settings_reach_generated_lite_package(web_deployment, monkeypatch):
    module, manager, row, infos, root = web_deployment
    row['mode'] = 'lite'
    # Exercise real identity writers with only the temporary QMT directories.
    monkeypatch.setattr(module, 'write_qmt_bridge_identity', REAL_IDENTITY_WRITER)
    result = module.save_account_runtime_config({"qmt_auto_login": {"enabled": False},
        **{key: row[key] for key in ('account_id', 'account_type', 'bridge_id', 'qmt_dir', 'mode')},
        'qmt_runtime': {'timer_interval_ms': 5, 'log_enabled': False},
    })
    assert result['account']['qmt_runtime'] == {'timer_interval_ms': 5, 'log_enabled': False}
    job = assert_lite_package(manager, root)
    source = package_source(root / 'formulas' / (job['roles'][0]['name'] + '.rzrk'))
    config_node = next(n.value for n in ast.parse(source).body if isinstance(n, ast.Assign)
                       and any(isinstance(t, ast.Name) and t.id == 'EMBEDDED_RUNTIME_CONFIG' for t in n.targets))
    embedded = ast.literal_eval(config_node)
    assert embedded['qmt_timer_interval_ms'] == 5
    assert embedded['qmt_log_enabled'] is False


REAL_IDENTITY_WRITER = web.write_qmt_bridge_identity


def test_global_toggle_respects_independent_binding_logs(config, monkeypatch):
    for name, choice in [('ON', True), ('OFF', False), ('GLOBAL', None)]:
        save(config, name, bridge_id=name.lower(), qmt_runtime={'log_enabled': choice})
    calls = []
    monkeypatch.setattr(web, 'WEB_CONFIG', config)
    monkeypatch.setattr(web, 'current_bridges', lambda: {name.lower(): {} for name in ('ON', 'OFF', 'GLOBAL')})
    monkeypatch.setattr(web, 'CLIENTS', SimpleNamespace(request=lambda *args, **kwargs: calls.append(args)))
    monkeypatch.setattr(web, 'sync_qmt_bridge_identities', lambda: [])
    web.save_qmt_log_language({'enabled': False, 'language': 'zh'})
    toggles = {args[0]: args[3]['enabled'] for args in calls if args[2] == 'cfquant.set_log_enabled'}
    assert toggles == {'on': True, 'off': False, 'global': False}


def test_common_bridges_in_one_process_have_independent_log_switches(capsys):
    from tools.sync_qmt_binding_settings import HELPERS
    def namespace(enabled):
        result = {'RUNTIME_CONFIG': {'qmt_log_enabled': enabled}, 'os': __import__('os'),
                  '_config_bool': lambda value, default=True: default if value is None else bool(value)}
        exec(HELPERS, result)
        return result
    quiet = PipeNormalQmtBridge(None, globals_dict=namespace(False))
    verbose = PipeNormalQmtBridge(None, globals_dict=namespace(True))
    quiet._log('QUIET')
    verbose._log('VERBOSE')
    assert capsys.readouterr().out.strip() == versioned_message('VERBOSE')
    verbose._set_log_enabled({'enabled': False})
    quiet._set_log_enabled({'enabled': True})
    assert verbose._status()['log_enabled'] is False
    assert quiet._status()['log_enabled'] is True


def test_legacy_bridge_without_scoped_getter_observes_global_log_changes(monkeypatch):
    from cfquant import tx_trade_bridge
    enabled = [True]
    monkeypatch.setattr(tx_trade_bridge, 'get_log_enabled', lambda: enabled[0])
    bridge = PipeNormalQmtBridge(None, globals_dict={'RUNTIME_CONFIG': {'qmt_log_enabled': True}})
    assert bridge._status()['log_enabled'] is True
    enabled[0] = False
    assert bridge._status()['log_enabled'] is False
