"""QMT策略网页配置接口的自动化回归测试。"""

import os

import pytest


@pytest.fixture
def web_config(tmp_path, monkeypatch):
    monkeypatch.setenv("CFQUANT_RUNTIME_DIR", str(tmp_path / "runtime"))
    from cfquant import runtime_services as web
    config = web.WebRuntimeConfig(str(tmp_path / "web.json"), str(tmp_path / "settings.db"))
    monkeypatch.setattr(web, "WEB_CONFIG", config)
    return web, config


@pytest.fixture
def login_credentials(monkeypatch):
    import cfquant.qmt_credentials as credentials
    monkeypatch.setattr(credentials, "_protect", lambda value, entropy: b"opaque-test-ciphertext")
    return {"login_account": "fixture-login", "password": "synthetic-test-secret"}


def test_initialize_web_setup_can_skip_optional_admin_registration(web_config, monkeypatch, tmp_path):
    web, config = web_config
    monkeypatch.setattr(web, "auto_deploy_qmt_core_for_account", lambda *args, **kwargs: {
        "summary": {"ok": True},
        "results": [],
    })
    monkeypatch.setattr(web, "write_qmt_bridge_identity", lambda row: {"written": True, "path": "fake"})
    monkeypatch.setattr(web, "write_qmt_market_bridge_identities", lambda row: [])
    monkeypatch.setattr(web, "configure_account_qmt_strategies", lambda row, identity: {})
    monkeypatch.setattr(web, "qmt_auto_login_apply_for_account", lambda row, request=None, **kwargs: {
        "enabled": False,
    })
    monkeypatch.setattr(web, "ensure_account_runtime", lambda mode: {"mode": mode})

    data = web.initialize_web_setup({"qmt_auto_login": {"enabled": False},
        "account_id": "1000000001",
        "qmt_dir": str(tmp_path / "bin.x64"),
        "web_auth_enabled": False,
    })

    assert config.web_auth_enabled() is False
    assert data["server_access"]["web_auth_enabled"] is False
    assert data["web_auth"]["configured"] is False
    assert data["web_auth"]["username"] == ""
    assert data["setup"]["setup_required"] is False


@pytest.mark.parametrize('alias', ['bin.x64', 'python', ''])
def test_web_startup_starts_saved_qmt_bindings_once(web_config, monkeypatch, tmp_path, alias):
    web, config = web_config
    # This case exercises the saved policy, independently of a launcher's
    # global auto-start override. The login action below is fully mocked.
    monkeypatch.setenv("CFQUANT_QMT_AUTO_START", "saved")
    qmt_dir = tmp_path / "qmt" / "bin.x64"
    config._data["account_configs"] = {
        "one": {
            "account_id": "1001",
            "account_type": "STOCK",
            "enabled": True,
            "qmt_dir": str(qmt_dir),
            "qmt_auto_login": {"enabled": True},
        },
        "two": {
            "account_id": "1002",
            "account_type": "STOCK",
            "enabled": True,
            "qmt_dir": str(qmt_dir.parent / alias),
            "qmt_auto_login": {"enabled": True},
        },
    }
    calls = []
    monkeypatch.setattr(web, "qmt_auto_login_apply_for_account", lambda row, request=None, **kwargs: calls.append((row["account_id"], kwargs)) or {"started": True})

    result = web.start_configured_qmt_on_web_startup()

    assert len(result) == 1
    assert calls == [("1001", {"restart": False, "reason": "web_startup"})]


def test_initialize_web_setup_persists_custom_python_environment(web_config, monkeypatch, tmp_path):
    web, config = web_config
    installs = []
    monkeypatch.setattr(web, "install_python_sdk", lambda executable: installs.append(executable))
    python_exe = tmp_path / "python.exe"
    python_exe.write_bytes(b"")
    monkeypatch.setattr(web, "auto_deploy_qmt_core_for_account", lambda *args, **kwargs: {"summary": {"ok": True}, "results": []})
    monkeypatch.setattr(web, "write_qmt_bridge_identity", lambda row: {"written": True})
    monkeypatch.setattr(web, "write_qmt_market_bridge_identities", lambda row: [])
    monkeypatch.setattr(web, "configure_account_qmt_strategies", lambda row, identity: {})
    monkeypatch.setattr(web, "qmt_auto_login_apply_for_account", lambda row, request=None, **kwargs: {"enabled": False})
    monkeypatch.setattr(web, "ensure_account_runtime", lambda mode: {"mode": mode})
    result = web.initialize_web_setup({"qmt_auto_login": {"enabled": False},
        "account_id": "1000000001",
        "python_environment": {"mode": "custom", "python_executable": str(python_exe)},
        "qmt_dir": str(tmp_path / "bin.x64"),
        "web_auth_enabled": False,
    })
    assert result["python_environment"]["mode"] == "custom"
    assert config.python_executable() == str(python_exe)
    assert installs == [str(python_exe)]
    assert web.PIPE_HUB._python_exe() == web.sys.executable


def test_sdk_install_failure_preserves_settings(web_config, monkeypatch, tmp_path):
    web, config = web_config
    executable = tmp_path / "python.exe"
    executable.touch()
    def fail(*args, **kwargs):
        return {"ok": False, "output": "test pip failure"}
    monkeypatch.setattr(web._editable_install, "_run_pip_command", fail)
    monkeypatch.setattr(web._editable_install, "_dependency_inventory", lambda *args: [])
    with pytest.raises(RuntimeError, match="test pip failure"):
        web.save_python_environment({"mode": "custom", "python_executable": str(executable)})
    assert config.python_environment_info()["mode"] == "default"
    assert web.runtime_python_executable() == web.sys.executable


def test_sdk_settings_install_into_target_only(web_config, monkeypatch, tmp_path):
    web, config = web_config
    executable = tmp_path / "python.exe"
    executable.touch()
    calls = []
    def requirements(root, python_exe, **kwargs):
        assert python_exe == str(executable)
        return {"ok": True, "skipped": True}
    monkeypatch.setattr(web._editable_install, "run_requirements_install", requirements)
    def install(command, root, **kwargs):
        calls.append(command)
        return {"ok": True}
    monkeypatch.setattr(web._editable_install, "_run_pip_command", install)
    web.save_python_environment({"mode": "custom", "python_executable": str(executable)})
    assert calls[0][:4] == [str(executable), "-m", "pip", "install"]
    assert "--no-deps" in calls[0]
    assert web.runtime_python_executable() == web.sys.executable
    assert config.python_environment_info()["runtime_executable"] == web.sys.executable
    web.save_python_environment({"mode": "default"})
    assert len(calls) == 1


def test_web_reload_info_uses_target_port_and_preserves_previous_listener(web_config, monkeypatch):
    web, _ = web_config
    monkeypatch.setattr(web, "WEB_BOUND_HOST", "127.0.0.1")
    monkeypatch.setattr(web, "WEB_BOUND_PORT", 8765)
    monkeypatch.setattr(web, "server_access_info", lambda: {
        "configured_host": "0.0.0.0",
        "configured_port": 9876,
        "next_url": "http://127.0.0.1:9876/",
    })

    info = web.web_reload_info(reason="settings")

    assert info["host"] == "0.0.0.0"
    assert info["port"] == 9876
    assert info["previous_host"] == "127.0.0.1"
    assert info["previous_port"] == 8765


def test_spawn_reloaded_web_server_preserves_host_port_and_wait_env(web_config, monkeypatch, tmp_path):
    web, _ = web_config
    calls = []

    class FakePopen:
        pid = 4321

        def __init__(self, command, **kwargs):
            calls.append((command, kwargs))

    monkeypatch.setattr(web.subprocess, "Popen", FakePopen)
    monkeypatch.setattr(web, "LOG_DIR", str(tmp_path))
    monkeypatch.setattr(web, "STATE_DIR", str(tmp_path))

    result = web.spawn_reloaded_web_server({
        "host": "0.0.0.0",
        "port": 9876,
        "next_url": "http://127.0.0.1:9876/",
    })

    assert result["pid"] == 4321
    command, kwargs = calls[0]
    assert command[0]
    if web.os.name == "nt" and os.path.isfile(os.path.join(web.BASE_DIR, "restart_cfquant.bat")):
        assert command[0].lower().endswith(("cmd.exe", "wscript.exe"))
        if command[0].lower().endswith("wscript.exe"):
            assert command[1].endswith("run_hidden_batch.vbs")
            assert command[2].endswith("restart_cfquant.bat")
        else:
            assert command[1:3] == ["/d", "/c"]
            assert command[3] == "call"
            assert command[4].endswith("restart_cfquant.bat")
    else:
        assert command[1].endswith("cfquant_web_server.py")
        assert command[command.index("--host") + 1] == "0.0.0.0"
        assert command[command.index("--port") + 1] == "9876"
    env = kwargs["env"]
    assert env["CFQUANT_WEB_HOST"] == "0.0.0.0"
    assert env["CFQUANT_WEB_PORT"] == "9876"
    assert env[web.WEB_RELOAD_WAIT_HOST_ENV] == "0.0.0.0"
    assert env[web.WEB_RELOAD_WAIT_PORT_ENV] == "9876"
    if web.os.name == "nt" and os.path.isfile(os.path.join(web.BASE_DIR, "restart_cfquant.bat")):
        assert env["CFQUANT_RESTART_NO_PAUSE"] == "1"
        assert env["CFQUANT_START_NO_PAUSE"] == "1"


def test_web_persists_strategy_flags_and_preserves_them_for_older_clients(web_config, tmp_path):
    web, config = web_config
    row = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path), qmt_strategy={
        "enabled": True, "live": True, "autorun": False})
    saved = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path), display_name="Updated")
    assert saved["qmt_strategy"] == row["qmt_strategy"]
    reloaded = web.WebRuntimeConfig(config.path, config.settings_db_path)
    assert reloaded.account_configs()[row["account_key"]]["qmt_strategy"] == row["qmt_strategy"]


def test_new_binding_defaults_strategy_to_live_mode(web_config, tmp_path):
    _, config = web_config
    row = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path),
                                     qmt_strategy={"enabled": True})
    assert row["qmt_strategy"]["live"] is True


def test_new_binding_defaults_qmt_auto_login_to_enabled(web_config, tmp_path, login_credentials):
    _, config = web_config
    row = config.save_account_config("1000000001", qmt_dir=str(tmp_path), qmt_auto_login=login_credentials)
    assert row["qmt_auto_login"] == {"enabled": True, "restart_times": ["09:00"],
                                     "login_account": "fixture-login", "password_saved": True, "auto_fill_credentials": True, "auto_update": True, "login_environment": "live"}


def test_binding_preserves_explicitly_disabled_qmt_auto_login(web_config, tmp_path):
    _, config = web_config
    config.save_account_config(
        "1000000001",
        qmt_dir=str(tmp_path),
        qmt_auto_login={"enabled": False},
    )
    row = config.save_account_config("1000000001", qmt_dir=str(tmp_path))
    assert row["qmt_auto_login"] == {"enabled": False, "restart_times": [], "auto_fill_credentials": True, "auto_update": True, "login_environment": "live"}


@pytest.mark.parametrize("account_type", ["STOCK", "CREDIT"])
def test_first_binding_defaults_to_persisted_data_provider(web_config, tmp_path, account_type):
    web, config = web_config
    settings = {"qmt_auto_login": {"enabled": False}, "qmt_dir": str(tmp_path)}
    first = config.save_account_config("0000000001", account_type=account_type, **settings)
    assert first["data_provider"] is True
    reloaded = web.WebRuntimeConfig(config.path, config.settings_db_path)
    setup = reloaded.setup_info()
    assert setup["data_provider_account_key"] == first["account_key"]
    assert setup["data_provider_account_id"] == "0000000001"
    assert setup["data_provider_account_type"] == account_type
    assert reloaded.account_configs()[first["account_key"]]["data_provider"] is True

    second = reloaded.save_account_config("0000000002", **settings)
    assert second["data_provider"] is False
    updated = reloaded.save_account_config("0000000001", account_type=account_type,
                                          display_name="Updated", **settings)
    assert updated["data_provider"] is True
    assert reloaded.data_provider_account_key() == first["account_key"]

    reloaded.save_account_config("0000000002", data_provider=True, **settings)
    updated = reloaded.save_account_config("0000000001", account_type=account_type, **settings)
    assert updated["data_provider"] is False
    assert reloaded.data_provider_account_key() == second["account_key"]


@pytest.mark.parametrize("overrides", [{"data_provider": False}, {"enabled": False},
                                       {"enabled": False, "data_provider": True}])
def test_binding_data_provider_default_respects_opt_out_and_disabled(web_config, tmp_path, overrides):
    web, config = web_config
    settings = {"qmt_auto_login": {"enabled": False}, "qmt_dir": str(tmp_path)}
    first = config.save_account_config("0000000001", **settings, **overrides)
    assert first["data_provider"] is False
    reloaded = web.WebRuntimeConfig(config.path, config.settings_db_path)
    updated = reloaded.save_account_config("0000000001", enabled=first["enabled"], **settings)
    assert updated["data_provider"] is False
    second = reloaded.save_account_config("0000000002", **settings)
    assert second["data_provider"] is False
    assert reloaded.data_provider_account_key() == ""


def test_same_qmt_same_fund_has_one_mode_across_path_aliases_and_bindings(web_config, tmp_path):
    web, config = web_config
    first = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, bridge_id="first", qmt_dir=str(tmp_path), data_provider=True, mode="ctypes")
    other = config.save_account_config("1000000002", qmt_auto_login={"enabled": False}, bridge_id="other", qmt_dir=str(tmp_path))
    second = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, bridge_id="second", qmt_dir=str(tmp_path / "bin.x64"), mode="lite")
    rows = config.account_configs()
    assert rows[first["account_key"]]["enabled"] is False
    assert rows[first["account_key"]]["data_provider"] is False
    assert config.account_pairs()[first["account_key"]]["enabled"] is False
    assert rows[second["account_key"]]["enabled"] is True
    assert rows[other["account_key"]]["enabled"] is True
    assert config.setup_info()["default_account_key"] != first["account_key"]


def test_set_data_provider_returns_complete_account_payload(web_config, tmp_path, monkeypatch):
    web, config = web_config
    first = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, bridge_id="first", qmt_dir=str(tmp_path), data_provider=True)
    second = config.save_account_config("8885060548", qmt_auto_login={"enabled": False}, bridge_id="default", qmt_dir=str(tmp_path / "guojin"))
    monkeypatch.setattr(web.ACCOUNT_CACHE, "prime_configured_accounts", lambda: None)
    monkeypatch.setattr(web.STATUS_MONITOR, "wake", lambda: None)
    monkeypatch.setattr(web.CALLBACKS, "refresh_channels", lambda channels: None)

    data = web.set_data_provider({"account_key": second["account_key"]})

    assert data["setup"]["data_provider_account_key"] == second["account_key"]
    assert data["account"]["account_id"] == "8885060548"
    assert data["account_configs"][first["account_key"]]["data_provider"] is False
    assert data["account_configs"][second["account_key"]]["data_provider"] is True
    assert data["bridges"]["default"]["python_dir"] == str(tmp_path / "guojin")


def test_disabled_account_cannot_be_set_as_data_provider(web_config, tmp_path, monkeypatch):
    web, config = web_config
    disabled = config.save_account_config("8885060548", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path), enabled=False)
    monkeypatch.setattr(web.ACCOUNT_CACHE, "prime_configured_accounts", lambda: None)
    monkeypatch.setattr(web.STATUS_MONITOR, "wake", lambda: None)
    monkeypatch.setattr(web.CALLBACKS, "refresh_channels", lambda channels: None)

    with pytest.raises(ValueError, match="disabled account"):
        web.set_data_provider({"account_key": disabled["account_key"]})


def test_advanced_mode_cannot_use_two_aliases_for_one_qmt(web_config, tmp_path):
    _, config = web_config
    with pytest.raises(ValueError, match="QMT"):
        config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, mode="socket", qmt_dir=str(tmp_path),
                                   qmt_trade_dir=str(tmp_path / "bin.x64"))


def test_managed_accounts_in_one_qmt_get_distinct_channels(web_config, tmp_path):
    _, config = web_config
    first = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path), qmt_strategy={"enabled": True})
    second = config.save_account_config("1000000002", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path), qmt_strategy={"enabled": True})
    assert first["bridge_id"] != second["bridge_id"]
    assert all(row["enabled"] for row in config.account_configs().values())


def test_managed_market_routes_inherit_main_qmt_directory(web_config, tmp_path):
    _, config = web_config
    row = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path),
                                    market_routing_enabled=True, market_bridges={}, qmt_strategy={"enabled": True})
    assert {route['qmt_dir'] for route in row['market_bridges'].values()} == {str(tmp_path)}
    assert len({route['bridge_id'] for route in row['market_bridges'].values()}) == 2
    reloaded = config.account_configs()[row['account_key']]
    assert reloaded['market_bridges'] == row['market_bridges']
    # Explicit legacy deployments in separate directories continue to work.
    row = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path),
                                    market_routing_enabled=True, market_bridges={'SH': {'qmt_dir': str(tmp_path/'legacy')}})
    assert row['market_bridges']['SH']['qmt_dir'] == str(tmp_path/'legacy')
    assert row['market_bridges']['SZ']['qmt_dir'] == str(tmp_path)


def test_junhong_normal_binding_does_not_infer_independent_markets(web_config, tmp_path):
    _, config = web_config
    qmt_dir = tmp_path / '君弘君智交易系统' / 'bin.x64'
    row = config.save_account_config('1000001234', qmt_auto_login={'enabled': False}, qmt_dir=str(qmt_dir),
                                     qmt_strategy={'enabled': True}, mode='lite')
    assert row['market_routing_enabled'] is False and row['market_bridges'] == {}
    assert row['qmt_strategy']['enabled'] is True
    assert config.account_configs()[row['account_key']]['market_routing_enabled'] is False


def test_market_identities_written_to_shared_qmt_without_route_directories(web_config, tmp_path, monkeypatch):
    web, config = web_config
    monkeypatch.setattr(web, 'UPDATER', None)
    row = config.save_account_config('1000000001', qmt_auto_login={'enabled': False}, qmt_dir=str(tmp_path),
                                    market_routing_enabled=True, market_bridges={}, qmt_strategy={'enabled': True})
    # Also exercise a historical row that has not yet been normalized on save.
    row['market_bridges'] = {market: {'bridge_id': route['bridge_id'], 'position_account_key': market + '_key'}
                             for market, route in row['market_bridges'].items()}
    identities = web.write_qmt_market_bridge_identities(row)
    assert len(identities) == 2 and all(item['written'] for item in identities)
    assert {item['core_dir'] for item in identities} == {str(tmp_path)}
    assert len({item['path'] for item in identities}) == 2


def test_market_routes_can_be_disabled_without_resending_route_details(web_config, tmp_path):
    _, config = web_config
    original = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path),
        market_routing_enabled=True,
        market_bridges={market: {"qmt_dir": str(tmp_path)} for market in ("SH", "SZ")},
        qmt_strategy={"enabled": True})
    unchanged = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path))
    assert unchanged["market_bridges"] == original["market_bridges"]
    assert unchanged["market_routing_enabled"] is True
    disabled = config.save_account_config("1000000001", qmt_auto_login={"enabled": False}, qmt_dir=str(tmp_path), market_routing_enabled=False)
    assert disabled["market_routing_enabled"] is False
    assert disabled["market_bridges"] == {}
    assert disabled["qmt_strategy"]["enabled"] is True


@pytest.mark.parametrize("provider_options, expected_provider", [({}, True), ({"data_provider": True}, True),
                                                               ({"data_provider": False}, False)])
def test_save_and_delete_call_deployment_manager(web_config, monkeypatch, provider_options, expected_provider):
    web, config = web_config
    calls = []
    class Manager:
        def reconcile(self, accounts):
            calls.append(("reconcile", set(accounts)))
        def configure(self, row, identities, force=False, scripts_dir=None):
            assert force is True
            assert scripts_dir == os.path.join(web.BASE_DIR, "qmt_scripts")
            calls.append(("configure", row["qmt_strategy"], identities))
            return {"enabled": True, "targets": [{"state": "waiting_exit"}]}
    monkeypatch.setattr(web, "QMT_STRATEGIES", Manager())
    monkeypatch.setattr(web, "auto_deploy_qmt_core_for_account", lambda *args, **kwargs: {})
    monkeypatch.setattr(web, "write_qmt_bridge_identity", lambda row: {"written": True, "path": "fake"})
    monkeypatch.setattr(web, "write_qmt_market_bridge_identities", lambda row: [])
    monkeypatch.setattr(web, "ensure_account_runtime", lambda mode: {})
    monkeypatch.setattr(web.ACCOUNT_CACHE, "prime_configured_accounts", lambda: None)
    monkeypatch.setattr(web.STATUS_MONITOR, "wake", lambda: None)
    monkeypatch.setattr(web.CALLBACKS, "refresh_channels", lambda channels: None)
    data = web.save_account_runtime_config({"qmt_auto_login": {"enabled": False}, "account_id": "1000000001", "qmt_dir": "D:/FAKE-QMT",
                                           "qmt_strategy": {"enabled": True, "live": False, "autorun": True}, **provider_options})
    assert data["account"]["data_provider"] is expected_provider
    assert data["setup"]["data_provider_account_key"] == (data["account"]["account_key"] if expected_provider else "")
    assert data["qmt_strategy_deploy"]["targets"][0]["state"] == "waiting_exit"
    assert calls[1][0] == "configure"
    assert calls[1][1]["autorun"] is True
    web.delete_account_runtime_config({"account_key": data["account"]["account_key"]})
    assert calls[-1] == ("reconcile", set())


def test_save_can_start_qmt_auto_login_and_persist_restart_times(web_config, monkeypatch, tmp_path, login_credentials):
    web, config = web_config
    calls = []
    monkeypatch.setattr(web, "auto_deploy_qmt_core_for_account", lambda *args, **kwargs: {})
    monkeypatch.setattr(web, "write_qmt_bridge_identity", lambda row: {"written": True, "path": "fake"})
    monkeypatch.setattr(web, "write_qmt_market_bridge_identities", lambda row: [])
    monkeypatch.setattr(web, "configure_account_qmt_strategies", lambda row, identity: {})
    monkeypatch.setattr(web, "ensure_account_runtime", lambda mode: {})
    monkeypatch.setattr(web.ACCOUNT_CACHE, "prime_configured_accounts", lambda: None)
    monkeypatch.setattr(web.STATUS_MONITOR, "wake", lambda: None)
    monkeypatch.setattr(web.CALLBACKS, "refresh_channels", lambda channels: None)

    def apply(row, request=None, **kwargs):
        calls.append((row["account_id"], request, row["qmt_auto_login"]))
        return {"enabled": True, "started": True, "pid": 1234,
                "restart_times": row["qmt_auto_login"]["restart_times"]}

    monkeypatch.setattr(web, "qmt_auto_login_apply_for_account", apply)
    data = web.save_account_runtime_config({
        "account_id": "8885060548",
        "display_name": "国金证券",
        "qmt_dir": str(tmp_path / "QMT" / "bin.x64"),
        "qmt_auto_login": {"enabled": True, "restart_times": ["6:30", "06:30", "18:05"], **login_credentials},
    })
    assert data["qmt_auto_login"]["pid"] == 1234
    settings = {"enabled": True, "restart_times": ["06:30", "18:05"],
                "login_account": "fixture-login", "password_saved": True, "auto_fill_credentials": True, "auto_update": True, "login_environment": "live"}
    assert data["account"]["qmt_auto_login"] == settings
    assert calls == [("8885060548", {"enabled": True, "restart_times": ["6:30", "06:30", "18:05"], **login_credentials}, settings)]


def test_complete_qmt_auto_login_restarts_saved_account(web_config, monkeypatch, tmp_path, login_credentials):
    web, config = web_config
    row = config.save_account_config(
        "8885060548",
        qmt_dir=str(tmp_path),
        display_name="国金证券",
        qmt_auto_login={"enabled": True, "restart_times": ["07:30"], **login_credentials},
    )
    calls = []
    monkeypatch.setattr(web, "qmt_auto_login_restart_for_account",
                        lambda account, request=None, reason="manual": calls.append((account["account_key"], request, reason)) or {"restarted": True})
    data = web.complete_qmt_auto_login({"account_key": row["account_key"]})
    assert data["restarted"] is True
    assert calls == [(row["account_key"], row["qmt_auto_login"], "manual")]


def test_reset_web_auth_password_writes_file_and_revokes_old_session(web_config, monkeypatch, tmp_path):
    web, config = web_config
    monkeypatch.setattr(web, "BASE_DIR", str(tmp_path / "project"))
    config.set_server_access_settings(
        web_auth_enabled=True,
        web_auth_username="operator",
        web_auth_password="old-password",
    )
    token = web.issue_web_auth_token("operator", remember=True)
    assert config.verify_web_auth("operator", "old-password")
    assert web.web_auth_token_info(token)

    result = config.reset_web_auth_password()

    password_file = tmp_path / "project" / "cfquant_web_reset_password.txt"
    assert result["password_file"] == str(password_file)
    assert config.server_access_info()["web_auth_password_file"] == str(password_file)
    assert password_file.is_file()
    content = password_file.read_text(encoding="utf-8")
    new_password = content.split("新密码: ", 1)[1].splitlines()[0]
    assert len(new_password) == 18
    assert new_password != "old-password"
    assert not config.verify_web_auth("operator", "old-password")
    assert config.verify_web_auth("operator", new_password)
    assert web.web_auth_token_info(token) is None


def test_reset_web_auth_password_enables_auth_when_it_was_not_configured(web_config, monkeypatch, tmp_path):
    web, config = web_config
    monkeypatch.setattr(web, "BASE_DIR", str(tmp_path / "project"))
    result = config.reset_web_auth_password()
    password_file = tmp_path / "project" / "cfquant_web_reset_password.txt"
    new_password = password_file.read_text(encoding="utf-8").split("新密码: ", 1)[1].splitlines()[0]
    assert result["username"] == "admin"
    assert config.web_auth_enabled()
    assert config.verify_web_auth("admin", new_password)


def test_qmt_process_snapshot_matches_directory_and_reports_pids(web_config, monkeypatch, tmp_path):
    web, _ = web_config
    qmt_bin = tmp_path / "QMT" / "bin.x64"
    qmt_bin.mkdir(parents=True)
    (qmt_bin / "XtItClient.exe").write_bytes(b"")
    monkeypatch.setattr(web, "_qmt_auto_login_processes", lambda path: [{
        "pid": 2718,
        "name": "XtItClient.exe",
        "executable_path": os.path.join(str(path), "XtItClient.exe"),
    }])
    result = web.qmt_process_snapshot(str(qmt_bin.parent))
    assert result["running"] is True
    assert result["pids"] == [2718]
    assert result["exe_path"].lower().endswith("bin.x64\\xtitclient.exe")


def test_qmt_process_preflight_rejects_running_strategy_before_mutation(web_config, monkeypatch, tmp_path):
    web, _ = web_config
    calls = []
    monkeypatch.setattr(web, "qmt_process_snapshots_for_request", lambda **kwargs: [{
        "qmt_dir": str(tmp_path), "running": True, "pids": [1234],
    }])
    with pytest.raises(RuntimeError, match="PID 1234"):
        web.qmt_process_preflight(body={
            "qmt_dir": str(tmp_path),
            "qmt_strategy": {"enabled": True},
        })
    assert calls == []


def test_qmt_process_snapshot_request_uses_saved_row_when_body_has_only_account_key(web_config, monkeypatch, tmp_path):
    web, _ = web_config
    captured = []
    monkeypatch.setattr(web, "qmt_process_snapshot", lambda path: captured.append(path) or {"running": False})
    web.qmt_process_snapshots_for_request(
        body={"account_key": "900010001595"},
        row={"qmt_dir": str(tmp_path / "QMT")},
    )
    assert captured == [web.normalize_optional_path(str(tmp_path / "QMT"))]
