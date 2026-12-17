"""Attach to a CFQuant listener owned by the current OS user.

This module never starts a service,
changes authentication settings, or writes the service database. Returned
headers are secrets: keep them in native memory, never in logs or web views.
"""
import hashlib
from contextlib import closing
import hmac
import ipaddress
import json
import os
from pathlib import Path
import sqlite3
import urllib.parse
import urllib.request

DESKTOP_HEADER = "X-CFQuant-Desktop-Key"
DESKTOP_GET_PATHS = frozenset((
    "/api/config", "/api/bindings/status", "/api/qmt/processes",
    "/api/account", "/api/quotes/latest", "/api/monitor", "/api/management/status",
))
DESKTOP_POST_PATHS = frozenset((
    "/api/account-config", "/api/account-config/delete",
    "/api/management/restart", "/api/management/stop",
    "/api/trade/algo/list", "/api/trade/algo/query", "/api/trade/algo/submit",
    "/api/trade/algo/pause", "/api/trade/algo/resume", "/api/trade/algo/cancel",
))


def desktop_proof(key):
    return hmac.new(key.encode("utf-8"), b"cfquant-desktop-local-v1", hashlib.sha256).hexdigest()


def local_endpoint(endpoint):
    url = urllib.parse.urlsplit(endpoint)
    if (url.scheme != "http" or url.username is not None or url.password is not None
            or url.query or url.fragment or url.path not in ("", "/", "/api/health")):
        raise ValueError("Automatic attachment requires a local HTTP service URL")
    host = "127.0.0.1" if url.hostname == "localhost" else url.hostname
    if not host or not ipaddress.ip_address(host).is_loopback:
        raise ValueError("Automatic attachment is only available on loopback")
    port = url.port or 80
    authority = "[%s]" % host if ":" in host else host
    return "http://%s:%d" % (authority, port), host, port


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _health(endpoint):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())
    with opener.open(endpoint + "/api/health", timeout=3) as response:
        payload = json.loads(response.read(128 * 1024).decode("utf-8"))
    data = payload.get("data") or {}
    if (payload.get("ok") is not True or not data.get("running_core_version")
            or not data.get("boot_id") or data.get("status") not in ("ok", "starting", "restart_required")):
        raise ValueError("The listener is not a supported CFQuant service")
    return data


def _listener(host, port):
    import psutil
    wildcard = "::" if ":" in host else "0.0.0.0"
    pids = {row.pid for row in psutil.net_connections(kind="tcp")
            if row.status == psutil.CONN_LISTEN and row.laddr.port == port
            and row.laddr.ip in (host, wildcard) and row.pid}
    if not pids:
        raise ConnectionError("The local service is not running")
    if len(pids) != 1:
        raise ValueError("Cannot identify the local listener")
    process = psutil.Process(pids.pop())
    if process.username().casefold() != psutil.Process().username().casefold():
        raise PermissionError("The service belongs to another OS user")
    args = process.cmdline()
    modules = {"cfquant.runtime_services", "cfquant.center_runtime", "cfquant_web_server"}
    module = any(args[i] == "-m" and args[i + 1] in modules for i in range(len(args) - 1))
    script = any(Path(arg).name.lower() == "cfquant_web_server.py" for arg in args[1:])
    if not (module or script):
        raise ValueError("The listener is not a recognized CFQuant process")
    return process


def _runtime_paths(process):
    environment = process.environ()
    cwd = Path(process.cwd())

    def absolute(value):
        path = Path(value)
        return path.resolve() if path.is_absolute() else (cwd / path).resolve()

    state = environment.get("CFQUANT_HOME") or environment.get("CFQUANT_STATE_DIR")
    if not state:
        if (cwd / "cfquant_web_server.py").is_file() and (cwd / "pyproject.toml").is_file():
            state = str(cwd)
        elif environment.get("LOCALAPPDATA"):
            state = str(Path(environment["LOCALAPPDATA"]) / "cfquant")
        else:
            raise ValueError("Cannot locate the service state directory")
    runtime = absolute(environment.get("CFQUANT_RUNTIME_DIR") or str(absolute(state) / "runtime"))
    database = absolute(environment.get("CFQUANT_WEB_SETTINGS_DB_FILE") or str(runtime / "db/cfquant_web_config.db"))
    internal = absolute(environment.get("CFQUANT_INTERNAL_API_KEY_FILE") or str(runtime / "config/cfquant_internal_api_key"))
    return environment, database, internal


def discover_local_service(endpoint="http://127.0.0.1:8765"):
    """Return private connection headers after verifying the live port owner.

    New cores accept a local desktop proof. Older cores can reuse an existing
    primary API key. No password is read, recovered, or reset.
    """
    endpoint, host, port = local_endpoint(endpoint)
    process = _listener(host, port)
    identity = (process.pid, process.create_time())
    health = _health(endpoint)
    environment, database, internal = _runtime_paths(process)
    headers = {}
    if health.get("desktop_local_auth") == 1:
        key = environment.get("CFQUANT_INTERNAL_API_KEY") or internal.read_text(encoding="ascii").strip()
        if not key:
            raise ValueError("The local desktop credential is unavailable")
        headers[DESKTOP_HEADER] = desktop_proof(key)
    else:
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=2)) as conn:
            settings = dict(conn.execute("select key, value from settings where key in ('api_key', 'web_auth_enabled')"))
        key = str(settings.get("api_key") or "").strip()
        if key and not key.startswith("cfqm_"):
            headers["X-API-Key"] = key
        elif str(settings.get("web_auth_enabled") or "0").lower() in ("1", "true", "yes", "on"):
            raise ValueError("This older core needs an update or a manual login")
        managed = environment.get("CFQUANT_MANAGEMENT_TOKEN_FILE")
        if managed:
            path = Path(managed)
            if not path.is_absolute():
                path = Path(process.cwd()) / path
            headers["X-CFQuant-Management-Key"] = path.read_text(encoding="ascii").strip()
    current = _listener(host, port)
    if identity != (current.pid, current.create_time()) or _health(endpoint).get("boot_id") != health["boot_id"]:
        raise ValueError("The local service changed during attachment; retry")
    return {"endpoint": endpoint, "headers": headers, "pid": process.pid,
            "boot_id": health["boot_id"], "version": health["running_core_version"]}


if __name__ == "__main__":
    import sys
    try:
        # This entry point is consumed through a private pipe by the native app.
        result = discover_local_service(sys.argv[1])
    except Exception:
        result = {"error": "无法自动接入：请确认服务属于当前 Windows 用户；旧版服务可升级核心或手动登录。"}
    sys.stdout.write(json.dumps(result, ensure_ascii=True))
