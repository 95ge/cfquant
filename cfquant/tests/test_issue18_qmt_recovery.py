"""Offline regressions for healthy polling and uncertain native login outcomes."""

import copy
import sys
import threading
import time
from types import SimpleNamespace

import pytest

from cfquant.qmt_native_worker import NativeWorker, QmtAutomationError, QmtAutomationTimeout
from cfquant.tests.test_069_QMT策略自动恢复 import recovery_case
from cfquant.tests.test_052_QMT自动登录与定时重启 import login_health, scheduler
from cfquant.tests.test_067_QMT策略网页配置接口 import web_config


@pytest.fixture
def healthy(recovery_case):
    recovery, backend, calls, now, job, accounts = recovery_case
    backend.models[0]["running"] = True
    backend.main_hwnd = 456
    job["roles"][0]["control_sync"]["generation"] = job["generation"]
    recovery.terminal_probe = lambda *a: 100.0
    opened = []
    recovery.backend_factory = lambda root: opened.append(root) or backend
    return recovery, backend, calls, now, job, accounts, opened


def test_healthy_polls_only_attach_once_and_do_not_reuse_saved_confirmation(healthy):
    recovery, backend, calls, now, job, accounts, opened = healthy
    assert recovery(job)["check_source"] == "native"
    for _ in range(100):
        now[0] += 5
        job["roles"][0]["control_sync"]["last_success_at"] = now[0]
        result = recovery(job)
        assert result["state"] == "running" and result["bridge_confirmed"]
        assert result["check_source"] == "pipe"
    assert len(opened) == 1 and not calls
    # A controller recreated by a service restart must inspect again.
    recovery._native_confirmations.clear()
    now[0] += 5
    assert recovery(job)["check_source"] == "native"
    assert len(opened) == 2


@pytest.mark.parametrize("change", [
    "stale", "future", "role_pid", "role_generation", "role_error", "role_stopped", "missing_role",
    "process_replaced", "window_missing", "probe_error", "popup", "popup_probe_error", "generation",
    "pending_incident", "pending_start", "pending_restart", "notice_error", "immediate", "inspect",
])
def test_any_uncertain_identity_or_pending_event_keeps_native_inspection(healthy, change):
    recovery, backend, calls, now, job, accounts, opened = healthy
    recovery(job)
    now[0] += 5
    sync = job["roles"][0]["control_sync"]
    if change == "stale": sync["last_success_at"] = now[0] - 15
    elif change == "future": sync["last_success_at"] = now[0] + 1
    elif change == "role_pid": sync["pid"] = 789
    elif change == "role_generation": sync["generation"] = "old"
    elif change == "role_error": sync["last_error"] = "lost reply"
    elif change == "role_stopped": sync["state"] = "stopped"
    elif change == "missing_role": sync.clear()
    elif change == "process_replaced": recovery.terminal_probe = lambda *a: 200.0
    elif change == "window_missing": recovery.terminal_probe = lambda *a: None
    elif change in ("probe_error", "popup_probe_error"):
        def fail(*a): raise OSError("access denied")
        if change == "probe_error": recovery.terminal_probe = fail
        else: recovery.notice_probe = fail
    elif change == "popup": recovery.notice_probe = lambda *a: [999]
    elif change == "generation": job["generation"] = sync["generation"] = "g2"
    elif change == "pending_incident":
        job["recovery"]["incident"] = {"handled": False, "detected_at": now[0]}
    elif change == "pending_start":
        job["recovery"]["stop_observations"] = {"test": {"start_pending": True}}
    elif change == "pending_restart": job["recovery"]["terminal_restart_pending"] = True
    elif change == "notice_error": job["recovery"]["notice_error"] = "query failed"
    result = recovery(job, immediate=change == "immediate", inspect_only=change == "inspect")
    assert len(opened) == 2
    assert result["check_source"] == "native"
    assert not calls


def test_dead_heartbeat_still_recovers_a_stopped_strategy(healthy):
    recovery, backend, calls, now, job, accounts, opened = healthy
    recovery(job)
    now[0] += 15
    backend.models[0]["running"] = False
    assert recovery(job)["state"] == "start_requested"
    assert len(calls) == 1 and len(opened) == 2


def test_popup_scan_failure_between_intervals_falls_back_to_native(healthy):
    recovery, backend, calls, now, job, accounts, opened = healthy
    recovery(job)
    now[0] += 1
    def denied(*a): raise OSError("window scan unavailable")
    recovery.notice_probe = denied
    assert recovery(job)["check_source"] == "native"
    assert len(opened) == 2 and not calls


def test_every_role_must_be_healthy_and_model_changes_require_a_new_snapshot(healthy):
    from cfquant.qmt_strategy_deploy import _job_strategy_name
    from cfquant.qmt_strategy_recovery import expected_models
    recovery, backend, calls, now, job, accounts, opened = healthy
    role = copy.deepcopy(job["roles"][0])
    role.update(role="sh", name=_job_strategy_name(job, "sh"), model_id="8")
    job["roles"].append(role)
    backend.models.append(dict(expected_models(job, accounts)[-1], running=True))
    recovery(job)
    now[0] += 5
    role["control_sync"]["state"] = "stopped"
    assert recovery(job)["check_source"] == "native"
    now[0] += 5
    role["control_sync"]["state"] = "running"
    role["model_id"] = backend.models[-1]["id"] = "9"
    assert recovery(job)["check_source"] == "native"
    assert len(opened) == 3 and not calls


@pytest.mark.parametrize("case", ["healthy", "exited", "wrong_executable", "missing_window", "hidden", "wrong_window_pid", "wrong_class"])
def test_terminal_identity_checks_process_path_and_window(monkeypatch, tmp_path, case):
    import psutil
    import cfquant.qmt_strategy_recovery as module
    exe = tmp_path / "bin.x64" / "XtItClient.exe"
    process = SimpleNamespace(is_running=lambda: case != "exited", create_time=lambda: 123.0,
                              exe=lambda: str(tmp_path / "other.exe" if case == "wrong_executable" else exe))
    monkeypatch.setattr(psutil, "Process", lambda pid: process)
    modules = {
        "win32gui": SimpleNamespace(IsWindow=lambda hwnd: case != "missing_window",
            IsWindowVisible=lambda hwnd: case != "hidden",
            GetClassName=lambda hwnd: "Other" if case == "wrong_class" else "Qt5QWindowIcon"),
        "win32process": SimpleNamespace(GetWindowThreadProcessId=lambda hwnd: (1, 999 if case == "wrong_window_pid" else 123)),
    }
    monkeypatch.setattr(module, "import_login_module", lambda name: modules[name])
    # Isolate the platform selector without changing pathlib's global os module.
    monkeypatch.setattr(module, "os", SimpleNamespace(name="nt"))
    result = module.terminal_identity(tmp_path, 123, 456)
    assert result == (123.0 if case == "healthy" else None)


def test_native_timeout_type_excludes_known_tls_incompatibility():
    worker = NativeWorker.__new__(NativeWorker)
    worker._tls_error = False
    error = worker._failure("timeout", timed_out=True, operation="submit")
    assert isinstance(error, QmtAutomationTimeout) and error.operation == "submit"
    worker._tls_error = True
    error = worker._failure("timeout", timed_out=True, operation="open")
    assert isinstance(error, QmtAutomationError) and not isinstance(error, QmtAutomationTimeout)


@pytest.mark.parametrize("tls", [False, True])
def test_cold_open_timeout_reaps_worker_and_preserves_tls_failure(monkeypatch, tmp_path, tls):
    monkeypatch.setenv("CFQUANT_FRIDA_TEMP_DIR", str(tmp_path / "native"))
    monkeypatch.delenv("CFQUANT_QMT_AUTOMATION", raising=False)
    original = NativeWorker.call
    workers = []
    def short_open(self, method, *args, **kwargs):
        self.open_timeout = 1
        workers.append(self)
        return original(self, method, *args, **kwargs)
    monkeypatch.setattr(NativeWorker, "call", short_open)
    script = "import sys,time; " + (
        "print('Unable to locate the ntdll loader TLS routines',file=sys.stderr,flush=True); " if tls else ""
    ) + "time.sleep(30)"
    with pytest.raises(QmtAutomationError) as caught:
        NativeWorker("verify", ".", timeout=5, command=[sys.executable, "-u", "-c", script])
    assert isinstance(caught.value, QmtAutomationTimeout) == (not tls)
    if not tls: assert caught.value.operation == "open"
    assert len(workers) == 1
    worker = workers[0]
    assert worker.process.poll() is not None and not worker.files.path.exists()
    assert all(not thread.is_alive() for thread in worker._readers)


def test_login_open_budget_does_not_extend_action_timeout(monkeypatch, tmp_path):
    monkeypatch.setenv("CFQUANT_FRIDA_TEMP_DIR", str(tmp_path / "native"))
    monkeypatch.delenv("CFQUANT_QMT_AUTOMATION", raising=False)
    budgets = []
    original = NativeWorker.call
    def scaled_call(self, method, *args, **kwargs):
        if method == "open":
            budgets.append((self.open_timeout, self.call_timeout))
            self.open_timeout = 5
            self.call_timeout = .1
        return original(self, method, *args, **kwargs)
    monkeypatch.setattr(NativeWorker, "call", scaled_call)
    script = """
import os, time
from cfquant.qmt_native_worker import serve
class Backend:
    pid = os.getpid()
    main_hwnd = 123
    def __init__(self): time.sleep(.3)
    def submit(self): time.sleep(10)
    def close(self): pass
serve(lambda **kw: Backend())
"""
    worker = NativeWorker("login", ".", command=[sys.executable, "-u", "-c", script])
    try:
        assert budgets == [(120.0, 50.0)]
        with pytest.raises(QmtAutomationTimeout) as caught:
            worker.submit()
        assert caught.value.operation == "submit"
        assert worker.process.poll() is not None and worker._sequence == 2
    finally:
        worker.close()


@pytest.fixture
def exit_recovery(web_config, monkeypatch, tmp_path):
    web, config = web_config
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {})
    row = {"account_id": "fixture", "qmt_dir": str(tmp_path / "QMT/bin.x64"),
           "qmt_auto_login": {"enabled": True, "auto_fill_credentials": True}}
    paths = {"bin_dir": row["qmt_dir"], "exe_path": "fixture.exe"}
    monkeypatch.setattr(web, "_qmt_auto_login_paths", lambda d: paths)
    monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda *a, **k: [])
    calls = []
    monkeypatch.setattr(web, "_qmt_auto_login_stop_xtitclient", lambda *a, **k: pytest.fail("must not stop"))
    monkeypatch.setattr(web, "QMT_STRATEGIES", SimpleNamespace(prepare_for_start=lambda d: {}))
    monkeypatch.setattr(web, "_qmt_auto_login_start_xtitclient",
                        lambda *a, **k: calls.append("launch") or {"pid": 456})
    monkeypatch.setattr(web, "_qmt_queue_component_login", lambda *a: calls.append("login"))
    return web, row, calls


@pytest.mark.parametrize("case", ["exit", "manual", "restart", "running", "scan_error", "dependency", "tls", "credentials", "action"])
def test_only_absent_terminal_exit_recovery_defers_a_pure_open_timeout(exit_recovery, monkeypatch, case):
    from cfquant.qmt_dependencies import QmtDependencyError
    web, row, calls = exit_recovery
    error = QmtAutomationTimeout("synthetic timeout", operation="submit" if case == "action" else "open")
    if case == "dependency":
        error = QmtDependencyError("missing dependency")
        monkeypatch.setattr(web, "check_login_dependencies", lambda **kw: {})
    elif case == "tls": error = QmtAutomationError("TLS incompatible")
    elif case == "credentials": error = ValueError("missing credentials")
    def preflight(*a): raise error
    monkeypatch.setattr(web, "_qmt_component_login_preflight", preflight)
    if case == "running":
        monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda *a, **k: [{"pid": 789}])
    elif case == "scan_error":
        def denied(*a, **kw): raise RuntimeError("access denied")
        monkeypatch.setattr(web, "_qmt_auto_login_processes", denied)
    result = web.qmt_auto_login_apply_for_account(row, reason="save" if case == "manual" else "process_exit",
                                                 restart=case == "restart")
    if case == "exit":
        assert result["configured"] and result["login_preflight_deferred"] and calls == ["launch", "login"]
    else:
        assert not result["configured"] and not calls
        if case in ("manual", "restart", "running", "action"):
            assert result["login_state"] == "component_timeout"


def test_login_worker_records_uncertain_timeout_without_replaying(web_config, monkeypatch, tmp_path):
    import cfquant.qmt_component_login as component
    web, config = web_config
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    row = {"account_id": "fixture", "qmt_auto_login": {"login_account": "fixture-login"}}
    key = web._qmt_component_job_key(str(tmp_path))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {key: threading.current_thread()})
    web._qmt_auto_login_update_session(row, {"pid": 456})
    calls = []
    def login(*a, **kw):
        calls.append(True)
        raise QmtAutomationTimeout("unknown result", operation="submit")
    monkeypatch.setattr(component, "login_running_qmt", login)
    web._qmt_component_login_worker(row, {"bin_dir": str(tmp_path)}, 456, config.path)
    session = web._qmt_auto_login_saved_session(row)
    assert session["login_state"] == "component_timeout" and not session["login_succeeded"]
    assert calls == [True]


@pytest.fixture
def stale_login(login_health, monkeypatch):
    web, row, calls, record, tick = login_health
    bridge = web.resolve_bridge_id(account_id=row["account_id"], account_key=row["account_key"])
    reply = {"result": [record], "account_key": row["account_key"], "base_bridge_id": bridge,
             "bridge_id": bridge, "channel": "normal"}
    monkeypatch.setattr(web, "account_request", lambda *a, **kw: copy.deepcopy(reply))
    channel = web.bridge_channels(bridge)["normal"]
    state = {"ready": True, "rx": {"process_id": "123"}, "tx": {"process_id": "123"}}
    hub = {"sampled_at": time.time(), "qmt_channel_states": {channel: state}}
    monkeypatch.setattr(web.PIPE_HUB, "status", lambda: {"status": hub})
    return web, row, calls, record, tick, reply, state, hub


@pytest.mark.parametrize("failure", ["component_timeout", "component_error", "component_unavailable"])
def test_positive_account_confirmation_clears_stale_component_failures(stale_login, failure):
    web, row, calls, record, tick, reply, state, hub = stale_login
    web._qmt_auto_login_update_session(row, dict(state="login_failed", login_state=failure,
        login_succeeded=False, effective_auto_fill_credentials=False, error="old failure"))
    record["status"] = 0
    tick(0)
    session = web._qmt_auto_login_saved_session(row)
    assert session["login_succeeded"] and session["login_state"] == "logged_in" and not session["error"]
    assert session["effective_auto_fill_credentials"]
    assert not calls


@pytest.mark.parametrize("case", ["wrong_binding", "wrong_bridge", "wrong_source_pid", "new_process", "stale_hub",
                                  "unknown", "empty", "account_offline", "wrong_account", "wrong_type", "active_login"])
def test_uncertain_or_unrelated_account_evidence_never_clears_or_replays(stale_login, monkeypatch, case):
    web, row, calls, record, tick, reply, state, hub = stale_login
    web._qmt_auto_login_update_session(row, dict(login_state="component_timeout", login_succeeded=False,
        effective_auto_fill_credentials=False, error="old failure"))
    record["status"] = 0
    if case == "wrong_binding": reply["account_key"] = "other"
    elif case == "wrong_bridge": reply["base_bridge_id"] = "other"
    elif case == "wrong_source_pid": state["tx"]["process_id"] = "456"
    elif case == "new_process":
        monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda *a, **kw: [{"pid": 456}])
    elif case == "stale_hub": hub["sampled_at"] -= 60
    elif case == "unknown": record["status"] = None
    elif case == "empty": reply["result"] = []
    elif case == "account_offline": record["status"] = 1
    elif case == "wrong_account": record["account_id"] = "other"
    elif case == "wrong_type": record["account_type"] = 3
    elif case == "active_login":
        web.QMT_COMPONENT_JOBS[web._qmt_component_job_key(row["qmt_dir"])] = SimpleNamespace(is_alive=lambda: True)
    for second in (0, 20, 40, 60): tick(second)
    session = web._qmt_auto_login_saved_session(row)
    assert not session["login_succeeded"] and session["error"] == "old failure"
    assert not calls


@pytest.mark.parametrize("change", ["binding", "session", "new_job"])
def test_late_health_response_cannot_overwrite_changed_login_ownership(stale_login, monkeypatch, change):
    web, row, calls, record, tick, reply, state, hub = stale_login
    web._qmt_auto_login_update_session(row, dict(login_state="component_timeout", login_succeeded=False,
        effective_auto_fill_credentials=False, error="old failure"))
    record["status"] = 0
    def respond(*a, **kw):
        if change == "binding":
            web.WEB_CONFIG._data["account_configs"][row["account_key"]]["enabled"] = False
        elif change == "session":
            web._qmt_auto_login_update_session(row, {"pid": 456, "error": "new session"})
        else:
            web.QMT_COMPONENT_JOBS[web._qmt_component_job_key(row["qmt_dir"])] = SimpleNamespace(is_alive=lambda: True)
        return copy.deepcopy(reply)
    monkeypatch.setattr(web, "account_request", respond)
    tick(0)
    assert not web._qmt_auto_login_saved_session(row)["login_succeeded"]
    assert not calls
