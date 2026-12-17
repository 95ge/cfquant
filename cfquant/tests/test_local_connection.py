"""Local attachment verifies process ownership and preserves remote authentication."""
import json
import sqlite3
from types import SimpleNamespace
from urllib.parse import urlparse

import pytest
from cfquant import local_connection as local
from cfquant.tests.test_127_项目管理SDK与HTTP接口 import service


@pytest.fixture
def deployment(tmp_path, monkeypatch):
    runtime = tmp_path / "existing" / "runtime"
    (runtime / "db").mkdir(parents=True)
    (runtime / "config").mkdir()
    database = runtime / "db/cfquant_web_config.db"
    with sqlite3.connect(database) as conn:
        conn.execute("create table settings (key text primary key, value text)")
        conn.executemany("insert into settings values (?, ?)", [("api_key", "existing-secret"), ("web_auth_enabled", "1")])
    (runtime / "config/cfquant_internal_api_key").write_text("internal-secret", encoding="ascii")
    environment = {"CFQUANT_HOME": str(runtime.parent), "CFQUANT_RUNTIME_DIR": str(runtime)}
    process = SimpleNamespace(pid=101, create_time=lambda: 123, environ=lambda: environment, cwd=lambda: str(tmp_path))
    monkeypatch.setattr(local, "_listener", lambda *args: process)
    health = {"boot_id": "original", "running_core_version": "0.2.93", "status": "ok"}
    monkeypatch.setattr(local, "_health", lambda endpoint: dict(health))
    return SimpleNamespace(runtime=runtime, database=database, environment=environment, health=health)


def test_existing_deployment_reuses_its_key_without_changes(deployment, monkeypatch, tmp_path):
    before = deployment.database.read_bytes()
    monkeypatch.setenv("CFQUANT_RUNTIME_DIR", str(tmp_path / "other-install"))
    result = local.discover_local_service("http://localhost:8765")
    assert result["headers"] == {"X-API-Key": "existing-secret"}
    assert result["endpoint"] == "http://127.0.0.1:8765"
    assert result["pid"] == 101
    assert deployment.database.read_bytes() == before
    assert not (tmp_path / "other-install").exists()


def test_new_core_uses_desktop_proof_without_primary_key(deployment):
    deployment.health["desktop_local_auth"] = 1
    with sqlite3.connect(deployment.database) as conn:
        conn.execute("delete from settings where key='api_key'")
    result = local.discover_local_service()
    assert result["headers"] == {local.DESKTOP_HEADER: local.desktop_proof("internal-secret")}
    assert "internal-secret" not in json.dumps(result)


def test_old_password_only_core_requires_explicit_login_without_reset(deployment):
    with sqlite3.connect(deployment.database) as conn:
        conn.execute("delete from settings where key='api_key'")
    before = deployment.database.read_bytes()
    with pytest.raises(ValueError, match="update or a manual login"):
        local.discover_local_service()
    assert deployment.database.read_bytes() == before


@pytest.mark.parametrize("url", ["http://example.com:8765", "http://127.0.0.1.evil:8765", "https://127.0.0.1:8765", "http://user@127.0.0.1:8765", "http://127.0.0.1:8765/?key=x"])
def test_remote_or_ambiguous_urls_never_read_local_credentials(url, monkeypatch):
    monkeypatch.setattr(local, "_listener", lambda *args: pytest.fail("Must not inspect credentials"))
    with pytest.raises(ValueError):
        local.discover_local_service(url)


def test_changed_listener_invalidates_attachment(deployment, monkeypatch):
    boots = iter([dict(deployment.health), dict(deployment.health, boot_id="replacement")])
    monkeypatch.setattr(local, "_health", lambda endpoint: next(boots))
    with pytest.raises(ValueError, match="changed during attachment"):
        local.discover_local_service()


def test_listener_must_belong_to_current_os_user(monkeypatch):
    import psutil
    row = SimpleNamespace(pid=101, status=psutil.CONN_LISTEN, laddr=SimpleNamespace(ip="127.0.0.1", port=8765))
    monkeypatch.setattr(psutil, "net_connections", lambda **kwargs: [row])
    monkeypatch.setattr(psutil, "Process", lambda pid=None: SimpleNamespace(username=lambda: "other-user" if pid else "current-user"))
    with pytest.raises(PermissionError):
        local._listener("127.0.0.1", 8765)


def test_sdk_rechecks_attachment_and_does_not_install(deployment, monkeypatch, tmp_path):
    import io
    from cfquant.management import RuntimeManager, ManagementError
    runtime = RuntimeManager.attach_local(home=tmp_path / "unused")
    requests = []
    def open_request(request, **kwargs):
        requests.append(request)
        return io.BytesIO(b'{"ok":true,"data":{"ready":true}}')
    runtime._opener = SimpleNamespace(open=open_request)
    assert runtime.status()["ready"]
    assert requests[0].get_header("X-api-key") == "existing-secret"
    assert not runtime.home.exists()
    with pytest.raises(ManagementError):
        runtime.ensure_installed()
    def unavailable(*args):
        raise ConnectionError("stopped")
    monkeypatch.setattr(local, "_listener", unavailable)
    with pytest.raises(ManagementError) as error:
        runtime.status()
    assert error.value.code == "service_unavailable"
    assert len(requests) == 1


@pytest.fixture
def handler(monkeypatch):
    from cfquant import runtime_services as web
    monkeypatch.setattr(web, "WEB_CONFIG", SimpleNamespace(web_auth_enabled=lambda: True, api_key=lambda: ""))
    monkeypatch.setattr(web, "internal_api_key", lambda: "internal-secret")
    monkeypatch.setattr(web, "web_auth_token_info", lambda token: None)
    result = object.__new__(web.CfquantWebHandler)
    result.headers = {local.DESKTOP_HEADER: local.desktop_proof("internal-secret")}
    result.client_address = ("127.0.0.1", 12345)
    result.command = "GET"
    return result


def test_local_desktop_proof_only_allows_desktop_routes(handler):
    assert handler._has_access_token(urlparse("/api/config"))
    assert handler._authorized(urlparse("/api/account"))
    assert not handler._has_access_token(urlparse("/api/apikey"))
    handler.command = "POST"
    assert handler._authorized(urlparse("/api/account-config"))
    assert handler._authorized(urlparse("/api/management/restart"))
    assert not handler._authorized(urlparse("/api/order"))
    assert not handler._authorized(urlparse("/api/web-auth/reset-password"))
    assert not handler._authorized(urlparse("/api/internal/runtime-route"))


def test_remote_browser_and_wrong_proof_are_rejected(handler):
    path = urlparse("/api/account")
    handler.client_address = ("192.0.2.1", 12345)
    assert not handler._authorized(path)
    handler.client_address = ("127.0.0.1", 12345)
    for header in ("Origin", "Sec-Fetch-Site"):
        handler.headers[header] = "http://127.0.0.1:8765"
        assert not handler._authorized(path)
        del handler.headers[header]
    handler.headers[local.DESKTOP_HEADER] = "wrong"
    assert not handler._authorized(path)


@pytest.mark.parametrize("operation", ["list", "query", "submit", "pause", "resume", "cancel"])
def test_local_desktop_algorithm_routes_preserve_auth_boundaries(handler, operation):
    path = urlparse("/api/trade/algo/" + operation)
    handler.command = "POST"
    assert handler._authorized(path)
    handler.command = "GET"
    assert not handler._authorized(path)
    handler.command = "POST"
    handler.client_address = ("192.0.2.1", 12345)
    assert not handler._authorized(path)
    handler.client_address = ("127.0.0.1", 12345)
    for name in ("Origin", "Sec-Fetch-Site"):
        handler.headers[name] = "http://127.0.0.1:8765"
        assert not handler._authorized(path)
        del handler.headers[name]
    for proof in ("", "wrong"):
        handler.headers[local.DESKTOP_HEADER] = proof
        assert not handler._authorized(path)


def test_desktop_algorithm_access_is_not_a_prefix_wildcard(handler):
    handler.command = "POST"
    for path in ("/api/trade/algo/delete", "/api/trade/algo/submit/", "/api/trade/condition/submit", "/api/trade/plan/submit", "/api/apikey", "/api/web-auth/reset-password"):
        assert not handler._desktop_local_key_valid(urlparse(path))


def test_algorithm_http_uses_desktop_proof_without_web_login_or_api_key(service, monkeypatch):
    import urllib.request
    import urllib.error
    from cfquant import runtime_services as web
    monkeypatch.setattr(web, "internal_api_key", lambda: "internal-secret")
    monkeypatch.setattr(web.WEB_CONFIG, "api_key", lambda: "")
    monkeypatch.setattr(web.WEB_CONFIG, "web_auth_enabled", lambda: True)
    calls = []
    def algorithm(action, params):
        calls.append((action, params))
        return [] if action.endswith("list_algos") else "fixture-result"
    monkeypatch.setattr(web, "algorithm_request", algorithm)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    operations = {"list":"list_algos", "query":"query_algo", "submit":"order_algo", "pause":"pause_algo", "resume":"resume_algo", "cancel":"cancel_algo"}
    params = {"account":{"account_id":"TEST_ONLY","account_type":"STOCK"}, "algo_id":"fixture-task"}
    for operation, action in operations.items():
        url = service.runtime.base_url + "/api/trade/algo/" + operation
        payload = json.dumps(params).encode("utf-8")
        for headers in ({}, {local.DESKTOP_HEADER:"wrong"}, {local.DESKTOP_HEADER:local.desktop_proof("internal-secret"), "Origin":"http://localhost"}):
            request = urllib.request.Request(url, data=payload, headers={"Content-Type":"application/json", **headers})
            before = len(calls)
            with pytest.raises(urllib.error.HTTPError) as error:
                opener.open(request, timeout=3)
            assert error.value.code in (401, 403)
            assert len(calls) == before
        request = urllib.request.Request(url, data=payload, headers={"Content-Type":"application/json", local.DESKTOP_HEADER:local.desktop_proof("internal-secret")})
        with opener.open(request, timeout=3) as response:
            result = json.loads(response.read().decode("utf-8"))
        assert result["ok"] is True
        assert calls[-1] == ("cftrader." + action, params)
    assert len(calls) == 6


def test_new_core_http_accepts_local_desktop_without_primary_key(service, monkeypatch):
    import urllib.request
    import urllib.error
    from cfquant import runtime_services as web
    monkeypatch.setattr(web, "internal_api_key", lambda: "internal-secret")
    monkeypatch.setattr(web.WEB_CONFIG, "api_key", lambda: "")
    monkeypatch.setattr(web.WEB_CONFIG, "web_auth_enabled", lambda: True)
    url = service.runtime.base_url + "/api/management/status"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with pytest.raises(urllib.error.HTTPError) as error:
        opener.open(url, timeout=3)
    assert error.value.code == 401
    request = urllib.request.Request(url, headers={local.DESKTOP_HEADER: local.desktop_proof("internal-secret")})
    with opener.open(request, timeout=3) as response:
        payload = json.loads(response.read().decode("utf-8"))
    assert payload["ok"] is True
    assert payload["data"]["boot_id"] == "first-boot"
