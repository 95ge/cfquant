"""Dual-terminal login orchestration without live terminals or credentials."""
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from cfquant.tests.test_qmt_strategy_web import web_config
from cfquant.tests.test_qmt_component_login import Terminal


@pytest.fixture
def advanced(web_config, monkeypatch, tmp_path):
    from cfquant import qmt_component_login as component, qmt_credentials, trading_calendar
    web, config = web_config
    main, trade = str(tmp_path / "main"), str(tmp_path / "trade")
    row = dict(account_key="fixture", account_id="fixture-fund", enabled=True,
               mode="lite_advanced", qmt_dir=main, qmt_trade_dir=trade,
               qmt_auto_login=dict(enabled=True, auto_fill_credentials=True,
                                   login_account="fixture-login", restart_times=["09:00"]))
    config._data["account_configs"] = {"fixture": row}
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {})
    monkeypatch.setattr(web, "QMT_PYTHON_RUNTIME_JOBS", {})
    monkeypatch.setattr(web, "_record_monitor_notification", lambda *a, **k: None)
    monkeypatch.setattr(trading_calendar, "is_trading_day", lambda day: True)
    monkeypatch.setattr(qmt_credentials, "_protect", lambda value, entropy: b"opaque-test-data")
    monkeypatch.setattr(qmt_credentials, "_unprotect", lambda value, entropy: b"synthetic-fixture")
    qmt_credentials.QmtCredentialStore(config.path).save(main, "fixture-login", "synthetic-fixture")
    checked, events, queued, live = [], [], [], {main: 101, trade: 201}
    next_pid = [1000]
    monkeypatch.setattr(component, "verify_environment", lambda directory: checked.append(directory))
    monkeypatch.setattr(web, "_qmt_auto_login_paths", lambda directory: dict(
        bin_dir=directory, exe_path=str(Path(directory) / "fixture-nonexistent.exe")))
    monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda directory, **kwargs:
                        [{"pid": live[directory]}] if directory in live else [])
    def stop(target, paths, **kwargs):
        directory = paths["bin_dir"]
        events.append(("stop", directory))
        live.pop(directory, None)
        return {"exit_confirmed": True}
    def launch(paths, **kwargs):
        directory = paths["bin_dir"]
        events.append(("start", directory))
        next_pid[0] += 1
        live[directory] = next_pid[0]
        return {"pid": live[directory]}
    monkeypatch.setattr(web, "_qmt_auto_login_stop_xtitclient", stop)
    monkeypatch.setattr(web, "_qmt_auto_login_start_xtitclient", launch)
    monkeypatch.setattr(web, "QMT_STRATEGIES", SimpleNamespace(prepare_for_start=lambda directory: {}))
    monkeypatch.setattr(web, "_qmt_queue_component_login", lambda *args: queued.append(args))
    return SimpleNamespace(web=web, config=config, row=row, main=main, trade=trade,
                           events=events, queued=queued, live=live, checked=checked)


@pytest.mark.parametrize("mode", ["lite_advanced", "socket"])
@pytest.mark.parametrize("entry", ["scheduled", "startup", "manual", "save"])
def test_all_binding_start_paths_manage_both_terminals(advanced, mode, entry):
    a = advanced
    a.row["mode"] = mode
    if entry == "scheduled":
        now = time.strptime("2026-11-30 09:00", "%Y-%m-%d %H:%M")
        results = a.web.QmtAutoLoginRestartScheduler().run_pending(now)
        assert len(results) == 2 and all(result["configured"] for result in results)
        assert a.web.QmtAutoLoginRestartScheduler().run_pending(now) == []
    elif entry == "startup":
        results = a.web.start_configured_qmt_on_web_startup()
        assert len(results) == 2 and all(result["configured"] for result in results)
    else:
        method = a.web.qmt_auto_login_restart_for_account if entry == "manual" else a.web.qmt_auto_login_apply_for_account
        result = method(a.row)
        assert result["configured"] and len(result["targets"]) == 2
    assert a.events == [("stop", a.main), ("start", a.main), ("stop", a.trade), ("start", a.trade)]
    assert a.checked == [a.main, a.trade]
    assert [paths["bin_dir"] for _, paths, _ in a.queued] == [a.main, a.trade]
    assert all(paths["credential_dir"] == a.main for _, paths, _ in a.queued)
    sessions = [a.web._qmt_auto_login_saved_session(target) for target, _, _ in a.queued]
    assert len({session["account_key"] for session in sessions}) == 2
    assert [session["pid"] for session in sessions] == [a.live[a.main], a.live[a.trade]]


@pytest.mark.parametrize("entry", ["scheduled", "startup"])
def test_shared_primary_directory_does_not_hide_second_trade_target(advanced, entry):
    a = advanced
    third = str(Path(a.trade).with_name("other-trade"))
    a.config._data["account_configs"]["other"] = dict(a.row, account_key="other", qmt_trade_dir=third)
    if entry == "scheduled":
        results = a.web.QmtAutoLoginRestartScheduler().run_pending(time.strptime("2026-11-30 09:00", "%Y-%m-%d %H:%M"))
    else:
        results = a.web.start_configured_qmt_on_web_startup()
    assert len(results) == 3
    assert [paths["bin_dir"] for _, paths, _ in a.queued] == [a.main, a.trade, third]


def test_process_start_endpoint_uses_managed_login_for_both_saved_targets(advanced, monkeypatch):
    a = advanced
    a.live.clear()
    monkeypatch.setattr(a.web, "qmt_process_snapshot", lambda directory: {"running": directory in a.live})
    result = a.web.start_qmt_processes_for_request({"targets": [a.main, a.trade]})
    assert all(target["started"] for target in result["targets"])
    assert [paths["bin_dir"] for _, paths, _ in a.queued] == [a.main, a.trade]
    # Repeating the endpoint must not disturb either existing process.
    a.web.start_qmt_processes_for_request({"targets": [a.main, a.trade]})
    assert len(a.queued) == 2


def test_watchdog_recovers_only_exited_trade_terminal(advanced):
    a = advanced
    clock = [0.0]
    job = a.web.QmtProcessWatchdog(clock=lambda: clock[0])
    assert job.run_pending() == []
    a.live.pop(a.trade)
    clock[0] = 10
    assert job.run_pending() == []
    clock[0] = 20
    result = job.run_pending()
    assert len(result) == 1 and result[0]["configured"]
    assert a.events == [("start", a.trade)]
    assert a.live[a.main] == 101


@pytest.mark.parametrize("role", ["normal", "trade"])
def test_runtime_restart_is_scoped_to_selected_terminal(advanced, role):
    a = advanced
    directory = a.main if role == "normal" else a.trade
    manager = SimpleNamespace(qmt_dir=Path(directory), bin_dir=Path(directory))
    target = a.web._qmt_python_runtime_binding_row(manager, "fixture-fund")
    assert target["qmt_role"] == role
    result = a.web.qmt_auto_login_restart_for_account(target)
    assert result["configured"]
    assert a.events == [("stop", directory), ("start", directory)]


def test_one_terminal_failure_does_not_hide_or_block_the_other(advanced, monkeypatch):
    a = advanced
    launch = a.web._qmt_auto_login_start_xtitclient
    def fail_main(paths, **kwargs):
        if paths["bin_dir"] == a.main:
            raise RuntimeError("synthetic launch failure")
        return launch(paths, **kwargs)
    monkeypatch.setattr(a.web, "_qmt_auto_login_start_xtitclient", fail_main)
    result = a.web.qmt_auto_login_restart_for_account(a.row)
    assert not result["configured"] and "synthetic launch failure" in result["error"]
    assert result["targets"][1]["configured"]
    assert [paths["bin_dir"] for _, paths, _ in a.queued] == [a.trade]


def test_trade_status_does_not_overwrite_main_or_report_both_logged_in(advanced):
    a = advanced
    # Fallback account-key generation must preserve the role scope too.
    row = dict(a.row)
    row.pop("account_key")
    main, trade = a.web._qmt_auto_login_targets(row)
    a.web._qmt_auto_login_update_session(main, dict(pid=101, state="logged_in", login_state="logged_in", login_succeeded=True))
    a.web._qmt_auto_login_update_session(trade, dict(pid=201, state="login_failed", login_state="challenge", error="fixture captcha"))
    status = a.web._qmt_auto_login_binding_status(row)
    assert not status["login_succeeded"] and status["login_state"] == "challenge"
    assert "fixture captcha" in status["error"]
    assert a.web._qmt_auto_login_saved_session(main)["pid"] == 101
    assert a.web._qmt_auto_login_saved_session(main)["login_succeeded"]


def test_binding_snapshot_includes_trade_login_failure(advanced, monkeypatch):
    a = advanced
    main, trade = a.web._qmt_auto_login_targets(a.row)
    a.web._qmt_auto_login_update_session(main, dict(login_state="logged_in", login_succeeded=True))
    a.web._qmt_auto_login_update_session(trade, dict(login_state="challenge", login_succeeded=False, error="fixture captcha"))
    monkeypatch.setattr(a.web, "account_route_status", lambda *args, **kwargs: {})
    monkeypatch.setattr(a.web, "QMT_STRATEGIES", SimpleNamespace(status=lambda key: {}))
    monkeypatch.setattr(a.web, "QMT_STRATEGY_RECOVERY", SimpleNamespace(decorate=lambda key, status: status))
    status = a.web.binding_status_snapshot()["bindings"][0]["qmt_auto_login"]
    assert status["login_state"] == "challenge" and not status["login_succeeded"]
    assert "fixture captcha" in status["error"] and len(status["targets"]) == 2


@pytest.mark.parametrize("persistent", [False, True])
def test_trade_captcha_restarts_only_trade_and_uses_binding_credentials(advanced, monkeypatch, persistent):
    from cfquant import qmt_component_login as component
    from cfquant.qmt_credentials import QmtCredentialStore
    a = advanced
    a.web.qmt_auto_login_restart_for_account(a.row)
    target, paths, pid = a.queued[1]
    main_before = a.web._qmt_auto_login_saved_session(a.queued[0][0])
    original_main_pid = a.live[a.main]
    a.events.clear()
    # A stale directory-specific credential must not override the binding's password.
    reads = []
    original_password = QmtCredentialStore.password
    def password(store, directory, account):
        reads.append((directory, account))
        return original_password(store, directory, account)
    monkeypatch.setattr(QmtCredentialStore, "password", password)
    attached = []
    def backend(directory, timeout, expected_pid, **kwargs):
        assert str(directory) == a.trade
        attached.append(expected_pid)
        terminal = Terminal(outcomes=("challenge" if expected_pid == pid or persistent else "logged_in",))
        terminal.pid = expected_pid
        terminal.select_account = lambda *a, **k: None
        terminal.configure_login = lambda *a: None
        terminal.solve_captcha = lambda: False
        terminal.close = lambda: None
        return terminal
    monkeypatch.setattr(component, "IsolatedLoginBackend", backend)
    key = a.web._qmt_component_job_key(a.trade)
    a.web.QMT_COMPONENT_JOBS[key] = threading.current_thread()
    a.web._qmt_component_login_worker(target, paths, pid, a.config.path)
    status = a.web._qmt_auto_login_saved_session(target)
    assert status["login_state"] == ("challenge" if persistent else "logged_in")
    assert status["challenge_restarts"] == 1
    assert status["last_captcha_restart"]["pid"] == status["pid"] == a.live[a.trade]
    assert attached == [pid, a.live[a.trade]] and attached[0] != attached[1]
    assert a.events == [("stop", a.trade), ("start", a.trade)]
    assert a.live[a.main] == original_main_pid
    assert a.web._qmt_auto_login_saved_session(a.queued[0][0]) == main_before
    assert reads == [(a.main, "fixture-login"), (a.main, "fixture-login")]
    assert key not in a.web.QMT_COMPONENT_JOBS


def test_disabling_auto_login_cancels_both_workers(advanced):
    a = advanced
    for directory in (a.main, a.trade):
        a.web.QMT_COMPONENT_JOBS[a.web._qmt_component_job_key(directory)] = SimpleNamespace(is_alive=lambda: True)
    result = a.web.qmt_auto_login_apply_for_account(a.row, {"enabled": False, "auto_fill_credentials": False})
    assert not result["configured"] and a.events == []
    assert a.web.QMT_COMPONENT_JOBS == {}
    assert all(a.web._qmt_auto_login_saved_session(target)["enabled"] is False
               for target in a.web._qmt_auto_login_targets(a.row))
