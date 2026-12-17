# -*- coding: utf-8 -*-
import json
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
import urllib.error
import urllib.request
from urllib.parse import urlparse

import pytest

from cfquant import runtime_services as web


def _status(online, mode):
    return {
        "normal": {"online": online, "channel": "%s.normal" % mode},
        "trade": {"online": online, "channel": "%s.trade" % mode},
        "monitor": {"ready": True, "cached": True, "transport_mode": mode},
    }


def _handler(headers=None):
    handler = object.__new__(web.CfquantWebHandler)
    handler.headers = dict(headers or {})
    return handler


def _start_probe_server(payload, status_code=200):
    raw = json.dumps(payload).encode("utf-8")

    class ProbeHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/api/health":
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def log_message(self, fmt, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), ProbeHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread


def _close_probe_server(server, thread):
    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def test_internal_api_key_is_generated_once_and_persisted(monkeypatch, tmp_path):
    key_file = tmp_path / "cfquant_internal_api_key"
    monkeypatch.delenv("CFQUANT_INTERNAL_API_KEY", raising=False)
    monkeypatch.setattr(web, "INTERNAL_API_KEY_FILE", str(key_file))
    monkeypatch.setattr(web, "_INTERNAL_API_KEY", None)

    first = web.internal_api_key()
    second = web.internal_api_key()

    assert first.startswith("cfqi_")
    assert second == first
    assert key_file.read_text(encoding="ascii").strip() == first


def test_internal_api_key_only_authorizes_allowlisted_paths(monkeypatch):
    config = SimpleNamespace(
        web_auth_enabled=lambda: True,
        api_key=lambda: "primary-secret",
    )
    monkeypatch.setattr(web, "WEB_CONFIG", config)
    monkeypatch.setattr(web, "internal_api_key", lambda: "internal-secret")
    monkeypatch.setattr(web, "web_auth_token_info", lambda token: None)
    handler = _handler({web.INTERNAL_API_KEY_HEADER: "internal-secret"})

    assert handler._authorized(urlparse("/api/internal/runtime-route")) is True
    assert handler._authorized(urlparse("/api/health")) is True
    assert handler._authorized(urlparse("/api/order")) is False
    assert handler._internal_api_key_valid(urlparse("/api/config")) is False
    assert handler._has_access_token(urlparse("/api/config")) is False


def test_internal_api_still_requires_its_key_when_primary_auth_is_disabled(monkeypatch):
    config = SimpleNamespace(
        web_auth_enabled=lambda: False,
        api_key=lambda: "",
    )
    monkeypatch.setattr(web, "WEB_CONFIG", config)
    monkeypatch.setattr(web, "internal_api_key", lambda: "internal-secret")
    monkeypatch.setattr(web, "web_auth_token_info", lambda token: None)

    assert _handler()._authorized(urlparse("/api/internal/runtime-route")) is False
    assert _handler({web.INTERNAL_API_KEY_HEADER: "wrong"})._authorized(
        urlparse("/api/internal/runtime-route")
    ) is False
    assert _handler({web.INTERNAL_API_KEY_HEADER: "internal-secret"})._authorized(
        urlparse("/api/internal/runtime-route")
    ) is True


def test_internal_runtime_route_redacts_account_details(monkeypatch):
    provider = {
        "account_key": "bridge-a:STOCK:123456",
        "account_id": "123456",
        "account_type": "STOCK",
        "bridge_id": "bridge-a",
        "mode": "lite",
        "qmt_dir": r"D:\\broker\\bin.x64",
        "enabled": True,
    }
    config = SimpleNamespace(
        account_configs=lambda: {provider["account_key"]: provider},
        data_provider_account_key=lambda: provider["account_key"],
        setup_info=lambda: {"default_account_key": provider["account_key"]},
        transport_mode=lambda: "ctypes",
    )
    monitor = SimpleNamespace(latest=lambda bridge_id, mode=None: {
        "normal": {"online": True, "channel": "cfquant.bridge-a.normal.request"},
        "checked_at": 123.0,
    })
    monkeypatch.setattr(web, "WEB_CONFIG", config)
    monkeypatch.setattr(web, "STATUS_MONITOR", monitor)

    result = web.internal_runtime_route_info()
    serialized = json.dumps(result, ensure_ascii=False)

    assert result == {
        "available": True,
        "source": "configured_data_provider",
        "bridge_id": "bridge-a",
        "mode": "lite",
        "transport": "ctypes",
        "channel": "cfquant.bridge-a.normal.request",
        "online": True,
        "checked_at": 123.0,
    }
    assert "123456" not in serialized
    assert "broker" not in serialized


def test_internal_http_api_enforces_its_own_scope(monkeypatch):
    provider = {
        "account_key": "bridge-a:STOCK:123456",
        "account_id": "123456",
        "account_type": "STOCK",
        "bridge_id": "bridge-a",
        "mode": "lite",
        "enabled": True,
    }
    config = SimpleNamespace(
        allow_remote=lambda: False,
        allowed_domains=lambda: [],
        web_auth_enabled=lambda: True,
        api_key=lambda: "primary-secret",
        account_configs=lambda: {provider["account_key"]: provider},
        data_provider_account_key=lambda: provider["account_key"],
        setup_info=lambda: {"default_account_key": provider["account_key"]},
        transport_mode=lambda: "ctypes",
        transport_info=lambda: {"mode": "ctypes"},
        qmt_log_language_info=lambda: {"language": "zh"},
        api_key_info=lambda include_secret=True: {"enabled": True, "masked": "cfq_***", "api_key": ""},
    )
    monitor = SimpleNamespace(latest=lambda bridge_id, mode=None: {
        "normal": {"online": True, "channel": "cfquant.bridge-a.normal.request"},
        "checked_at": 123.0,
    })
    monkeypatch.setattr(web, "WEB_CONFIG", config)
    monkeypatch.setattr(web, "STATUS_MONITOR", monitor)
    monkeypatch.setattr(web, "PIPE_HUB", SimpleNamespace(
        status=lambda: {"running": True},
        _read_status_file=lambda: {},
    ))
    monkeypatch.setattr(web, "internal_api_key", lambda: "internal-secret")
    monkeypatch.setattr(web, "web_auth_token_info", lambda token: None)
    monkeypatch.setattr(
        web,
        "server_access_info",
        lambda include_auth_details=False: {"web_auth": {"enabled": True}},
    )
    monkeypatch.setattr(web, "project_version_info", lambda include_remote=False: {"version": "test"})

    server = web.ThreadingHTTPServer(("127.0.0.1", 0), web.CfquantWebHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = "http://127.0.0.1:%s" % server.server_address[1]
    monkeypatch.setenv("CFQUANT_INTERNAL_API_KEY", "internal-secret")
    monkeypatch.setenv("CFQUANT_WEB_INTERNAL_URL", base_url)

    def get(path, key=None):
        headers = {web.INTERNAL_API_KEY_HEADER: key} if key else {}
        request = urllib.request.Request(base_url + path, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(request, timeout=2) as response:
                return response.status, json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read().decode("utf-8"))

    try:
        health_status, health = get("/api/health")
        denied_status, _ = get("/api/internal/runtime-route")
        route_status, route = get("/api/internal/runtime-route", "internal-secret")
        order_status, _ = get("/api/order", "internal-secret")
        config_status, public_config = get("/api/config", "internal-secret")
        from cfquant.tests import _helpers as test_helpers
        discovered_route = test_helpers.discover_data_provider_route()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    assert health_status == 200, health
    assert health["data"]["status"] == "ok"
    assert denied_status == 401
    assert route_status == 200
    assert route["data"]["mode"] == "lite"
    assert discovered_route == route["data"]
    assert order_status == 401
    assert config_status == 200
    assert public_config["data"]["auth_required"] is True
    assert "account_configs" not in public_config["data"]


def test_cfquant_web_available_detects_health_payload():
    server, thread = _start_probe_server({"ok": True, "data": {"status": "ok"}})
    try:
        assert web.cfquant_web_available("127.0.0.1", server.server_address[1], timeout=1.0) is True
    finally:
        _close_probe_server(server, thread)


def test_cfquant_web_available_rejects_non_cfquant_payload():
    server, thread = _start_probe_server({"ok": True, "data": {"status": "other"}})
    try:
        assert web.cfquant_web_available("127.0.0.1", server.server_address[1], timeout=1.0) is False
    finally:
        _close_probe_server(server, thread)


def test_web_main_reuses_existing_cfquant_port(monkeypatch, tmp_path):
    from cfquant_web_server import main
    monkeypatch.setenv('CFQUANT_WEB_HOST', '')
    monkeypatch.setenv('CFQUANT_WEB_PORT', '')
    status_file = tmp_path / 'running-center.json'
    status_file.write_text('{"pid": 123, "running": true}', encoding='utf-8')
    monkeypatch.setenv('CFQUANT_PIPE_HUB_STATUS_FILE', str(status_file))
    server, thread = _start_probe_server({"ok": True, "data": {"status": "ok"}})
    calls = []
    monkeypatch.setattr(web, "static_assets_available", lambda: True)
    monkeypatch.setattr(web, "tcp_readiness", lambda reason: calls.append(reason))
    try:
        assert main(["--host", "127.0.0.1", "--port", str(server.server_address[1])]) == 0
        assert calls == []
        assert status_file.read_text(encoding='utf-8') == '{"pid": 123, "running": true}'
    finally:
        _close_probe_server(server, thread)


def test_web_main_rejects_non_cfquant_port_owner(monkeypatch):
    from cfquant_web_server import main
    monkeypatch.setenv('CFQUANT_WEB_HOST', '')
    monkeypatch.setenv('CFQUANT_WEB_PORT', '')
    server, thread = _start_probe_server({"ok": True, "data": {"status": "other"}})
    calls = []
    monkeypatch.setattr(web, "static_assets_available", lambda: True)
    monkeypatch.setattr(web, "tcp_readiness", lambda reason: calls.append(reason))
    try:
        with pytest.raises(RuntimeError, match="already occupied by another process"):
            main(["--host", "127.0.0.1", "--port", str(server.server_address[1])])
        assert calls == []
    finally:
        _close_probe_server(server, thread)


def test_channel_status_monitor_keeps_ctypes_and_tcp_snapshots_separate():
    monitor = web.ChannelStatusMonitor()
    monitor._snapshots["default"] = {
        "ctypes": _status(True, "ctypes"),
        "socket": _status(False, "socket"),
    }

    assert monitor.latest("default", mode="ctypes")["normal"]["online"] is True
    assert monitor.latest("default", mode="socket")["normal"]["online"] is False


def test_runtime_version_registry_keeps_newer_tcp_report_for_same_channel(tmp_path):
    now = time.time()
    persist_file = tmp_path / "qmt_runtime_versions.json"
    current = {
        "bridge_id": "default",
        "channel_key": "trade",
        "version": "core_20260904_01",
        "core_version": "core_20260904_01",
        "mode": "socket",
        "transport": "socket",
        "reported_at": now - 5,
        "reported_at_text": "2026-09-04 10:28:31",
    }
    old = {
        "bridge_id": "default",
        "channel_key": "trade",
        "version": "core_20260903_04",
        "core_version": "core_20260903_04",
        "mode": "ctypes",
        "transport": "pipe",
        "reported_at": now - 86400,
        "reported_at_text": "2026-09-03 16:07:18",
    }
    persist_file.write_text(
        json.dumps({"reports": [current, old]}, ensure_ascii=False),
        encoding="utf-8",
    )

    registry = web.RuntimeVersionRegistry(ttl_seconds=120, persist_file=str(persist_file))
    registry.update_from_event({
        "event": "cfquant.runtime",
        "bridge_id": "default",
        "data": old,
        "meta": {"source": "qmt_runtime_marker"},
    })

    report = registry.latest("default")
    trade_report = next(item for item in report["reports"] if item["channel_key"] == "trade")
    assert trade_report["mode"] == "socket"
    assert trade_report["version"] == "core_20260904_01"


def test_auto_deploy_local_core_resolves_qmt_install_dir(tmp_path):
    source = tmp_path / "source"
    source_core = source / "cfquant"
    source_core.mkdir(parents=True)
    (source_core / "__init__.py").write_text("__version__ = 'test_auto'\n", encoding="utf-8")
    (source_core / "client.py").write_text("# client\n", encoding="utf-8")
    (source_core / "protocol.py").write_text("# protocol\n", encoding="utf-8")
    (source_core / "extra.py").write_text("VALUE = 1\n", encoding="utf-8")
    qmt_root = tmp_path / "QMT"
    bin_dir = qmt_root / "bin.x64"
    bin_dir.mkdir(parents=True)

    updater = web.CfquantUpdater(None)
    result = updater.install_local_core_to_qmt_dir(
        str(qmt_root),
        bridge_id="demo",
        source_dir=str(source),
    )

    assert result["updated"] is True
    assert result["python_dir"] == str(bin_dir)
    assert (bin_dir / "cfquant" / "extra.py").read_text(encoding="utf-8") == "VALUE = 1\n"
    assert result["current_version"] == "test_auto"


def test_auto_deploy_local_core_skips_when_target_matches(tmp_path):
    source = tmp_path / "source"
    source_core = source / "cfquant"
    target_core = tmp_path / "QMT" / "bin.x64" / "cfquant"
    source_core.mkdir(parents=True)
    target_core.mkdir(parents=True)
    for root in (source_core, target_core):
        (root / "__init__.py").write_text("__version__ = 'same'\n", encoding="utf-8")
        (root / "client.py").write_text("# client\n", encoding="utf-8")
        (root / "protocol.py").write_text("# protocol\n", encoding="utf-8")

    updater = web.CfquantUpdater(None)
    result = updater.install_local_core_to_qmt_dir(
        str(tmp_path / "QMT" / "bin.x64"),
        bridge_id="demo",
        source_dir=str(source),
    )

    assert result["skipped"] is True
    assert result["updated"] is False
    assert result["current_version"] == "same"
    assert not (tmp_path / "QMT" / "bin.x64" / ".cfquant_updates").exists()


def test_local_entry_sync_overwrites_bound_qmt_python_script(tmp_path):
    source = tmp_path / "source"
    (source / "qmt_scripts").mkdir(parents=True)
    (source / "qmt_scripts" / "CFQUANT_LITE.py").write_bytes(b'LITE_ENTRY_VERSION = "test"\n')
    qmt_root = tmp_path / "QMT"
    (qmt_root / "bin.x64").mkdir(parents=True)
    (qmt_root / "python").mkdir()
    entry = qmt_root / "python" / "CFQUANT_LITE.py"
    entry.write_bytes(b"old-entry\n")

    updater = web.CfquantUpdater(None)
    result = updater.install_local_entry_script_to_qmt_dir(
        str(qmt_root),
        "CFQUANT_LITE.py",
        bridge_id="demo",
        qmt_role="normal",
        source_dir=str(source),
    )

    assert result["updated"] is True
    assert entry.read_bytes() == b'LITE_ENTRY_VERSION = "test"\n'
    assert result["entry_file"] == str(entry)
    assert result["backup"]
    assert (qmt_root / "bin.x64" / ".cfquant_updates" / "entry_backups").is_dir()


def test_auto_deploy_project_update_copies_bound_mode_entry(tmp_path, monkeypatch):
    source = tmp_path / "source"
    source_core = source / "cfquant"
    source_core.mkdir(parents=True)
    for name in ("__init__.py", "client.py", "protocol.py"):
        (source_core / name).write_text("# source\n", encoding="utf-8")
    (source / "qmt_scripts").mkdir()
    (source / "qmt_scripts" / "CFQUANT_LITE.py").write_bytes(b'LITE_ENTRY_VERSION = "latest"\n')

    qmt_root = tmp_path / "QMT"
    target_core = qmt_root / "bin.x64" / "cfquant"
    target_core.mkdir(parents=True)
    for name in ("__init__.py", "client.py", "protocol.py"):
        (target_core / name).write_text("# old\n", encoding="utf-8")
    (qmt_root / "python").mkdir()
    (qmt_root / "python" / "CFQUANT_LITE.py").write_bytes(b"old-lite\n")

    row = {"account_key": "demo", "enabled": True, "mode": "lite", "qmt_dir": str(qmt_root)}
    monkeypatch.setattr(web, "WEB_CONFIG", type("Config", (), {"account_configs": lambda self: {"demo": row}})())
    monkeypatch.setattr(web, "UPDATER", web.CfquantUpdater(None))
    monkeypatch.setattr(web, "sync_qmt_bridge_identities", lambda: [])

    result = web.auto_deploy_qmt_core_for_all_accounts(
        source_dir=str(source), sync_entry_scripts=True,
    )

    assert result["summary"]["ok"] is True
    assert result["summary"]["entry_updated_count"] == 1
    assert (qmt_root / "python" / "CFQUANT_LITE.py").read_bytes() == b'LITE_ENTRY_VERSION = "latest"\n'
    assert result["results"][0]["entry_script"] == "CFQUANT_LITE.py"


def test_qmt_entry_script_mapping_follows_binding_mode_and_market():
    assert web.qmt_entry_script_name_for_target("lite") == "CFQUANT_LITE.py"
    assert web.qmt_entry_script_name_for_target("socket", "trade") == "CFQUANT_TRADE_LOWLAT.py"
    assert web.qmt_entry_script_name_for_target("lite", "market_SH", "SH").endswith(
        "CFQUANT_LITE_SH.py"
    )


def test_powershell_process_detail_timeout_is_nonfatal(monkeypatch):
    monkeypatch.setattr(web.os, "name", "nt")
    monkeypatch.setattr(web, "psutil", None)

    def fake_run(*args, **kwargs):
        raise subprocess.TimeoutExpired(cmd=args[0], timeout=kwargs.get("timeout"))

    monkeypatch.setattr(web.subprocess, "run", fake_run)

    assert web.run_powershell_json('"[]"', timeout=0.01) == []
    assert web.process_details_by_pid([15792]) == {}


def test_process_details_by_pid_uses_psutil_before_powershell(monkeypatch):
    monkeypatch.setattr(web.os, "name", "nt")

    class FakeProcess(object):
        def __init__(self, pid):
            self.pid = pid

        def oneshot(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def name(self):
            return "python.exe"

        def cmdline(self):
            return ["python", "TCP_server.py"]

        def exe(self):
            return r"D:\Python\python.exe"

    class FakePsutil(object):
        NoSuchProcess = RuntimeError
        AccessDenied = PermissionError
        ZombieProcess = RuntimeError

        @staticmethod
        def Process(pid):
            return FakeProcess(pid)

    def fail_run(*args, **kwargs):
        raise AssertionError("PowerShell fallback should not be used")

    monkeypatch.setattr(web, "psutil", FakePsutil)
    monkeypatch.setattr(web.subprocess, "run", fail_run)

    assert web.process_details_by_pid([15792]) == {
        15792: {
            "pid": 15792,
            "name": "python.exe",
            "command_line": "python TCP_server.py",
            "executable_path": r"D:\Python\python.exe",
        }
    }


def test_account_route_status_reads_monitor_cache_without_sync_probe(monkeypatch):
    ctypes_snapshot = _status(True, "ctypes")
    tcp_snapshot = _status(True, "socket")
    calls = []

    class FakeMonitor(object):
        def latest(self, bridge_id, mode=None):
            calls.append((bridge_id, mode))
            return tcp_snapshot if mode == "socket" else ctypes_snapshot

    fake_config = SimpleNamespace(
        account_config=lambda **kwargs: {
            "account_key": "default:STOCK:8885060548",
            "bridge_id": "default",
            "mode": "socket",
        },
        data_provider_account_key=lambda: "",
    )

    monkeypatch.setattr(web, "WEB_CONFIG", fake_config)
    monkeypatch.setattr(web, "resolve_bridge_id", lambda **kwargs: "default")
    monkeypatch.setattr(web, "resolve_account_mode", lambda *args, **kwargs: "socket")
    monkeypatch.setattr(web, "account_market_route_config", lambda **kwargs: ({}, {}))
    monkeypatch.setattr(web, "bridge_config", lambda bridge_id: {"name": bridge_id})
    monkeypatch.setattr(web, "STATUS_MONITOR", FakeMonitor())
    monkeypatch.setattr(
        web,
        "ctypes_bridge_status",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("sync ctypes probe")),
    )
    monkeypatch.setattr(
        web,
        "probe_bridge_status",
        lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("sync TCP probe")),
    )

    result = web.account_route_status(
        "8885060548",
        bridge_id="default",
        account_type="STOCK",
        account_key="default:STOCK:8885060548",
    )

    assert result["ready"] is True
    assert result["effective_mode"] == "socket"
    assert ("default", "ctypes") in calls
    assert ("default", "socket") in calls


def test_tcp_routes_xttrader_queries_and_callback_xtdata_channels():
    assert web.route_channel_for_account(
        "8885060548",
        requested_channel="normal",
        default="normal",
        mode="socket",
        action="xttrader.query_stock_positions",
    ) == "trade"
    assert web.route_channel_for_account(
        "8885060548",
        requested_channel="trade",
        default="trade",
        mode="socket",
        action="xtdata.download_history_data2",
    ) == "normal"
    assert web.route_channel_for_account(
        "8885060548",
        requested_channel="trade",
        default="trade",
        mode="socket",
        action="xtdata.subscribe_quote",
    ) == "normal"
    assert web.route_channel_for_account(
        "8885060548",
        requested_channel=None,
        default="normal",
        mode="socket",
        action="xtdata.get_instrument_detail",
    ) == "trade"
    assert web.route_channel_for_account(
        "8885060548",
        requested_channel=None,
        default="normal",
        mode="socket",
        action="xtdata.get_full_tick",
    ) == "trade"
    assert web.route_channel_for_account(
        "8885060548",
        requested_channel="normal",
        default="normal",
        mode="socket",
        action="xtdata.get_full_tick",
    ) == "normal"
    assert web.route_channel_for_account(
        "8885060548",
        requested_channel=None,
        default="normal",
        mode="socket",
        action="xtdata.call_formula",
        params={"callback_event": "formula:callback"},
    ) == "normal"


def test_external_xtdata_default_channel_is_mode_aware(monkeypatch):
    monkeypatch.setattr(web, "default_runtime_client_mode", lambda: "socket")
    assert web._external_default_channel("xtdata.get_instrument_detail") == "trade"
    assert web._external_default_channel("xtdata.get_full_tick") == "trade"
    assert web._external_default_channel("xtdata.download_holiday_data") == "normal"
    assert web._external_default_channel("xttrader.order_stock") == "trade"
    monkeypatch.setattr(web, "default_runtime_client_mode", lambda: "ctypes")
    assert web._external_default_channel("xtdata.get_full_tick") == "normal"


def test_data_channel_request_reports_tcp_trade_default_for_readonly_xtdata(monkeypatch):
    captured = {}

    def fake_data_provider_request(action, params, **kwargs):
        captured.update({
            "action": action,
            "params": params,
            "kwargs": kwargs,
        })
        return {
            "bridge_id": "default",
            "channel": "trade",
            "mode": "socket",
            "fallback": False,
            "fallback_reason": "",
            "result": {"000001.SZ": {"lastPrice": 10.0}},
            "attempts": [],
            "data_provider": "A123",
            "data_provider_account_type": "STOCK",
            "data_provider_account_key": "default:STOCK:A123",
        }

    monkeypatch.setattr(web, "data_provider_request", fake_data_provider_request)

    result = web.get_full_tick({"code_list": "000001.SZ"})

    assert result["channel"] == "trade"
    assert result["preferred_channel"] == "trade"
    assert captured["action"] == "xtdata.get_full_tick"
    assert captured["kwargs"]["default_channel"] == "normal"


def test_tcp_readonly_xtdata_falls_back_from_trade_to_normal(monkeypatch):
    calls = []

    class FakeClients(object):
        def request(self, bridge_id, channel, action, params=None, **kwargs):
            calls.append({
                "bridge_id": bridge_id,
                "channel": channel,
                "action": action,
                "mode": kwargs.get("mode"),
            })
            if channel == "trade":
                raise RuntimeError("get_instrument_detail not found")
            return {"InstrumentID": "000001"}

    fake_config = SimpleNamespace(account_config=lambda **kwargs: {"account_key": "default:STOCK:8885060548"})
    monkeypatch.setattr(web, "WEB_CONFIG", fake_config)
    monkeypatch.setattr(web, "CLIENTS", FakeClients())
    monkeypatch.setattr(web, "resolve_bridge_id", lambda **kwargs: kwargs.get("bridge_id") or "default")
    monkeypatch.setattr(web, "resolve_market_route_for_request", lambda **kwargs: (kwargs["bridge_id"], {}))
    monkeypatch.setattr(web, "resolve_account_mode", lambda *args, **kwargs: "socket")

    route = web.account_request(
        "8885060548",
        "default",
        None,
        "xtdata.get_instrument_detail",
        {"stock_code": "000001.SZ"},
        default_channel="normal",
        account_type="STOCK",
    )

    assert route["channel"] == "normal"
    assert route["fallback"] is True
    assert [(item["mode"], item["channel"]) for item in calls] == [
        ("socket", "trade"),
        ("socket", "normal"),
    ]


def test_account_request_forces_trade_channel_for_tcp_queries(monkeypatch):
    calls = []

    class FakeClients(object):
        def request(self, bridge_id, channel, action, params=None, **kwargs):
            calls.append({
                "bridge_id": bridge_id,
                "channel": channel,
                "action": action,
                "mode": kwargs.get("mode"),
            })
            return {"ok": True}

    fake_config = SimpleNamespace(account_config=lambda **kwargs: {"account_key": "default:STOCK:8885060548"})
    monkeypatch.setattr(web, "WEB_CONFIG", fake_config)
    monkeypatch.setattr(web, "CLIENTS", FakeClients())
    monkeypatch.setattr(web, "resolve_bridge_id", lambda **kwargs: kwargs.get("bridge_id") or "default")
    monkeypatch.setattr(web, "resolve_market_route_for_request", lambda **kwargs: (kwargs["bridge_id"], {}))
    monkeypatch.setattr(web, "resolve_account_mode", lambda *args, **kwargs: "socket")

    route = web.account_request(
        "8885060548",
        "default",
        "normal",
        "xttrader.query_stock_orders",
        {"account": {"account_id": "8885060548", "account_type": "STOCK"}},
        default_channel="normal",
        account_type="STOCK",
        account_key="default:STOCK:8885060548",
    )

    assert route["channel"] == "trade"
    assert calls == [{
        "bridge_id": "default",
        "channel": "trade",
        "action": "xttrader.query_stock_orders",
        "mode": "socket",
    }]


def test_account_cache_channel_uses_trade_for_tcp_account_sections():
    assert web.account_cache_channel_for_sections(
        "8885060548",
        requested_channel="normal",
        default="normal",
        mode="socket",
        sections=["asset", "positions"],
    ) == "trade"


def test_market_account_row_market_uses_qmt_numeric_exchange_mapping():
    assert web.normalize_market_code("0") == "SH"
    assert web.normalize_market_code("1") == "SZ"
    assert web.market_account_row_market({
        "stock_code": "000001.SZ",
        "market": "1",
        "m_strExchangeID": "1",
    }) == "SZ"
    assert web.market_account_row_market({
        "stock_code": "000001.SZ",
        "m_nMarket": 1,
        "m_strExchangeID": "",
    }) == "SZ"


def test_market_bridge_config_preserves_position_query_account():
    sh_key = "2____10501____98101____49____77557115____"
    sz_key = "2____10502____98102____49____77557115____"

    assert web.looks_like_qmt_account_unit_key(sh_key)
    assert not web.looks_like_qmt_account_unit_key("0800514969")

    routes = web.normalize_market_bridge_config(
        {
            "SH": {
                "bridge_id": "acct_sh",
                "qmt_dir": r"D:\\qmt-sh",
                "position_account_key": sh_key,
                "shareholder_account_id": "B885307113",
            },
            "SZ": {"bridge_id": "acct_sz", "qmt_dir": r"D:\\qmt-sz", "query_account_id": sz_key},
        },
        account_id="77557115",
        account_type="STOCK",
        parent_bridge_id="acct_parent",
        enabled=True,
    )

    assert routes["SH"]["position_account_key"] == sh_key
    assert routes["SH"]["query_account_key"] == sh_key
    assert routes["SH"]["account_unit_key"] == sh_key
    assert routes["SH"]["position_account_id"] == "B885307113"
    assert routes["SH"]["query_account_id"] == "B885307113"
    assert routes["SZ"]["position_account_key"] == sz_key
    assert routes["SZ"]["query_account_key"] == sz_key
    assert routes["SZ"]["account_unit_key"] == sz_key
    assert routes["SZ"]["position_account_id"] == sz_key
    assert routes["SZ"]["query_account_id"] == sz_key


def test_market_account_positions_merge_keeps_numeric_sz_rows():
    result = web.merge_market_account_section(
        "positions",
        [
            {
                "market": "SH",
                "bridge_id": "acct_sh",
                "positions": {
                    "ok": True,
                    "data": [
                        {
                            "stock_code": "600000.SH",
                            "market": "0",
                            "volume": 100,
                        },
                    ],
                },
            },
            {
                "market": "SZ",
                "bridge_id": "acct_sz",
                "positions": {
                    "ok": True,
                    "data": [
                        {
                            "stock_code": "000001.SZ",
                            "market": "1",
                            "volume": 200,
                        },
                    ],
                },
            },
        ],
        time.perf_counter(),
    )

    assert result["ok"] is True
    assert result["market_counts"] == {"SH": 1, "SZ": 1}
    assert [row["stock_code"] for row in result["data"]] == ["600000.SH", "000001.SZ"]
    assert [row["source_market"] for row in result["data"]] == ["SH", "SZ"]


def test_account_data_cache_prewarm_tracks_configured_accounts_separately(monkeypatch):
    cache = web.AccountDataCache(interval=5, background_timeout=2)
    stale_key = ("old", "normal", "old:STOCK:000001", "000001", "STOCK")
    page_key = ("default", "normal", "default:STOCK:8885060548", "8885060548", "STOCK")
    cache._prewarm_subscriptions[stale_key] = {"asset"}
    cache._subscriptions[page_key] = {"orders"}
    monkeypatch.setattr(
        web,
        "enabled_account_configs",
        lambda: {
            "default:STOCK:8885060548": {
                "account_key": "default:STOCK:8885060548",
                "account_id": "8885060548",
                "account_type": "STOCK",
                "bridge_id": "default",
                "enabled": True,
                "mode": "ctypes",
            },
        },
    )
    monkeypatch.setattr(web, "bridge_config", lambda bridge_id: {"name": bridge_id})
    monkeypatch.setattr(web, "account_market_route_entries", lambda **kwargs: ({}, []))

    result = cache.prime_configured_accounts(sections=["asset", "positions"])
    key = ("default", "normal", "default:STOCK:8885060548", "8885060548", "STOCK")

    assert result == {
        "account_count": 1,
        "subscription_count": 1,
        "sections": ["asset", "positions"],
    }
    assert cache._prewarm_subscriptions[key] == {"asset", "positions"}
    assert stale_key not in cache._prewarm_subscriptions
    assert cache._subscriptions[page_key] == {"orders"}


def test_account_data_cache_prewarm_uses_trade_for_tcp_accounts(monkeypatch):
    cache = web.AccountDataCache(interval=5, background_timeout=2)
    monkeypatch.setattr(
        web,
        "enabled_account_configs",
        lambda: {
            "default:STOCK:8885060548": {
                "account_key": "default:STOCK:8885060548",
                "account_id": "8885060548",
                "account_type": "STOCK",
                "bridge_id": "default",
                "enabled": True,
                "mode": "socket",
            },
        },
    )
    monkeypatch.setattr(web, "bridge_config", lambda bridge_id: {"name": bridge_id})
    monkeypatch.setattr(web, "account_market_route_entries", lambda **kwargs: ({}, []))

    result = cache.prime_configured_accounts(sections=["asset", "positions"])
    key = ("default", "trade", "default:STOCK:8885060548", "8885060548", "STOCK")

    assert result == {
        "account_count": 1,
        "subscription_count": 1,
        "sections": ["asset", "positions"],
    }
    assert cache._prewarm_subscriptions[key] == {"asset", "positions"}


def test_account_data_cache_uses_short_background_timeout(monkeypatch):
    cache = web.AccountDataCache(interval=5, background_timeout=2.5)
    cache._running = True
    cache._prewarm_subscriptions[("default", "normal", "default:STOCK:8885060548", "8885060548", "STOCK")] = {"asset"}
    calls = []

    def fake_query(bridge_id, channel, account_id, sections, **kwargs):
        calls.append((bridge_id, channel, account_id, list(sections), kwargs["timeout"]))
        return {"asset": {"ok": True, "data": {}}}

    monkeypatch.setattr(web, "query_account_live", fake_query)
    monkeypatch.setattr(cache, "_store_result", lambda *args, **kwargs: None)

    cache._refresh_subscriptions()

    assert calls == [("default", "normal", "8885060548", ["asset"], 2.5)]


def test_save_account_runtime_config_parses_string_disabled(monkeypatch, tmp_path):
    config = web.WebRuntimeConfig(
        str(tmp_path / "runtime.json"),
        settings_db_path=str(tmp_path / "settings.db"),
    )
    deploy_calls = []
    monkeypatch.setattr(web, "WEB_CONFIG", config)
    monkeypatch.setattr(
        web,
        "auto_deploy_qmt_core_for_account",
        lambda row, enabled=True: deploy_calls.append((row["account_key"], enabled)) or {
            "enabled": enabled,
            "results": [],
            "summary": {"ok": True, "error_count": 0, "warning_count": 0},
        },
    )
    monkeypatch.setattr(web, "write_qmt_bridge_identity", lambda row: {})
    monkeypatch.setattr(web, "write_qmt_market_bridge_identities", lambda row: [])
    monkeypatch.setattr(web, "ensure_account_runtime", lambda mode: {"ok": True, "mode": mode})
    monkeypatch.setattr(web, "ACCOUNT_CACHE", SimpleNamespace(prime_configured_accounts=lambda: None))
    monkeypatch.setattr(web, "STATUS_MONITOR", SimpleNamespace(wake=lambda: None))
    monkeypatch.setattr(web, "CALLBACKS", SimpleNamespace(refresh_channels=lambda channels: None))
    monkeypatch.setattr(web, "callback_channels", lambda: [])

    result = web.save_account_runtime_config({"qmt_auto_login": {"enabled": False},
        "qmt_strategy": {"enabled": False, "autorun": False},
        "account_id": "77557115",
        "account_type": "stock",
        "enabled": "false",
    })

    assert result["account"]["enabled"] is False
    assert result["setup"]["default_account_id"] == ""
    assert web.enabled_account_configs() == {}
    assert deploy_calls == [(result["account"]["account_key"], False)]


def test_binding_status_snapshot_does_not_probe_disabled_accounts(monkeypatch, tmp_path):
    config = web.WebRuntimeConfig(
        str(tmp_path / "runtime.json"),
        settings_db_path=str(tmp_path / "settings.db"),
    )
    row = config.save_account_config(
        account_id="77557115",
        account_type="STOCK",
        bridge_id="acct_disabled",
        qmt_strategy={"enabled": False, "autorun": False},
        qmt_auto_login={"enabled": False},
        enabled=False,
    )
    monkeypatch.setattr(web, "WEB_CONFIG", config)

    def fail_latest(*args, **kwargs):
        raise AssertionError("disabled account should not be probed")

    monkeypatch.setattr(web, "STATUS_MONITOR", SimpleNamespace(latest=fail_latest))

    snapshot = web.binding_status_snapshot()

    assert len(snapshot["bindings"]) == 1
    binding = snapshot["bindings"][0]
    assert binding["account_key"] == row["account_key"]
    assert binding["enabled"] is False
    assert binding["status"]["disabled"] is True
    assert binding["status"]["ready"] is False


def test_update_account_qmt_core_runs_for_disabled_binding(monkeypatch, tmp_path):
    config = web.WebRuntimeConfig(
        str(tmp_path / "runtime.json"),
        settings_db_path=str(tmp_path / "settings.db"),
    )
    row = config.save_account_config(
        account_id="77557115",
        account_type="STOCK",
        bridge_id="acct_disabled",
        qmt_dir=str(tmp_path / "QMT" / "bin.x64"),
        qmt_strategy={"enabled": False, "autorun": False},
        qmt_auto_login={"enabled": False},
        enabled=False,
    )
    deploy_calls = []
    monkeypatch.setattr(web, "WEB_CONFIG", config)
    monkeypatch.setattr(
        web,
        "auto_deploy_qmt_core_for_account",
        lambda account, enabled=True: deploy_calls.append((account["account_key"], enabled)) or {
            "enabled": enabled,
            "results": [{"updated": True, "qmt_dir": account.get("qmt_dir")}],
            "summary": {"ok": True, "updated_count": 1, "error_count": 0, "warning_count": 0},
        },
    )
    monkeypatch.setattr(web, "write_qmt_bridge_identity", lambda account: {"written": True})
    monkeypatch.setattr(web, "write_qmt_market_bridge_identities", lambda account: [])
    monkeypatch.setattr(web, "ACCOUNT_CACHE", SimpleNamespace(prime_configured_accounts=lambda: None))
    monkeypatch.setattr(web, "STATUS_MONITOR", SimpleNamespace(wake=lambda: None))
    monkeypatch.setattr(web, "CALLBACKS", SimpleNamespace(refresh_channels=lambda channels: None))
    monkeypatch.setattr(web, "callback_channels", lambda: [])

    result = web.update_account_qmt_core({"account_key": row["account_key"]})

    assert result["account"]["enabled"] is False
    assert result["qmt_core_deploy"]["summary"]["updated_count"] == 1
    assert result["qmt_bridge_identity"]["written"] is True
    assert deploy_calls == [(row["account_key"], True)]
