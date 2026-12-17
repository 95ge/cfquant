"""First-login Python activation; all terminals, processes and credentials are fixtures."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from cfquant.qmt_python_runtime import QmtPythonRuntime, QmtPythonRuntimeError
from cfquant.tests.test_067_QMT策略网页配置接口 import web_config
from cfquant.tests.test_066_QMT策略部署与模式切换 import deployment
from cfquant.tests.test_046_QMT首次绑定初始化 import bootstrap


def libraries(root, account='TEST_ONLY'):
    for runtime in ('py36', 'py312'):
        directory = root / 'bin.x64' / 'python312' if runtime == 'py312' else root / 'bin.x64'
        (directory / 'Lib').mkdir(parents=True, exist_ok=True)
        (directory / ('python312.dll' if runtime == 'py312' else 'python36.dll')).write_bytes(b'fixture')
        if runtime == 'py312':
            (directory / 'python.exe').write_bytes(b'fixture, never executed')
    return QmtPythonRuntime(root, account_id=account)


def login_config(manager, account=None):
    path = manager.qmt_dir / 'userdata/users' / (account or manager.account_id) / 'Config.xml'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('<root><Global version="2.1.33.0"/><python libs_path="%s" m_nPythonVersion="0"/></root>'
                    % manager.bin_dir.as_posix(), encoding='utf-8')
    return path


@pytest.fixture(autouse=True)
def known_version(monkeypatch):
    monkeypatch.setattr(QmtPythonRuntime, '_client_version', lambda self: '2.1.33.0')
    monkeypatch.setattr(QmtPythonRuntime, 'fetch_package', lambda *args: pytest.fail('No network'))


def test_install_before_login_remembers_choice_across_manager_reload(tmp_path, monkeypatch):
    manager = libraries(tmp_path / 'qmt')
    monkeypatch.setattr(manager, '_qmt_processes', lambda: [])
    result = manager.download_and_switch('py312', reuse_installed=True, allow_missing_account_config=True)
    assert result['account_config_required'] and result['switched'] is None
    reloaded = QmtPythonRuntime(manager.qmt_dir, account_id=manager.account_id)
    assert reloaded.binding_status()['pending_runtime'] == 'py312'
    assert not reloaded.binding_status()['config_exists']
    login_config(reloaded)
    switched = reloaded.switch_account('py312')
    assert Path(switched['backup']).is_file()
    assert reloaded.binding_status()['configured_runtime'] == 'py312'
    assert reloaded.pending_account_switch() is None


@pytest.mark.parametrize('has_strategy_key', [False, True])
def test_first_login_applies_selected_executor_before_second_launch(bootstrap, monkeypatch, has_strategy_key):
    b = bootstrap
    manager = libraries(b.root, b.row['account_id'])
    manager.defer_account_switch('py312')
    if has_strategy_key:
        from cfquant.tests.test_066_QMT策略部署与模式切换 import ACCOUNT_KEY
        b.row['qmt_strategy']['account_keys'] = {'normal': ACCOUNT_KEY}
        next(iter(b.manager.jobs.values()))['roles'][0]['account_key'] = ACCOUNT_KEY
    old_exit = b.web._qmt_bootstrap_graceful_exit
    def exit_and_save(*args, **kwargs):
        result = old_exit(*args, **kwargs)
        login_config(manager)
        return result
    monkeypatch.setattr(b.web, '_qmt_bootstrap_graceful_exit', exit_and_save)
    old_launch = b.web._qmt_auto_login_start_xtitclient
    def launch(*args, **kwargs):
        if b.launches:
            assert not b.running[0]
            manager.verify_account_runtime('py312')
        return old_launch(*args, **kwargs)
    monkeypatch.setattr(b.web, '_qmt_auto_login_start_xtitclient', launch)
    first = b.web.qmt_auto_login_apply_for_account(b.row)
    assert first['python_runtime_pending'] and first['strategy_bootstrap_phase'] == 'waiting_login'
    b.work()
    assert b.launches == [101, 102] and b.stops == [101]
    assert manager.pending_account_switch() is None
    b.work()
    assert b.web._qmt_auto_login_saved_session(b.row)['strategy_bootstrap_phase'] == 'complete'
    manager.verify_account_runtime('py312')


@pytest.mark.parametrize('failure', ['exit', 'config', 'write'])
def test_first_login_failure_keeps_choice_and_does_not_launch_again(bootstrap, monkeypatch, failure):
    b = bootstrap
    manager = libraries(b.root, b.row['account_id'])
    manager.defer_account_switch('py312')
    old_exit = b.web._qmt_bootstrap_graceful_exit
    def exit_and_save(*args, **kwargs):
        if failure == 'exit':
            raise RuntimeError('fixture exit refused')
        result = old_exit(*args, **kwargs)
        if failure != 'config':
            login_config(manager)
        return result
    monkeypatch.setattr(b.web, '_qmt_bootstrap_graceful_exit', exit_and_save)
    if failure == 'write':
        def fail(*args, **kwargs):
            raise PermissionError('fixture write refused')
        monkeypatch.setattr(QmtPythonRuntime, '_switch_account', fail)
    b.web.qmt_auto_login_apply_for_account(b.row)
    b.work()
    assert b.launches == [101]
    assert b.web._qmt_auto_login_saved_session(b.row)['strategy_bootstrap_phase'] == 'error'
    assert manager.pending_account_switch()['runtime'] == 'py312'


def test_second_login_detects_qmt_resetting_selector(bootstrap, monkeypatch):
    b = bootstrap
    manager = libraries(b.root, b.row['account_id'])
    manager.defer_account_switch('py312')
    old_exit = b.web._qmt_bootstrap_graceful_exit
    def exit_and_save(*args, **kwargs):
        result = old_exit(*args, **kwargs)
        login_config(manager)
        return result
    monkeypatch.setattr(b.web, '_qmt_bootstrap_graceful_exit', exit_and_save)
    b.web.qmt_auto_login_apply_for_account(b.row)
    b.work()
    login_config(manager)  # Simulate a vendor reset during the second launch.
    b.work()
    session = b.web._qmt_auto_login_saved_session(b.row)
    assert session['strategy_bootstrap_phase'] == 'error'
    assert '核验失败' in session['error']
    assert b.launches == [101, 102]
    assert manager.pending_account_switch()['runtime'] == 'py312'


def test_manual_first_login_applies_on_next_managed_start(bootstrap):
    b = bootstrap
    manager = libraries(b.root, b.row['account_id'])
    manager.defer_account_switch('py312')
    b.row['qmt_auto_login']['auto_fill_credentials'] = False
    first = b.web.qmt_auto_login_apply_for_account(b.row)
    assert first['python_runtime_pending'] and not first['strategy_bootstrap_phase']
    assert manager.pending_account_switch()
    login_config(manager)
    b.running[0] = False  # User finished login and exited normally.
    second = b.web.qmt_auto_login_apply_for_account(b.row)
    assert second['python_runtime_switches'][0]['runtime'] == 'py312'
    manager.verify_account_runtime('py312')
    assert b.launches == [101, 102] and not b.stops


def test_pending_choices_are_scoped_to_account_and_terminal(web_config, tmp_path, monkeypatch):
    web, _ = web_config
    normal = libraries(tmp_path / 'normal')
    trade = libraries(tmp_path / 'trade')
    other = QmtPythonRuntime(normal.qmt_dir, account_id='OTHER')
    for manager in (normal, trade, other):
        manager.defer_account_switch('py312')
        login_config(manager)
    monkeypatch.setattr(web, '_qmt_auto_login_processes', lambda *args, **kwargs: [])
    row = dict(account_id='TEST_ONLY', mode='lite_advanced', qmt_dir=str(normal.qmt_dir),
               qmt_trade_dir=str(trade.qmt_dir))
    target = web._qmt_auto_login_targets(row)[1]
    result = web._qmt_apply_pending_python_runtime(target, {'bin_dir': str(trade.bin_dir)})
    assert result['switched'][0]['runtime'] == 'py312'
    trade.verify_account_runtime('py312')
    assert normal.binding_status()['configured_runtime'] == other.binding_status()['configured_runtime'] == 'py36'
    assert normal.pending_account_switch() and other.pending_account_switch()


def test_live_terminal_is_never_modified(web_config, tmp_path, monkeypatch):
    web, _ = web_config
    manager = libraries(tmp_path / 'qmt')
    manager.defer_account_switch('py312')
    config = login_config(manager)
    original = config.read_bytes()
    monkeypatch.setattr(web, '_qmt_auto_login_processes', lambda *args, **kwargs: [{'pid': 123}])
    with pytest.raises(RuntimeError, match='尚未退出'):
        web._qmt_apply_pending_python_runtime({'account_id': manager.account_id}, {'bin_dir': str(manager.bin_dir)})
    assert config.read_bytes() == original and manager.pending_account_switch()


def test_unavailable_runtime_is_rejected_before_pending_choice(tmp_path):
    manager = libraries(tmp_path / 'qmt')
    (manager.bin_dir / 'python312/python312.dll').unlink()
    with pytest.raises(QmtPythonRuntimeError, match='not installed'):
        manager.defer_account_switch('py312')
    assert manager.pending_account_switch() is None


def test_shared_login_conflicting_choices_fail_before_any_config_write(web_config, tmp_path, monkeypatch):
    web, config = web_config
    first = libraries(tmp_path / 'qmt', 'FUND_A')
    second = QmtPythonRuntime(first.qmt_dir, account_id='FUND_B')
    first.defer_account_switch('py312')
    second.defer_account_switch('py36')
    path = login_config(first, account='PLATFORM_LOGIN')
    text = path.read_text(encoding='utf-8').replace('</root>',
        '<Account user_id="FUND_A"/><Account user_id="FUND_B"/></root>')
    path.write_text(text, encoding='utf-8')
    config._data['account_configs'] = {
        account: dict(account_id=account, qmt_dir=str(first.qmt_dir), enabled=True)
        for account in ('FUND_A', 'FUND_B')}
    monkeypatch.setattr(web, '_qmt_auto_login_processes', lambda *args, **kwargs: [])
    with pytest.raises(RuntimeError, match='选择不一致'):
        web._qmt_apply_pending_python_runtime({}, {'bin_dir': str(first.bin_dir)})
    assert path.read_text(encoding='utf-8') == text
    assert first.pending_account_switch() and second.pending_account_switch()


def test_manual_start_with_auto_start_disabled_still_applies_choice(web_config, tmp_path, monkeypatch):
    web, config = web_config
    manager = libraries(tmp_path / 'qmt')
    manager.defer_account_switch('py312')
    login_config(manager)
    config._data['account_configs'] = {'test': dict(account_id='TEST_ONLY', qmt_dir=str(manager.qmt_dir),
        enabled=True, qmt_auto_login={'enabled': False})}
    paths = {'bin_dir': str(manager.bin_dir), 'exe_path': str(manager.bin_dir / 'XtItClient.exe')}
    monkeypatch.setattr(web, '_qmt_auto_login_paths', lambda *args: paths)
    monkeypatch.setattr(web, 'qmt_process_snapshot', lambda *args: {'running': False})
    monkeypatch.setattr(web, '_qmt_auto_login_processes', lambda *args, **kwargs: [])
    monkeypatch.setattr(web, 'QMT_STRATEGIES', SimpleNamespace(prepare_for_start=lambda *args: {}))
    def start(*args, **kwargs):
        manager.verify_account_runtime('py312')
        return {'pid': 123}
    monkeypatch.setattr(web, '_qmt_auto_login_start_xtitclient', start)
    result = web.start_qmt_processes_for_request({'targets': [{'qmt_dir': str(manager.qmt_dir)}]})
    assert result['targets'][0]['started'] and manager.pending_account_switch() is None


def test_invalid_saved_choice_fails_before_process_preflight(web_config, tmp_path, monkeypatch):
    web, _ = web_config
    manager = libraries(tmp_path / 'qmt')
    (manager.bin_dir / 'python312/python312.dll').unlink()
    monkeypatch.setattr(web, 'qmt_process_preflight', lambda **kwargs: pytest.fail('No process stop'))
    with pytest.raises(ValueError, match='尚未安装'):
        web.save_account_runtime_config(dict(account_id='TEST_ONLY', qmt_dir=str(manager.qmt_dir),
            qmt_auto_login={'enabled': False}, qmt_strategy={'enabled': False},
            qmt_python_choices={'normal': 'py312'}))
    assert manager.pending_account_switch() is None


def test_save_forwards_both_preinstalled_choices_before_auto_start(web_config, tmp_path, monkeypatch):
    web, config = web_config
    normal, trade = libraries(tmp_path / 'normal'), libraries(tmp_path / 'trade')
    monkeypatch.setattr(web, 'qmt_process_preflight', lambda **kwargs: [])
    monkeypatch.setattr(web, 'auto_deploy_qmt_core_for_account', lambda *args, **kwargs: {})
    monkeypatch.setattr(web, 'write_qmt_bridge_identity', lambda *args: {})
    monkeypatch.setattr(web, 'write_qmt_market_bridge_identities', lambda *args: [])
    monkeypatch.setattr(web, 'configure_account_qmt_strategies', lambda *args: {})
    monkeypatch.setattr(web, 'ensure_account_runtime', lambda *args: {})
    monkeypatch.setattr(web, 'ACCOUNT_CACHE', SimpleNamespace(prime_configured_accounts=lambda: None))
    monkeypatch.setattr(web, 'STATUS_MONITOR', SimpleNamespace(wake=lambda: None))
    monkeypatch.setattr(web, 'CALLBACKS', SimpleNamespace(refresh_channels=lambda *args: None))
    def start(*args, **kwargs):
        assert normal.pending_account_switch()['runtime'] == 'py312'
        assert trade.pending_account_switch()['runtime'] == 'py36'
        return {'configured': True}
    monkeypatch.setattr(web, 'qmt_auto_login_apply_for_account', start)
    body = dict(account_id='TEST_ONLY', qmt_dir=str(normal.qmt_dir), qmt_trade_dir=str(trade.qmt_dir),
                mode='lite_advanced', qmt_strategy={'enabled': False}, qmt_auto_login={'enabled': False},
                qmt_python_choices={'normal': 'py312', 'trade': 'py36'})
    result = web.save_account_runtime_config(body)
    assert result['qmt_python_choices'] == body['qmt_python_choices']
    # No memory-only request is needed after a service restart.
    assert QmtPythonRuntime(normal.qmt_dir, account_id='TEST_ONLY').pending_account_switch()['runtime'] == 'py312'
