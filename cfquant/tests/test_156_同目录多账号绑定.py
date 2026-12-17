"""共享 QMT 的账号隔离、登录继承及保存事务；不操作真实终端。"""

import json
import threading
from types import SimpleNamespace

import pytest

from cfquant.tests.test_067_QMT策略网页配置接口 import web_config, login_credentials
from cfquant.tests.test_066_QMT策略部署与模式切换 import deployment, models, finish_import
from cfquant.qmt_strategy_deploy import _strategy_runtime_key, _job_strategy_name, _strategy_slot_name, _valid_managed_strategy_name
from cfquant.qmt_strategy_recovery import expected_models


@pytest.mark.parametrize('same_number', [False, True])
def test_shared_accounts_inherit_login_and_survive_reload(web_config, tmp_path, login_credentials, same_number):
    web, config = web_config
    first = config.save_account_config('10001', qmt_dir=str(tmp_path / 'QMT'),
        qmt_auto_login=dict(login_credentials, enabled=True, restart_times=['09:00']))
    body = dict(account_id='10001' if same_number else '10002', account_type='CREDIT',
                qmt_dir=str(tmp_path / 'QMT' / 'python'))
    config.validate_account_auto_login(body)  # No second login/password is required.
    second = config.save_account_config(**body, qmt_auto_login={'enabled': True, 'login_account': 'wrong-default'})
    rows = config.account_configs()
    assert rows[first['account_key']]['enabled'] and rows[second['account_key']]['enabled']
    assert first['bridge_id'] != second['bridge_id']
    assert second['qmt_auto_login'] == first['qmt_auto_login']
    assert second['qmt_terminal_owner_key'] == first['account_key']
    reloaded = web.WebRuntimeConfig(config.path, config.settings_db_path)
    assert web.qmt_terminal_binding(reloaded.account_configs(), str(tmp_path / 'QMT' / 'bin.x64'))['account_key'] == first['account_key']
    updated = reloaded.save_account_config(second['account_id'], account_type='CREDIT',
        bridge_id=second['bridge_id'], qmt_dir=second['qmt_dir'],
        qmt_auto_login={'restart_times': ['08:50'], 'enabled': True})
    assert reloaded.account_configs()[first['account_key']]['qmt_auto_login'] == updated['qmt_auto_login']
    assert len(list(web._qmt_auto_login_configured_targets(reloaded.account_configs()))) == 1


def test_same_number_type_and_mode_replaces_only_its_own_binding(web_config, tmp_path):
    _, config = web_config
    args = dict(qmt_dir=str(tmp_path), qmt_auto_login={'enabled': False})
    stock = config.save_account_config('10001', account_type='STOCK', bridge_id='stock', **args)
    credit = config.save_account_config('10001', account_type='CREDIT', bridge_id='credit', **args)
    replacement = config.save_account_config('10001', account_type='CREDIT', bridge_id='new-credit', **args)
    rows = config.account_configs()
    assert rows[stock['account_key']]['enabled']
    assert not rows[credit['account_key']]['enabled']
    assert rows[replacement['account_key']]['enabled']


def test_same_number_strategies_keep_both_types_and_independent_controls(deployment):
    manager, credit, infos, _, root = deployment
    credit['qmt_strategy']['autorun'] = True
    manager.configure(credit, infos)
    stock = dict(credit, account_type='STOCK', account_key='stock:STOCK:' + credit['account_id'], bridge_id='stock')
    auth = '2____101____201____49____%s____' % stock['account_id']
    stock['qmt_strategy'] = dict(credit['qmt_strategy'], account_keys={'normal': auth})
    identity = json.loads(open(infos[0]['path'], encoding='utf-8').read())
    identity.update(bridge_id='stock', account_type='STOCK', channels={'normal': 'stock_normal'})
    with open(infos[0]['path'], 'w', encoding='utf-8') as stream:
        json.dump(identity, stream)
    manager.configure(stock, infos)
    manager.prepare_for_start(root)
    jobs = list(manager.jobs.values())
    assert len(jobs) == 2
    assert len({_strategy_runtime_key(job) for job in jobs}) == 2
    assert len({job['control_path'] for job in jobs}) == 2
    rows = models(root)
    for job in jobs:
        role = job['roles'][0]
        model = rows[role['name']]
        assert model.getAttribute('accountType') == ('3' if job['account_type'] == 'CREDIT' else '2')
        assert model.getAttribute('startupAutorun') == '1'
        embedded = json.loads(open(role['identity_path'], encoding='utf-8').read())
        assert embedded['account_type'] == job['account_type']
    finish_import(manager, root)
    manager.prepare_for_start(root)
    for job in jobs:
        assert expected_models(job, {credit['account_key']: credit, stock['account_key']: stock})
    manager.reconcile({stock['account_key']: stock})
    manager.prepare_for_start(root)
    rows = models(root)
    for job in jobs:
        assert rows[job['roles'][0]['name']].getAttribute('startupAutorun') == ('1' if job['account_type'] == 'STOCK' else '0')


def test_legacy_job_is_reused_only_for_matching_account_type(deployment):
    manager, row, infos, _, root = deployment
    manager.configure(row, infos)
    old = next(iter(manager.jobs.values()))
    old['identity_version'] = 1
    for role in old['roles']:
        role['name'] = _job_strategy_name(old, role['role'])
    old_key = _strategy_runtime_key(old)
    manager.jobs = {old_key: old}
    manager.configure(row, infos, force=True)
    assert list(manager.jobs) == [old_key]
    assert manager.jobs[old_key]['identity_version'] == 1
    other = dict(row, account_key='stock:STOCK:' + row['account_id'], account_type='STOCK')
    manager.configure(other, infos)
    assert len(manager.jobs) == 2
    assert len({job['roles'][0]['name'] for job in manager.jobs.values()}) == 2


@pytest.fixture
def shared_save(web_config, monkeypatch, tmp_path):
    web, config = web_config
    monkeypatch.setenv('CFQUANT_QMT_AUTO_START', 'saved')
    root = tmp_path / 'QMT'
    root.mkdir()
    first = config.save_account_config('10001', qmt_dir=str(root),
        qmt_auto_login={'enabled': True, 'auto_fill_credentials': False})
    calls, running = [], [True]
    monkeypatch.setattr(web, 'QMT_COMPONENT_JOBS', {})
    monkeypatch.setattr(web, 'QMT_AUTO_LOGIN_STATE_FILE', str(tmp_path / 'sessions.json'))
    monkeypatch.setattr(web, '_record_monitor_notification', lambda *a, **kw: None)
    monkeypatch.setattr(web, '_qmt_auto_login_paths', lambda directory: dict(
        bin_dir=str(root / 'bin.x64'), exe_path=str(root / 'bin.x64' / 'XtItClient.exe')))
    monkeypatch.setattr(web, '_qmt_auto_login_processes', lambda *a, **kw: [{'pid': 123}] if running[0] else [])
    def stop(*args, **kwargs):
        calls.append('stop')
        running[0] = False
        return {'exit_confirmed': True}
    monkeypatch.setattr(web, '_qmt_auto_login_stop_xtitclient', stop)
    def start(*args, **kwargs):
        calls.append('start')
        running[0] = True
        return {'pid': 456}
    monkeypatch.setattr(web, '_qmt_auto_login_start_xtitclient', start)
    monkeypatch.setattr(web, 'QMT_STRATEGIES', SimpleNamespace(prepare_for_start=lambda directory: calls.append('prepare') or {}))
    monkeypatch.setattr(web, 'auto_deploy_qmt_core_for_account', lambda *a, **kw: calls.append('deploy') or {})
    monkeypatch.setattr(web, 'write_qmt_bridge_identity', lambda row: {'written': True})
    monkeypatch.setattr(web, 'write_qmt_market_bridge_identities', lambda row: [])
    monkeypatch.setattr(web, 'configure_account_qmt_strategies', lambda *a: {'targets': [{'state': 'waiting_exit'}]})
    monkeypatch.setattr(web, 'ensure_account_runtime', lambda mode: {})
    monkeypatch.setattr(web.ACCOUNT_CACHE, 'prime_configured_accounts', lambda: None)
    monkeypatch.setattr(web.STATUS_MONITOR, 'wake', lambda: None)
    monkeypatch.setattr(web.CALLBACKS, 'refresh_channels', lambda *a: None)
    body = dict(account_id='10002', account_type='CREDIT', qmt_dir=str(root / 'python'), auto_close_qmt=True)
    return web, config, first, body, calls, running


@pytest.mark.parametrize('deployment_state', ['waiting_exit', 'waiting_import', 'configured'])
def test_save_restarts_shared_terminal_once_with_original_owner(shared_save, monkeypatch, deployment_state):
    web, config, first, body, calls, running = shared_save
    monkeypatch.setattr(web, 'configure_account_qmt_strategies', lambda *a: {'targets': [{'state': deployment_state}]})
    before = web.qmt_process_snapshot(first['qmt_dir'])
    assert before['affected_accounts'][0]['account_key'] == first['account_key']
    result = web.save_account_runtime_config(body)
    assert calls == ['stop', 'deploy', 'prepare', 'start']
    assert running[0] and result['qmt_restart']['targets'][0]['started']
    assert config.account_configs()[first['account_key']]['enabled']
    assert result['account']['enabled']
    assert result['qmt_auto_login']['account_key'] == first['account_key']


def test_save_blocks_watchdog_until_restart_is_finished(shared_save, monkeypatch):
    web, _, _, body, calls, _ = shared_save
    in_deploy, release, observer_finished = threading.Event(), threading.Event(), threading.Event()
    errors = []
    def deploy(*a, **kw):
        calls.append('deploy')
        in_deploy.set()
        assert release.wait(10)
        return {}
    monkeypatch.setattr(web, 'auto_deploy_qmt_core_for_account', deploy)
    def save():
        try:
            web.save_account_runtime_config(body)
        except BaseException as error:
            errors.append(error)
    def observe():
        web.QmtProcessWatchdog().run_pending()
        observer_finished.set()
    saver = threading.Thread(target=save)
    observer = threading.Thread(target=observe)
    saver.start()
    try:
        assert in_deploy.wait(10)
        observer.start()
        assert not observer_finished.wait(0.1)
    finally:
        release.set()
        saver.join(10)
        if observer.ident:
            observer.join(10)
    assert not errors and not saver.is_alive() and not observer.is_alive()
    assert observer_finished.is_set()
    assert calls.count('stop') == calls.count('start') == 1


def test_failed_save_restores_original_terminal(shared_save, monkeypatch):
    web, config, first, body, calls, running = shared_save
    def fail(**kwargs):
        raise ValueError('synthetic save failure')
    monkeypatch.setattr(config, 'save_account_config', fail)
    with pytest.raises(ValueError, match='synthetic'):
        web.save_account_runtime_config(body)
    assert running[0] and calls == ['stop', 'prepare', 'start']
    assert config.account_configs()[first['account_key']]['enabled']


def test_no_permission_leaves_running_terminal_untouched(shared_save):
    web, _, _, body, calls, running = shared_save
    body['auto_close_qmt'] = False
    with pytest.raises(web.QmtRunningError):
        web.save_account_runtime_config(body)
    assert running[0] and calls == []


def test_long_account_names_remain_distinct_and_valid():
    names = [_strategy_slot_name(account, 'lite', account_type=kind)
             for account in ('1111111111111111111112345', '2222222222222222222212345')
             for kind in ('STOCK', 'CREDIT')]
    assert len(set(names)) == 4
    assert all(_valid_managed_strategy_name(name) for name in names)


def test_legacy_terminal_owner_preserves_enabled_login(web_config, tmp_path):
    web, _ = web_config
    directory = str(tmp_path / 'QMT')
    rows = {key: dict(account_key=key, qmt_dir=directory, qmt_auto_login={'enabled': enabled})
            for key, enabled in [('first', False), ('second', True)]}
    assert web.qmt_terminal_binding(rows, directory)['account_key'] == 'second'


@pytest.mark.parametrize('credit_ready', [True, False])
def test_guosen_completes_all_bound_types_before_reporting_login_success(credit_ready):
    from cfquant.qmt_component_login import QtLoginBackend
    backend = object.__new__(QtLoginBackend)
    backend.login_environment, backend.main_hwnd, backend.timeout = 'live', 123, 1
    backend.should_cancel = lambda: False
    backend.trading_accounts = [dict(account_id='10001', account_type=kind) for kind in ('STOCK', 'CREDIT')]
    calls = []
    def complete(hwnd, account, kind):
        calls.append((account, kind))
        ready = kind == 'STOCK' or credit_ready
        return {'result': {'ready': ready, 'outcome': 'logged_in' if ready else 'trading_account_not_found'}}
    backend.api = SimpleNamespace(broker=lambda: 'guosen', environment=lambda *a: 2, completeaccount=complete)
    result = backend.complete_login()
    assert calls == [('10001', 'STOCK'), ('10001', 'CREDIT')]
    assert result['ready'] is credit_ready
    if not credit_ready:
        assert result['account_type'] == 'CREDIT'


def test_terminal_login_targets_only_enabled_accounts_in_this_directory(shared_save):
    web, config, first, _, _, _ = shared_save
    config.save_account_config('10001', account_type='CREDIT', qmt_dir=first['qmt_dir'])
    config.save_account_config('disabled', enabled=False, qmt_dir=first['qmt_dir'])
    config.save_account_config('other', qmt_dir=first['qmt_dir'] + '-other', qmt_auto_login={'enabled': False})
    accounts = web._qmt_terminal_trading_accounts(first['qmt_dir'])
    assert {(row['account_id'], row['account_type']) for row in accounts} == {('10001', 'STOCK'), ('10001', 'CREDIT')}


def test_shared_runtime_bootstrap_observes_terminal_owner_login(shared_save):
    web, config, first, _, _, _ = shared_save
    second = config.save_account_config('10002', account_type='CREDIT', qmt_dir=first['qmt_dir'])
    web._qmt_auto_login_update_session(first, {'login_succeeded': True, 'pid': 123})
    result = web._qmt_wait_for_runtime_bootstrap_login(second, {}, timeout=1)
    assert result['login_succeeded'] and result['account_key'] == first['account_key']
