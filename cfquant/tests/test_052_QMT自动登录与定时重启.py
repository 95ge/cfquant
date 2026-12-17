"""QMT自动登录与定时重启的自动化回归测试。"""

import datetime
import json
import time
import threading
from types import SimpleNamespace

import pytest

from cfquant.tests.test_067_QMT策略网页配置接口 import web_config, login_credentials
from cfquant.tests.test_066_QMT策略部署与模式切换 import deployment
from cfquant.tests.test_127_项目管理SDK与HTTP接口 import service
from cfquant.qmt_credentials import QmtCredentialStore
from cfquant.trading_calendar import is_trading_day


@pytest.fixture
def scheduler(web_config, monkeypatch, tmp_path):
    web, config = web_config
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "schedule.json"))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {})
    row = {"account_key": "test", "account_id": "synthetic", "qmt_dir": str(tmp_path / "QMT"),
           "enabled": True, "qmt_auto_login": {"enabled": True, "restart_times": ["09:00"]}}
    config._data["account_configs"] = {"test": row}
    calls = []
    monkeypatch.setattr(web, "qmt_auto_login_restart_for_account",
                        lambda r, settings, reason: calls.append((r["account_key"], reason)) or {"restarted": True})
    return web, config, calls


def at(day, clock="09:00:00"):
    return time.strptime(day + " " + clock, "%Y-%m-%d %H:%M:%S")


@pytest.fixture
def login_health(scheduler, monkeypatch):
    web, config, calls = scheduler
    row = config._data["account_configs"]["test"]
    row["qmt_auto_login"]["auto_fill_credentials"] = True
    web._qmt_auto_login_update_session(row, dict(pid=123, login_state="logged_in", login_succeeded=True))
    monkeypatch.setattr(web, "QMT_PYTHON_RUNTIME_JOBS", {})
    monkeypatch.setattr(web, "_qmt_auto_login_paths", lambda directory: {"bin_dir": directory})
    monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda *args, **kwargs: [{"pid": 123}])
    recovery = web.QMT_STRATEGY_RECOVERY
    monkeypatch.setattr(recovery.manager, "jobs", {"job": dict(root=row["qmt_dir"], enabled=True, generation="one")})
    monkeypatch.setattr(recovery, "states", {"job": dict(pid=123, generation="one")})
    record = dict(account_id="synthetic", account_type=2, status=1)
    monkeypatch.setattr(web, "account_request", lambda *args, **kwargs: {"result": [record]})
    clock = [0]
    job = web.QmtAutoLoginRestartScheduler(clock=lambda: clock[0])

    def tick(seconds, wall="10:00:00"):
        clock[0] = seconds
        return job.run_pending(at("2026-10-19", wall))

    return web, row, calls, record, tick


def test_login_health_confirmation_interval_and_retry(login_health):
    web, row, calls, record, tick = login_health
    for seconds in (0, 1, 19, 20, 39):
        assert not tick(seconds)
    assert tick(40)
    for seconds in range(60, 160, 20):
        assert not tick(seconds)
    assert tick(160)
    assert calls == [("test", "login_health:account_unavailable")] * 2


@pytest.mark.parametrize("status", [0, 2, 4, 5, 6, 8, 9, None, False])
def test_login_health_transient_or_indeterminate_resets_count(login_health, status):
    web, row, calls, record, tick = login_health
    tick(0)
    tick(20)
    record["status"] = status
    tick(40)
    record["status"] = 3
    tick(60)
    tick(80)
    assert not calls
    assert tick(100)


def test_login_health_illegal_ip_resets_and_blocks_schedule(login_health):
    web, row, calls, record, tick = login_health
    tick(0)
    tick(20)
    status = web.QMT_STRATEGY_RECOVERY.states["job"]
    status["incident"] = {"dismissed": True, "handled": False}
    for seconds in (40, 60, 80):
        assert not tick(seconds)
    assert not tick(100, "09:00:00")
    status["incident"]["handled"] = True
    assert not tick(120)
    assert not tick(140)
    assert tick(160)
    assert tick(180, "09:04:00")
    assert calls[-1] == ("test", "scheduled:09:00")


def test_login_health_busy_recovery_and_breaks(login_health):
    web, row, calls, record, tick = login_health
    with web.QMT_STRATEGY_RECOVERY.run_lock:
        for seconds in (0, 20, 40):
            assert not tick(seconds)
    assert not tick(60, "11:30:00")
    assert not tick(80, "13:00:00")
    assert not tick(100, "13:00:20")
    assert not tick(120, "15:00:00")
    assert not calls


@pytest.mark.parametrize("state", ["challenge", "credential_error", "manual_login_required", "logging_in", "client_login"])
def test_login_health_does_not_interrupt_manual_or_active_login(login_health, state):
    web, row, calls, record, tick = login_health
    web._qmt_auto_login_update_session(row, {"login_state": state})
    for seconds in (0, 20, 40, 60):
        assert not tick(seconds)
    assert not calls


def test_login_health_live_confirmation_supersedes_old_timeout(login_health, monkeypatch):
    web, row, calls, record, tick = login_health
    web._qmt_auto_login_update_session(row, dict(login_state="timeout", login_succeeded=False))
    record["status"] = 0
    assert not tick(0)
    assert web._qmt_auto_login_saved_session(row)["login_succeeded"]
    monkeypatch.setattr(web, "account_request", lambda *args, **kwargs: {"result": []})
    for seconds in (20, 40, 60):
        assert not tick(seconds)
    assert not calls


def test_login_health_timeout_alone_is_not_logout(login_health, monkeypatch):
    web, row, calls, record, tick = login_health

    def timeout(*args, **kwargs):
        raise TimeoutError()

    monkeypatch.setattr(web, "account_request", timeout)
    for seconds in (0, 20, 40):
        assert not tick(seconds)
    web._qmt_auto_login_update_session(row, dict(login_state="network_error", login_succeeded=False))
    tick(60)
    tick(80)
    assert tick(100)
    assert calls == [("test", "login_health:login_failed")]


def test_weekend_and_holiday_skip_then_first_session_runs(scheduler):
    web, _, calls = scheduler
    job = web.QmtAutoLoginRestartScheduler()
    assert job.run_pending(at("2026-10-01")) == []
    assert job.run_pending(at("2026-10-04")) == []
    assert job.run_pending(at("2026-10-07")) == []
    assert job.run_pending(at("2026-10-08")) == [{"restarted": True}]
    assert calls == [("test", "scheduled:09:00")]


def test_schedule_deduplicates_directory_across_bindings_and_web_restarts(scheduler):
    web, config, calls = scheduler
    original = config._data["account_configs"]["test"]
    config._data["account_configs"]["other"] = dict(original, account_key="other", qmt_dir=original["qmt_dir"] + "/bin.x64")
    assert len(web.QmtAutoLoginRestartScheduler().run_pending(at("2026-10-19"))) == 1
    assert web.QmtAutoLoginRestartScheduler().run_pending(at("2026-10-19", "09:02:00")) == []
    assert len(calls) == 1


def test_failed_login_on_previous_day_does_not_block_next_trading_day(scheduler, monkeypatch):
    web, _, calls = scheduler
    def fail(row, settings, reason):
        calls.append(reason)
        raise RuntimeError("network failure")
    monkeypatch.setattr(web, "qmt_auto_login_restart_for_account", fail)
    job = web.QmtAutoLoginRestartScheduler()
    assert job.run_pending(at("2026-10-16"))[0]["error"]
    assert job.run_pending(at("2026-10-17")) == []
    assert job.run_pending(at("2026-10-19"))[0]["error"]
    assert len(calls) == 2


def test_catchup_is_bounded_and_disabled_bindings_do_not_restart(scheduler):
    web, config, calls = scheduler
    assert web.QmtAutoLoginRestartScheduler().run_pending(at("2026-10-19", "12:00:00")) == []
    config._data["account_configs"]["test"]["enabled"] = False
    assert web.QmtAutoLoginRestartScheduler().run_pending(at("2026-10-19")) == []
    config._data["account_configs"]["test"]["enabled"] = True
    assert len(web.QmtAutoLoginRestartScheduler().run_pending(at("2026-10-19", "09:04:00"))) == 1
    assert len(calls) == 1


def test_calendar_failure_never_kills_a_process(scheduler, monkeypatch):
    import cfquant.trading_calendar as calendar
    web, _, calls = scheduler
    monkeypatch.setattr(calendar, "is_trading_day", lambda day: (_ for _ in ()).throw(ValueError("outdated calendar")))
    with pytest.raises(ValueError, match="outdated"):
        web.QmtAutoLoginRestartScheduler().run_pending(at("2026-10-19"))
    assert calls == []


def test_china_calendar_does_not_treat_makeup_saturday_as_trading_day():
    assert not is_trading_day(datetime.date(2026, 10, 10))
    assert is_trading_day(datetime.date(2026, 10, 8))


def test_saved_password_is_encrypted_not_in_config_or_public_state(web_config, monkeypatch, tmp_path):
    import cfquant.qmt_credentials as credentials
    web, config = web_config
    monkeypatch.setattr(credentials, "_protect", lambda value, entropy: b"opaque-test-ciphertext")
    monkeypatch.setattr(credentials, "_unprotect", lambda value, entropy: b"synthetic-test-secret")
    options = {"enabled": True, "login_account": "test-login", "password": "synthetic-test-secret"}
    row = config.save_account_config("test-fund", qmt_dir=str(tmp_path / "QMT"), qmt_auto_login=options)
    assert row["qmt_auto_login"]["password_saved"]
    assert row["qmt_auto_login"]["restart_times"] == ["09:00"]
    for value in (row, config.snapshot(), config.account_configs(), config.setup_info()):
        assert "synthetic-test-secret" not in json.dumps(value)
        assert '"password"' not in json.dumps(value)
    assert "synthetic-test-secret" not in open(config.path, encoding="utf-8").read()
    store = QmtCredentialStore(config.path)
    assert "synthetic-test-secret" not in store.path.read_text(encoding="utf-8")
    assert store.password(str(tmp_path / "QMT/bin.x64"), "test-login") == "synthetic-test-secret"
    assert store.password(str(tmp_path / "QMT"), "different-login") == ""
    updated = config.save_account_config("test-fund", qmt_dir=str(tmp_path / "QMT"),
                                         qmt_auto_login={"login_account": "test-login", "password": ""})
    assert updated["qmt_auto_login"]["password_saved"]
    restored = web.WebRuntimeConfig(config.path, str(tmp_path / "reloaded.db"))
    assert restored.account_configs()[row["account_key"]]["qmt_auto_login"]["password_saved"]


def test_explicit_empty_schedule_stays_disabled(web_config, tmp_path, login_credentials):
    _, config = web_config
    row = config.save_account_config("test-fund", qmt_dir=str(tmp_path), qmt_auto_login={"enabled": True, "restart_times": [], **login_credentials})
    assert row["qmt_auto_login"]["restart_times"] == []


@pytest.mark.parametrize("environment", [None, "live", "simulation"])
def test_login_environment_survives_save_reload_and_partial_update(web_config, tmp_path, environment):
    web, config = web_config
    options = {"enabled": False}
    if environment is not None:
        options["login_environment"] = environment
    row = config.save_account_config("fixture", qmt_dir=str(tmp_path), qmt_auto_login=options)
    assert row["qmt_auto_login"]["login_environment"] == (environment or "live")
    reloaded = web.WebRuntimeConfig(config.path, config.settings_db_path)
    updated = reloaded.save_account_config("fixture", qmt_dir=str(tmp_path),
                                          qmt_auto_login={"restart_times": []})
    assert updated["qmt_auto_login"]["login_environment"] == (environment or "live")


@pytest.mark.parametrize("environment", ["", None, "paper", "LIVE"])
def test_invalid_login_environment_does_not_mutate_binding(web_config, tmp_path, environment):
    _, config = web_config
    before = config.snapshot()
    with pytest.raises(ValueError, match="登录环境"):
        config.save_account_config("fixture", qmt_dir=str(tmp_path),
                                   qmt_auto_login={"enabled": False, "login_environment": environment})
    assert config.snapshot() == before


@pytest.mark.parametrize("settings,match", [
    (None, "登录账号"),
    ({"enabled": True, "password": "synthetic-secret"}, "登录账号"),
    ({"enabled": True, "login_account": "fixture-login"}, "登录密码"),
    ({"enabled": True, "login_account": "fixture-login", "password_saved": True}, "登录密码"),
    ({"enabled": True, "login_account": "fixture-login", "password": 123}, "字符串"),
])
def test_missing_credentials_cannot_save_or_change_config(web_config, tmp_path, settings, match):
    _, config = web_config
    before = config.snapshot()
    with pytest.raises(ValueError, match=match):
        config.save_account_config("test-fund", qmt_dir=str(tmp_path / "QMT"), qmt_auto_login=settings)
    assert config.snapshot() == before
    assert not QmtCredentialStore(config.path).path.exists()


@pytest.mark.parametrize("endpoint", ["save_account_runtime_config", "initialize_web_setup"])
def test_validation_precedes_process_stop_and_setup_changes(web_config, monkeypatch, tmp_path, endpoint):
    web, config = web_config
    monkeypatch.setattr(web, "qmt_process_preflight", lambda **kw: pytest.fail("invalid request reached process preflight"))
    before = config.snapshot()
    with pytest.raises(ValueError, match="登录密码"):
        getattr(web, endpoint)({"account_id": "test-fund", "qmt_dir": str(tmp_path), "auto_close_qmt": True,
            "qmt_auto_login": {"enabled": True, "login_account": "fixture-login", "password_saved": True}})
    assert config.snapshot() == before


@pytest.mark.parametrize("change", ["account", "directory", "deleted_secret"])
def test_saved_password_must_match_actual_account_and_directory(web_config, tmp_path, login_credentials, change):
    _, config = web_config
    directory = str(tmp_path / "QMT")
    row = config.save_account_config("test-fund", qmt_dir=directory, qmt_auto_login=login_credentials)
    settings = dict(row["qmt_auto_login"])
    if change == "account":
        settings["login_account"] = "other-login"
    elif change == "directory":
        directory = str(tmp_path / "OtherQMT")
    else:
        QmtCredentialStore(config.path).path.unlink()
    before = config.snapshot()
    with pytest.raises(ValueError, match="登录密码"):
        config.save_account_config("test-fund", qmt_dir=directory, qmt_auto_login=settings)
    assert config.snapshot() == before


def test_disabling_auto_restart_needs_no_credentials(web_config):
    _, config = web_config
    row = config.save_account_config("test-fund", qmt_auto_login={"enabled": False}, qmt_strategy={"enabled": False})
    assert row["qmt_auto_login"] == {"enabled": False, "restart_times": [], "auto_fill_credentials": True, "auto_update": True, "login_environment": "live"}


def test_reenabling_auto_restart_defaults_to_nine(web_config, tmp_path, login_credentials):
    _, config = web_config
    config.save_account_config('test-fund', qmt_dir=str(tmp_path), qmt_auto_login={'enabled': False})
    row = config.save_account_config('test-fund', qmt_dir=str(tmp_path), qmt_auto_login=dict(login_credentials, enabled=True))
    assert row['qmt_auto_login']['restart_times'] == ['09:00']


def test_legacy_binding_cannot_restart_without_saved_credentials(web_config, monkeypatch, tmp_path):
    import cfquant.qmt_component_login as component
    web, _ = web_config
    monkeypatch.setattr(component, "verify_environment", lambda *args: pytest.fail("credentials must be checked first"))
    with pytest.raises(ValueError, match="登录密码"):
        web._qmt_component_login_preflight({"bin_dir": str(tmp_path)},
            {"enabled": True, "login_account": "fixture-login", "password_saved": True})


def test_saved_password_reveal_is_explicit_and_bound_to_saved_identity(web_config, tmp_path, login_credentials, monkeypatch):
    import cfquant.qmt_credentials as credentials
    web, config = web_config
    monkeypatch.setattr(credentials, "_unprotect", lambda value, entropy: b"synthetic-test-secret")
    row = config.save_account_config("test-fund", qmt_dir=str(tmp_path), qmt_auto_login=login_credentials)
    request = {"account_key": row["account_key"], "login_account": "fixture-login", "qmt_dir": str(tmp_path / "bin.x64")}
    assert web.reveal_account_qmt_password(request) == {"password": "synthetic-test-secret"}
    assert "synthetic-test-secret" not in json.dumps(config.snapshot())
    for changes in ({"login_account": "other-login"}, {"qmt_dir": str(tmp_path / "other")}, {"account_key": "missing"}):
        with pytest.raises(ValueError):
            web.reveal_account_qmt_password(dict(request, **changes))


def test_password_reveal_http_requires_auth_and_disables_caching(service, tmp_path, login_credentials, monkeypatch):
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen
    import cfquant.qmt_credentials as credentials
    monkeypatch.setattr(credentials, "_unprotect", lambda value, entropy: b"synthetic-test-secret")
    service.config.set_api_key('fixture-api-key')
    row = service.config.save_account_config('fixture-fund', qmt_dir=str(tmp_path), qmt_auto_login=login_credentials)
    url = service.runtime.base_url + '/api/account-config/qmt-password'
    body = json.dumps({'account_key': row['account_key'], 'login_account': 'fixture-login', 'qmt_dir': str(tmp_path)}).encode()
    request = Request(url, data=body, headers={'Content-Type': 'application/json'})
    with pytest.raises(HTTPError) as error:
        urlopen(request, timeout=5)
    assert error.value.code == 401
    assert b'synthetic-test-secret' not in error.value.read()
    request.add_header('X-API-Key', 'fixture-api-key')
    with urlopen(request, timeout=5) as response:
        assert response.headers['Cache-Control'] == 'no-store'
        assert json.load(response)['data']['password'] == 'synthetic-test-secret'


@pytest.mark.skipif(__import__("os").name != "nt", reason="Windows DPAPI")
def test_real_dpapi_round_trip(tmp_path):
    store = QmtCredentialStore(tmp_path / "web.json")
    store.save(str(tmp_path / "QMT"), "fixture-user", "synthetic-credential")
    assert "synthetic-credential" not in store.path.read_text(encoding="utf-8")
    assert store.password(str(tmp_path / "QMT"), "fixture-user") == "synthetic-credential"


@pytest.mark.parametrize("old_process_remains", [False, True])
@pytest.mark.parametrize("active_job", [False, True])
@pytest.mark.parametrize("explicit_restart", [False, True])
def test_restart_stops_old_process_before_starting_and_queueing_login(web_config, monkeypatch, tmp_path, old_process_remains, active_job, explicit_restart):
    web, config = web_config
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {})
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    calls = []
    running = [{'pid': 123}]
    paths = {"bin_dir": str(tmp_path / "QMT/bin.x64"), "exe_path": "fixture.exe"}
    if active_job:
        web.QMT_COMPONENT_JOBS[web._qmt_component_job_key(paths['bin_dir'])] = SimpleNamespace(is_alive=lambda: True, qmt_pid=123)
    monkeypatch.setattr(web, "_qmt_auto_login_paths", lambda directory: paths)
    monkeypatch.setattr(web, "_qmt_component_login_preflight", lambda *args: None)
    def stop(*args, **kwargs):
        calls.append('stop')
        if not old_process_remains:
            running.clear()
        return {}
    monkeypatch.setattr(web, "_qmt_auto_login_stop_xtitclient", stop)
    monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda directory, **kwargs: list(running))
    monkeypatch.setattr(web, "QMT_STRATEGIES", SimpleNamespace(
        prepare_for_start=lambda directory: calls.append(("deploy", directory))))
    monkeypatch.setattr(web, "_qmt_auto_login_start_xtitclient", lambda *a, **k: calls.append("start") or {"pid": 456})
    monkeypatch.setattr(web, "_qmt_queue_component_login", lambda row, p, pid: calls.append(("login", pid)))
    row = {"account_id": "fixture", "qmt_dir": paths["bin_dir"], "qmt_auto_login": {"enabled": True}}
    result = web.qmt_auto_login_apply_for_account(row, restart=explicit_restart)
    if active_job and not explicit_restart:
        assert calls == []  # Duplicate startup waits; an explicit restart must terminate it.
        assert result['login_state'] == 'logging_in'
    elif old_process_remains:
        assert result["error"]
        assert calls == ["stop"]
    else:
        assert calls == ["stop", ("deploy", paths["bin_dir"]), "start", ("login", 456)]
        assert result["login_state"] == "logging_in"


def test_failed_offline_deployment_blocks_launch_and_login(web_config, monkeypatch, tmp_path):
    web, _ = web_config
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {})
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    paths = {"bin_dir": str(tmp_path / "QMT/bin.x64"), "exe_path": "fixture.exe"}
    monkeypatch.setattr(web, "_qmt_auto_login_paths", lambda directory: paths)
    monkeypatch.setattr(web, "_qmt_component_login_preflight", lambda *args: None)
    monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda *args, **kwargs: [])
    def prepare(directory):
        assert directory == paths["bin_dir"]
        raise RuntimeError("deployment write failed")
    monkeypatch.setattr(web, "QMT_STRATEGIES", SimpleNamespace(prepare_for_start=prepare))
    monkeypatch.setattr(web, "_qmt_auto_login_start_xtitclient", lambda *a, **k: pytest.fail("must not launch"))
    monkeypatch.setattr(web, "_qmt_queue_component_login", lambda *a: pytest.fail("must not log in"))
    result = web.qmt_auto_login_apply_for_account({"account_id": "fixture", "qmt_dir": paths["bin_dir"],
                                                  "qmt_auto_login": {"enabled": True}})
    assert "deployment write failed" in result["error"]
    assert not result["started"] and not result["configured"]


@pytest.mark.parametrize("auto_fill", [True, False])
@pytest.mark.parametrize("restart", [True, False])
def test_first_login_without_model_key_launches_and_reports_pending_deployment(
        web_config, deployment, monkeypatch, tmp_path, auto_fill, restart):
    web, _ = web_config
    manager, row, infos, running, root = deployment
    (root / "config" / "indexUserConfig.xml").write_text(
        '<ICUserConfigFile><FormulaCatalog/><strategyTrade/></ICUserConfigFile>', encoding="utf-8")
    manager.configure(row, infos)
    row["qmt_auto_login"] = {"enabled": True, "auto_fill_credentials": auto_fill, "auto_update": True}
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {})
    monkeypatch.setattr(web, "QMT_STRATEGIES", manager)
    paths = {"bin_dir": str(root / "bin.x64"), "exe_path": "fixture.exe"}
    monkeypatch.setattr(web, "_qmt_auto_login_paths", lambda _: paths)
    monkeypatch.setattr(web, "_qmt_component_login_preflight", lambda *a: None)
    monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda *a, **k: [])
    monkeypatch.setattr(web, "_qmt_auto_login_stop_xtitclient", lambda *a, **k: {})
    calls = []
    monkeypatch.setattr(web, "_qmt_auto_login_start_xtitclient", lambda *a, **k: calls.append("start") or {"pid": 456})
    monkeypatch.setattr(web, "_qmt_queue_component_login", lambda *a: calls.append("login"))
    result = web.qmt_auto_login_apply_for_account(row, restart=restart)
    assert result["configured"] and not result.get("error")
    assert result["strategy_deploy_deferred"]
    assert calls == ["start", "login"]
    session = web._qmt_auto_login_saved_session(row)
    assert session["strategy_deploy_deferred"] and not session["error"]
    assert "首次登录" in session["message"]


def test_worker_records_success_and_supplies_saved_password_only_on_request(web_config, monkeypatch, tmp_path):
    import cfquant.qmt_component_login as component
    web, config = web_config
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    row = {"account_id": "fixture", "qmt_auto_login": {"login_account": "fixture-login"}}
    monkeypatch.setattr(web, 'QMT_COMPONENT_JOBS', {web._qmt_component_job_key(str(tmp_path)): threading.current_thread()})
    web._qmt_auto_login_update_session(row, {"pid": 456})
    monkeypatch.setattr(QmtCredentialStore, "password", lambda *a: "synthetic-credential")
    def login(directory, account, password_provider, expected_pid, startup_timeout, should_cancel, on_wait,
              login_environment, trading_account, account_type):
        assert (login_environment, trading_account, account_type) == ("live", "fixture", "STOCK")
        assert expected_pid == 456 and account == "fixture-login"
        assert startup_timeout is None and not should_cancel()
        on_wait("waiting_ready")
        waiting = web._qmt_auto_login_saved_session(row)
        assert waiting["state"] == waiting["login_state"] == "logging_in"
        assert waiting["login_phase"] == "waiting_ready" and not waiting["error"]
        assert "版本检查" in waiting["message"]
        assert password_provider() == "synthetic-credential"
        return {"outcome": "logged_in", "login_succeeded": True, "attempts": ["provided"]}
    monkeypatch.setattr(component, "login_running_qmt", login)
    web._qmt_component_login_worker(row, {"bin_dir": str(tmp_path)}, 456, config.path)
    state = web._qmt_auto_login_saved_session(row)
    assert state["login_succeeded"]
    assert state["login_phase"] == ""
    assert "synthetic-credential" not in json.dumps(state)


def test_web_records_native_worker_failure_with_repair_hint(web_config, monkeypatch, tmp_path):
    import cfquant.qmt_component_login as component
    from cfquant.qmt_native_worker import QmtAutomationError
    web, config = web_config
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    row = {"account_id": "fixture", "qmt_auto_login": {"login_account": "fixture-login"}}
    key = web._qmt_component_job_key(str(tmp_path))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {key: threading.current_thread()})
    web._qmt_auto_login_update_session(row, {"pid": 456})
    def login(*a, **kw):
        raise QmtAutomationError("Frida native worker unavailable; install frida==17.16.4")
    monkeypatch.setattr(component, "login_running_qmt", login)
    web._qmt_component_login_worker(row, {"bin_dir": str(tmp_path)}, 456, config.path)
    state = web._qmt_auto_login_saved_session(row)
    assert state["login_state"] == "component_unavailable"
    assert "17.16.4" in state["error"]
    assert not state["login_succeeded"]
    assert key not in web.QMT_COMPONENT_JOBS


def test_scheduled_restart_is_not_skipped_by_an_old_login_task(scheduler, monkeypatch):
    web, config, calls = scheduler
    row = config._data['account_configs']['test']
    job = SimpleNamespace(is_alive=lambda: True, qmt_pid=123)
    monkeypatch.setattr(web, 'QMT_COMPONENT_JOBS', {web._qmt_component_job_key(row['qmt_dir']): job})
    assert web.QmtAutoLoginRestartScheduler().run_pending(at('2026-10-19')) == [{'restarted': True}]
    assert calls == [('test', 'scheduled:09:00')]


def test_old_login_worker_cannot_clear_or_overwrite_a_new_job(web_config, monkeypatch, tmp_path):
    import cfquant.qmt_component_login as component
    web, config = web_config
    monkeypatch.setattr(web, 'QMT_AUTO_LOGIN_STATE_FILE', str(tmp_path / 'sessions.json'))
    key = web._qmt_component_job_key(str(tmp_path))
    new_job = SimpleNamespace(is_alive=lambda: True)
    monkeypatch.setattr(web, 'QMT_COMPONENT_JOBS', {key: new_job})
    row = {'account_id': 'fixture'}
    web._qmt_auto_login_update_session(row, {'pid': 456, 'message': 'new login in progress'})
    def login(*args, should_cancel, on_wait, **kwargs):
        assert should_cancel()
        on_wait("waiting_ready")
        return {'outcome': 'cancelled', 'login_succeeded': False}
    monkeypatch.setattr(component, 'login_running_qmt', login)
    # Even if Windows reuses a PID, ownership of the job distinguishes the workers.
    web._qmt_component_login_worker(row, {'bin_dir': str(tmp_path)}, 456, config.path)
    assert web.QMT_COMPONENT_JOBS[key] is new_job
    assert web._qmt_auto_login_saved_session(row)['message'] == 'new login in progress'


@pytest.mark.parametrize("change", ["disabled", "new_pid", "auto_fill_disabled"])
def test_waiting_login_worker_stops_without_overwriting_changed_session(web_config, monkeypatch, tmp_path, change):
    import cfquant.qmt_component_login as component
    web, config = web_config
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    key = web._qmt_component_job_key(str(tmp_path))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {key: threading.current_thread()})
    row = {"account_id": "fixture"}
    web._qmt_auto_login_update_session(row, {"pid": 456, "enabled": True})
    def login(*args, should_cancel, on_wait, **kwargs):
        assert not should_cancel()
        updates = {"enabled": False} if change == "disabled" else (
            {"auto_fill_credentials": False} if change == "auto_fill_disabled" else {"pid": 789})
        web._qmt_auto_login_update_session(row, dict(updates, message="changed"))
        assert should_cancel()
        on_wait("waiting_ready")
        return {"outcome": "cancelled", "login_succeeded": False}
    monkeypatch.setattr(component, "login_running_qmt", login)
    web._qmt_component_login_worker(row, {"bin_dir": str(tmp_path)}, 456, config.path)
    assert key not in web.QMT_COMPONENT_JOBS
    assert web._qmt_auto_login_saved_session(row)["message"] == "changed"


def test_force_stop_targets_exact_directory_and_waits_for_exit(web_config, monkeypatch, tmp_path):
    web, _ = web_config
    paths = {'bin_dir': str(tmp_path / 'target'), 'exe_path': str(tmp_path / 'target/XtItClient.exe')}
    target = SimpleNamespace(info={'pid': 123, 'name': 'XtItClient.exe'}, exe=lambda: paths['exe_path'])
    other = SimpleNamespace(info={'pid': 987, 'name': 'XtItClient.exe'}, exe=lambda: str(tmp_path / 'other/XtItClient.exe'))
    remaining = [target, other]
    monkeypatch.setattr(web, '_qmt_auto_login_paths', lambda directory: paths)
    monkeypatch.setattr(web.psutil, 'process_iter', lambda attrs: list(remaining))
    commands = []
    def terminate(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stdout='', stderr='')
    monkeypatch.setattr(web.subprocess, 'run', terminate)
    def sleep(_):
        assert commands  # Exit is asynchronous, after the termination request.
        remaining.remove(target)
    monkeypatch.setattr(web.time, 'sleep', sleep)
    result = web._qmt_auto_login_stop_xtitclient({}, paths, session={'pid': 987})
    assert result['exit_confirmed'] and result['requested_pids'] == [123]
    if web.os.name == 'nt':
        assert commands == [['taskkill', '/PID', '123', '/T', '/F']]
    assert remaining == [other]


def test_process_query_failure_aborts_restart_before_launch(web_config, monkeypatch, tmp_path):
    web, _ = web_config
    monkeypatch.setenv('CFQUANT_QMT_AUTO_START', 'saved')
    monkeypatch.setattr(web, 'QMT_AUTO_LOGIN_STATE_FILE', str(tmp_path / 'sessions.json'))
    monkeypatch.setattr(web, '_qmt_component_login_preflight', lambda *a: None)
    monkeypatch.setattr(web, '_qmt_auto_login_paths', lambda directory: {'bin_dir': str(tmp_path), 'exe_path': 'fixture.exe'})
    def denied(*args, **kwargs):
        raise RuntimeError('cannot verify process exit')
    monkeypatch.setattr(web, '_qmt_auto_login_processes', denied)
    monkeypatch.setattr(web, '_qmt_auto_login_start_xtitclient', lambda *a, **kw: pytest.fail('must not launch'))
    result = web.qmt_auto_login_restart_for_account({'account_id': 'fixture', 'qmt_dir': str(tmp_path)})
    assert 'cannot verify process exit' in result['error']


def test_force_stop_times_out_if_process_does_not_exit(web_config, monkeypatch, tmp_path):
    web, _ = web_config
    clock = [0.0]
    monkeypatch.setattr(web, 'time', SimpleNamespace(monotonic=lambda: clock[0], sleep=lambda seconds: clock.__setitem__(0, clock[0] + seconds)))
    monkeypatch.setattr(web, '_qmt_auto_login_processes', lambda *a, **kw: [{'pid': 123}])
    monkeypatch.setattr(web.subprocess, 'run', lambda *a, **kw: SimpleNamespace(returncode=5, stdout='', stderr='access denied'))
    with pytest.raises(RuntimeError, match='旧 QMT 进程未完全退出'):
        web._qmt_auto_login_stop_xtitclient({}, {'bin_dir': str(tmp_path)})
    assert 8 <= clock[0] < 9


def test_client_login_setting_survives_save_reload_and_partial_updates(web_config, tmp_path):
    web, config = web_config
    options = {"enabled": True, "auto_fill_credentials": False, "auto_update": True, "restart_times": ["09:15"], "login_environment": "live"}
    row = config.save_account_config("fixture", qmt_dir=str(tmp_path), qmt_auto_login=options)
    assert row["qmt_auto_login"] == options
    assert not QmtCredentialStore(config.path).path.exists()
    config = web.WebRuntimeConfig(config.path, config.settings_db_path)
    assert config.account_configs()[row["account_key"]]["qmt_auto_login"] == options
    updated = config.save_account_config("fixture", qmt_dir=str(tmp_path), qmt_auto_login={"restart_times": ["10:00"]})
    assert updated["qmt_auto_login"] == dict(options, restart_times=["10:00"])
    with pytest.raises(ValueError, match="登录账号"):
        config.save_account_config("fixture", qmt_dir=str(tmp_path), qmt_auto_login={"auto_fill_credentials": True})
    with pytest.raises(ValueError, match="QMT 目录"):
        config.save_account_config("other", qmt_auto_login=options)


def test_disabling_fill_keeps_saved_secret_without_replacing_or_decrypting_it(web_config, tmp_path, login_credentials, monkeypatch):
    _, config = web_config
    row = config.save_account_config("fixture", qmt_dir=str(tmp_path), qmt_auto_login=login_credentials)
    def forbidden(*args, **kwargs):
        pytest.fail("client login must not decrypt or replace saved credentials")
    monkeypatch.setattr(QmtCredentialStore, "password", forbidden)
    monkeypatch.setattr(QmtCredentialStore, "save", forbidden)
    updated = config.save_account_config("fixture", qmt_dir=str(tmp_path),
        qmt_auto_login={"auto_fill_credentials": False, "password": "unused-synthetic-secret"})
    assert updated["qmt_auto_login"]["password_saved"] is True
    assert updated["qmt_auto_login"]["login_account"] == row["qmt_auto_login"]["login_account"]
    assert "unused-synthetic-secret" not in json.dumps(config.snapshot())


@pytest.mark.parametrize("entry", ["save", "manual", "startup", "scheduled"])
def test_client_login_starts_qmt_with_update_monitor_without_credentials(web_config, tmp_path, monkeypatch, entry):
    web, config = web_config
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    options = {"enabled": True, "auto_fill_credentials": False, "restart_times": ["09:00"]}
    row = config.save_account_config("fixture", qmt_dir=str(tmp_path), qmt_auto_login=options)
    paths = {"bin_dir": str(tmp_path), "exe_path": "fixture.exe"}
    key = web._qmt_component_job_key(str(tmp_path))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {key: SimpleNamespace(is_alive=lambda: True, qmt_pid=123)})
    running = [{"pid": 123}]
    calls = []
    def forbidden(*args, **kwargs):
        pytest.fail("client login must not check native login dependencies or inject credentials")
    def stop(*args, **kwargs):
        calls.append("stop")
        assert key not in web.QMT_COMPONENT_JOBS
        running.clear()
    monkeypatch.setattr(web, "_qmt_auto_login_paths", lambda directory: paths)
    monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda *a, **kw: list(running))
    monkeypatch.setattr(web, "_qmt_auto_login_stop_xtitclient", stop)
    monkeypatch.setattr(web, "_qmt_auto_login_start_xtitclient", lambda *a, **kw: calls.append("start") or {"pid": 456})
    monkeypatch.setattr(web, "_qmt_component_login_preflight", forbidden)
    def queue_update_monitor(binding, paths, pid):
        assert binding['qmt_auto_login']['auto_update'] is True
        assert binding['qmt_auto_login']['auto_fill_credentials'] is False
        calls.append('updates')
    monkeypatch.setattr(web, "_qmt_queue_component_login", queue_update_monitor)
    monkeypatch.setattr(QmtCredentialStore, "password", forbidden)
    if entry == "save":
        result = web.qmt_auto_login_apply_for_account(row)
    elif entry == "manual":
        result = web.qmt_auto_login_restart_for_account(row)
    elif entry == "startup":
        result = web.start_configured_qmt_on_web_startup()[0]
    else:
        result = web.QmtAutoLoginRestartScheduler().run_pending(at("2026-10-19"))[0]
    assert calls == ["stop", "start", "updates"]
    assert result["configured"] and not result["auto_fill_credentials"]
    assert result["login_state"] == "client_login" and not result.get("login_succeeded")
    session = web._qmt_auto_login_saved_session(row)
    assert session["login_state"] == "client_login" and not session["login_succeeded"]
    assert "未自动填写" in session["message"] and not session["error"]


def test_disabling_fill_cancels_old_worker_even_when_launch_is_deferred(web_config, tmp_path, monkeypatch):
    web, _ = web_config
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    monkeypatch.setattr(web, "QMT_AUTO_LOGIN_STATE_FILE", str(tmp_path / "sessions.json"))
    key = web._qmt_component_job_key(str(tmp_path))
    monkeypatch.setattr(web, "QMT_COMPONENT_JOBS", {key: threading.current_thread()})
    row = {"account_id": "fixture", "qmt_dir": str(tmp_path),
           "qmt_auto_login": {"enabled": True, "auto_fill_credentials": False}}
    result = web.qmt_auto_login_apply_for_account(row, strategy_deploy={"targets": [{"state": "waiting_exit"}]})
    assert result["deferred"] and key not in web.QMT_COMPONENT_JOBS
    assert "已关闭自动输入" in result["reminder"]
