# -*- coding: utf-8 -*-
import sys
sys.dont_write_bytecode = True

import argparse
import base64
from contextlib import contextmanager
from contextvars import ContextVar
import email.parser
import email.policy
import fnmatch
import hashlib
import inspect
import io
import itertools
import json
import math
import mimetypes
import os
from pathlib import Path
# Embedded Python's ._pth can omit the entry script directory. Select the
# adjacent package before the first cfquant import; adjusting sys.path later
# cannot replace a stale package that is already cached in sys.modules.
_ENTRY_PACKAGE_ROOT = Path(__file__).resolve().parents[1]
if (_ENTRY_PACKAGE_ROOT / "cfquant" / "__init__.py").is_file():
    sys.path.insert(0, str(_ENTRY_PACKAGE_ROOT))

from cfquant.diagnostics import latency_report, SCHEMA as QUOTE_LATENCY_SCHEMA
from cfquant.stock_connect import connect_account_type, normalize_connect_code, validate_connect_order, validate_connect_market
from cfquant.qmt_binding_settings import normalize_qmt_runtime_settings, qmt_runtime_identity
from cfquant.transport_config import load_transport_config, saved_transport_mode, TransportConfigMigrationError
from cfquant.local_connection import DESKTOP_HEADER, DESKTOP_GET_PATHS, DESKTOP_POST_PATHS, desktop_proof
from cfquant.qmt_proxy import (
    QmtProxyCredentialStore,
    normalize_qmt_proxy_settings,
    qmt_proxy_environment,
)
from cfquant.qmt_vm_settings import normalize_qmt_vm_settings, qmt_vm_settings_enabled
from cfquant.qmt_vm_runtime import start_feature_process, preflight_feature_process
from cfquant.qmt_dependencies import check_login_dependencies, report_startup_dependencies
from cfquant import remote_management as remote_agent_module
from cfquant.trading_monitor import TradingMonitor, monitored_request
from cfquant.monitor_notifications import MonitorNotificationService
from cfquant.webhook import normalize_webhook, public_binding, send_webhook, validate_message
from cfquant.monitor_performance import PerformanceSampler
import posixpath
import queue
import re
import secrets
import shutil
import sqlite3
import socket
import stat
import subprocess
import tempfile
import threading
import time
import tokenize
import urllib.parse
import urllib.request
import uuid
import zipfile
from cfquant.log_management import (
    RollingLogWriter,
    component_log_dirs,
    retention_days as validate_log_retention_days,
    log_files as list_log_files,
    read_log as read_managed_log,
)
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from functools import wraps
try:
    import psutil
except Exception:
    psutil = None
try:
    from importlib import resources as importlib_resources
    if not hasattr(importlib_resources, "files"):
        raise ImportError
except Exception:
    try:
        import importlib_resources
    except Exception:
        importlib_resources = None

_PROJECT_DIR = str(Path(__file__).resolve().parents[1])
_PACKAGE_DIR = os.path.dirname(os.path.abspath(__import__("cfquant").__file__))


def _is_project_root(path):
    """Return whether *path* is a complete runnable cfquant project.

    The web entry point can be launched with an old editable/site-packages
    installation already present in the selected Python environment.  Using
    that imported package's parent as the update root can therefore make an
    update modify a different, stale installation than the one that launched
    this process.  The script directory is the authoritative project root
    whenever it contains the runnable project files.
    """
    path = os.path.abspath(path)
    return (
        os.path.isfile(os.path.join(path, "pyproject.toml"))
        and os.path.isfile(os.path.join(path, "cfquant_web_server.py"))
        and os.path.isfile(os.path.join(path, "web_dashboard", "index.html"))
        and os.path.isfile(os.path.join(path, "cfquant", "__init__.py"))
    )


_IMPORTED_SOURCE_ROOT = os.path.abspath(os.path.join(_PACKAGE_DIR, os.pardir))
_SOURCE_ROOT = _PROJECT_DIR if _is_project_root(_PROJECT_DIR) else _IMPORTED_SOURCE_ROOT
_RUNNING_FROM_SOURCE = _is_project_root(_SOURCE_ROOT)


def _prepend_import_path(path):
    path = os.path.abspath(path)
    if not os.path.isdir(path):
        return
    normalized = path.lower()
    sys.path = [
        item for item in sys.path
        if os.path.abspath(item or os.curdir).lower() != normalized
    ]
    sys.path.insert(0, path)


_prepend_import_path(_PROJECT_DIR)

from cfquant.client import CfquantError, CfquantTimeout, SocketRpcClient
from cfquant.api_access import ApiAccessStore, AccessDenied, DEFAULT_LIMITS, permission_for, ACCOUNT_OPTIONAL
from cfquant.batch_orders import (
    CFTRADER_BATCH_ACTIONS, CFTRADER_BATCH_CANCEL_ACTIONS, CFTRADER_BATCH_ORDER_ACTIONS,
    batch_cancel_result_rows, batch_rejected, batch_result, batch_result_rows, batch_unknown,
    prepare_batch_cancels, prepare_batch_orders, prepare_batch_cancel_request, prepare_batch_request,
    validate_batch_cancel_response, validate_batch_response,
)
from cfquant import _editable_install
from cfquant import xtconstant as cf_xtconstant
from cfquant.qmt_strategy_deploy import (QmtStrategyManager, account_qmt_roots,
    normalize_strategy_settings, qmt_root, entry_script_for_mode, read_entry_source,
    configured_pipe_source, PipeStrategyController)
from cfquant.qmt_strategy_recovery import QmtStrategyRecoveryScheduler, StrategyRecoveryBusy
from cfquant.channels import configured_bridges, normalize_bridge_id
from cfquant.config import get_config as get_cfquant_config
from cfquant.logging_i18n import normalize_log_enabled, normalize_log_language
from cfquant.level2 import L2_PERIODS
from cfquant.protocol import dataframe_numeric_rows
from cfquant.pipe_transport import DEFAULT_PIPE_NAME, normalize_pipe_name
from cfquant.protocol import decode_value, loads_message, new_id, pack_event, pack_response, pack_whole_quote_event
from cfquant.protocol import is_readonly_request
from cfquant.quote_service import ProjectQuoteService
from cfquant.algo import ALGO_ACTIONS, AlgoEngine, AlgoStore
from cfquant.algo_broker import RoutedAlgoBroker
from cfquant.smart_orders import SMART_ACTIONS, SmartOrderEngine
from cfquant.planning_broker import PlanningBroker
from cfquant.position_sizing import calculate_position
from cfquant.subscription_store import SubscriptionStore
from cfquant.subscription_manager import SubscriptionManager
from cfquant.qmt_python_runtime import QmtPythonRuntime

ALGO_ACTIONS = ALGO_ACTIONS | SMART_ACTIONS
from cfquant.flow_control import KeyedExecutor, OrderedSender
from cfquant.quote_history import QuoteHistory
from cfquant.runtime_report import read_qmt_runtime_markers as read_qmt_runtime_marker_files
from cfquant.runtime_report import module_source_state
from cfquant.version import WEB_VERSION, __version__ as CORE_VERSION
from cfquant.diagnostic_context import versioned_message
from cfquant.build_info import build_identity
from cfquant.tcp_transport import SocketTransport


BASE_DIR = os.path.abspath(os.environ.get("CFQUANT_BASE_DIR") or _SOURCE_ROOT)
CORE_VERSION_PATH = os.path.join(BASE_DIR, "cfquant", "version.py")
STATIC_DIR = os.environ.get("CFQUANT_WEB_STATIC_DIR") or os.path.join(BASE_DIR, "web_dashboard")
PACKAGE_STATIC_NAME = "web_dashboard"


def default_state_dir():
    configured = os.environ.get("CFQUANT_HOME") or os.environ.get("CFQUANT_STATE_DIR")
    if configured:
        return os.path.abspath(os.path.expanduser(os.path.expandvars(configured)))
    if _RUNNING_FROM_SOURCE:
        return BASE_DIR
    if os.name == "nt":
        root = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA") or os.path.expanduser("~")
        return os.path.abspath(os.path.join(root, "cfquant"))
    root = os.environ.get("XDG_STATE_HOME") or os.path.join(os.path.expanduser("~"), ".local", "state")
    return os.path.abspath(os.path.join(root, "cfquant"))


STATE_DIR = default_state_dir()
RUNTIME_DIR = os.path.abspath(os.environ.get("CFQUANT_RUNTIME_DIR") or os.path.join(STATE_DIR, "runtime"))
RUNTIME_CONFIG_DIR = os.path.join(RUNTIME_DIR, "config")
RUNTIME_DB_DIR = os.path.join(RUNTIME_DIR, "db")
RUNTIME_MEDIA_DIR = os.path.join(RUNTIME_DIR, "media")
RUNTIME_REPORTS_DIR = os.path.join(RUNTIME_DIR, "reports")
RUNTIME_STATUS_DIR = os.path.join(RUNTIME_DIR, "status")
QMT_RUNTIME_MARKER_DIR = os.path.abspath(
    os.environ.get("CFQUANT_QMT_RUNTIME_MARKER_DIR") or os.path.join(RUNTIME_STATUS_DIR, "qmt_runtime")
)
RUNTIME_AVATAR_DIR = os.path.join(RUNTIME_MEDIA_DIR, "avatars")
try:
    os.makedirs(RUNTIME_CONFIG_DIR, exist_ok=True)
    os.makedirs(RUNTIME_DB_DIR, exist_ok=True)
    os.makedirs(RUNTIME_MEDIA_DIR, exist_ok=True)
    os.makedirs(RUNTIME_REPORTS_DIR, exist_ok=True)
    os.makedirs(RUNTIME_STATUS_DIR, exist_ok=True)
    os.makedirs(QMT_RUNTIME_MARKER_DIR, exist_ok=True)
    os.makedirs(RUNTIME_AVATAR_DIR, exist_ok=True)
except Exception:
    if os.environ.get("CFQUANT_DATA_ROOT"):
        raise RuntimeError("安装目录中的运行数据不可写，请检查目录权限或磁盘空间")
    RUNTIME_DIR = os.path.join(tempfile.gettempdir(), "cfquant", "runtime")
    RUNTIME_CONFIG_DIR = os.path.join(RUNTIME_DIR, "config")
    RUNTIME_DB_DIR = os.path.join(RUNTIME_DIR, "db")
    RUNTIME_MEDIA_DIR = os.path.join(RUNTIME_DIR, "media")
    RUNTIME_REPORTS_DIR = os.path.join(RUNTIME_DIR, "reports")
    RUNTIME_STATUS_DIR = os.path.join(RUNTIME_DIR, "status")
    QMT_RUNTIME_MARKER_DIR = os.path.abspath(
        os.environ.get("CFQUANT_QMT_RUNTIME_MARKER_DIR") or os.path.join(RUNTIME_STATUS_DIR, "qmt_runtime")
    )
    RUNTIME_AVATAR_DIR = os.path.join(RUNTIME_MEDIA_DIR, "avatars")
    for directory in (
        RUNTIME_CONFIG_DIR,
        RUNTIME_DB_DIR,
        RUNTIME_MEDIA_DIR,
        RUNTIME_REPORTS_DIR,
        RUNTIME_STATUS_DIR,
        QMT_RUNTIME_MARKER_DIR,
        RUNTIME_AVATAR_DIR,
    ):
        try:
            os.makedirs(directory, exist_ok=True)
        except Exception:
            pass
LOG_DIR = os.path.abspath(os.environ.get("CFQUANT_LOG_DIR") or os.path.join(STATE_DIR, "log"))
try:
    LOG_COMPONENT_DIRS = component_log_dirs(LOG_DIR)
except Exception:
    if os.environ.get("CFQUANT_DATA_ROOT"):
        raise RuntimeError("安装目录中的日志目录不可写，请检查目录权限或磁盘空间")
    LOG_DIR = os.path.join(tempfile.gettempdir(), "cfquant", "log")
    try:
        LOG_COMPONENT_DIRS = component_log_dirs(LOG_DIR)
    except Exception:
        LOG_DIR = tempfile.gettempdir()
        LOG_COMPONENT_DIRS = {name: LOG_DIR for name in ("web", "center", "startup", "pipe_hub", "qmt_bridge")}
LOG_FILE = os.path.join(LOG_COMPONENT_DIRS["web"], "cfquant_web_server.runtime.log")
LOG_RETENTION_DAYS = int(os.environ.get("CFQUANT_LOG_RETENTION_DAYS", "30"))
LOG_RETENTION_DAYS = max(1, min(3650, LOG_RETENTION_DAYS))
LOG_CLEANUP_INTERVAL_SECONDS = float(os.environ.get("CFQUANT_LOG_CLEANUP_INTERVAL_SECONDS", "21600"))


def read_python_dunder_version(path):
    path = os.path.abspath(str(path or ""))
    if not path or not os.path.isfile(path):
        return ""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            text = f.read(8192)
        match = re.search(r"__version__\s*=\s*['\"]([^'\"]+)['\"]", text)
        return match.group(1).strip() if match else ""
    except Exception:
        return ""


def current_core_version_info():
    file_version = read_python_dunder_version(CORE_VERSION_PATH)
    # Project/web/core are released as one unified version.  The imported
    # package can remain stale in an editable install after a file update, so
    # it must never override the project's declared version in the UI.
    version = file_version or CORE_VERSION
    source = "cfquant/version.py" if file_version else "imported cfquant.version"
    checked_at = time.time()
    identity = build_identity(version, _SOURCE_ROOT)
    return {
        "version": version,
        "source": source,
        "path": CORE_VERSION_PATH if file_version else "",
        "file_version": file_version,
        "imported_version": CORE_VERSION,
        "project_version": version,
        "import_stale": bool(file_version and file_version != CORE_VERSION),
        "checked_at": checked_at,
        "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(checked_at)),
        **identity,
    }


def current_core_version():
    return current_core_version_info().get("version") or CORE_VERSION


def _normalize_sdk_release_date(value):
    text = str(value or "").strip()
    if not text:
        return ""
    match = re.search(r"(20\d{2})[-/](\d{1,2})[-/](\d{1,2})", text)
    if match:
        return "%04d-%02d-%02d" % (
            int(match.group(1)),
            int(match.group(2)),
            int(match.group(3)),
        )
    match = re.search(r"(20\d{6})", text)
    if match:
        compact = match.group(1)
        return "%s-%s-%s" % (compact[:4], compact[4:6], compact[6:8])
    return text


def installed_python_sdk_info(fallback_date=""):
    try:
        try:
            from importlib import metadata as importlib_metadata
        except ImportError:
            import importlib_metadata
        distribution = importlib_metadata.distribution("cfquant")
        version = str(distribution.version or "").strip()
        if not version:
            raise RuntimeError("cfquant distribution version is empty")
        release_date = ""
        release_date_source = ""
        for metadata_key in ("Release-Date", "Release-Date-Time"):
            release_date = _normalize_sdk_release_date(
                distribution.metadata.get(metadata_key)
            )
            if release_date:
                release_date_source = "package_metadata"
                break
        if not release_date:
            release_date = _normalize_sdk_release_date(fallback_date)
            if release_date:
                release_date_source = "project_version"
        return {
            "version": version,
            "source": "importlib.metadata",
            "error": "",
            "release_date": release_date,
            "release_date_source": release_date_source,
        }
    except Exception as error:
        return {
            "version": "",
            "source": "",
            "error": str(error),
            "release_date": "",
            "release_date_source": "",
        }


def _version_date_tuple(version):
    match = re.search(r"(20\d{6})", str(version or ""))
    if not match:
        return None
    value = match.group(1)
    try:
        return int(value[:4]), int(value[4:6]), int(value[6:8])
    except Exception:
        return None


def version_date_text(version):
    value = _version_date_tuple(version)
    if not value:
        return ""
    return "%04d-%02d-%02d" % value


def latest_version_date_text(*versions):
    values = [_version_date_tuple(version) for version in versions]
    values = [value for value in values if value]
    if not values:
        return ""
    return "%04d-%02d-%02d" % max(values)


def project_script_path(filename):
    candidates = []
    for base in (BASE_DIR, _SOURCE_ROOT, _PROJECT_DIR):
        path = os.path.abspath(os.path.join(base, filename))
        if path not in candidates:
            candidates.append(path)
    for path in candidates:
        if os.path.isfile(path):
            return path
    return candidates[0] if candidates else os.path.abspath(filename)


def normalize_official_site_url(site_url=None):
    value = str(site_url or DEFAULT_OFFICIAL_SITE_URL or "").strip()
    return value.rstrip("/")


def official_site_api_url(path, site_url=None):
    base = normalize_official_site_url(site_url)
    if not base:
        return ""
    return urllib.parse.urljoin(base + "/", str(path or "").lstrip("/"))


def fetch_json_url(url, timeout=None):
    if timeout is None:
        timeout = UPDATE_REMOTE_TIMEOUT_SECONDS
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "cfquant-web/%s" % current_core_version()},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(1024 * 1024)
    text = raw.decode("utf-8", errors="replace")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise RuntimeError("invalid json response")
    if data.get("ok") is False:
        raise RuntimeError(str(data.get("error") or "official site api failed"))
    return data


def official_release_info(site_url=None):
    endpoint = official_site_api_url("/api/releases/latest", site_url)
    if not endpoint:
        raise RuntimeError("未配置 cfquant 官网地址")
    data = fetch_json_url(endpoint)
    release = data.get("release") if isinstance(data.get("release"), dict) else data
    release = dict(release)
    download_url = str(release.get("download_url") or release.get("latest_download_url") or "").strip()
    if download_url and not re.match(r"^https?://", download_url, re.I):
        download_url = urllib.parse.urljoin(endpoint, download_url)
    if not download_url:
        download_url = official_site_api_url("/api/releases/latest/download", site_url)
    release["download_url"] = download_url
    release.setdefault("source", "cfquant.org")
    release.setdefault("site_url", normalize_official_site_url(site_url))
    return release


def _safe_static_rel_path(path):
    if path in ("", "/"):
        path = "/index.html"
    rel_path = posixpath.normpath(urllib.parse.unquote(path or ""))
    rel_path = rel_path.lstrip("/")
    if rel_path in ("", "."):
        rel_path = "index.html"
    parts = [part for part in rel_path.split("/") if part and part != "."]
    if not parts or any(part == ".." for part in parts):
        return ""
    return "/".join(parts)


def _package_static_file(rel_path):
    if importlib_resources is None:
        return None
    try:
        node = importlib_resources.files(PACKAGE_STATIC_NAME)
        for part in rel_path.split("/"):
            node = node.joinpath(part)
        return node if node.is_file() else None
    except Exception:
        return None


def static_assets_available():
    index_path = os.path.join(STATIC_DIR, "index.html")
    if os.path.isfile(index_path):
        return True
    return _package_static_file("index.html") is not None


PUBLIC_AI_DOCUMENT_PATHS = frozenset((
    "docs/AI_AGENT_INTEGRATION.md",
    "docs/AI_MCP_TRADING.md",
    "docs/AI_STRATEGY_MIGRATION.md",
    "docs/API_REFERENCE.md",
))


def read_static_asset(path):
    from cfquant.web_view import stamp_release_version
    rel_path = _safe_static_rel_path(path)
    if not rel_path:
        raise PermissionError("forbidden static path")
    # Only publish these public guides, never expose the project document tree.
    if rel_path in PUBLIC_AI_DOCUMENT_PATHS:
        source_path = os.path.join(_SOURCE_ROOT, *rel_path.split("/"))
        if os.path.isfile(source_path):
            with open(source_path, "rb") as f:
                return rel_path, f.read()
    static_root = os.path.abspath(STATIC_DIR)
    full_path = os.path.abspath(os.path.join(static_root, rel_path.replace("/", os.sep)))
    try:
        if os.path.commonpath([static_root, full_path]) == static_root and os.path.isfile(full_path):
            with open(full_path, "rb") as f:
                raw = f.read()
                return rel_path, (stamp_release_version(rel_path, raw, current_core_version())
                                  if rel_path in {"index.html", "app.js"} else raw)
    except ValueError:
        pass
    node = _package_static_file(rel_path)
    if node is not None:
        raw = node.read_bytes()
        return rel_path, (stamp_release_version(rel_path, raw, current_core_version())
                          if rel_path in {"index.html", "app.js"} else raw)
    return rel_path, None


TCP_HOST = get_cfquant_config()["host"]
TCP_PORT = int(get_cfquant_config()["port"])
PIPE_HUB_ENTRY = os.environ.get("CFQUANT_PIPE_HUB_ENTRY") or os.path.join(_SOURCE_ROOT, "cfquant_pipe_hub.py")
PIPE_HUB_MODULE = "cfquant_pipe_hub"
PIPE_HUB_STDOUT_LOG = os.path.join(LOG_COMPONENT_DIRS["pipe_hub"], "cfquant_pipe_hub.stdout.log")
PIPE_HUB_STDERR_LOG = os.path.join(LOG_COMPONENT_DIRS["pipe_hub"], "cfquant_pipe_hub.stderr.log")
PIPE_HUB_STATUS_FILE = os.environ.get("CFQUANT_PIPE_HUB_STATUS_FILE") or os.path.join(
    RUNTIME_STATUS_DIR,
    "cfquant_pipe_hub_status.json",
)
QMT_BRIDGE_CONFIG_FILENAME = os.environ.get("CFQUANT_QMT_BRIDGE_CONFIG_FILENAME", "cfquant_bridge_config.json")
TCP_DISCOVERY_KEY = os.environ.get("CFQUANT_DISCOVERY_KEY", "cfquant.runtime")
APPLICATION_REQUEST_CHANNEL = os.environ.get("CFQUANT_WEB_REQUEST_CHANNEL", "cfquant.web.request")
TCP_REGISTRY_INTERVAL_SECONDS = float(os.environ.get("CFQUANT_TCP_REGISTRY_INTERVAL_SECONDS", "5"))
try:
    _LOG_FP = RollingLogWriter(LOG_FILE)
    _WINDOWLESS = os.path.basename(sys.executable).lower() == "pythonw.exe"
    if _WINDOWLESS or sys.stdout is None:
        sys.stdout = _LOG_FP
    if _WINDOWLESS or sys.stderr is None:
        sys.stderr = _LOG_FP
except Exception:
    _LOG_FP = None
DEFAULT_ACCOUNT_ID = os.environ.get("CFQUANT_ACCOUNT_ID", "").strip()
DEFAULT_BINDING_MODE = "lite"
WEB_CONFIG_FILE = os.environ.get("CFQUANT_WEB_CONFIG_FILE") or os.path.join(
    RUNTIME_CONFIG_DIR,
    "cfquant_web_config.json",
)
WEB_SETTINGS_DB_FILE = os.environ.get("CFQUANT_WEB_SETTINGS_DB_FILE") or os.path.join(
    RUNTIME_DB_DIR,
    "cfquant_web_config.db",
)
RECONNECT_COOLDOWN_SECONDS = float(os.environ.get("CFQUANT_WEB_RECONNECT_COOLDOWN", "30"))
ENV_BRIDGES = configured_bridges()
BRIDGES = dict(ENV_BRIDGES)
DEFAULT_BRIDGE_ID = normalize_bridge_id(
    os.environ.get("CFQUANT_WEB_DEFAULT_BRIDGE_ID") or next(iter(ENV_BRIDGES.keys()))
)
if DEFAULT_BRIDGE_ID not in ENV_BRIDGES:
    DEFAULT_BRIDGE_ID = next(iter(ENV_BRIDGES.keys()))
CHANNELS = ENV_BRIDGES[DEFAULT_BRIDGE_ID]["channels"]
CALLBACK_EVENT_CHANNEL = CHANNELS["callback"]
STATUS_CHECK_INTERVAL_SECONDS = float(os.environ.get("CFQUANT_WEB_STATUS_INTERVAL", "5"))
STATUS_PROBE_TIMEOUT_SECONDS = float(os.environ.get("CFQUANT_WEB_STATUS_PROBE_TIMEOUT", "8"))
PIPE_HUB_STATUS_CACHE_SECONDS = float(os.environ.get("CFQUANT_WEB_PIPE_HUB_STATUS_CACHE_SECONDS", "2"))
RUNTIME_REPORT_TTL_SECONDS = float(os.environ.get("CFQUANT_QMT_RUNTIME_REPORT_TTL", "75"))
QMT_RUNTIME_VERSION_FILE = os.environ.get("CFQUANT_QMT_RUNTIME_VERSION_FILE") or os.path.join(
    RUNTIME_STATUS_DIR,
    "cfquant_qmt_runtime_versions.json",
)
QMT_AUTO_LOGIN_STATE_FILE = os.environ.get("CFQUANT_QMT_AUTO_LOGIN_STATE_FILE") or os.path.join(
    RUNTIME_STATUS_DIR,
    "qmt_auto_login_sessions.json",
)
QMT_AUTO_LOGIN_CAPTURE_SCRIPT_NAME = os.environ.get(
    "CFQUANT_QMT_AUTO_LOGIN_CAPTURE_SCRIPT",
    "cfquant_capture_linkMini.bat",
)
QMT_AUTO_LOGIN_RESTART_ARG = os.environ.get("CFQUANT_QMT_AUTO_LOGIN_RESTART_ARG", "linkMini")
ACCOUNT_CACHE_REFRESH_SECONDS = max(1.0, float(os.environ.get("CFQUANT_WEB_ACCOUNT_CACHE_INTERVAL", "5")))
ACCOUNT_CACHE_IDLE_SECONDS = max(1.0, float(os.environ.get("CFQUANT_WEB_ACCOUNT_CACHE_IDLE_SECONDS", "90")))
ACCOUNT_CACHE_EVENT_REFRESH_SECONDS = 2.0
# QMT opens its receive and send endpoints independently during startup. Probe
# quickly at first, then back off to avoid polling a bridge that stays offline.
ACCOUNT_CACHE_QMT_RETRY_DELAYS = (2.0, 5.0, 15.0, 30.0, 60.0)
ACCOUNT_QUERY_TIMEOUT_SECONDS = float(os.environ.get("CFQUANT_WEB_ACCOUNT_QUERY_TIMEOUT", "30"))
ACCOUNT_CACHE_BACKGROUND_TIMEOUT_SECONDS = max(
    0.5,
    min(
        ACCOUNT_QUERY_TIMEOUT_SECONDS,
        float(os.environ.get("CFQUANT_WEB_ACCOUNT_CACHE_BACKGROUND_TIMEOUT", "5")),
    ),
)
ACCOUNT_CACHE_PREWARM_SECTIONS = tuple(
    section.strip().lower()
    for section in os.environ.get("CFQUANT_WEB_ACCOUNT_CACHE_PREWARM_SECTIONS", "").split(",")
    if section.strip()
)
UPDATE_UPLOAD_MAX_BYTES = int(os.environ.get("CFQUANT_UPDATE_UPLOAD_MAX_BYTES", str(80 * 1024 * 1024)))
AVATAR_UPLOAD_MAX_BYTES = int(os.environ.get("CFQUANT_AVATAR_UPLOAD_MAX_BYTES", str(2 * 1024 * 1024)))
DEFAULT_UPDATE_REPO_URL = os.environ.get("CFQUANT_UPDATE_REPO_URL", "https://github.com/95ge/cfquant.git").strip()
DEFAULT_OFFICIAL_SITE_URL = os.environ.get("CFQUANT_OFFICIAL_SITE_URL", "https://cfquant.org").strip().rstrip("/")
DEFAULT_UPDATE_REF = os.environ.get("CFQUANT_UPDATE_REF", "main").strip()
UPDATE_REMOTE_CACHE_SECONDS = float(os.environ.get("CFQUANT_UPDATE_REMOTE_CACHE_SECONDS", "300"))
UPDATE_REMOTE_TIMEOUT_SECONDS = float(os.environ.get("CFQUANT_UPDATE_REMOTE_TIMEOUT_SECONDS", "12"))
SOURCE_EDITABLE_INSTALL_TIMEOUT_SECONDS = float(
    os.environ.get("CFQUANT_SOURCE_EDITABLE_INSTALL_TIMEOUT_SECONDS", "180")
)
PROJECT_UPDATE_DIR = os.path.join(
    BASE_DIR if _RUNNING_FROM_SOURCE else STATE_DIR,
    ".cfquant_project_updates",
)
PROJECT_UPDATE_BACKUP_KEEP = int(os.environ.get("CFQUANT_PROJECT_UPDATE_BACKUP_KEEP", "2"))
PROJECT_UPDATE_TRADE_WRITE_PATHS = frozenset({
    "/api/order",
    "/api/credit/order",
    "/api/future/order",
    "/api/future-option/order",
    "/api/stock-option/order",
    "/api/orders/batch",
    "/api/credit/orders/batch",
    "/api/future/orders/batch",
    "/api/future-option/orders/batch",
    "/api/stock-option/orders/batch",
    "/api/cancel",
    "/api/trade/condition/submit",
    "/api/trade/plan/submit",
    "/api/trade/plan/cancel",
    "/api/trade/algo/submit",
    "/api/trade/algo/pause",
    "/api/trade/algo/resume",
    "/api/trade/algo/cancel",
})
QMT_ENTRY_SCRIPT_NAMES = (
    "CFQUANT_CTYPE_ALL_LOWLAT.py",
    "CFQUANT_LITE.py",
    "CFQUANT.py",
    "CFQUANT_TRADE_LOWLAT.py",
    os.path.join("同账号独立市场", "CFQUANT_CTYPE_ALL_LOWLAT_SH.py"),
    os.path.join("同账号独立市场", "CFQUANT_CTYPE_ALL_LOWLAT_SZ.py"),
    os.path.join("同账号独立市场", "CFQUANT_TRADE_LOWLAT_SH.py"),
    os.path.join("同账号独立市场", "CFQUANT_TRADE_LOWLAT_SZ.py"),
    os.path.join("同账号独立市场", "CFQUANT_LITE_SH.py"),
    os.path.join("同账号独立市场", "CFQUANT_LITE_SZ.py"),
)


def qmt_entry_script_name_for_target(mode, qmt_role="normal", market=""):
    """Return the source entry script used by a saved QMT binding target."""
    return entry_script_for_mode(mode, str(qmt_role or "normal").strip().lower(), market)


WEB_BOUND_HOST = None
WEB_BOUND_PORT = None
WEB_RESTART_REQUEST = None
MANAGEMENT_BOOT_ID = uuid.uuid4().hex
MANAGEMENT_STARTED_AT = time.time()
MANAGEMENT_READY = False
MANAGEMENT_API_PATHS = frozenset({
    "/api/management/status", "/api/management/restart", "/api/management/stop",
    "/api/setup/initialize", "/api/account-config", "/api/account-config/delete", "/api/account-config/qmt-password",
    "/api/account-config/draft",
    "/api/bindings/status", "/api/project-updates/status", "/api/project-updates/official",
    "/api/project-updates/github", "/api/project-updates/rollback", "/api/project-updates/ensure-latest",
    "/api/version", "/api/config", "/api/remote-management", "/api/qmt/strategies/recover", "/api/tcp-listener",
})
WEB_RESTART_LOCK = threading.RLock()
WEB_RELOAD_WAIT_HOST_ENV = "CFQUANT_WEB_RELOAD_WAIT_HOST"
WEB_RELOAD_WAIT_PORT_ENV = "CFQUANT_WEB_RELOAD_WAIT_PORT"
WEB_RELOAD_WAIT_SECONDS_ENV = "CFQUANT_WEB_RELOAD_WAIT_SECONDS"
WEB_RELOAD_WAIT_DEFAULT_SECONDS = float(os.environ.get("CFQUANT_WEB_RELOAD_WAIT_DEFAULT_SECONDS", "35"))
WEB_AUTH_TOKENS = {}
WEB_AUTH_LOCK = threading.RLock()
WEB_AUTH_COOKIE_NAME = "cfquant_web_token"
WEB_AUTH_SESSION_TTL_SECONDS = float(os.environ.get("CFQUANT_WEB_AUTH_SESSION_TTL_SECONDS", str(30 * 24 * 3600)))
INTERNAL_API_KEY_HEADER = "X-CFQuant-Internal-Key"
INTERNAL_API_KEY_FILE = os.path.abspath(
    os.environ.get("CFQUANT_INTERNAL_API_KEY_FILE")
    or os.path.join(RUNTIME_CONFIG_DIR, "cfquant_internal_api_key")
)
PUBLIC_API_PATHS = frozenset({"/api/health"})
INTERNAL_API_PATHS = frozenset({"/api/internal/runtime-route"})
INTERNAL_API_KEY_LOCK = threading.RLock()
_INTERNAL_API_KEY = None
BUILTIN_AVATARS = (
    {"id": "market-blue", "name": "Market Blue", "url": "/avatars/market-blue.svg"},
    {"id": "signal-green", "name": "Signal Green", "url": "/avatars/signal-green.svg"},
    {"id": "copper-grid", "name": "Copper Grid", "url": "/avatars/copper-grid.svg"},
    {"id": "violet-node", "name": "Violet Node", "url": "/avatars/violet-node.svg"},
    {"id": "slate-wave", "name": "Slate Wave", "url": "/avatars/slate-wave.svg"},
    {"id": "amber-pulse", "name": "Amber Pulse", "url": "/avatars/amber-pulse.svg"},
    {"id": "teal-orbit", "name": "Teal Orbit", "url": "/avatars/teal-orbit.svg"},
    {"id": "rose-circuit", "name": "Rose Circuit", "url": "/avatars/rose-circuit.svg"},
)
DEFAULT_AVATAR_URL = BUILTIN_AVATARS[0]["url"]
BUILTIN_AVATAR_URLS = set(item["url"] for item in BUILTIN_AVATARS)
AVATAR_UPLOAD_URL_PREFIX = "/media/avatars/"
AVATAR_UPLOAD_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
STOCK_BUY = 23
STOCK_SELL = 24
FIX_PRICE = 11
CREDIT_BUY = 33
CREDIT_SELL = 34
CREDIT_FIN_BUY = 27
CREDIT_SLO_SELL = 28
CREDIT_BUY_SECU_REPAY = 29
CREDIT_DIRECT_SECU_REPAY = 30
CREDIT_SELL_SECU_REPAY = 31
CREDIT_DIRECT_CASH_REPAY = 32
CREDIT_FIN_BUY_SPECIAL = 70
CREDIT_SLO_SELL_SPECIAL = 71
CREDIT_BUY_SECU_REPAY_SPECIAL = 72
CREDIT_DIRECT_SECU_REPAY_SPECIAL = 73
CREDIT_SELL_SECU_REPAY_SPECIAL = 74
CREDIT_DIRECT_CASH_REPAY_SPECIAL = 75
FUTURE_OPEN_LONG = cf_xtconstant.FUTURE_OPEN_LONG
FUTURE_CLOSE_LONG_HISTORY = cf_xtconstant.FUTURE_CLOSE_LONG_HISTORY
FUTURE_CLOSE_LONG_TODAY = cf_xtconstant.FUTURE_CLOSE_LONG_TODAY
FUTURE_OPEN_SHORT = cf_xtconstant.FUTURE_OPEN_SHORT
FUTURE_CLOSE_SHORT_HISTORY = cf_xtconstant.FUTURE_CLOSE_SHORT_HISTORY
FUTURE_CLOSE_SHORT_TODAY = cf_xtconstant.FUTURE_CLOSE_SHORT_TODAY
FUTURE_CLOSE_LONG_TODAY_FIRST = cf_xtconstant.FUTURE_CLOSE_LONG_TODAY_FIRST
FUTURE_CLOSE_LONG_HISTORY_FIRST = cf_xtconstant.FUTURE_CLOSE_LONG_HISTORY_FIRST
FUTURE_CLOSE_SHORT_TODAY_FIRST = cf_xtconstant.FUTURE_CLOSE_SHORT_TODAY_FIRST
FUTURE_CLOSE_SHORT_HISTORY_FIRST = cf_xtconstant.FUTURE_CLOSE_SHORT_HISTORY_FIRST
FUTURE_CLOSE_LONG_TODAY_HISTORY_THEN_OPEN_SHORT = cf_xtconstant.FUTURE_CLOSE_LONG_TODAY_HISTORY_THEN_OPEN_SHORT
FUTURE_CLOSE_LONG_HISTORY_TODAY_THEN_OPEN_SHORT = cf_xtconstant.FUTURE_CLOSE_LONG_HISTORY_TODAY_THEN_OPEN_SHORT
FUTURE_CLOSE_SHORT_TODAY_HISTORY_THEN_OPEN_LONG = cf_xtconstant.FUTURE_CLOSE_SHORT_TODAY_HISTORY_THEN_OPEN_LONG
FUTURE_CLOSE_SHORT_HISTORY_TODAY_THEN_OPEN_LONG = cf_xtconstant.FUTURE_CLOSE_SHORT_HISTORY_TODAY_THEN_OPEN_LONG
FUTURE_OPEN = cf_xtconstant.FUTURE_OPEN
FUTURE_CLOSE = cf_xtconstant.FUTURE_CLOSE
FUTURE_ARBITRAGE_OPEN = cf_xtconstant.FUTURE_ARBITRAGE_OPEN
FUTURE_ARBITRAGE_CLOSE_HISTORY_FIRST = cf_xtconstant.FUTURE_ARBITRAGE_CLOSE_HISTORY_FIRST
FUTURE_ARBITRAGE_CLOSE_TODAY_FIRST = cf_xtconstant.FUTURE_ARBITRAGE_CLOSE_TODAY_FIRST
FUTURE_RENEW_LONG_CLOSE_HISTORY_FIRST = cf_xtconstant.FUTURE_RENEW_LONG_CLOSE_HISTORY_FIRST
FUTURE_RENEW_LONG_CLOSE_TODAY_FIRST = cf_xtconstant.FUTURE_RENEW_LONG_CLOSE_TODAY_FIRST
FUTURE_RENEW_SHORT_CLOSE_HISTORY_FIRST = cf_xtconstant.FUTURE_RENEW_SHORT_CLOSE_HISTORY_FIRST
FUTURE_RENEW_SHORT_CLOSE_TODAY_FIRST = cf_xtconstant.FUTURE_RENEW_SHORT_CLOSE_TODAY_FIRST
STOCK_OPTION_BUY_OPEN = cf_xtconstant.STOCK_OPTION_BUY_OPEN
STOCK_OPTION_SELL_CLOSE = cf_xtconstant.STOCK_OPTION_SELL_CLOSE
STOCK_OPTION_SELL_OPEN = cf_xtconstant.STOCK_OPTION_SELL_OPEN
STOCK_OPTION_BUY_CLOSE = cf_xtconstant.STOCK_OPTION_BUY_CLOSE
STOCK_OPTION_COVERED_OPEN = cf_xtconstant.STOCK_OPTION_COVERED_OPEN
STOCK_OPTION_COVERED_CLOSE = cf_xtconstant.STOCK_OPTION_COVERED_CLOSE
STOCK_OPTION_CALL_EXERCISE = cf_xtconstant.STOCK_OPTION_CALL_EXERCISE
STOCK_OPTION_PUT_EXERCISE = cf_xtconstant.STOCK_OPTION_PUT_EXERCISE
STOCK_OPTION_SECU_LOCK = cf_xtconstant.STOCK_OPTION_SECU_LOCK
STOCK_OPTION_SECU_UNLOCK = cf_xtconstant.STOCK_OPTION_SECU_UNLOCK
OPTION_FUTURE_OPTION_EXERCISE = cf_xtconstant.OPTION_FUTURE_OPTION_EXERCISE
ACCOUNT_ACTIONS = {
    "asset": "xttrader.query_stock_asset",
    "positions": "xttrader.query_stock_positions",
    "orders": "xttrader.query_stock_orders",
    "trades": "xttrader.query_stock_trades",
}
NORMAL_QMT_ACTIONS = {
    "xtdata.subscribe_quote",
    "xtdata.subscribe_whole_quote",
    "xtdata.subscribe_whole_quote_latency",
    "xtdata.unsubscribe_quote",
    "xtdata.download_history_data",
    "xtdata.download_history_data2",
    "xtdata.download_financial_data",
    "xtdata.download_financial_data2",
    "xtdata.get_local_data",
    "xtdata.get_financial_data",
    "xtdata.get_financial_data_ori",
    "xtdata.get_financial_data_raw",
    "xtdata.subscribe_formula",
    "xtdata.unsubscribe_formula",
    "xtdata.subscribe_l2thousand",
    "xtdata.subscribe_l2thousand_queue",
}
XTDATA_NORMAL_METHOD_PREFIXES = ("subscribe_", "unsubscribe_", "download_")
MARKET_ACCOUNT_ROW_SECTIONS = {"positions", "orders", "trades"}
CREDIT_ACTIONS = {
    "detail": "xttrader.query_credit_detail",
    "credit_detail": "xttrader.query_credit_detail",
    "subjects": "xttrader.query_credit_subjects",
    "credit_subjects": "xttrader.query_credit_subjects",
    "slo_code": "xttrader.query_credit_slo_code",
    "credit_slo_code": "xttrader.query_credit_slo_code",
    "assure": "xttrader.query_credit_assure",
    "credit_assure": "xttrader.query_credit_assure",
    "compacts": "xttrader.query_stk_compacts",
    "stk_compacts": "xttrader.query_stk_compacts",
}
CREDIT_ORDER_ACTIONS = {
    "credit_buy": {
        "order_type": CREDIT_BUY,
        "side": "buy",
        "label": "担保品买入",
        "description": "信用账户担保品买入，对应大 QMT passorder opType=33。",
    },
    "credit_sell": {
        "order_type": CREDIT_SELL,
        "side": "sell",
        "label": "担保品卖出",
        "description": "信用账户担保品卖出，对应大 QMT passorder opType=34。",
    },
    "credit_fin_buy": {
        "order_type": CREDIT_FIN_BUY,
        "side": "buy",
        "label": "融资买入",
        "description": "信用账户融资买入，对应大 QMT passorder opType=27。",
    },
    "credit_slo_sell": {
        "order_type": CREDIT_SLO_SELL,
        "side": "sell",
        "label": "融券卖出",
        "description": "信用账户融券卖出，对应大 QMT passorder opType=28。",
    },
    "credit_buy_secu_repay": {
        "order_type": CREDIT_BUY_SECU_REPAY,
        "side": "buy",
        "label": "买券还券",
        "description": "信用账户买券还券，对应大 QMT passorder opType=29。",
    },
    "credit_direct_secu_repay": {
        "order_type": CREDIT_DIRECT_SECU_REPAY,
        "side": "buy",
        "label": "直接还券",
        "description": "信用账户直接还券，对应大 QMT passorder opType=30。",
    },
    "credit_sell_secu_repay": {
        "order_type": CREDIT_SELL_SECU_REPAY,
        "side": "sell",
        "label": "卖券还款",
        "description": "信用账户卖券还款，对应大 QMT passorder opType=31。",
    },
    "credit_direct_cash_repay": {
        "order_type": CREDIT_DIRECT_CASH_REPAY,
        "side": "sell",
        "label": "直接还款",
        "description": "信用账户直接还款，对应大 QMT passorder opType=32。",
    },
    "credit_fin_buy_special": {
        "order_type": CREDIT_FIN_BUY_SPECIAL,
        "side": "buy",
        "label": "专项融资买入",
        "description": "信用账户专项融资买入，对应大 QMT passorder opType=70。",
    },
    "credit_slo_sell_special": {
        "order_type": CREDIT_SLO_SELL_SPECIAL,
        "side": "sell",
        "label": "专项融券卖出",
        "description": "信用账户专项融券卖出，对应大 QMT passorder opType=71。",
    },
    "credit_buy_secu_repay_special": {
        "order_type": CREDIT_BUY_SECU_REPAY_SPECIAL,
        "side": "buy",
        "label": "专项买券还券",
        "description": "信用账户专项买券还券，对应大 QMT passorder opType=72。",
    },
    "credit_direct_secu_repay_special": {
        "order_type": CREDIT_DIRECT_SECU_REPAY_SPECIAL,
        "side": "buy",
        "label": "专项直接还券",
        "description": "信用账户专项直接还券，对应大 QMT passorder opType=73。",
    },
    "credit_sell_secu_repay_special": {
        "order_type": CREDIT_SELL_SECU_REPAY_SPECIAL,
        "side": "sell",
        "label": "专项卖券还款",
        "description": "信用账户专项卖券还款，对应大 QMT passorder opType=74。",
    },
    "credit_direct_cash_repay_special": {
        "order_type": CREDIT_DIRECT_CASH_REPAY_SPECIAL,
        "side": "sell",
        "label": "专项直接还款",
        "description": "信用账户专项直接还款，对应大 QMT passorder opType=75。",
    },
}
CREDIT_ORDER_ACTION_ALIASES = {
    "buy": "credit_buy",
    "collateral_buy": "credit_buy",
    "assure_buy": "credit_buy",
    "担保品买入": "credit_buy",
    "sell": "credit_sell",
    "collateral_sell": "credit_sell",
    "assure_sell": "credit_sell",
    "担保品卖出": "credit_sell",
    "fin_buy": "credit_fin_buy",
    "finance_buy": "credit_fin_buy",
    "margin_buy": "credit_fin_buy",
    "融资买入": "credit_fin_buy",
    "slo_sell": "credit_slo_sell",
    "short_sell": "credit_slo_sell",
    "融券卖出": "credit_slo_sell",
    "buy_secu_repay": "credit_buy_secu_repay",
    "buy_security_repay": "credit_buy_secu_repay",
    "买券还券": "credit_buy_secu_repay",
    "direct_secu_repay": "credit_direct_secu_repay",
    "direct_security_repay": "credit_direct_secu_repay",
    "直接还券": "credit_direct_secu_repay",
    "sell_secu_repay": "credit_sell_secu_repay",
    "sell_security_repay": "credit_sell_secu_repay",
    "卖券还款": "credit_sell_secu_repay",
    "direct_cash_repay": "credit_direct_cash_repay",
    "cash_repay": "credit_direct_cash_repay",
    "直接还款": "credit_direct_cash_repay",
    "fin_buy_special": "credit_fin_buy_special",
    "finance_buy_special": "credit_fin_buy_special",
    "margin_buy_special": "credit_fin_buy_special",
    "专项融资买入": "credit_fin_buy_special",
    "slo_sell_special": "credit_slo_sell_special",
    "short_sell_special": "credit_slo_sell_special",
    "专项融券卖出": "credit_slo_sell_special",
    "buy_secu_repay_special": "credit_buy_secu_repay_special",
    "专项买券还券": "credit_buy_secu_repay_special",
    "direct_secu_repay_special": "credit_direct_secu_repay_special",
    "专项直接还券": "credit_direct_secu_repay_special",
    "sell_secu_repay_special": "credit_sell_secu_repay_special",
    "专项卖券还款": "credit_sell_secu_repay_special",
    "direct_cash_repay_special": "credit_direct_cash_repay_special",
    "专项直接还款": "credit_direct_cash_repay_special",
}
CREDIT_ORDER_TYPE_ACTIONS = dict(
    (int(info["order_type"]), action)
    for action, info in CREDIT_ORDER_ACTIONS.items()
)
QMT_ENTRY_SCRIPT_NAME_SET = {
    name.replace("\\", "/")
    for name in QMT_ENTRY_SCRIPT_NAMES
}


def _qmt_entry_script_roots():
    roots = []
    for base in (BASE_DIR, _SOURCE_ROOT):
        root = os.path.abspath(os.path.join(base, "qmt_scripts"))
        if root not in roots and os.path.isdir(root):
            roots.append(root)
    return roots


def _normalize_qmt_entry_script_name(value):
    name = str(value or "").strip().replace("\\", "/")
    name = posixpath.normpath(name).lstrip("/")
    if not name or name == "." or ".." in name.split("/"):
        raise ValueError("invalid QMT script name")
    if name not in QMT_ENTRY_SCRIPT_NAME_SET:
        raise ValueError("unsupported QMT script: %s" % name)
    return name


def qmt_entry_script_sources(names):
    result = []
    seen = set()
    for raw_name in names or []:
        name = _normalize_qmt_entry_script_name(raw_name)
        if name in seen:
            continue
        seen.add(name)
        source_path = None
        for root in _qmt_entry_script_roots():
            candidate = os.path.abspath(os.path.join(root, *name.split("/")))
            try:
                inside_root = os.path.commonpath([root, candidate]) == root
            except ValueError:
                inside_root = False
            if inside_root and os.path.isfile(candidate):
                source_path = candidate
                break
        if not source_path:
            raise FileNotFoundError("QMT script not found: %s" % name)
        try:
            with tokenize.open(source_path) as source_file:
                source = source_file.read()
        except Exception:
            with open(source_path, "r", encoding="utf-8", errors="replace") as source_file:
                source = source_file.read()
        result.append({
            "name": os.path.basename(name),
            "path": name,
            "source": source,
            "line_count": len(source.splitlines()),
        })
    return result


TEST_SOURCE_META = {
    "readme.md": (
        "测试脚本说明",
        "说明文档",
        "按场景说明 cfquant/tests 目录下各测试脚本的用途和运行方式。",
        "",
    ),
    "_helpers.py": (
        "测试公共辅助函数",
        "辅助文件",
        "集中处理测试脚本的命令行参数、连接配置和输出格式。",
        "",
    ),
    "test_134_Python接口文档完整性.py": (
        "Python 接口参考文档测试",
        "自动化测试",
        "验证网页端 Python 接口参考数据可以被正确加载和解析。",
        'python -X utf8 -m pytest "cfquant/tests/test_134_Python接口文档完整性.py" -q',
    ),
    "test_133_教程阅读器与Python接口导航.py": (
        "教程阅读器测试",
        "自动化测试",
        "验证教程阅读器页面结构、导航和内容读取行为。",
        'python -X utf8 -m pytest "cfquant/tests/test_133_教程阅读器与Python接口导航.py" -q',
    ),
    "34_全推内部延迟测试.py": (
        "全推内部延迟测试",
        "行情测试",
        "独立订阅全推，打印行情时间到程序、QMT 发送到程序的延迟及数据样本。",
        'python -X utf8 "cfquant/tests/34_全推内部延迟测试.py"',
    ),
    "1_行情接收测试.py": (
        "全市场行情接收测试",
        "行情测试",
        "按配置的市场或证券代码订阅全推行情，验证 cfquant 行情回调。",
        'python -X utf8 "cfquant/tests/1_行情接收测试.py"',
    ),
    "2_数据获取测试.py": (
        "历史数据获取测试",
        "行情测试",
        "验证 K 线、行情快照等常用数据读取接口是否可用。",
        'python -X utf8 "cfquant/tests/2_数据获取测试.py"',
    ),
    "3_数据下载测试.py": (
        "历史数据下载测试",
        "行情测试",
        "验证数据下载接口、下载任务和本地缓存写入流程。",
        'python -X utf8 "cfquant/tests/3_数据下载测试.py"',
    ),
    "4_交易委托查询测试.py": (
        "交易委托查询测试",
        "交易查询",
        "查询账号资产、持仓、委托和成交等交易数据。",
        'python -X utf8 "cfquant/tests/4_交易委托查询测试.py"',
    ),
    "5_真实下单测试.py": (
        "真实下单测试",
        "交易测试",
        "包含真实委托流程，运行前必须确认测试账号、价格、数量和撤单策略。",
        "",
    ),
    "6_回调测试.py": (
        "交易回调测试",
        "交易测试",
        "验证成交、委托、账号状态等交易回调是否正常到达。",
        'python -X utf8 "cfquant/tests/6_回调测试.py"',
    ),
    "7_同步异步下单测试.py": (
        "同步异步下单测试",
        "交易测试",
        "包含同步、异步委托和撤单流程，运行前必须确认测试账号和脚本参数。",
        "",
    ),
    "8_成交订单和委托订单查询测试.py": (
        "成交订单和委托订单查询测试",
        "交易查询",
        "集中验证委托列表、成交列表和订单状态读取。",
        'python -X utf8 "cfquant/tests/8_成交订单和委托订单查询测试.py"',
    ),
    "9_可撤订单测试.py": (
        "可撤订单测试",
        "自动化测试",
        "验证可撤订单筛选、订单状态判断和兼容逻辑。",
        'python -X utf8 -m pytest "cfquant/tests/9_可撤订单测试.py" -q',
    ),
    "10_命令行接口测试.py": (
        "命令行接口测试",
        "自动化测试",
        "验证 cfquant 命令行入口和参数解析行为。",
        'python -X utf8 -m pytest "cfquant/tests/10_命令行接口测试.py" -q',
    ),
    "11_普通桥接派发测试.py": (
        "普通桥接派发测试",
        "自动化测试",
        "验证普通桥请求派发、回包和异常处理。",
        'python -X utf8 -m pytest "cfquant/tests/11_普通桥接派发测试.py" -q',
    ),
    "12_订单备注测试.py": (
        "订单备注测试",
        "自动化测试",
        "验证订单备注字段在请求、回调和查询结果中的兼容处理。",
        'python -X utf8 -m pytest "cfquant/tests/12_订单备注测试.py" -q',
    ),
    "13_管道中心连接测试.py": (
        "管道中心连接测试",
        "自动化测试",
        "验证管道中心连接、请求通道和回调通道的基础行为。",
        'python -X utf8 -m pytest "cfquant/tests/13_管道中心连接测试.py" -q',
    ),
    "14_运行时报告测试.py": (
        "运行时报告测试",
        "自动化测试",
        "验证 QMT 运行时标记和网页端运行状态上报。",
        'python -X utf8 -m pytest "cfquant/tests/14_运行时报告测试.py" -q',
    ),
    "15_网页状态缓存测试.py": (
        "网页状态缓存测试",
        "自动化测试",
        "验证网页端对桥接状态、账号状态和缓存数据的读取。",
        'python -X utf8 -m pytest "cfquant/tests/15_网页状态缓存测试.py" -q',
    ),
    "16_启动安装测试.py": (
        "启动安装测试",
        "自动化测试",
        "验证启动脚本、安装流程和部署辅助逻辑。",
        'python -X utf8 -m pytest "cfquant/tests/16_启动安装测试.py" -q',
    ),
    "17_大QMT接口适配测试.py": (
        "大 QMT 接口适配测试",
        "自动化测试",
        "验证 cfquant 对大 QMT 常用接口的兼容适配。",
        'python -X utf8 -m pytest "cfquant/tests/17_大QMT接口适配测试.py" -q',
    ),
    "18_高级模式实机联调.py": (
        "高级模式实机联调",
        "实机联调",
        "用于真实 QMT 环境下验证高级模式连接、查询和回调链路。",
        'python -X utf8 "cfquant/tests/18_高级模式实机联调.py"',
    ),
    "19_实机联调判定测试.py": (
        "实机联调判定测试",
        "自动化测试",
        "验证实机联调结果的判定、输出和错误归因。",
        'python -X utf8 -m pytest "cfquant/tests/19_实机联调判定测试.py" -q',
    ),
    "20_联调问题修复测试.py": (
        "联调问题修复测试",
        "自动化测试",
        "覆盖近期实机联调中发现的问题和回归场景。",
        'python -X utf8 -m pytest "cfquant/tests/20_联调问题修复测试.py" -q',
    ),
    "21_单股行情订阅测试.py": (
        "单股行情订阅测试",
        "行情测试",
        "订阅单只股票行情，验证 subscribe_quote/subscribe_quote2 是否正常接收。",
        'python -X utf8 "cfquant/tests/21_单股行情订阅测试.py" --seconds 10 --stock-code 000001.SZ --period tick',
    ),
}

TEST_SOURCE_DANGEROUS_NAMES = {
    "5_真实下单测试.py",
    "7_同步异步下单测试.py",
}


def _test_source_roots():
    roots = []
    for base in (BASE_DIR, _SOURCE_ROOT):
        root = os.path.abspath(os.path.join(base, "cfquant", "tests"))
        if root not in roots and os.path.isdir(root):
            roots.append(root)
    return roots


def _test_source_sort_key(name):
    match = re.match(r"^(?:test_)?(\d+)_", name)
    if match:
        return (0, int(match.group(1)), name)
    if name.lower() == "readme.md":
        return (1, 0, name)
    if name.startswith("_"):
        return (2, name, name)
    return (3, name, name)


def _available_test_source_names():
    seen = set()
    for root in _test_source_roots():
        for name in os.listdir(root):
            path = os.path.join(root, name)
            if os.path.isfile(path) and (name.endswith(".py") or name.endswith(".md")):
                seen.add(name)
    return sorted(seen, key=_test_source_sort_key)


def _normalize_test_source_name(value, available_names=None):
    name = str(value or "").strip()
    name = name.replace("/", os.sep).replace("\\", os.sep)
    name = os.path.basename(name)
    if not name or name in (".", "..") or ".." in name:
        raise ValueError("invalid test source name: %s" % value)
    if not (name.endswith(".py") or name.endswith(".md")):
        raise ValueError("unsupported test source file: %s" % value)
    if available_names is not None and name not in available_names:
        raise ValueError("test source not found: %s" % name)
    return name


def _find_test_source_path(name):
    for root in _test_source_roots():
        candidate = os.path.abspath(os.path.join(root, name))
        try:
            inside_root = os.path.commonpath([root, candidate]) == root
        except ValueError:
            inside_root = False
        if inside_root and os.path.isfile(candidate):
            return candidate
    return None


def _read_test_source(path):
    if path.endswith(".py"):
        with tokenize.open(path) as source_file:
            return source_file.read()
    with open(path, "r", encoding="utf-8", errors="replace") as source_file:
        return source_file.read()


def _test_source_meta(name):
    if name in TEST_SOURCE_META:
        return TEST_SOURCE_META[name]
    stem, _ext = os.path.splitext(name)
    title = re.sub(r"^(?:test_)?\d+_", "", stem).replace("_", " ")
    if name.startswith("test_"):
        category = "自动化测试"
        command = 'python -X utf8 -m pytest "cfquant/tests/%s" -q' % name
    elif name.endswith(".md"):
        category = "说明文档"
        command = ""
    elif name.startswith("_"):
        category = "辅助文件"
        command = ""
    else:
        category = "测试脚本"
        command = 'python -X utf8 "cfquant/tests/%s"' % name
    return title, category, "cfquant 测试目录中的脚本。", command


def test_source_catalog(names=None, include_source=True):
    available = _available_test_source_names()
    available_set = set(available)
    selected = [_normalize_test_source_name(name, available_set) for name in names] if names else available
    result = []
    for name in selected:
        source_path = _find_test_source_path(name)
        if not source_path:
            raise FileNotFoundError("test source not found: %s" % name)
        title, category, description, command = _test_source_meta(name)
        source = _read_test_source(source_path) if include_source else ""
        stat_result = os.stat(source_path)
        dangerous = name in TEST_SOURCE_DANGEROUS_NAMES
        result.append({
            "name": name,
            "title": title,
            "category": category,
            "description": description,
            "command": command,
            "dangerous": dangerous,
            "warning": "该脚本可能提交真实委托，请先阅读代码并确认账号、价格、数量和撤单策略。" if dangerous else "",
            "language": "markdown" if name.endswith(".md") else "python",
            "line_count": len(source.splitlines()) if include_source else 0,
            "size": stat_result.st_size,
            "updated_at": int(stat_result.st_mtime),
            "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat_result.st_mtime)),
            "source": source,
        })
    return result
CREDIT_LEGACY_ORDER_TYPE_MAP = {
    STOCK_BUY: CREDIT_BUY,
    STOCK_SELL: CREDIT_SELL,
    40: CREDIT_FIN_BUY_SPECIAL,
    41: CREDIT_SLO_SELL_SPECIAL,
    42: CREDIT_BUY_SECU_REPAY_SPECIAL,
    43: CREDIT_DIRECT_SECU_REPAY_SPECIAL,
    44: CREDIT_SELL_SECU_REPAY_SPECIAL,
    45: CREDIT_DIRECT_CASH_REPAY_SPECIAL,
}
FUTURE_ORDER_ACTIONS = {
    "future_open_long": {"order_type": FUTURE_OPEN_LONG, "side": "buy", "label": "期货开多", "description": "MiniQMT FUTURE_OPEN_LONG，大 QMT passorder opType=0。"},
    "future_close_long_history": {"order_type": FUTURE_CLOSE_LONG_HISTORY, "side": "sell", "label": "期货平昨多", "description": "MiniQMT FUTURE_CLOSE_LONG_HISTORY，大 QMT passorder opType=1。"},
    "future_close_long_today": {"order_type": FUTURE_CLOSE_LONG_TODAY, "side": "sell", "label": "期货平今多", "description": "MiniQMT FUTURE_CLOSE_LONG_TODAY，大 QMT passorder opType=2。"},
    "future_open_short": {"order_type": FUTURE_OPEN_SHORT, "side": "sell", "label": "期货开空", "description": "MiniQMT FUTURE_OPEN_SHORT，大 QMT passorder opType=3。"},
    "future_close_short_history": {"order_type": FUTURE_CLOSE_SHORT_HISTORY, "side": "buy", "label": "期货平昨空", "description": "MiniQMT FUTURE_CLOSE_SHORT_HISTORY，大 QMT passorder opType=4。"},
    "future_close_short_today": {"order_type": FUTURE_CLOSE_SHORT_TODAY, "side": "buy", "label": "期货平今空", "description": "MiniQMT FUTURE_CLOSE_SHORT_TODAY，大 QMT passorder opType=5。"},
    "future_close_long_today_first": {"order_type": FUTURE_CLOSE_LONG_TODAY_FIRST, "side": "sell", "label": "期货平多今优先", "description": "MiniQMT FUTURE_CLOSE_LONG_TODAY_FIRST，大 QMT passorder opType=6。"},
    "future_close_long_history_first": {"order_type": FUTURE_CLOSE_LONG_HISTORY_FIRST, "side": "sell", "label": "期货平多昨优先", "description": "MiniQMT FUTURE_CLOSE_LONG_HISTORY_FIRST，大 QMT passorder opType=7。"},
    "future_close_short_today_first": {"order_type": FUTURE_CLOSE_SHORT_TODAY_FIRST, "side": "buy", "label": "期货平空今优先", "description": "MiniQMT FUTURE_CLOSE_SHORT_TODAY_FIRST，大 QMT passorder opType=8。"},
    "future_close_short_history_first": {"order_type": FUTURE_CLOSE_SHORT_HISTORY_FIRST, "side": "buy", "label": "期货平空昨优先", "description": "MiniQMT FUTURE_CLOSE_SHORT_HISTORY_FIRST，大 QMT passorder opType=9。"},
    "future_close_long_today_history_then_open_short": {"order_type": FUTURE_CLOSE_LONG_TODAY_HISTORY_THEN_OPEN_SHORT, "side": "sell", "label": "平多今昨后开空", "description": "MiniQMT FUTURE_CLOSE_LONG_TODAY_HISTORY_THEN_OPEN_SHORT，大 QMT passorder opType=10。"},
    "future_close_long_history_today_then_open_short": {"order_type": FUTURE_CLOSE_LONG_HISTORY_TODAY_THEN_OPEN_SHORT, "side": "sell", "label": "平多昨今后开空", "description": "MiniQMT FUTURE_CLOSE_LONG_HISTORY_TODAY_THEN_OPEN_SHORT，大 QMT passorder opType=11。"},
    "future_close_short_today_history_then_open_long": {"order_type": FUTURE_CLOSE_SHORT_TODAY_HISTORY_THEN_OPEN_LONG, "side": "buy", "label": "平空今昨后开多", "description": "MiniQMT FUTURE_CLOSE_SHORT_TODAY_HISTORY_THEN_OPEN_LONG，大 QMT passorder opType=12。"},
    "future_close_short_history_today_then_open_long": {"order_type": FUTURE_CLOSE_SHORT_HISTORY_TODAY_THEN_OPEN_LONG, "side": "buy", "label": "平空昨今后开多", "description": "MiniQMT FUTURE_CLOSE_SHORT_HISTORY_TODAY_THEN_OPEN_LONG，大 QMT passorder opType=13。"},
    "future_open": {"order_type": FUTURE_OPEN, "side": "", "label": "期货开仓", "description": "MiniQMT FUTURE_OPEN，大 QMT passorder opType=14。"},
    "future_close": {"order_type": FUTURE_CLOSE, "side": "", "label": "期货平仓", "description": "MiniQMT FUTURE_CLOSE，大 QMT passorder opType=15。"},
    "future_arbitrage_open": {"order_type": FUTURE_ARBITRAGE_OPEN, "side": "", "label": "期货套利开仓", "description": "MiniQMT FUTURE_ARBITRAGE_OPEN，大 QMT passorder opType=16。"},
    "future_arbitrage_close_history_first": {"order_type": FUTURE_ARBITRAGE_CLOSE_HISTORY_FIRST, "side": "", "label": "套利平仓昨优先", "description": "MiniQMT FUTURE_ARBITRAGE_CLOSE_HISTORY_FIRST，大 QMT passorder opType=17。"},
    "future_arbitrage_close_today_first": {"order_type": FUTURE_ARBITRAGE_CLOSE_TODAY_FIRST, "side": "", "label": "套利平仓今优先", "description": "MiniQMT FUTURE_ARBITRAGE_CLOSE_TODAY_FIRST，大 QMT passorder opType=18。"},
    "future_renew_long_close_history_first": {"order_type": FUTURE_RENEW_LONG_CLOSE_HISTORY_FIRST, "side": "sell", "label": "多头换月平昨优先", "description": "MiniQMT FUTURE_RENEW_LONG_CLOSE_HISTORY_FIRST，大 QMT passorder opType=19。"},
    "future_renew_long_close_today_first": {"order_type": FUTURE_RENEW_LONG_CLOSE_TODAY_FIRST, "side": "sell", "label": "多头换月平今优先", "description": "MiniQMT FUTURE_RENEW_LONG_CLOSE_TODAY_FIRST，大 QMT passorder opType=20。"},
    "future_renew_short_close_history_first": {"order_type": FUTURE_RENEW_SHORT_CLOSE_HISTORY_FIRST, "side": "buy", "label": "空头换月平昨优先", "description": "MiniQMT FUTURE_RENEW_SHORT_CLOSE_HISTORY_FIRST，大 QMT passorder opType=21。"},
    "future_renew_short_close_today_first": {"order_type": FUTURE_RENEW_SHORT_CLOSE_TODAY_FIRST, "side": "buy", "label": "空头换月平今优先", "description": "MiniQMT FUTURE_RENEW_SHORT_CLOSE_TODAY_FIRST，大 QMT passorder opType=22。"},
}
FUTURE_OPTION_ORDER_ACTIONS = dict(FUTURE_ORDER_ACTIONS)
FUTURE_OPTION_ORDER_ACTIONS["future_option_exercise"] = {
    "order_type": OPTION_FUTURE_OPTION_EXERCISE,
    "side": "",
    "label": "期货期权行权",
    "description": "MiniQMT OPTION_FUTURE_OPTION_EXERCISE，按大 QMT passorder opType=100 透传。",
}
STOCK_OPTION_ORDER_ACTIONS = {
    "stock_option_buy_open": {"order_type": STOCK_OPTION_BUY_OPEN, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_BUY_OPEN, "side": "buy", "label": "股票期权买入开仓", "description": "MiniQMT STOCK_OPTION_BUY_OPEN=48，桥接到大 QMT opType=50。"},
    "stock_option_sell_close": {"order_type": STOCK_OPTION_SELL_CLOSE, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_SELL_CLOSE, "side": "sell", "label": "股票期权卖出平仓", "description": "MiniQMT STOCK_OPTION_SELL_CLOSE=49，桥接到大 QMT opType=51。"},
    "stock_option_sell_open": {"order_type": STOCK_OPTION_SELL_OPEN, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_SELL_OPEN, "side": "sell", "label": "股票期权卖出开仓", "description": "MiniQMT STOCK_OPTION_SELL_OPEN=50，桥接到大 QMT opType=52。"},
    "stock_option_buy_close": {"order_type": STOCK_OPTION_BUY_CLOSE, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_BUY_CLOSE, "side": "buy", "label": "股票期权买入平仓", "description": "MiniQMT STOCK_OPTION_BUY_CLOSE=51，桥接到大 QMT opType=53。"},
    "stock_option_covered_open": {"order_type": STOCK_OPTION_COVERED_OPEN, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_COVERED_OPEN, "side": "sell", "label": "股票期权备兑开仓", "description": "MiniQMT STOCK_OPTION_COVERED_OPEN=52，桥接到大 QMT opType=54。"},
    "stock_option_covered_close": {"order_type": STOCK_OPTION_COVERED_CLOSE, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_COVERED_CLOSE, "side": "buy", "label": "股票期权备兑平仓", "description": "MiniQMT STOCK_OPTION_COVERED_CLOSE=53，桥接到大 QMT opType=55。"},
    "stock_option_call_exercise": {"order_type": STOCK_OPTION_CALL_EXERCISE, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_CALL_EXERCISE, "side": "", "label": "股票期权认购行权", "description": "MiniQMT STOCK_OPTION_CALL_EXERCISE=54，桥接到大 QMT opType=56。"},
    "stock_option_put_exercise": {"order_type": STOCK_OPTION_PUT_EXERCISE, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_PUT_EXERCISE, "side": "", "label": "股票期权认沽行权", "description": "MiniQMT STOCK_OPTION_PUT_EXERCISE=55，桥接到大 QMT opType=57。"},
    "stock_option_secu_lock": {"order_type": STOCK_OPTION_SECU_LOCK, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_SECU_LOCK, "side": "", "label": "股票期权证券锁定", "description": "MiniQMT STOCK_OPTION_SECU_LOCK=56，桥接到大 QMT opType=58。"},
    "stock_option_secu_unlock": {"order_type": STOCK_OPTION_SECU_UNLOCK, "qmt_order_type": cf_xtconstant.QMT_STOCK_OPTION_SECU_UNLOCK, "side": "", "label": "股票期权证券解锁", "description": "MiniQMT STOCK_OPTION_SECU_UNLOCK=57，桥接到大 QMT opType=59。"},
}
ORDER_ACTIONS_BY_ACCOUNT_TYPE = {
    "FUTURE": FUTURE_ORDER_ACTIONS,
    "FUTURE_OPTION": FUTURE_OPTION_ORDER_ACTIONS,
    "STOCK_OPTION": STOCK_OPTION_ORDER_ACTIONS,
}
DERIVATIVE_ACCOUNT_TYPES = set(ORDER_ACTIONS_BY_ACCOUNT_TYPE)
ORDER_ACTION_ALIASES = {
    "open_long": "future_open_long",
    "buy_open": "future_open_long",
    "close_long": "future_close_long_history_first",
    "sell_close": "future_close_long_history_first",
    "close_long_history": "future_close_long_history",
    "close_long_today": "future_close_long_today",
    "open_short": "future_open_short",
    "sell_open": "future_open_short",
    "close_short": "future_close_short_history_first",
    "buy_close": "future_close_short_history_first",
    "close_short_history": "future_close_short_history",
    "close_short_today": "future_close_short_today",
    "open": "future_open",
    "close": "future_close",
    "exercise": "future_option_exercise",
    "option_future_option_exercise": "future_option_exercise",
    "stock_option_buy_open": "stock_option_buy_open",
    "stock_option_sell_close": "stock_option_sell_close",
    "stock_option_sell_open": "stock_option_sell_open",
    "stock_option_buy_close": "stock_option_buy_close",
    "covered_open": "stock_option_covered_open",
    "covered_close": "stock_option_covered_close",
    "call_exercise": "stock_option_call_exercise",
    "put_exercise": "stock_option_put_exercise",
    "secu_lock": "stock_option_secu_lock",
    "secu_unlock": "stock_option_secu_unlock",
    "lock": "stock_option_secu_lock",
    "unlock": "stock_option_secu_unlock",
}
ORDER_TYPE_ACTIONS_BY_ACCOUNT_TYPE = {
    account_type: dict((int(info["order_type"]), action) for action, info in actions.items())
    for account_type, actions in ORDER_ACTIONS_BY_ACCOUNT_TYPE.items()
}
CREDIT_PROBE_ACTIONS = [
    ("asset", "xttrader.query_stock_asset"),
    ("positions", "xttrader.query_stock_positions"),
    ("orders", "xttrader.query_stock_orders"),
    ("trades", "xttrader.query_stock_trades"),
    ("credit_detail", "xttrader.query_credit_detail"),
    ("credit_subjects", "xttrader.query_credit_subjects"),
    ("credit_slo_code", "xttrader.query_credit_slo_code"),
    ("credit_assure", "xttrader.query_credit_assure"),
    ("stk_compacts", "xttrader.query_stk_compacts"),
]
ACCOUNT_TYPE_LABELS = {
    "STOCK": "普通",
    "CREDIT": "信用",
    "FUTURE": "期货",
    "FUTURE_OPTION": "期货期权",
    "STOCK_OPTION": "股票期权",
    "HUGANGTONG": "沪港通",
    "SHENGANGTONG": "深港通",
}
DOWNLOAD_CALLBACK_EVENT = "xtdata:download_progress"
DOWNLOAD_EVENT_PREFIX = "xtdata:download"
MARKET_ROUTE_MARKETS = ("SH", "SZ")
MARKET_ROUTE_TRADE_ACTIONS = {
    *CFTRADER_BATCH_ACTIONS,
    "xttrader.order_stock",
    "xttrader.order_stock_async",
    "xttrader.order_stock_batch",
    "xttrader.cancel_order_stock_sysid",
    "xttrader.cancel_order_stock_sysid_async",
}
MARKET_ROUTE_CONFIG_FILENAME_TEMPLATE = "cfquant_bridge_config_%s.json"


def normalize_account_type(value=None, default="STOCK"):
    raw = value
    if raw is None or raw == "":
        raw = default
    text = str(raw or default or "STOCK").strip()
    if not text:
        text = str(default or "STOCK")
    upper = text.upper().replace("-", "_").replace(" ", "_")
    aliases = {
        "2": "STOCK",
        "STOCK": "STOCK",
        "SECURITY": "STOCK",
        "SECURITY_ACCOUNT": "STOCK",
        "STOCK_ACCOUNT": "STOCK",
        "NORMAL": "STOCK",
        "普通": "STOCK",
        "普通账户": "STOCK",
        "普通证券账户": "STOCK",
        "1": "FUTURE",
        "FUTURE": "FUTURE",
        "FUTURE_ACCOUNT": "FUTURE",
        "期货": "FUTURE",
        "期货账户": "FUTURE",
        "3": "CREDIT",
        "CREDIT": "CREDIT",
        "MARGIN": "CREDIT",
        "MARGIN_TRADING": "CREDIT",
        "CREDIT_ACCOUNT": "CREDIT",
        "信用": "CREDIT",
        "信用账户": "CREDIT",
        "融资融券": "CREDIT",
        "5": "FUTURE_OPTION",
        "FUTURE_OPTION": "FUTURE_OPTION",
        "FUTURE_OPTION_ACCOUNT": "FUTURE_OPTION",
        "FUTUREOPTION": "FUTURE_OPTION",
        "期货期权": "FUTURE_OPTION",
        "期货期权账户": "FUTURE_OPTION",
        "6": "STOCK_OPTION",
        "STOCK_OPTION": "STOCK_OPTION",
        "STOCK_OPTION_ACCOUNT": "STOCK_OPTION",
        "STOCKOPTION": "STOCK_OPTION",
        "OPTION": "STOCK_OPTION",
        "股票期权": "STOCK_OPTION",
        "股票期权账户": "STOCK_OPTION",
    }
    upper = {"沪港通": "HUGANGTONG", "深港通": "SHENGANGTONG"}.get(upper, upper)
    account_type = connect_account_type(aliases.get(upper) or aliases.get(text) or upper)
    if account_type not in ("STOCK", "CREDIT", "FUTURE", "FUTURE_OPTION", "STOCK_OPTION", "HUGANGTONG", "SHENGANGTONG"):
        raise ValueError("unsupported account_type: %s" % text)
    return account_type


def account_type_label(account_type):
    return ACCOUNT_TYPE_LABELS.get(normalize_account_type(account_type), normalize_account_type(account_type))


def normalize_credit_order_action(value=None, side=None):
    text = str(value or "").strip()
    if not text:
        side_text = str(side or "").strip().lower()
        return "credit_sell" if side_text == "sell" else "credit_buy"
    lowered = text.lower()
    normalized = CREDIT_ORDER_ACTION_ALIASES.get(lowered) or CREDIT_ORDER_ACTION_ALIASES.get(text)
    if normalized:
        return normalized
    normalized = lowered if lowered.startswith("credit_") else "credit_%s" % lowered
    if normalized in CREDIT_ORDER_ACTIONS:
        return normalized
    raise ValueError("unknown credit order action: %s" % text)


def credit_order_action_info(value=None, side=None):
    action = normalize_credit_order_action(value, side=side)
    info = dict(CREDIT_ORDER_ACTIONS[action])
    info["action"] = action
    return info


def credit_actions_info():
    return {
        "queries": [
            {"action": key, "xttrader_action": action}
            for key, action in sorted(CREDIT_ACTIONS.items())
        ],
        "orders": [
            dict({"action": action}, **CREDIT_ORDER_ACTIONS[action])
            for action in CREDIT_ORDER_ACTIONS
        ],
        "aliases": dict(CREDIT_ORDER_ACTION_ALIASES),
    }


def derivative_order_action_candidates(account_type, text):
    account_type = normalize_account_type(account_type)
    text = str(text or "").strip().lower()
    if not text:
        return []
    if account_type == "STOCK_OPTION":
        aliases = {
            "buy_open": "stock_option_buy_open",
            "open_long": "stock_option_buy_open",
            "sell_close": "stock_option_sell_close",
            "close_long": "stock_option_sell_close",
            "sell_open": "stock_option_sell_open",
            "open_short": "stock_option_sell_open",
            "buy_close": "stock_option_buy_close",
            "close_short": "stock_option_buy_close",
            "covered_open": "stock_option_covered_open",
            "covered_close": "stock_option_covered_close",
            "call_exercise": "stock_option_call_exercise",
            "put_exercise": "stock_option_put_exercise",
            "secu_lock": "stock_option_secu_lock",
            "secu_unlock": "stock_option_secu_unlock",
            "lock": "stock_option_secu_lock",
            "unlock": "stock_option_secu_unlock",
        }
        return [
            text,
            aliases.get(text, ""),
            "stock_option_%s" % text,
            "stock_%s" % text,
            "option_%s" % text,
        ]
    aliases = {
        "open_long": "future_open_long",
        "buy_open": "future_open_long",
        "close_long": "future_close_long_history_first",
        "sell_close": "future_close_long_history_first",
        "close_long_history": "future_close_long_history",
        "close_long_today": "future_close_long_today",
        "open_short": "future_open_short",
        "sell_open": "future_open_short",
        "close_short": "future_close_short_history_first",
        "buy_close": "future_close_short_history_first",
        "close_short_history": "future_close_short_history",
        "close_short_today": "future_close_short_today",
        "open": "future_open",
        "close": "future_close",
        "exercise": "future_option_exercise",
        "option_future_option_exercise": "future_option_exercise",
    }
    return [
        text,
        aliases.get(text, ""),
        "future_%s" % text,
    ]


def normalize_derivative_order_action(account_type, value=None, side=None):
    account_type = normalize_account_type(account_type)
    actions = ORDER_ACTIONS_BY_ACCOUNT_TYPE.get(account_type)
    if not actions:
        raise ValueError("unsupported derivative account_type: %s" % account_type)
    text = str(value or "").strip()
    if not text:
        side_text = str(side or "").strip().lower()
        if account_type == "STOCK_OPTION":
            return "stock_option_sell_open" if side_text == "sell" else "stock_option_buy_open"
        return "future_open_short" if side_text == "sell" else "future_open_long"
    if text.lstrip("+-").isdigit():
        action = ORDER_TYPE_ACTIONS_BY_ACCOUNT_TYPE.get(account_type, {}).get(int(text))
        if action:
            return action
    for candidate in derivative_order_action_candidates(account_type, text):
        if candidate and candidate in actions:
            return candidate
    raise ValueError("unknown %s order action: %s" % (account_type, text))


def derivative_order_action_info(account_type, value=None, side=None):
    account_type = normalize_account_type(account_type)
    action = normalize_derivative_order_action(account_type, value, side=side)
    info = dict(ORDER_ACTIONS_BY_ACCOUNT_TYPE[account_type][action])
    info["action"] = action
    return info


def derivative_order_type_info(account_type, order_type):
    account_type = normalize_account_type(account_type)
    order_type = int(order_type)
    action = ORDER_TYPE_ACTIONS_BY_ACCOUNT_TYPE.get(account_type, {}).get(order_type, "")
    info = dict(ORDER_ACTIONS_BY_ACCOUNT_TYPE.get(account_type, {}).get(action) or {})
    if not info:
        info = {"order_type": order_type, "side": "", "label": "", "description": ""}
    info["action"] = action
    info["order_type"] = order_type
    return info


def order_actions_info():
    return {
        "credit": [
            dict({"action": action}, **CREDIT_ORDER_ACTIONS[action])
            for action in CREDIT_ORDER_ACTIONS
        ],
        "future": [
            dict({"action": action}, **FUTURE_ORDER_ACTIONS[action])
            for action in FUTURE_ORDER_ACTIONS
        ],
        "future_option": [
            dict({"action": action}, **FUTURE_OPTION_ORDER_ACTIONS[action])
            for action in FUTURE_OPTION_ORDER_ACTIONS
        ],
        "stock_option": [
            dict({"action": action}, **STOCK_OPTION_ORDER_ACTIONS[action])
            for action in STOCK_OPTION_ORDER_ACTIONS
        ],
        "aliases": dict(ORDER_ACTION_ALIASES),
        "credit_aliases": dict(CREDIT_ORDER_ACTION_ALIASES),
    }


def order_confirmation_text(action, stock_code, volume, price):
    return "%s %s %s @ %.3f" % (
        str(action or "").strip().upper(),
        normalize_stock_code(stock_code),
        int(volume),
        float(price),
    )


def order_confirmation_options(
    account_type,
    side,
    stock_code,
    volume,
    price,
    credit_action=None,
    order_action=None,
    order_type=None,
    allow_legacy_side=False,
):
    account_type = normalize_account_type(account_type)
    side = str(side or "").strip().lower()
    if account_type == "CREDIT":
        info = credit_order_action_info(credit_action, side=side)
        primary = order_confirmation_text(info["action"], stock_code, volume, price)
        legacy = order_confirmation_text(side, stock_code, volume, price)
        return [primary, legacy] if allow_legacy_side and legacy != primary else [primary]
    if account_type in DERIVATIVE_ACCOUNT_TYPES:
        if order_action not in (None, ""):
            info = derivative_order_action_info(account_type, order_action, side=side)
        elif order_type not in (None, ""):
            info = derivative_order_type_info(account_type, order_type)
        else:
            info = derivative_order_action_info(account_type, None, side=side)
        action = info.get("action") or "ORDER_TYPE_%s" % info.get("order_type")
        return [order_confirmation_text(action, stock_code, volume, price)]
    return [order_confirmation_text(side, stock_code, volume, price)]


def resolve_order_action(account_type, side, credit_action=None, order_action=None, explicit_order_type=None):
    account_type = normalize_account_type(account_type)
    if account_type == "CREDIT":
        if credit_action not in (None, ""):
            info = credit_order_action_info(credit_action, side=side)
            return {
                "side": info["side"],
                "order_type": int(info["order_type"]),
                "credit_action": info["action"],
                "credit_action_label": info["label"],
                "order_action": "",
                "order_action_label": "",
            }
        if explicit_order_type not in (None, ""):
            order_type = int(explicit_order_type)
            order_type = CREDIT_LEGACY_ORDER_TYPE_MAP.get(order_type, order_type)
            action = CREDIT_ORDER_TYPE_ACTIONS.get(order_type, "")
            info = CREDIT_ORDER_ACTIONS.get(action) or {}
            return {
                "side": info.get("side") or str(side or "").strip().lower(),
                "order_type": order_type,
                "credit_action": action,
                "credit_action_label": info.get("label", ""),
                "order_action": "",
                "order_action_label": "",
            }
        info = credit_order_action_info(None, side=side)
        return {
            "side": info["side"],
            "order_type": int(info["order_type"]),
            "credit_action": info["action"],
            "credit_action_label": info["label"],
            "order_action": "",
            "order_action_label": "",
        }
    if account_type in DERIVATIVE_ACCOUNT_TYPES:
        if order_action not in (None, ""):
            info = derivative_order_action_info(account_type, order_action, side=side)
        elif explicit_order_type not in (None, ""):
            info = derivative_order_type_info(account_type, explicit_order_type)
        else:
            info = derivative_order_action_info(account_type, None, side=side)
        return {
            "side": info.get("side") or str(side or "").strip().lower(),
            "order_type": int(info["order_type"]),
            "credit_action": "",
            "credit_action_label": "",
            "order_action": info.get("action", ""),
            "order_action_label": info.get("label", ""),
        }
    order_type = explicit_order_type
    if order_type in (None, ""):
        side = str(side or "").strip().lower()
        if side not in ("buy", "sell"):
            raise ValueError("side must be buy or sell")
        order_type = STOCK_BUY if side == "buy" else STOCK_SELL
    return {
        "side": str(side or "").strip().lower(),
        "order_type": int(order_type),
        "credit_action": "",
        "credit_action_label": "",
        "order_action": "",
        "order_action_label": "",
    }


def account_key_for(account_id, account_type=None, bridge_id=None):
    account_id = str(account_id or "").strip()
    if not account_id:
        return ""
    return "%s:%s:%s" % (
        normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID),
        normalize_account_type(account_type),
        account_id,
    )


def account_subscription_keys(account_id, account_type=None, bridge_id=None, account_key=None):
    account_id = str(account_id or "").strip()
    account_key = str(account_key or "").strip()
    bridge_id = normalize_bridge_id(bridge_id) if bridge_id else ""
    keys = []

    def add(value):
        value = str(value or "").strip()
        if value and value not in keys:
            keys.append(value)

    add(account_key)
    if account_id:
        try:
            add(account_key_for(account_id, account_type, bridge_id or DEFAULT_BRIDGE_ID))
        except Exception:
            pass

    web_config = globals().get("WEB_CONFIG")
    if web_config is not None and account_id:
        try:
            configs = web_config.account_configs()
        except Exception:
            configs = {}
        for key, row in configs.items():
            if not isinstance(row, dict):
                continue
            if not account_config_is_enabled(row):
                continue
            row_account_id = str(row.get("account_id") or "").strip()
            if row_account_id != account_id:
                continue
            if account_type not in (None, ""):
                try:
                    if normalize_account_type(row.get("account_type") or "STOCK") != normalize_account_type(account_type):
                        continue
                except Exception:
                    continue
            if bridge_id and normalize_bridge_id(row.get("bridge_id") or DEFAULT_BRIDGE_ID) != bridge_id:
                continue
            add(key)
            add(row.get("account_key"))
            if str(row.get("account_key") or "").strip() == row_account_id:
                add(row_account_id)
            try:
                add(account_key_for(row_account_id, row.get("account_type") or account_type, row.get("bridge_id") or bridge_id or DEFAULT_BRIDGE_ID))
            except Exception:
                pass
    return keys


def account_identity(account_id=None, account_type=None, bridge_id=None, account_key=None):
    account_id = str(account_id or "").strip()
    account_type = normalize_account_type(account_type)
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    key = str(account_key or "").strip() or account_key_for(account_id, account_type, bridge_id)
    return {
        "account_key": key,
        "account_id": account_id,
        "account_type": account_type,
        "account_type_label": account_type_label(account_type),
        "bridge_id": bridge_id,
    }


def parse_config_bool(value, default=False):
    if isinstance(value, bool):
        return value
    if value is None:
        return bool(default)
    text = str(value).strip().lower()
    if not text:
        return bool(default)
    if text in ("1", "true", "yes", "y", "on", "enable", "enabled", "open"):
        return True
    if text in ("0", "false", "no", "n", "off", "disable", "disabled", "closed", "close"):
        return False
    return bool(default)


def normalize_qmt_auto_login_restart_times(value):
    if value is None:
        items = []
    elif isinstance(value, str):
        items = re.split(r"[,;\s]+", value)
    elif isinstance(value, (list, tuple, set)):
        items = value
    else:
        items = [value]
    result = []
    seen = set()
    for item in items:
        text = str(item or "").strip()
        if not text:
            continue
        match = re.match(r"^([01]?\d|2[0-3]):([0-5]\d)$", text)
        if not match:
            continue
        normalized = "%02d:%s" % (int(match.group(1)), match.group(2))
        if normalized in seen:
            continue
        seen.add(normalized)
        result.append(normalized)
    return result


def normalize_qmt_auto_login_settings(value=None, existing=None):
    existing = existing if isinstance(existing, dict) else {}
    default_enabled = parse_config_bool(existing.get("enabled"), True)
    default_times = existing.get("restart_times", ["09:00"])
    if not default_enabled and not default_times:
        default_times = ["09:00"]
    if value is None:
        value = existing
    if isinstance(value, dict):
        enabled = parse_config_bool(value.get("enabled"), default_enabled)
        if "restart_times" in value:
            restart_source = value.get("restart_times")
        elif "restartTimes" in value:
            restart_source = value.get("restartTimes")
        elif "restart_time" in value:
            restart_source = value.get("restart_time")
        elif "restartTime" in value:
            restart_source = value.get("restartTime")
        else:
            restart_source = default_times if enabled else existing.get("restart_times", [])
    else:
        enabled = parse_config_bool(value, default_enabled)
        restart_source = default_times if enabled else existing.get("restart_times", [])
    result = {
        "enabled": bool(enabled),
        "restart_times": normalize_qmt_auto_login_restart_times(restart_source),
    }
    source = value if isinstance(value, dict) else {}
    environment = source.get("login_environment", existing.get("login_environment", "live"))
    if environment not in ("simulation", "live"):
        raise ValueError("QMT 登录环境必须为 simulation（仿真）或 live（实盘）")
    result["login_environment"] = environment
    result["auto_fill_credentials"] = parse_config_bool(
        source.get("auto_fill_credentials"), parse_config_bool(existing.get("auto_fill_credentials"), True)
    )
    if "auto_update" in source or "auto_update" in existing:
        result["auto_update"] = parse_config_bool(
            source.get("auto_update"), parse_config_bool(existing.get("auto_update"), False)
        )
    if "login_account" in source or "login_account" in existing:
        result["login_account"] = str(source.get("login_account", existing.get("login_account", "")) or "").strip()
        result["password_saved"] = parse_config_bool(source.get("password_saved", existing.get("password_saved")), False)
    return result


def account_config_is_enabled(config):
    if not isinstance(config, dict):
        return True
    return parse_config_bool(config.get("enabled"), True)


def qmt_terminal_binding(configs, directory):
    """Select the saved login owner for a physical terminal, including path aliases."""
    if not directory:
        return None
    root = os.path.normcase(str(qmt_root(directory)))
    matches = []
    for row in configs.values():
        if not isinstance(row, dict) or not account_config_is_enabled(row):
            continue
        for target in _qmt_auto_login_targets(row):
            path = target.get("qmt_dir") or target.get("python_dir")
            if path and os.path.normcase(str(qmt_root(path))) == root:
                matches.append(target)
    owners = {row.get("qmt_terminal_owner_key") for row in matches if row.get("qmt_terminal_owner_key")}
    preferred = [row for row in matches if row.get("account_key") in owners]
    # Legacy configurations did not record an owner. Preserve their effective
    # auto-start policy when a disabled-login row precedes an enabled one.
    automatic = [row for row in matches if normalize_qmt_auto_login_settings(row.get("qmt_auto_login"))["enabled"]]
    return min(preferred or automatic or matches, key=lambda row: (float(row.get("updated_at") or 0),
               str(row.get("account_key") or ""))) if matches else None


def _qmt_vm_roots(row):
    roots = account_qmt_roots(row)
    if row.get("qmt_dir"):
        roots.add(os.path.normcase(str(qmt_root(row["qmt_dir"]))))
    return roots


def _qmt_vm_effective_settings(row):
    settings = normalize_qmt_vm_settings(row.get("qmt_vm"))
    return settings["disable_vm"], settings["mac_address"] if settings["inject_mac"] else ''


def _validate_qmt_vm_conflicts(row, configs):
    if not account_config_is_enabled(row):
        return
    roots = _qmt_vm_roots(row)
    if qmt_vm_settings_enabled(row.get("qmt_vm")) and not roots:
        raise ValueError("启用虚拟机检测适配或 MAC 注入时必须填写 QMT 目录")
    for key, other in configs.items():
        if key == row.get("account_key") or not account_config_is_enabled(other):
            continue
        if (other.get("account_id") == row.get("account_id")
                and normalize_account_type(other.get("account_type") or "STOCK") == normalize_account_type(row.get("account_type") or "STOCK")
                and (other.get("mode") != row.get("mode") or (row.get("qmt_strategy") or {}).get("enabled"))):
            continue  # save_account_config disables this replaced binding.
        if roots.intersection(_qmt_vm_roots(other)) and _qmt_vm_effective_settings(row) != _qmt_vm_effective_settings(other):
            raise ValueError("共用同一 QMT 目录的启用绑定必须使用相同的虚拟机与 MAC 设置")


def validate_qmt_auto_login_credentials(config_path, qmt_dir, settings, password=None):
    """Validate before stopping QMT or changing configuration; never trust a saved flag."""
    from cfquant.qmt_credentials import QmtCredentialStore
    enabled = settings.get("enabled", False)
    login_account = settings.get("login_account", "")
    if enabled and not qmt_dir:
        raise ValueError("开启 QMT 自动重启时必须填写 QMT 目录")
    if not parse_config_bool(settings.get("auto_fill_credentials"), True):
        # QMT handles its own login. Never require or decrypt its credentials.
        return QmtCredentialStore(config_path).has(qmt_dir, login_account) if login_account else False
    if enabled or password:
        if not qmt_dir:
            raise ValueError("开启 QMT 自动重启时必须填写 QMT 目录")
        if not login_account:
            raise ValueError("开启 QMT 自动重启时必须填写 QMT 登录账号")
    if password is not None and (not isinstance(password, str) or len(password) > 1024):
        raise ValueError("QMT 登录密码必须是长度不超过 1024 的字符串")
    saved = QmtCredentialStore(config_path).has(qmt_dir, login_account) if login_account else False
    if enabled and not password and not saved:
        raise ValueError("开启 QMT 自动重启时必须填写 QMT 登录密码；更换账号或目录后请重新填写密码")
    return saved


def normalize_market_code(value):
    text = str(value or "").strip().upper()
    if not text:
        return ""
    text = text.replace("_", "").replace("-", "")
    aliases = {
        "SH": "SH",
        "SSE": "SH",
        "SHSE": "SH",
        "XSHG": "SH",
        "0": "SH",
        "SZ": "SZ",
        "SZSE": "SZ",
        "XSHE": "SZ",
        "1": "SZ",
    }
    return aliases.get(text, text if text in MARKET_ROUTE_MARKETS else "")


def stock_code_market(stock_code):
    text = str(stock_code or "").strip().upper()
    if not text:
        return ""
    if "." in text:
        return normalize_market_code(text.rsplit(".", 1)[-1])
    code = re.sub(r"\D", "", text)
    if not code:
        return ""
    if code.startswith(("5", "6", "9")):
        return "SH"
    if code.startswith(("0", "1", "2", "3")):
        return "SZ"
    return ""


def request_params_market(params):
    if not isinstance(params, dict):
        return ""
    for key in ("route_market", "market", "exchange", "exchange_id", "market_id"):
        market = normalize_market_code(params.get(key))
        if market:
            return market
    for key in ("stock_code", "code", "security_code", "instrument_id"):
        market = stock_code_market(params.get(key))
        if market:
            return market
    orders = params.get("orders")
    if isinstance(orders, list):
        markets = set()
        for row in orders:
            market = request_params_market(row) if isinstance(row, dict) else ""
            if market:
                markets.add(market)
        if len(markets) == 1:
            return next(iter(markets))
    return ""


def split_orders_by_market(orders):
    groups = {}
    for index, row in enumerate(orders or []):
        market = request_params_market(row) if isinstance(row, dict) else ""
        if not market:
            return {}
        groups.setdefault(market, []).append((index, row))
    return groups


def data_request_markets(params):
    result = []

    def add(value):
        market = normalize_market_code(value) or stock_code_market(value)
        if market and market not in result:
            result.append(market)

    if not isinstance(params, dict):
        return result
    explicit = request_params_market(params)
    if explicit:
        add(explicit)
    for key in ("stock_code", "code", "security_code", "instrument_id"):
        if params.get(key) not in (None, ""):
            add(params.get(key))
    for key in ("code_list", "stock_list", "stock_codes", "stocks"):
        value = params.get(key)
        if isinstance(value, str):
            items = [item.strip() for item in value.replace("，", ",").split(",") if item.strip()]
        elif isinstance(value, (list, tuple, set)):
            items = [item for item in value if str(item).strip()]
        else:
            items = []
        for item in items:
            add(item)
    return result


def market_account_row_market(row):
    if isinstance(row, dict):
        for key in ("market", "exchange", "exchange_id", "market_id", "m_nMarket", "m_strExchangeID", "m_strMarket"):
            market = normalize_market_code(row.get(key))
            if market:
                return market
        for key in ("stock_code", "code", "security_code"):
            market = stock_code_market(row.get(key))
            if market:
                return market
        instrument = str(row.get("m_strInstrumentID") or row.get("instrument_id") or "").strip()
        exchange = normalize_market_code(row.get("m_strExchangeID") or row.get("exchange_id"))
        if instrument and exchange:
            return exchange
        if instrument:
            market = stock_code_market(instrument)
            if market:
                return market
    return stock_code_market(row)


def default_market_bridge_id(account_id, account_type="STOCK", parent_bridge_id=None, market=""):
    market = normalize_market_code(market)
    if market not in MARKET_ROUTE_MARKETS:
        market = "SH"
    parent = normalize_bridge_id(parent_bridge_id or DEFAULT_BRIDGE_ID)
    if parent == DEFAULT_BRIDGE_ID:
        seed = "%s:%s" % (normalize_account_type(account_type), str(account_id or "").strip())
        parent = "acct_%s" % hashlib.sha1(seed.encode("utf-8")).hexdigest()[:10]
    return normalize_bridge_id("%s_%s" % (parent, market.lower()))


def looks_like_qmt_account_unit_key(value):
    text = str(value or "").strip()
    return bool(text and "____" in text and text.count("____") >= 4)


def normalize_market_bridge_config(value, account_id="", account_type="STOCK", parent_bridge_id=None, enabled=False, default_qmt_dir=""):
    raw = value if isinstance(value, dict) else {}
    result = {}
    for market in MARKET_ROUTE_MARKETS:
        item = raw.get(market) or raw.get(market.lower()) or {}
        if isinstance(item, str):
            item = {"bridge_id": item}
        if not isinstance(item, dict):
            item = {}
        has_input = bool(item)
        qmt_dir = normalize_optional_path(
            item.get("qmt_dir") or item.get("python_dir") or item.get("core_dir") or default_qmt_dir
        )
        bridge_id = str(item.get("bridge_id") or item.get("id") or "").strip()
        position_account_key = str(
            item.get("position_account_key")
            or item.get("query_account_key")
            or item.get("account_unit_key")
            or item.get("qmt_account_key")
            or item.get("market_account_key")
            or item.get("market_position_account_key")
            or item.get("market_query_account_key")
            or item.get("sub_account_key")
            or item.get("child_account_key")
            or ""
        ).strip()
        position_account_id = str(
            item.get("position_account_id")
            or item.get("query_account_id")
            or item.get("account_query_id")
            or item.get("market_query_account_id")
            or item.get("shareholder_account_id")
            or item.get("stock_holder_account_id")
            or item.get("stockholder_account_id")
            or item.get("secu_account")
            or ""
        ).strip()
        if not position_account_key and looks_like_qmt_account_unit_key(position_account_id):
            position_account_key = position_account_id
        if enabled or has_input or qmt_dir:
            bridge_id = normalize_bridge_id(
                bridge_id or default_market_bridge_id(account_id, account_type, parent_bridge_id, market)
            )
            result[market] = {
                "market": market,
                "bridge_id": bridge_id,
                "qmt_dir": qmt_dir,
                "position_account_key": position_account_key,
                "query_account_key": position_account_key,
                "account_unit_key": position_account_key,
                "position_account_id": position_account_id,
                "query_account_id": position_account_id,
                "config_filename": MARKET_ROUTE_CONFIG_FILENAME_TEMPLATE % market,
                "enabled": parse_config_bool(item.get("enabled"), True),
            }
    return result


def account_config_market_bridge_ids(config, account_id="", account_type="STOCK", parent_bridge_id=None):
    if not isinstance(config, dict):
        return []
    if not parse_config_bool(config.get("market_routing_enabled"), False):
        return []
    routes = normalize_market_bridge_config(
        config.get("market_bridges") or {},
        account_id=str(config.get("account_id") or account_id or "").strip(),
        account_type=normalize_account_type(config.get("account_type") or account_type or "STOCK"),
        parent_bridge_id=config.get("bridge_id") or parent_bridge_id,
        enabled=True,
        default_qmt_dir=config.get("qmt_dir") or config.get("python_dir"),
    )
    bridge_ids = []
    for route in routes.values():
        if not isinstance(route, dict):
            continue
        if route.get("enabled", True) is False:
            continue
        bridge_id = normalize_bridge_id(route.get("bridge_id") or "")
        if bridge_id and bridge_id not in bridge_ids:
            bridge_ids.append(bridge_id)
    return bridge_ids


def account_config_has_market_bridge(config, bridge_id, account_id="", account_type="STOCK", parent_bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or "")
    if not bridge_id:
        return False
    return bridge_id in account_config_market_bridge_ids(
        config,
        account_id=account_id,
        account_type=account_type,
        parent_bridge_id=parent_bridge_id,
    )


def get_lan_ip():
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.connect(("10.255.255.255", 1))
        return sock.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        if sock is not None:
            try:
                sock.close()
            except Exception:
                pass


def normalize_web_port(value, default=8765, strict=False):
    if value is None or value == "":
        if strict:
            raise ValueError("web port is required")
        return int(default)
    try:
        port = int(value)
    except Exception:
        if strict:
            raise ValueError("web port must be an integer")
        return int(default)
    if port < 1 or port > 65535:
        if strict:
            raise ValueError("web port must be between 1 and 65535")
        return int(default)
    return port


def normalize_domain_patterns(value):
    if isinstance(value, str):
        raw_items = re.split(r"[\s,;]+", value)
    elif isinstance(value, (list, tuple, set)):
        raw_items = value
    else:
        raw_items = []
    result = []
    for item in raw_items:
        item = str(item or "").strip().lower()
        if not item:
            continue
        if "://" in item:
            parsed = urllib.parse.urlparse(item)
            item = (parsed.hostname or "").lower()
        if item.startswith("[") and item.endswith("]"):
            item = item[1:-1]
        if item and item not in result:
            result.append(item)
    return result


def extract_host_name(value):
    value = str(value or "").strip()
    if not value:
        return ""
    try:
        if "://" in value:
            return (urllib.parse.urlparse(value).hostname or "").lower()
        if value.startswith("["):
            end = value.find("]")
            return value[1:end].lower() if end >= 0 else value.strip("[]").lower()
        return value.split(":", 1)[0].lower()
    except Exception:
        return ""


def is_loopback_host(host):
    host = extract_host_name(host)
    return host in ("localhost", "::1", "0:0:0:0:0:0:0:1") or host.startswith("127.")


def internal_api_key():
    """Return the dedicated key used only by allowlisted internal HTTP APIs."""
    configured = str(os.environ.get("CFQUANT_INTERNAL_API_KEY") or "").strip()
    if configured:
        return configured

    global _INTERNAL_API_KEY
    with INTERNAL_API_KEY_LOCK:
        if _INTERNAL_API_KEY:
            return _INTERNAL_API_KEY
        try:
            with open(INTERNAL_API_KEY_FILE, "r", encoding="ascii") as f:
                stored = f.read().strip()
        except FileNotFoundError:
            stored = ""
        if stored:
            _INTERNAL_API_KEY = stored
            return stored

        generated = "cfqi_%s" % secrets.token_urlsafe(32)
        parent = os.path.dirname(INTERNAL_API_KEY_FILE)
        os.makedirs(parent, exist_ok=True)
        temp_path = "%s.tmp-%s-%s" % (
            INTERNAL_API_KEY_FILE,
            os.getpid(),
            secrets.token_hex(4),
        )
        try:
            with open(temp_path, "w", encoding="ascii", newline="\n") as f:
                f.write(generated + "\n")
            try:
                os.chmod(temp_path, stat.S_IRUSR | stat.S_IWUSR)
            except OSError:
                pass
            os.replace(temp_path, INTERNAL_API_KEY_FILE)
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except OSError:
                    pass
        _INTERNAL_API_KEY = generated
        return generated


def host_matches_patterns(host, patterns):
    host = extract_host_name(host)
    if not host:
        return True
    if is_loopback_host(host):
        return True
    for pattern in normalize_domain_patterns(patterns):
        if pattern == "*" or fnmatch.fnmatch(host, pattern):
            return True
    return False


def web_password_hash(password, salt):
    salt_bytes = bytes.fromhex(str(salt))
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        str(password or "").encode("utf-8"),
        salt_bytes,
        120000,
    )
    return digest.hex()


def mask_text(value):
    value = str(value or "")
    if not value:
        return ""
    if len(value) <= 2:
        return "*" * len(value)
    return "%s%s" % (value[:1], "*" * (len(value) - 1))


def clear_web_auth_tokens():
    with WEB_AUTH_LOCK:
        WEB_AUTH_TOKENS.clear()
        _delete_persistent_web_auth_sessions_locked()


def _web_auth_token_hash(token):
    return hashlib.sha256(str(token or "").encode("utf-8")).hexdigest()


def _web_auth_settings_db_path():
    config = globals().get("WEB_CONFIG")
    return getattr(config, "settings_db_path", WEB_SETTINGS_DB_FILE)


def _ensure_web_auth_session_store_locked(conn):
    conn.execute(
        "create table if not exists web_auth_sessions ("
        "token_hash text primary key,"
        "username text not null,"
        "created_at real not null,"
        "expires_at real not null,"
        "last_seen_at real not null)"
    )


def _delete_persistent_web_auth_sessions_locked():
    try:
        with sqlite3.connect(_web_auth_settings_db_path()) as conn:
            _ensure_web_auth_session_store_locked(conn)
            conn.execute("delete from web_auth_sessions")
    except Exception as e:
        safe_print("web auth persistent sessions clear failed: %s" % e)


def _delete_persistent_web_auth_session_locked(token):
    try:
        with sqlite3.connect(_web_auth_settings_db_path()) as conn:
            _ensure_web_auth_session_store_locked(conn)
            conn.execute("delete from web_auth_sessions where token_hash = ?", (_web_auth_token_hash(token),))
    except Exception as e:
        safe_print("web auth persistent session revoke failed: %s" % e)


def _save_persistent_web_auth_session_locked(token, username, created_at, expires_at):
    try:
        with sqlite3.connect(_web_auth_settings_db_path()) as conn:
            _ensure_web_auth_session_store_locked(conn)
            conn.execute("delete from web_auth_sessions where expires_at <= ?", (time.time(),))
            conn.execute(
                "insert or replace into web_auth_sessions "
                "(token_hash, username, created_at, expires_at, last_seen_at) "
                "values (?, ?, ?, ?, ?)",
                (_web_auth_token_hash(token), str(username or ""), created_at, expires_at, created_at),
            )
    except Exception as e:
        safe_print("web auth persistent session save failed: %s" % e)


def _persistent_web_auth_token_info_locked(token):
    try:
        now = time.time()
        with sqlite3.connect(_web_auth_settings_db_path()) as conn:
            _ensure_web_auth_session_store_locked(conn)
            conn.execute("delete from web_auth_sessions where expires_at <= ?", (now,))
            row = conn.execute(
                "select username, created_at, expires_at from web_auth_sessions where token_hash = ?",
                (_web_auth_token_hash(token),),
            ).fetchone()
            if not row:
                return None
            conn.execute(
                "update web_auth_sessions set last_seen_at = ? where token_hash = ?",
                (now, _web_auth_token_hash(token)),
            )
        return {
            "username": str(row[0] or ""),
            "created_at": float(row[1] or 0),
            "expires_at": float(row[2] or 0),
            "persistent": True,
        }
    except Exception as e:
        safe_print("web auth persistent session lookup failed: %s" % e)
        return None


def issue_web_auth_token(username, remember=False):
    token = secrets.token_urlsafe(32)
    created_at = time.time()
    expires_at = created_at + WEB_AUTH_SESSION_TTL_SECONDS if remember else 0
    with WEB_AUTH_LOCK:
        WEB_AUTH_TOKENS[token] = {
            "username": str(username or ""),
            "created_at": created_at,
            "expires_at": expires_at,
            "persistent": bool(remember),
        }
        if remember:
            _save_persistent_web_auth_session_locked(token, username, created_at, expires_at)
    return token


def web_auth_token_info(token):
    token = str(token or "").strip()
    if not token:
        return None
    with WEB_AUTH_LOCK:
        info = WEB_AUTH_TOKENS.get(token)
        now = time.time()
        if info:
            expires_at = float(info.get("expires_at") or 0)
            if expires_at and expires_at <= now:
                WEB_AUTH_TOKENS.pop(token, None)
                _delete_persistent_web_auth_session_locked(token)
                return None
            return dict(info)
        info = _persistent_web_auth_token_info_locked(token)
        if info:
            WEB_AUTH_TOKENS[token] = dict(info)
            return dict(info)
        return None


def revoke_web_auth_token(token):
    token = str(token or "").strip()
    if not token:
        return
    with WEB_AUTH_LOCK:
        WEB_AUTH_TOKENS.pop(token, None)
        _delete_persistent_web_auth_session_locked(token)


def builtin_avatar_catalog():
    return [dict(item) for item in BUILTIN_AVATARS]


def normalize_avatar_url(value):
    url = str(value or "").strip()
    if not url:
        return DEFAULT_AVATAR_URL
    if url in BUILTIN_AVATAR_URLS:
        return url
    if url.startswith(AVATAR_UPLOAD_URL_PREFIX):
        filename = posixpath.basename(url)
        if (
            filename
            and filename == url[len(AVATAR_UPLOAD_URL_PREFIX):]
            and re.match(r"^[A-Za-z0-9_.-]+$", filename)
            and os.path.splitext(filename)[1].lower() in AVATAR_UPLOAD_EXTENSIONS
        ):
            return AVATAR_UPLOAD_URL_PREFIX + filename
    return DEFAULT_AVATAR_URL


def avatar_kind(url):
    url = normalize_avatar_url(url)
    return "upload" if url.startswith(AVATAR_UPLOAD_URL_PREFIX) else "builtin"


def normalize_user_profile(value=None):
    row = value if isinstance(value, dict) else {}
    avatar_url = normalize_avatar_url(row.get("avatar_url") or row.get("avatar"))
    display_name = str(row.get("display_name") or row.get("nickname") or "").strip()[:40]
    return {
        "display_name": display_name,
        "avatar_url": avatar_url,
        "avatar_kind": avatar_kind(avatar_url),
        "updated_at": float(row.get("updated_at") or 0),
    }


def profile_display_label(profile, username=""):
    profile = normalize_user_profile(profile)
    return profile.get("display_name") or str(username or "").strip() or "管理员"


def user_profile_response(profile=None):
    base_profile = profile if profile is not None else (WEB_CONFIG.user_profile() if WEB_CONFIG is not None else {})
    profile = normalize_user_profile(base_profile)
    username = WEB_CONFIG.web_auth_info(include_username=True).get("username") if WEB_CONFIG is not None else ""
    profile["username"] = username or ""
    profile["display_label"] = profile_display_label(profile, username)
    return {
        "profile": profile,
        "avatars": builtin_avatar_catalog(),
        "upload": {
            "max_bytes": AVATAR_UPLOAD_MAX_BYTES,
            "allowed_extensions": sorted(AVATAR_UPLOAD_EXTENSIONS),
        },
    }


def detect_avatar_extension(filename, content_type, content):
    content = content or b""
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith(b"GIF87a") or content.startswith(b"GIF89a"):
        return ".gif"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    ext = os.path.splitext(str(filename or ""))[1].lower()
    ctype = str(content_type or "").lower()
    if ext in AVATAR_UPLOAD_EXTENSIONS and ctype in ("image/png", "image/jpeg", "image/jpg", "image/webp", "image/gif"):
        return ".jpg" if ext == ".jpeg" else ext
    raise ValueError("只支持 PNG、JPG、WEBP 或 GIF 头像")


class WebRuntimeConfig(object):
    def __init__(self, path, settings_db_path=None):
        self.path = os.fsdecode(path)
        self.settings_db_path = os.fsdecode(settings_db_path or WEB_SETTINGS_DB_FILE)
        self._lock = threading.RLock()
        self._data = {
            "bridges": {},
            "account_pairs": {},
            "account_configs": {},
            "default_account_id": DEFAULT_ACCOUNT_ID,
            "default_account_type": "STOCK",
            "default_account_key": "",
            "initialized": False,
            "data_provider_account_id": "",
            "data_provider_account_type": "STOCK",
            "data_provider_account_key": "",
            "api_key": "",
            "allow_remote": False,
            "api_base_url": "",
            "web_port": normalize_web_port(os.environ.get("CFQUANT_WEB_PORT"), default=8765),
            "web_allowed_domains": "",
            "web_auth_enabled": False,
            "web_auth_username": "",
            "web_auth_salt": "",
            "web_auth_hash": "",
            "user_profile": normalize_user_profile({}),
            "cleanup_qmt_userdata_logs": False,
            "log_retention_days": LOG_RETENTION_DAYS,
            "qmt_log_language": os.environ.get("CFQUANT_QMT_LOG_LANGUAGE", "zh"),
            "qmt_log_enabled": normalize_log_enabled(os.environ.get("CFQUANT_QMT_LOG_ENABLED", "1")),
            "transport_mode": os.environ.get("CFQUANT_WEB_TRANSPORT_MODE", os.environ.get("CFQUANT_TRANSPORT", "ctypes")),
            "python_executable": "",
        }
        self.load()

    def load(self):
        with self._lock:
            legacy_settings = {}
            if os.path.isfile(self.path):
                try:
                    raw = load_transport_config(self.path)
                    if isinstance(raw, dict):
                        from cfquant.qmt_binding_defaults import MIGRATION_KEY
                        raw = self._migrate_automation_defaults_locked(raw)
                        self._data["saved_core_version"] = raw.get("saved_core_version", raw.get("core_version", ""))
                        self._data[MIGRATION_KEY] = raw.get(MIGRATION_KEY) or {}
                        self._data["bridges"] = self._normalize_bridges(raw.get("bridges") or {})
                        self._data["account_pairs"] = self._normalize_pairs(raw.get("account_pairs") or {})
                        self._data["account_configs"] = self._normalize_account_configs(raw.get("account_configs") or {})
                        self._data["default_account_id"] = str(
                            raw.get("default_account_id") or DEFAULT_ACCOUNT_ID
                        ).strip() or DEFAULT_ACCOUNT_ID
                        self._data["default_account_type"] = normalize_account_type(raw.get("default_account_type") or "STOCK")
                        self._data["default_account_key"] = self._coerce_account_key_locked(
                            account_key=raw.get("default_account_key"),
                            account_id=self._data["default_account_id"],
                            account_type=self._data["default_account_type"],
                        )
                        self._data["initialized"] = bool(raw.get("initialized"))
                        try:
                            self._data["python_executable"] = normalize_python_executable(raw.get("python_executable"), allow_empty=True)
                        except Exception:
                            self._data["python_executable"] = ""
                        self._data["data_provider_account_id"] = str(
                            raw.get("data_provider_account_id") or ""
                        ).strip()
                        self._data["data_provider_account_type"] = normalize_account_type(raw.get("data_provider_account_type") or "STOCK")
                        self._data["data_provider_account_key"] = self._coerce_account_key_locked(
                            account_key=raw.get("data_provider_account_key"),
                            account_id=self._data["data_provider_account_id"],
                            account_type=self._data["data_provider_account_type"],
                        )
                        self._data["user_profile"] = normalize_user_profile(raw.get("user_profile") or {})
                        try:
                            self._data["log_retention_days"] = validate_log_retention_days(raw.get("log_retention_days", LOG_RETENTION_DAYS))
                        except (TypeError, ValueError):
                            self._data["log_retention_days"] = LOG_RETENTION_DAYS
                        web_server = raw.get("web_server") if isinstance(raw.get("web_server"), dict) else {}
                        web_port = raw.get("web_port")
                        if web_port in (None, ""):
                            web_port = web_server.get("port")
                        self._data["web_port"] = normalize_web_port(web_port, default=self._data["web_port"])
                        legacy_settings = {
                            "api_key": str(raw.get("api_key") or "").strip(),
                            "allow_remote": "1" if bool(raw.get("allow_remote")) else "0",
                            "api_base_url": str(raw.get("api_base_url") or "").strip(),
                        }
                except TransportConfigMigrationError:
                    raise
                except Exception as e:
                    safe_print("web runtime config load failed: %s" % e)
            try:
                self._ensure_settings_db_locked()
                self._migrate_legacy_settings_locked(legacy_settings)
                self._load_settings_locked()
            except TransportConfigMigrationError:
                raise
            except Exception as e:
                safe_print("web sqlite settings load failed: %s" % e)
            self._repair_account_defaults_locked()

    def _migrate_automation_defaults_locked(self, raw):
        from cfquant.qmt_binding_defaults import migrate_qmt_automation_defaults, MIGRATION_KEY
        migrated, count = migrate_qmt_automation_defaults(raw)
        if migrated is raw:
            return raw
        # Persist before exposing enabled settings to startup jobs. A failed
        # write leaves the original preferences active and can be retried.
        temp_path = self.path + ".automation.tmp"
        try:
            backup_path = self.path + ".before-qmt-automation-0.2.59.bak"
            if not os.path.exists(backup_path):
                with open(self.path, "rb") as original, open(backup_path, "xb") as backup:
                    shutil.copyfileobj(original, backup)
            with open(temp_path, "w", encoding="utf-8") as output:
                json.dump(migrated, output, ensure_ascii=False, indent=2)
            os.replace(temp_path, self.path)
        except OSError as error:
            safe_print("QMT automation defaults migration could not be saved; original preferences retained: %s" % error)
            return raw
        finally:
            try:
                if os.path.exists(temp_path):
                    os.unlink(temp_path)
            except OSError:
                pass
        safe_print("QMT automation defaults migrated: %s binding(s), source %s, threshold 0.2.59" % (
            count, migrated[MIGRATION_KEY]["source_version"]))
        return migrated

    def snapshot(self):
        with self._lock:
            result = json.loads(json.dumps(self._data, ensure_ascii=False))
            result["account_configs"] = {key: public_binding(row) for key, row in result["account_configs"].items()}
            return result

    def bridges(self):
        bridges = dict(ENV_BRIDGES)
        with self._lock:
            custom = self._normalize_bridges(self._data.get("bridges") or {})
        bridges.update(custom)
        return bridges

    def account_pairs(self):
        with self._lock:
            return dict(self._data.get("account_pairs") or {})

    def account_configs(self):
        with self._lock:
            rows = {key: public_binding(row) for key, row in (self._data.get("account_configs") or {}).items()}
            return json.loads(json.dumps(rows, ensure_ascii=False))

    def account_config(self, account_id=None, account_type=None, bridge_id=None, account_key=None):
        account_id = str(account_id or "").strip()
        account_key = str(account_key or "").strip()
        with self._lock:
            key = self._coerce_account_key_locked(
                account_key=account_key,
                account_id=account_id,
                account_type=account_type,
                bridge_id=bridge_id,
            )
            value = (self._data.get("account_configs") or {}).get(key) if key else None
            return json.loads(json.dumps(public_binding(value), ensure_ascii=False)) if value else None

    def account_config_by_key(self, account_key):
        account_key = str(account_key or "").strip()
        if not account_key:
            return None
        with self._lock:
            value = (self._data.get("account_configs") or {}).get(account_key)
            return json.loads(json.dumps(public_binding(value), ensure_ascii=False)) if value else None

    def account_webhook(self, account_id=None, account_type=None, bridge_id=None, account_key=None):
        """Resolve exactly one binding; only the delivery path reads its secrets."""
        account_id = str(account_id or "").strip()
        account_key = str(account_key or "").strip()
        if not account_id and not account_key:
            raise ValueError("请指定资金账号 account_id 或 account_key")
        with self._lock:
            rows = self._find_account_configs_locked(account_id, account_type, bridge_id)
            if account_key:
                rows = [(key, row) for key, row in rows if key == str(account_key).strip()]
            if not rows:
                raise ValueError("未找到匹配的资金账号绑定")
            if len(rows) != 1:
                raise ValueError("资金账号对应多个绑定，请补充 account_type、bridge_id 或 account_key")
            key, row = rows[0]
            target = dict(row.get("notification_webhook") or {})
            if not target.get("enabled") or not target.get("url"):
                raise ValueError("该资金账号未启用 Webhook 推送或未配置地址")
            return target, key

    def save_account_display(self, account_key, display_name):
        if not isinstance(display_name, str) or not display_name.strip() or len(display_name) > 200:
            raise ValueError("请填写 1–200 字的账号名称")
        with self._lock:
            key = str(account_key or "").strip()
            row = (self._data.get("account_configs") or {}).get(key)
            if row is None:
                raise ValueError("账号绑定不存在，请刷新后重试")
            previous = dict(row)
            pairs = self._data.get("account_pairs") or {}
            previous_pair = pairs.get(key)
            if isinstance(previous_pair, dict):
                pairs[key] = dict(previous_pair, display_name=display_name.strip())
            row.update(display_name=display_name.strip(), updated_at=time.time())
            try:
                self._save_locked()
            except Exception:
                self._data["account_configs"][key] = previous
                if previous_pair is not None:
                    pairs[key] = previous_pair
                raise
            return public_binding(row)

    def save_account_webhook(self, account_key, value):
        with self._lock:
            key = str(account_key or "").strip()
            row = (self._data.get("account_configs") or {}).get(key)
            if row is None:
                raise ValueError("请先保存账号绑定，并提供有效的 account_key")
            settings = normalize_webhook(value, row.get("notification_webhook"))
            previous = dict(row)
            row.update(notification_webhook=settings, updated_at=time.time())
            try:
                self._save_locked()
            except Exception:
                self._data["account_configs"][key] = previous
                raise
            return public_binding(row)

    def save_account_proxy(self, account_key, value):
        """Update only the proxy profile for an existing binding.

        The endpoint intentionally does not restart QMT.  The response marks
        the binding as requiring a restart because native QMT sockets are
        created during login/startup.
        """
        with self._lock:
            key = str(account_key or "").strip()
            row = (self._data.get("account_configs") or {}).get(key)
            if row is None:
                raise ValueError("please save the account binding before configuring its proxy")
            settings = normalize_qmt_proxy_settings(value, row.get("qmt_proxy"), strict=True)
            password = value.get("password") if isinstance(value, dict) else None
            clear_password = isinstance(value, dict) and value.get("clear_password") is True
            if password:
                QmtProxyCredentialStore(self.path).save(key, password)
                settings["password_saved"] = True
            elif clear_password:
                QmtProxyCredentialStore(self.path).clear(key)
                settings["password_saved"] = False
            previous = dict(row)
            row.update(qmt_proxy=settings, updated_at=time.time())
            try:
                self._save_locked()
            except Exception:
                self._data["account_configs"][key] = previous
                raise
            return public_binding(row)

    def _runtime_trade_qmt_dir(self, bridge_id):
        registry = globals().get("RUNTIME_VERSIONS")
        if registry is None:
            return ""
        bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
        try:
            report = registry.latest(bridge_id)
        except Exception:
            return ""
        rows = report.get("reports") if isinstance(report, dict) else []
        if not isinstance(rows, list):
            return ""
        for row in rows:
            if not isinstance(row, dict):
                continue
            channel_key = str(row.get("channel_key") or "").strip().lower()
            runtime_mode = str(row.get("runtime_mode") or row.get("bridge") or "").strip().lower()
            if channel_key != "trade" and "txtradebridge" not in runtime_mode:
                continue
            core_dir = normalize_optional_path(row.get("core_dir") or "")
            if not core_dir:
                version_file = normalize_optional_path(row.get("version_file") or "")
                core_dir = os.path.dirname(version_file) if version_file else ""
            if os.path.basename(core_dir).lower() == "cfquant":
                core_dir = os.path.dirname(core_dir)
            return normalize_optional_path(core_dir)
        return ""

    def _find_account_configs_locked(self, account_id=None, account_type=None, bridge_id=None):
        account_id = str(account_id or "").strip()
        account_type = normalize_account_type(account_type) if account_type not in (None, "") else ""
        bridge_id = normalize_bridge_id(bridge_id) if bridge_id else ""
        rows = []
        for key, item in (self._data.get("account_configs") or {}).items():
            if not isinstance(item, dict):
                continue
            if account_id and str(item.get("account_id") or "").strip() != account_id:
                continue
            if account_type and normalize_account_type(item.get("account_type") or "STOCK") != account_type:
                continue
            if bridge_id and normalize_bridge_id(item.get("bridge_id") or DEFAULT_BRIDGE_ID) != bridge_id:
                continue
            row = dict(item)
            row.setdefault("account_key", key)
            rows.append((key, row))
        return rows

    def _coerce_account_key_locked(self, account_key=None, account_id=None, account_type=None, bridge_id=None):
        configs = self._data.get("account_configs") or {}
        account_key = str(account_key or "").strip()
        if account_key and account_key in configs:
            return account_key
        account_id = str(account_id or "").strip()
        if not account_id:
            return ""
        matches = self._find_account_configs_locked(account_id, account_type, bridge_id)
        if not matches:
            return ""
        default_key = str(self._data.get("default_account_key") or "").strip()
        if default_key:
            for key, row in matches:
                if key == default_key and account_config_is_enabled(row):
                    return key
        for key, row in matches:
            if account_config_is_enabled(row):
                return key
        return matches[0][0]

    def _first_account_key_locked(self, enabled_only=False):
        configs = self._data.get("account_configs") or {}
        for key, row in configs.items():
            if isinstance(row, dict) and account_config_is_enabled(row):
                return key
        if enabled_only:
            return ""
        for key in configs:
            return key
        return ""

    def _repair_account_defaults_locked(self):
        configs = self._data.get("account_configs") or {}
        default_key = str(self._data.get("default_account_key") or "").strip()
        if default_key not in configs or not account_config_is_enabled(configs.get(default_key)):
            candidate_key = self._coerce_account_key_locked(
                account_id=self._data.get("default_account_id") or DEFAULT_ACCOUNT_ID,
                account_type=self._data.get("default_account_type") or "STOCK",
            )
            default_key = candidate_key if account_config_is_enabled(configs.get(candidate_key)) else ""
            default_key = default_key or self._first_account_key_locked(enabled_only=True)
            self._data["default_account_key"] = default_key
        if default_key and default_key in configs:
            row = configs[default_key]
            self._data["default_account_id"] = str(row.get("account_id") or DEFAULT_ACCOUNT_ID).strip() or DEFAULT_ACCOUNT_ID
            self._data["default_account_type"] = normalize_account_type(row.get("account_type") or "STOCK")
        elif configs:
            self._data["default_account_id"] = ""
            self._data["default_account_type"] = "STOCK"
        provider_key = str(self._data.get("data_provider_account_key") or "").strip()
        if provider_key not in configs or not account_config_is_enabled(configs.get(provider_key)):
            provider_key = ""
            self._data["data_provider_account_key"] = provider_key
        if provider_key and provider_key in configs:
            row = configs[provider_key]
            self._data["data_provider_account_id"] = str(row.get("account_id") or "").strip()
            self._data["data_provider_account_type"] = normalize_account_type(row.get("account_type") or "STOCK")
            for key, item in configs.items():
                if isinstance(item, dict):
                    item["data_provider"] = key == provider_key
        else:
            self._data["data_provider_account_id"] = ""
            self._data["data_provider_account_type"] = "STOCK"
            for item in configs.values():
                if isinstance(item, dict):
                    item["data_provider"] = False

    def initialized(self):
        with self._lock:
            return bool(self._data.get("initialized"))

    def data_provider_account_id(self):
        with self._lock:
            return str(self._data.get("data_provider_account_id") or "").strip()

    def data_provider_account_key(self):
        with self._lock:
            return str(self._data.get("data_provider_account_key") or "").strip()

    def set_data_provider_account_id(self, account_id=None, account_type=None, bridge_id=None, account_key=None):
        account_id = str(account_id or "").strip()
        with self._lock:
            configs = self._data.setdefault("account_configs", {})
            selected_key = self._coerce_account_key_locked(
                account_key=account_key,
                account_id=account_id,
                account_type=account_type,
                bridge_id=bridge_id,
            )
            if (account_id or account_key) and not selected_key:
                raise ValueError("unknown account: %s" % (account_key or account_id))
            for key, item in configs.items():
                if isinstance(item, dict):
                    item["data_provider"] = key == selected_key
            selected = configs.get(selected_key) if selected_key else {}
            self._data["data_provider_account_key"] = selected_key
            self._data["data_provider_account_id"] = str((selected or {}).get("account_id") or account_id or "").strip()
            self._data["data_provider_account_type"] = normalize_account_type((selected or {}).get("account_type") or account_type or "STOCK")
            self._save_locked()
        return self.setup_info()

    def setup_info(self):
        with self._lock:
            configs = json.loads(json.dumps(self._data.get("account_configs") or {}, ensure_ascii=False))
            default_account_id = str(self._data.get("default_account_id") or "").strip()
            if not default_account_id and not configs:
                default_account_id = DEFAULT_ACCOUNT_ID
            default_account_type = normalize_account_type(self._data.get("default_account_type") or "STOCK")
            default_account_key = str(self._data.get("default_account_key") or "").strip()
            provider = str(self._data.get("data_provider_account_id") or "").strip()
            provider_type = normalize_account_type(self._data.get("data_provider_account_type") or "STOCK")
            provider_key = str(self._data.get("data_provider_account_key") or "").strip()
            initialized = bool(self._data.get("initialized"))
        default_config = configs.get(default_account_key) or {}
        default_mode = normalize_transport_mode(
            default_config.get("mode") or DEFAULT_BINDING_MODE
        )
        default_qmt_trade_dir = default_config.get("qmt_trade_dir") or ""
        if not default_qmt_trade_dir and is_advanced_transport_mode(default_mode):
            default_qmt_trade_dir = self._runtime_trade_qmt_dir(
                default_config.get("bridge_id") or DEFAULT_BRIDGE_ID
            )
        return {
            "initialized": initialized,
            "setup_required": not initialized,
            "default_account_id": default_account_id,
            "default_account_type": default_account_type,
            "default_account_key": default_account_key,
            "default_qmt_dir": default_config.get("qmt_dir") or "",
            "default_qmt_trade_dir": default_qmt_trade_dir,
            "default_mode": default_mode,
            "data_provider_account_id": provider,
            "data_provider_account_type": provider_type,
            "data_provider_account_key": provider_key,
            "account_configs": configs,
            "python_environment": self.python_environment_info(),
        }

    def python_executable(self):
        with self._lock:
            configured = str(self._data.get("python_executable") or "").strip()
        return configured or sys.executable

    def python_environment_info(self):
        with self._lock:
            configured = str(self._data.get("python_executable") or "").strip()
        executable = configured or sys.executable
        return {
            "mode": "custom" if configured else "default",
            "python_executable": executable,
            "configured_executable": configured,
            "purpose": "sdk_install",
            "runtime_executable": runtime_python_executable(),
            "exists": bool(executable and os.path.isfile(executable)),
            "is_current": os.path.normcase(os.path.abspath(executable)) == os.path.normcase(os.path.abspath(sys.executable)),
        }

    def set_python_environment(self, executable=None):
        normalized = normalize_python_executable(executable, allow_empty=True)
        if normalized:
            install_python_sdk(normalized)
        with self._lock:
            self._data["python_executable"] = normalized
            self._save_locked()
        return self.python_environment_info()

    def validate_account_auto_login(self, body):
        """Use the same binding lookup as save before any process/config mutations."""
        account_id = str(body.get("account_id") or DEFAULT_ACCOUNT_ID).strip()
        account_type = normalize_account_type(body.get("account_type") or "STOCK")
        qmt_dir = normalize_optional_path(body.get("qmt_dir") or body.get("python_dir"))
        request = body.get("qmt_auto_login")
        with self._lock:
            bridge_id = self._account_bridge_id_locked(account_id, account_type, body.get("bridge_id"), qmt_dir)
            existing = self._data.get("account_configs", {}).get(account_key_for(account_id, account_type, bridge_id)) or {}
            terminal = qmt_terminal_binding(self._data.get("account_configs", {}), qmt_dir)
            if not existing and terminal:
                request = terminal.get("qmt_auto_login")
            settings = normalize_qmt_auto_login_settings(request, existing=existing.get("qmt_auto_login"))
            vm_settings = normalize_qmt_vm_settings(body.get("qmt_vm"), existing=(existing or terminal or {}).get("qmt_vm"), strict=True)
            candidate = dict(existing, **body)
            candidate.update(qmt_vm=vm_settings, qmt_dir=qmt_dir, account_id=account_id, account_type=account_type,
                             mode=body.get("mode") or existing.get("mode") or DEFAULT_BINDING_MODE,
                             account_key=account_key_for(account_id, account_type, bridge_id))
            _validate_qmt_vm_conflicts(candidate, self._data.get("account_configs", {}))
            password = request.get("password") if isinstance(request, dict) else None
            credential_dir = qmt_dir
            if not existing and terminal:
                credential_dir = (terminal.get("_qmt_binding_source_row") or terminal).get("qmt_dir") or qmt_dir
            validate_qmt_auto_login_credentials(self.path, credential_dir, settings, password)

    def save_account_config(
        self,
        account_id,
        account_type="STOCK",
        bridge_id=None,
        display_name=None,
        qmt_dir=None,
        qmt_trade_dir=None,
        mode=None,
        data_provider=None,
        enabled=True,
        market_routing_enabled=None,
        market_bridges=None,
        qmt_strategy=None,
        qmt_auto_login=None,
        qmt_runtime=None,
        qmt_vm=None,
        qmt_proxy=None,
        notification_webhook=None,
    ):
        account_id = str(account_id or "").strip()
        if not account_id:
            raise ValueError("account_id is required")
        account_type = normalize_account_type(account_type)
        display_name = None if display_name is None else str(display_name).strip()
        qmt_dir = normalize_optional_path(qmt_dir)
        qmt_trade_dir = normalize_optional_path(qmt_trade_dir)
        enabled = parse_config_bool(enabled, True) if enabled is not None else None
        now = time.time()
        with self._lock:
            configs = self._data.setdefault("account_configs", {})
            bridge_id = self._account_bridge_id_locked(account_id, account_type, bridge_id, qmt_dir)
            account_key = account_key_for(account_id, account_type, bridge_id)
            existing = configs.get(account_key)
            terminal = qmt_terminal_binding(configs, qmt_dir)
            if not existing and terminal:
                # A new trading account joins the existing terminal login. Never
                # overwrite its directory-scoped credential with form defaults.
                qmt_auto_login = dict(terminal.get("qmt_auto_login") or {})
                if qmt_vm is None:
                    qmt_vm = terminal.get("qmt_vm")
            webhook_settings = normalize_webhook(notification_webhook, (existing or {}).get("notification_webhook"))
            proxy_settings = normalize_qmt_proxy_settings(
                qmt_proxy, existing=(existing or {}).get("qmt_proxy"), strict=True,
            )
            runtime_settings = normalize_qmt_runtime_settings(
                qmt_runtime, existing=(existing or {}).get("qmt_runtime"), strict=True,
            )
            # Older clients may omit mode when editing an existing binding.
            # Preserve saved selections; new bindings use the standalone Lite bridge.
            mode = normalize_transport_mode(mode or (existing or {}).get("mode") or DEFAULT_BINDING_MODE)
            if is_advanced_transport_mode(mode) and enabled is not False:
                if not qmt_dir:
                    raise ValueError("高级模式需要填写普通 QMT 核心目录")
                if not qmt_trade_dir:
                    raise ValueError("高级模式需要填写极速交易端 QMT 核心目录")
                if os.path.normcase(str(qmt_root(qmt_dir))) == os.path.normcase(str(qmt_root(qmt_trade_dir))):
                    raise ValueError("高级模式的两个 QMT 核心目录必须不同")
            if not is_advanced_transport_mode(mode):
                qmt_trade_dir = ""
            if mode == "lite_advanced" and parse_config_bool(market_routing_enabled if market_routing_enabled is not None else (existing or {}).get("market_routing_enabled"), False):
                raise ValueError("ctypes 高级模式使用行情回调端与交易端两个 QMT，请关闭同账号独立市场路由")
            strategy_source = qmt_strategy if qmt_strategy is not None else (existing or {}).get("qmt_strategy")
            if not existing:
                strategy_source = dict({"enabled": True, "autorun": True},
                                       **(strategy_source if isinstance(strategy_source, dict) else {}))
            strategy_settings = normalize_strategy_settings(strategy_source)
            auto_login_settings = normalize_qmt_auto_login_settings(
                qmt_auto_login,
                existing=existing.get("qmt_auto_login") if existing else {"auto_update": True},
            )
            vm_settings = normalize_qmt_vm_settings(
                qmt_vm,
                existing=existing.get("qmt_vm") if existing else None,
                strict=True,
            )
            if strategy_settings["enabled"] and not qmt_dir:
                raise ValueError("自动导入策略需要填写 QMT 目录")
            if strategy_settings["enabled"] and self._bridge_has_other_account_locked(bridge_id, account_key):
                bridge_id = self._new_account_bridge_id_locked(account_id, account_type)
                account_key = account_key_for(account_id, account_type, bridge_id)
            if display_name is None and isinstance(existing, dict):
                display_name = str(existing.get("display_name") or existing.get("account_name") or "").strip()
            display_name = display_name or ""
            if enabled is None and isinstance(existing, dict):
                enabled = existing.get("enabled", True)
            enabled = parse_config_bool(enabled, True)
            if data_provider is None:
                # Only the first binding defaults to supplying shared quotes.
                # Omitted fields on edits preserve the user's saved choice.
                data_provider = existing.get("data_provider", False) if existing else not configs
            data_provider = bool(data_provider and enabled)
            if market_bridges is None and isinstance(existing, dict):
                market_bridges = existing.get("market_bridges") or {}
            if market_routing_enabled is None and isinstance(existing, dict):
                market_routing_enabled = parse_config_bool(
                    existing.get("market_routing_enabled"),
                    False,
                )
            market_routing_enabled = parse_config_bool(market_routing_enabled, False)
            if market_routing_enabled and account_type in ("HUGANGTONG", "SHENGANGTONG"):
                raise ValueError("港股通请分别绑定沪港通/深港通账户，不使用 SH/SZ 独立市场路由")
            market_routes = normalize_market_bridge_config(
                market_bridges,
                account_id=account_id,
                account_type=account_type,
                parent_bridge_id=bridge_id,
                enabled=market_routing_enabled,
                default_qmt_dir=qmt_dir,
            )
            market_routing_enabled = bool(market_routing_enabled and market_routes)
            if strategy_settings["enabled"] and market_routing_enabled:
                missing_markets = [market for market, route in market_routes.items()
                                   if route.get("enabled", True) and not route.get("qmt_dir")]
                if enabled and missing_markets:
                    raise ValueError("自动导入独立市场策略需要填写主 QMT 目录，SH/SZ 共用此目录")
                if len({route["bridge_id"] for route in market_routes.values() if route.get("enabled", True)}) != sum(
                        bool(route.get("enabled", True)) for route in market_routes.values()):
                    raise ValueError("上海与深圳策略必须使用不同的通道标识")
                requested_channels = {route["bridge_id"] for route in market_routes.values() if route.get("enabled", True)}
                for other in configs.values():
                    if not isinstance(other, dict) or (other.get("account_id") == account_id
                            and normalize_account_type(other.get("account_type") or "STOCK") == account_type):
                        continue
                    occupied = {other.get("bridge_id")}
                    occupied.update(route.get("bridge_id") for route in (other.get("market_bridges") or {}).values())
                    if requested_channels.intersection(occupied):
                        raise ValueError("自动导入的市场入口需要独立 bridge_id，请清空市场 bridge_id 后重试")
            supplied_password = qmt_auto_login.get("password") if isinstance(qmt_auto_login, dict) else None
            proxy_password = qmt_proxy.get("password") if isinstance(qmt_proxy, dict) else None
            proxy_clear_password = isinstance(qmt_proxy, dict) and qmt_proxy.get("clear_password") is True
            if proxy_password:
                QmtProxyCredentialStore(self.path).save(account_key, proxy_password)
                proxy_settings["password_saved"] = True
            elif proxy_clear_password:
                QmtProxyCredentialStore(self.path).clear(account_key)
                proxy_settings["password_saved"] = False
            _validate_qmt_vm_conflicts(dict(account_key=account_key, account_id=account_id, account_type=account_type,
                enabled=enabled, qmt_dir=qmt_dir, qmt_trade_dir=qmt_trade_dir, mode=mode,
                qmt_strategy=strategy_settings, market_routing_enabled=market_routing_enabled,
                market_bridges=market_routes, qmt_vm=vm_settings), configs)
            credential_dir = qmt_dir
            if not existing and terminal:
                credential_dir = (terminal.get("_qmt_binding_source_row") or terminal).get("qmt_dir") or qmt_dir
            password_saved = validate_qmt_auto_login_credentials(self.path, credential_dir, auto_login_settings, supplied_password)
            if supplied_password and auto_login_settings["auto_fill_credentials"]:
                from cfquant.qmt_credentials import QmtCredentialStore
                QmtCredentialStore(self.path).save(qmt_dir, auto_login_settings["login_account"], supplied_password)
                password_saved = True
            if "login_account" in auto_login_settings:
                auto_login_settings["password_saved"] = password_saved
            if bridge_id not in self.bridges():
                self._data.setdefault("bridges", {})[bridge_id] = self._bridge_row(
                    bridge_id,
                    self._account_bridge_name(account_id, bridge_id),
                    qmt_dir,
                    {},
                )
            else:
                bridge = self._data.setdefault("bridges", {}).get(bridge_id)
                if bridge is None:
                    self._data.setdefault("bridges", {})[bridge_id] = self._bridge_row(
                        bridge_id,
                        self._account_bridge_name(account_id, bridge_id),
                        qmt_dir,
                        {},
                    )
                elif qmt_dir and self._can_update_bridge_python_dir_locked(bridge_id, account_key, qmt_dir):
                    bridge["python_dir"] = qmt_dir
            if market_routing_enabled:
                for market, market_row in market_routes.items():
                    if not market_row.get("enabled", True):
                        continue
                    market_bridge_id = normalize_bridge_id(market_row.get("bridge_id"))
                    market_qmt_dir = normalize_optional_path(market_row.get("qmt_dir"))
                    bridge = self._data.setdefault("bridges", {}).get(market_bridge_id)
                    if bridge is None:
                        self._data.setdefault("bridges", {})[market_bridge_id] = self._bridge_row(
                            market_bridge_id,
                            self._account_market_bridge_name(account_id, market, market_bridge_id),
                            market_qmt_dir,
                            {},
                        )
                    elif market_qmt_dir:
                        bridge["python_dir"] = market_qmt_dir
            row = {
                "account_key": account_key,
                "account_id": account_id,
                "account_type": account_type,
                "account_type_label": account_type_label(account_type),
                "display_name": display_name,
                "bridge_id": bridge_id,
                "qmt_dir": qmt_dir,
                "qmt_trade_dir": qmt_trade_dir,
                "mode": mode,
                "data_provider": bool(data_provider),
                "enabled": bool(enabled),
                "market_routing_enabled": market_routing_enabled,
                "market_bridges": market_routes if market_routing_enabled else {},
                "qmt_strategy": strategy_settings,
                "qmt_auto_login": auto_login_settings,
                "qmt_terminal_owner_key": (terminal or {}).get("account_key") or account_key,
                "qmt_runtime": runtime_settings,
                "qmt_proxy": proxy_settings,
                "notification_webhook": webhook_settings,
                "qmt_vm": vm_settings,
                "updated_at": now,
            }
            if enabled:
                target_roots = account_qmt_roots(row)
                for other_key, other in configs.items():
                    if (other_key != account_key and isinstance(other, dict)
                            and other.get("account_id") == account_id
                            and normalize_account_type(other.get("account_type") or "STOCK") == account_type
                            and (other.get("mode") != mode or strategy_settings["enabled"])
                            and target_roots.intersection(account_qmt_roots(other))):
                        other["enabled"] = False
                        other["data_provider"] = False
                        pair = self._data.setdefault("account_pairs", {}).get(other_key)
                        if isinstance(pair, dict):
                            pair["enabled"] = False
            if data_provider:
                for item in configs.values():
                    if isinstance(item, dict):
                        item["data_provider"] = False
                self._data["data_provider_account_key"] = account_key
                self._data["data_provider_account_id"] = account_id
                self._data["data_provider_account_type"] = account_type
            elif self._data.get("data_provider_account_key") == account_key:
                self._data["data_provider_account_key"] = ""
                self._data["data_provider_account_id"] = ""
            configs[account_key] = row
            if qmt_dir:
                root = os.path.normcase(str(qmt_root(qmt_dir)))
                for item in configs.values():
                    directory = item.get("qmt_dir")
                    if directory and os.path.normcase(str(qmt_root(directory))) == root:
                        item["qmt_auto_login"] = dict(auto_login_settings)
                        item["qmt_terminal_owner_key"] = row["qmt_terminal_owner_key"]
                        pair = self._data.setdefault("account_pairs", {}).get(item.get("account_key"))
                        if isinstance(pair, dict):
                            pair["qmt_auto_login"] = dict(auto_login_settings)
            self._data.setdefault("account_pairs", {})[account_key] = {
                "account_key": account_key,
                "account_id": account_id,
                "account_type": account_type,
                "bridge_id": bridge_id,
                "display_name": display_name,
                "qmt_dir": qmt_dir,
                "qmt_trade_dir": qmt_trade_dir,
                "market_routing_enabled": market_routing_enabled,
                "market_bridges": market_routes if market_routing_enabled else {},
                "qmt_auto_login": auto_login_settings,
                "qmt_vm": vm_settings,
                "qmt_proxy": proxy_settings,
                "enabled": enabled,
                "updated_at": now,
            }
            self._data["initialized"] = True
            if len(configs) == 1 and enabled:
                self._data["default_account_key"] = account_key
                self._data["default_account_id"] = account_id
                self._data["default_account_type"] = account_type
                self._data["transport_mode"] = mode
            self._repair_account_defaults_locked()
            self._save_locked()
            self._save_settings_locked({"transport_mode": self._data["transport_mode"]})
        return public_binding(row)

    def _account_bridge_id_locked(self, account_id, account_type="STOCK", requested_bridge_id=None, qmt_dir=""):
        requested = str(requested_bridge_id or "").strip()
        if requested:
            return normalize_bridge_id(requested)

        configs = self._data.setdefault("account_configs", {})
        qmt_dir_key = normalize_optional_path(qmt_dir).lower()
        existing_key = self._coerce_account_key_locked(account_id=account_id, account_type=account_type)
        existing = configs.get(existing_key) if existing_key else None
        if isinstance(existing, dict) and existing.get("bridge_id"):
            existing_bridge_id = normalize_bridge_id(existing.get("bridge_id"))
            existing_qmt_dir_key = normalize_optional_path(
                existing.get("qmt_dir") or existing.get("python_dir")
            ).lower()
            if not qmt_dir_key or not existing_qmt_dir_key or qmt_dir_key == existing_qmt_dir_key:
                return existing_bridge_id
            same_dir_bridge = self._bridge_id_for_qmt_dir_locked(qmt_dir_key)
            if same_dir_bridge:
                return same_dir_bridge
            if not self._bridge_has_other_account_locked(existing_bridge_id, existing_key):
                return existing_bridge_id
            return self._new_account_bridge_id_locked(account_id, account_type)

        if qmt_dir_key:
            same_dir_bridge = self._bridge_id_for_qmt_dir_locked(qmt_dir_key)
            if same_dir_bridge:
                return same_dir_bridge

        if not configs:
            return DEFAULT_BRIDGE_ID

        if not qmt_dir_key:
            return DEFAULT_BRIDGE_ID

        return self._new_account_bridge_id_locked(account_id, account_type)

    def _bridge_id_for_qmt_dir_locked(self, qmt_dir_key):
        for item in self._data.setdefault("account_configs", {}).values():
            if not isinstance(item, dict):
                continue
            item_qmt_dir = normalize_optional_path(item.get("qmt_dir") or item.get("python_dir")).lower()
            if item_qmt_dir and item_qmt_dir == qmt_dir_key and item.get("bridge_id"):
                return normalize_bridge_id(item.get("bridge_id"))
        return ""

    def _bridge_has_other_account_locked(self, bridge_id, account_key):
        bridge_id = normalize_bridge_id(bridge_id)
        for key, item in self._data.setdefault("account_configs", {}).items():
            if key == account_key or not isinstance(item, dict):
                continue
            if normalize_bridge_id(item.get("bridge_id")) == bridge_id:
                return True
        return False

    def _can_update_bridge_python_dir_locked(self, bridge_id, account_key, qmt_dir):
        qmt_dir_key = normalize_optional_path(qmt_dir).lower()
        if not qmt_dir_key:
            return False
        bridge = self._data.setdefault("bridges", {}).get(normalize_bridge_id(bridge_id)) or {}
        bridge_qmt_dir_key = normalize_optional_path(bridge.get("python_dir")).lower()
        if bridge_qmt_dir_key == qmt_dir_key:
            return False
        for key, item in self._data.setdefault("account_configs", {}).items():
            if key == account_key or not isinstance(item, dict):
                continue
            if normalize_bridge_id(item.get("bridge_id")) != normalize_bridge_id(bridge_id):
                continue
            item_qmt_dir_key = normalize_optional_path(item.get("qmt_dir") or item.get("python_dir")).lower()
            if item_qmt_dir_key and item_qmt_dir_key != qmt_dir_key:
                return False
        return True

    def _new_account_bridge_id_locked(self, account_id, account_type="STOCK"):
        seed = "%s:%s" % (normalize_account_type(account_type), str(account_id or "").strip())
        prefix = "acct_%s" % hashlib.sha1(seed.encode("utf-8")).hexdigest()[:10]
        bridge_id = normalize_bridge_id(prefix)
        used = set(self.bridges().keys())
        if bridge_id not in used:
            return bridge_id
        index = 2
        while True:
            candidate = normalize_bridge_id("%s_%s" % (bridge_id, index))
            if candidate not in used:
                return candidate
            index += 1

    def _account_bridge_name(self, account_id, bridge_id):
        if bridge_id == DEFAULT_BRIDGE_ID:
            return "默认账号"
        return "账号 %s" % mask_text(account_id)

    def _account_market_bridge_name(self, account_id, market, bridge_id):
        market = normalize_market_code(market) or str(market or "").upper()
        return "%s %s" % (self._account_bridge_name(account_id, bridge_id), market)

    def reset_setup(self):
        with self._lock:
            self._data["initialized"] = False
            self._data["account_configs"] = {}
            self._data["account_pairs"] = {}
            self._data["default_account_id"] = DEFAULT_ACCOUNT_ID
            self._data["default_account_type"] = "STOCK"
            self._data["default_account_key"] = ""
            self._data["data_provider_account_id"] = ""
            self._data["data_provider_account_type"] = "STOCK"
            self._data["data_provider_account_key"] = ""
            self._data["transport_mode"] = "ctypes"
            self._data["python_executable"] = ""
            self._save_locked()
            self._save_settings_locked({"transport_mode": "ctypes"})
        return self.setup_info()

    def api_key(self):
        with self._lock:
            return str(self._data.get("api_key") or "").strip()

    def api_key_info(self, include_secret=True):
        api_key = self.api_key()
        if not api_key:
            return {"enabled": False, "masked": "", "api_key": ""}
        if len(api_key) <= 8:
            masked = "*" * len(api_key)
        else:
            masked = "%s%s" % (api_key[:4], "*" * (len(api_key) - 8) + api_key[-4:])
        return {"enabled": True, "masked": masked, "api_key": api_key if include_secret else ""}

    def set_api_key(self, api_key):
        api_key = str(api_key or "").strip()
        with self._lock:
            self._data["api_key"] = api_key
            self._save_settings_locked({"api_key": api_key})
        return self.api_key_info()

    def generate_api_key(self):
        api_key = "cfq_%s" % secrets.token_urlsafe(24)
        info = self.set_api_key(api_key)
        info["api_key"] = api_key
        return info

    def allow_remote(self):
        with self._lock:
            return bool(self._data.get("allow_remote"))

    def web_port(self):
        with self._lock:
            return normalize_web_port(self._data.get("web_port"), default=8765)

    def allowed_domains(self):
        with self._lock:
            return normalize_domain_patterns(self._data.get("web_allowed_domains") or "")

    def web_auth_enabled(self):
        with self._lock:
            return bool(self._data.get("web_auth_enabled"))

    def web_auth_info(self, include_username=True):
        with self._lock:
            username = str(self._data.get("web_auth_username") or "").strip()
            enabled = bool(self._data.get("web_auth_enabled"))
            configured = bool(self._data.get("web_auth_hash"))
        return {
            "enabled": enabled,
            "configured": configured,
            "username": username if include_username else "",
            "username_masked": mask_text(username),
        }

    def user_profile(self):
        with self._lock:
            return normalize_user_profile(self._data.get("user_profile") or {})

    def set_user_profile(self, display_name=None, avatar_url=None):
        with self._lock:
            profile = normalize_user_profile(self._data.get("user_profile") or {})
            if display_name is not None:
                profile["display_name"] = str(display_name or "").strip()[:40]
            if avatar_url is not None:
                profile["avatar_url"] = normalize_avatar_url(avatar_url)
                profile["avatar_kind"] = avatar_kind(profile["avatar_url"])
            profile["updated_at"] = time.time()
            self._data["user_profile"] = profile
            self._save_locked()
            return dict(profile)

    def verify_web_auth(self, username, password):
        with self._lock:
            if not self._data.get("web_auth_enabled"):
                return False
            expected_user = str(self._data.get("web_auth_username") or "").strip()
            salt = str(self._data.get("web_auth_salt") or "").strip()
            expected_hash = str(self._data.get("web_auth_hash") or "").strip()
        if not expected_user or not salt or not expected_hash:
            return False
        if str(username or "").strip() != expected_user:
            return False
        try:
            actual_hash = web_password_hash(password, salt)
        except Exception:
            return False
        return secrets.compare_digest(actual_hash, expected_hash)

    def reset_web_auth_password(self):
        """Generate a new admin password, persist its hash, and write the secret to a local file."""
        alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
        password = "".join(secrets.choice(alphabet) for _ in range(18))
        with self._lock:
            username = str(self._data.get("web_auth_username") or "admin").strip() or "admin"
        password_path = self.web_auth_password_file()
        parent = os.path.dirname(password_path)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        temporary = password_path + ".tmp"
        content = (
            "cfquant Web 管理员密码重置\n"
            "请妥善保管此文件，登录后删除。\n"
            "管理员账号: %s\n"
            "新密码: %s\n"
            "生成时间: %s\n"
        ) % (username, password, time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()))
        try:
            with open(temporary, "w", encoding="utf-8", newline="\n") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, password_path)
        finally:
            if os.path.exists(temporary):
                try:
                    os.remove(temporary)
                except OSError:
                    pass
        self.set_server_access_settings(
            web_auth_enabled=True,
            web_auth_username=username,
            web_auth_password=password,
        )
        return {
            "enabled": True,
            "username": username,
            "password_file": password_path,
            "message": "密码已重置，请打开密码文件查看新密码；旧登录会话已失效。",
        }

    def web_auth_password_file(self):
        """Return the absolute path used for generated reset-password files."""
        return os.path.abspath(os.path.join(BASE_DIR, "cfquant_web_reset_password.txt"))

    def set_allow_remote(self, value, api_base_url=None):
        with self._lock:
            self._data["allow_remote"] = bool(value)
            if api_base_url is not None:
                self._data["api_base_url"] = str(api_base_url or "").strip()
            self._save_settings_locked({
                "allow_remote": "1" if self._data["allow_remote"] else "0",
                "api_base_url": self._data["api_base_url"],
            })
        return self.server_access_info()

    def set_server_access_settings(
        self,
        allow_remote=None,
        api_base_url=None,
        web_port=None,
        allowed_domains=None,
        web_auth_enabled=None,
        web_auth_username=None,
        web_auth_password=None,
    ):
        auth_changed = False
        with self._lock:
            settings_values = {}
            json_dirty = False

            next_allow_remote = bool(self._data.get("allow_remote"))
            next_api_base_url = str(self._data.get("api_base_url") or "").strip()
            next_web_port = normalize_web_port(self._data.get("web_port"), default=8765)
            next_domains_text = ",".join(self.allowed_domains())

            next_auth_enabled = bool(self._data.get("web_auth_enabled"))
            next_auth_username = str(self._data.get("web_auth_username") or "").strip()
            next_auth_salt = str(self._data.get("web_auth_salt") or "").strip()
            next_auth_hash = str(self._data.get("web_auth_hash") or "").strip()

            if allow_remote is not None:
                next_allow_remote = bool(allow_remote)
            if api_base_url is not None:
                next_api_base_url = str(api_base_url or "").strip()
            if web_port is not None:
                next_web_port = normalize_web_port(web_port, default=8765, strict=True)
            if allowed_domains is not None:
                next_domains_text = ",".join(normalize_domain_patterns(allowed_domains))

            if web_auth_enabled is not None:
                next_auth_enabled = bool(web_auth_enabled)
            if web_auth_username is not None:
                next_auth_username = str(web_auth_username or "").strip()
            if next_auth_enabled and not next_auth_username:
                next_auth_username = "admin"
            if web_auth_password is not None and str(web_auth_password) != "":
                next_auth_salt = secrets.token_hex(16)
                next_auth_hash = web_password_hash(web_auth_password, next_auth_salt)
            if next_auth_enabled and not next_auth_hash:
                raise ValueError("web auth password is required when web auth is enabled")

            if bool(self._data.get("allow_remote")) != next_allow_remote:
                self._data["allow_remote"] = next_allow_remote
                settings_values["allow_remote"] = "1" if next_allow_remote else "0"
            if str(self._data.get("api_base_url") or "").strip() != next_api_base_url:
                self._data["api_base_url"] = next_api_base_url
                settings_values["api_base_url"] = next_api_base_url
            if normalize_web_port(self._data.get("web_port"), default=8765) != next_web_port:
                self._data["web_port"] = next_web_port
                json_dirty = True
            if str(self._data.get("web_allowed_domains") or "") != next_domains_text:
                self._data["web_allowed_domains"] = next_domains_text
                settings_values["web_allowed_domains"] = next_domains_text

            current_auth = (
                bool(self._data.get("web_auth_enabled")),
                str(self._data.get("web_auth_username") or "").strip(),
                str(self._data.get("web_auth_salt") or "").strip(),
                str(self._data.get("web_auth_hash") or "").strip(),
            )
            next_auth = (next_auth_enabled, next_auth_username, next_auth_salt, next_auth_hash)
            if current_auth != next_auth:
                auth_changed = True
                self._data["web_auth_enabled"] = next_auth_enabled
                self._data["web_auth_username"] = next_auth_username
                self._data["web_auth_salt"] = next_auth_salt
                self._data["web_auth_hash"] = next_auth_hash
                settings_values.update({
                    "web_auth_enabled": "1" if next_auth_enabled else "0",
                    "web_auth_username": next_auth_username,
                    "web_auth_salt": next_auth_salt,
                    "web_auth_hash": next_auth_hash,
                })

            if settings_values:
                self._save_settings_locked(settings_values)
            if json_dirty:
                self._save_locked()

        if auth_changed:
            clear_web_auth_tokens()
        return self.server_access_info()

    def qmt_userdata_log_cleanup_enabled(self):
        with self._lock:
            return bool(self._data.get("cleanup_qmt_userdata_logs"))

    def log_cleanup_info(self):
        if os.environ.get("CFQUANT_DATA_ROOT"):
            from cfquant.data_storage import read_policy, safe_root
            policy = read_policy(safe_root(os.environ["CFQUANT_DATA_ROOT"]))
            return {"managed_by_desktop": True, "policy": policy,
                    "retention_days": policy["days"] if policy["mode"] == "days" else None,
                    "local_cfquant_logs_enabled": policy["mode"] != "forever",
                    "qmt_userdata_log_cleanup_enabled": False, "log_root": LOG_DIR,
                    "log_directories": dict(LOG_COMPONENT_DIRS)}
        with self._lock:
            configured_days = self._data.get("log_retention_days", LOG_RETENTION_DAYS)
        try:
            configured_days = validate_log_retention_days(configured_days)
        except (TypeError, ValueError):
            configured_days = LOG_RETENTION_DAYS
        return {
            "retention_days": configured_days,
            "local_cfquant_logs_enabled": True,
            "qmt_userdata_log_cleanup_enabled": self.qmt_userdata_log_cleanup_enabled(),
            "log_root": LOG_DIR,
            "log_directories": dict(LOG_COMPONENT_DIRS),
        }

    def set_log_cleanup_settings(self, cleanup_qmt_userdata_logs=None, retention_days=None):
        if os.environ.get("CFQUANT_DATA_ROOT"):
            raise ValueError("日志策略由桌面端统一管理，请在 EXE 设置中的“数据与日志”修改")
        with self._lock:
            if cleanup_qmt_userdata_logs is not None:
                self._data["cleanup_qmt_userdata_logs"] = bool(cleanup_qmt_userdata_logs)
            if retention_days is not None:
                self._data["log_retention_days"] = validate_log_retention_days(retention_days)
            self._save_settings_locked({
                "cleanup_qmt_userdata_logs": "1" if self._data.get("cleanup_qmt_userdata_logs") else "0",
                "log_retention_days": self._data.get("log_retention_days", LOG_RETENTION_DAYS),
            })
        return self.log_cleanup_info()

    def qmt_log_language(self):
        with self._lock:
            return normalize_log_language(self._data.get("qmt_log_language") or "zh")

    def qmt_log_enabled(self):
        with self._lock:
            return normalize_log_enabled(self._data.get("qmt_log_enabled"))

    def qmt_log_language_info(self):
        language = self.qmt_log_language()
        enabled = self.qmt_log_enabled()
        return {
            "language": language,
            "label": "中文" if language == "zh" else "English",
            "enabled": enabled,
            "enabled_label": "开启" if enabled else "关闭",
        }

    def transport_mode(self):
        with self._lock:
            return normalize_transport_mode(self._data.get("transport_mode") or "ctypes")

    def transport_info(self):
        mode = self.transport_mode()
        return {
            "mode": mode,
            "label": transport_mode_label(mode),
            "detail_label": transport_mode_detail_label(mode),
            "summary": transport_mode_summary(mode),
            "pipe_name": normalize_pipe_name(os.environ.get("CFQUANT_PIPE_NAME") or DEFAULT_PIPE_NAME),
        }

    def set_transport_mode(self, mode):
        mode = normalize_transport_mode(mode)
        with self._lock:
            self._data["transport_mode"] = mode
            self._save_settings_locked({"transport_mode": mode})
        return self.transport_info()

    def set_qmt_log_language(self, language, enabled=None):
        language = normalize_log_language(language)
        with self._lock:
            self._data["qmt_log_language"] = language
            values = {"qmt_log_language": language}
            if enabled is not None:
                self._data["qmt_log_enabled"] = normalize_log_enabled(enabled)
                values["qmt_log_enabled"] = "1" if self._data.get("qmt_log_enabled") else "0"
            self._save_settings_locked(values)
        return self.qmt_log_language_info()

    def server_access_info(self, bound_host=None, bound_port=None, include_auth_details=True):
        allow_remote = self.allow_remote()
        with self._lock:
            api_base_url = str(self._data.get("api_base_url") or "").strip()
        configured_host = "0.0.0.0" if allow_remote else "127.0.0.1"
        configured_port = self.web_port()
        host = bound_host if bound_host is not None else configured_host
        active_port = normalize_web_port(bound_port, default=configured_port) if bound_port else configured_port
        lan_ip = get_lan_ip()
        port_part = ":%s" % active_port if active_port else ""
        local_url = "http://127.0.0.1%s" % port_part if bound_port else ""
        lan_url = "http://%s%s" % (lan_ip, port_part) if bound_port and lan_ip != "127.0.0.1" else ""
        configured_local_url = "http://127.0.0.1:%s/" % configured_port
        configured_lan_url = "http://%s:%s/" % (lan_ip, configured_port) if lan_ip != "127.0.0.1" else ""
        host_needs_restart = bound_host is not None and host != configured_host
        port_needs_restart = bound_port is not None and int(bound_port) != int(configured_port)
        domains = self.allowed_domains()
        web_auth = self.web_auth_info(include_username=include_auth_details)
        return {
            "allow_remote": allow_remote,
            "configured_host": configured_host,
            "configured_port": configured_port,
            "web_port": configured_port,
            "bound_host": host,
            "bound_port": bound_port,
            "local_ip": lan_ip,
            "local_url": local_url,
            "lan_url": lan_url,
            "configured_local_url": configured_local_url,
            "configured_lan_url": configured_lan_url,
            "next_url": configured_local_url,
            "api_base_url": api_base_url,
            "allowed_domains": domains,
            "allowed_domains_text": ",".join(domains),
            "web_auth": web_auth,
            "web_auth_password_file": self.web_auth_password_file(),
            "web_auth_enabled": web_auth["enabled"],
            "web_auth_username": web_auth["username"],
            "web_auth_username_masked": web_auth["username_masked"],
            "requires_restart": host_needs_restart or port_needs_restart,
            "restart_required": host_needs_restart or port_needs_restart,
        }

    def save_bridge(self, bridge):
        bridge_id = normalize_bridge_id((bridge or {}).get("id") or (bridge or {}).get("bridge_id"))
        if not bridge_id:
            raise ValueError("bridge id is required")
        name = str((bridge or {}).get("name") or bridge_id).strip() or bridge_id
        channels = (bridge or {}).get("channels") or {}
        python_dir = normalize_optional_path((bridge or {}).get("python_dir") or (bridge or {}).get("project_dir"))
        row = {
            "id": bridge_id,
            "name": name,
            "python_dir": python_dir,
            "channels": {
                "normal": str(channels.get("normal") or ("cfquant.%s.normal.request" % bridge_id if bridge_id != "default" else CHANNELS["normal"])).strip(),
                "trade": str(channels.get("trade") or ("cfquant.%s.trade.request" % bridge_id if bridge_id != "default" else CHANNELS["trade"])).strip(),
                "callback": str(channels.get("callback") or ("cfquant.%s.callback.event" % bridge_id if bridge_id != "default" else CHANNELS["callback"])).strip(),
            },
        }
        with self._lock:
            self._data.setdefault("bridges", {})[bridge_id] = row
            self._save_locked()
        return row

    def _bridge_row(self, bridge_id, name, python_dir, channels):
        channels = channels or {}
        return {
            "id": bridge_id,
            "name": name,
            "python_dir": normalize_optional_path(python_dir),
            "channels": {
                "normal": str(channels.get("normal") or (
                    "cfquant.%s.normal.request" % bridge_id
                    if bridge_id != "default" else CHANNELS["normal"]
                )).strip(),
                "trade": str(channels.get("trade") or (
                    "cfquant.%s.trade.request" % bridge_id
                    if bridge_id != "default" else CHANNELS["trade"]
                )).strip(),
                "callback": str(channels.get("callback") or (
                    "cfquant.%s.callback.event" % bridge_id
                    if bridge_id != "default" else CHANNELS["callback"]
                )).strip(),
            },
        }

    def delete_bridge(self, bridge_id):
        bridge_id = normalize_bridge_id(bridge_id)
        if bridge_id in ENV_BRIDGES:
            raise ValueError("environment bridge cannot be deleted from web: %s" % bridge_id)
        with self._lock:
            self._data.setdefault("bridges", {}).pop(bridge_id, None)
            pairs = self._data.setdefault("account_pairs", {})
            for key, pair in list(pairs.items()):
                if normalize_bridge_id(pair.get("bridge_id")) == bridge_id:
                    pairs.pop(key, None)
            self._save_locked()

    def save_pair(self, account_id, bridge_id, account_type="STOCK", account_key=None, display_name=None):
        account_id = str(account_id or "").strip()
        account_type = normalize_account_type(account_type)
        bridge_id = normalize_bridge_id(bridge_id)
        display_name = str(display_name or "").strip()
        if not account_id:
            raise ValueError("account_id is required")
        if bridge_id not in self.bridges():
            raise ValueError("unknown bridge_id: %s" % bridge_id)
        account_key = str(account_key or "").strip() or account_key_for(account_id, account_type, bridge_id)
        row = {
            "account_key": account_key,
            "account_id": account_id,
            "account_type": account_type,
            "bridge_id": bridge_id,
            "display_name": display_name,
            "updated_at": time.time(),
        }
        with self._lock:
            self._data.setdefault("account_pairs", {})[account_key] = row
            self._save_locked()
        return row

    def delete_pair(self, account_id=None, account_type=None, bridge_id=None, account_key=None):
        account_id = str(account_id or "").strip()
        with self._lock:
            key = self._coerce_account_key_locked(
                account_key=account_key,
                account_id=account_id,
                account_type=account_type,
                bridge_id=bridge_id,
            ) or str(account_key or "").strip() or account_id
            self._data.setdefault("account_pairs", {}).pop(key, None)
            self._save_locked()

    def _ensure_settings_db_locked(self):
        db_dir = os.path.dirname(os.path.abspath(self.settings_db_path))
        if db_dir and not os.path.isdir(db_dir):
            os.makedirs(db_dir)
        with sqlite3.connect(self.settings_db_path) as conn:
            conn.execute(
                "create table if not exists settings ("
                "key text primary key,"
                "value text not null,"
                "updated_at real not null)"
            )
            _ensure_web_auth_session_store_locked(conn)

    def _settings_keys_locked(self):
        self._ensure_settings_db_locked()
        with sqlite3.connect(self.settings_db_path) as conn:
            rows = conn.execute("select key from settings").fetchall()
        return set(row[0] for row in rows)

    def _migrate_legacy_settings_locked(self, legacy_settings):
        if not legacy_settings:
            return
        existing = self._settings_keys_locked()
        values = {}
        api_key = str(legacy_settings.get("api_key") or "").strip()
        api_base_url = str(legacy_settings.get("api_base_url") or "").strip()
        if "api_key" not in existing and api_key:
            values["api_key"] = api_key
        if "allow_remote" not in existing:
            values["allow_remote"] = "1" if legacy_settings.get("allow_remote") == "1" else "0"
        if "api_base_url" not in existing and api_base_url:
            values["api_base_url"] = api_base_url
        if values:
            self._save_settings_locked(values)

    def _load_settings_locked(self):
        self._ensure_settings_db_locked()
        with sqlite3.connect(self.settings_db_path) as conn:
            rows = conn.execute("select key, value from settings").fetchall()
            migrated_rows = [(key, saved_transport_mode(value) if key == "transport_mode" else value)
                             for key, value in rows]
            if migrated_rows != rows:
                try:
                    backup = self.settings_db_path + ".before-socket-config.bak"
                    if not os.path.exists(backup):
                        with sqlite3.connect(backup) as target:
                            conn.backup(target)
                    for key, value in migrated_rows:
                        if key == "transport_mode":
                            conn.execute("update settings set value=? where key=?", (value, key))
                except (OSError, sqlite3.Error) as error:
                    raise TransportConfigMigrationError("无法保存 TCP 设置迁移: %s" % error) from error
            rows = migrated_rows
        settings = dict((str(key), str(value)) for key, value in rows)
        if "api_key" in settings:
            self._data["api_key"] = settings.get("api_key") or ""
        if "allow_remote" in settings:
            self._data["allow_remote"] = self._settings_bool(settings.get("allow_remote"))
        if "api_base_url" in settings:
            self._data["api_base_url"] = settings.get("api_base_url") or ""
        if "web_allowed_domains" in settings:
            self._data["web_allowed_domains"] = settings.get("web_allowed_domains") or ""
        if "web_auth_enabled" in settings:
            self._data["web_auth_enabled"] = self._settings_bool(settings.get("web_auth_enabled"))
        if "web_auth_username" in settings:
            self._data["web_auth_username"] = settings.get("web_auth_username") or ""
        if "web_auth_salt" in settings:
            self._data["web_auth_salt"] = settings.get("web_auth_salt") or ""
        if "web_auth_hash" in settings:
            self._data["web_auth_hash"] = settings.get("web_auth_hash") or ""
        if "cleanup_qmt_userdata_logs" in settings:
            self._data["cleanup_qmt_userdata_logs"] = self._settings_bool(settings.get("cleanup_qmt_userdata_logs"))
        if "log_retention_days" in settings:
            try:
                self._data["log_retention_days"] = validate_log_retention_days(settings["log_retention_days"])
            except (TypeError, ValueError):
                self._data["log_retention_days"] = LOG_RETENTION_DAYS
        if "qmt_log_language" in settings:
            self._data["qmt_log_language"] = normalize_log_language(settings.get("qmt_log_language"))
        if "qmt_log_enabled" in settings:
            self._data["qmt_log_enabled"] = normalize_log_enabled(settings.get("qmt_log_enabled"))
        if "transport_mode" in settings:
            self._data["transport_mode"] = normalize_transport_mode(settings.get("transport_mode"))

    def _save_settings_locked(self, values):
        self._ensure_settings_db_locked()
        rows = [(str(key), str(value or ""), time.time()) for key, value in (values or {}).items()]
        if not rows:
            return
        with sqlite3.connect(self.settings_db_path) as conn:
            conn.executemany(
                "insert or replace into settings (key, value, updated_at) values (?, ?, ?)",
                rows,
            )

    def _settings_bool(self, value):
        return str(value or "").strip().lower() in ("1", "true", "yes", "on")

    def _save_locked(self):
        temp_path = self.path + ".tmp"
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump({
                "saved_core_version": CORE_VERSION,
                "qmt_automation_defaults_migration": self._data.get("qmt_automation_defaults_migration") or {},
                "bridges": self._data.get("bridges") or {},
                "account_pairs": self._data.get("account_pairs") or {},
                "account_configs": self._data.get("account_configs") or {},
                "default_account_id": self._data.get("default_account_id") or DEFAULT_ACCOUNT_ID,
                "default_account_type": self._data.get("default_account_type") or "STOCK",
                "default_account_key": self._data.get("default_account_key") or "",
                "initialized": bool(self._data.get("initialized")),
                "data_provider_account_id": self._data.get("data_provider_account_id") or "",
                "data_provider_account_type": self._data.get("data_provider_account_type") or "STOCK",
                "data_provider_account_key": self._data.get("data_provider_account_key") or "",
                "web_port": normalize_web_port(self._data.get("web_port"), default=8765),
                "python_executable": str(self._data.get("python_executable") or ""),
                "log_retention_days": self._data.get("log_retention_days", LOG_RETENTION_DAYS),
            }, f, ensure_ascii=False, indent=2, sort_keys=True)
        os.replace(temp_path, self.path)
        if globals().get('WEB_CONFIG') is self and globals().get('TRADING_MONITOR') is not None:
            refresh_monitor_accounts(self._data.get('account_configs') or {})

    def _normalize_bridges(self, value):
        result = {}
        if isinstance(value, list):
            items = value
        elif isinstance(value, dict):
            items = value.values()
        else:
            items = []
        for item in items:
            if not isinstance(item, dict):
                continue
            bridge_id = normalize_bridge_id(item.get("id") or item.get("bridge_id"))
            channels = item.get("channels") or {}
            result[bridge_id] = {
                "id": bridge_id,
                "name": str(item.get("name") or bridge_id),
                "python_dir": normalize_optional_path(item.get("python_dir") or item.get("project_dir")),
                "channels": {
                    "normal": str(channels.get("normal") or ("cfquant.%s.normal.request" % bridge_id if bridge_id != "default" else CHANNELS["normal"])),
                    "trade": str(channels.get("trade") or ("cfquant.%s.trade.request" % bridge_id if bridge_id != "default" else CHANNELS["trade"])),
                    "callback": str(channels.get("callback") or ("cfquant.%s.callback.event" % bridge_id if bridge_id != "default" else CHANNELS["callback"])),
                },
            }
        return result

    def _normalize_pairs(self, value):
        result = {}
        if isinstance(value, list):
            items = value
        elif isinstance(value, dict):
            items = []
            for key, item in value.items():
                if isinstance(item, dict):
                    row = dict(item)
                    row.setdefault("account_key", key)
                    items.append(row)
                else:
                    items.append({"account_key": key, "account_id": key, "bridge_id": item})
        else:
            items = []
        for item in items:
            if not isinstance(item, dict):
                continue
            account_id = str(item.get("account_id") or "").strip()
            account_type = normalize_account_type(item.get("account_type") or "STOCK")
            bridge_id = normalize_bridge_id(item.get("bridge_id"))
            account_key = str(item.get("account_key") or "").strip() or account_key_for(account_id, account_type, bridge_id)
            if account_id and bridge_id:
                result[account_key] = {
                    "account_key": account_key,
                    "account_id": account_id,
                    "account_type": account_type,
                    "bridge_id": bridge_id,
                    "display_name": str(item.get("display_name") or item.get("account_name") or ""),
                    "qmt_dir": normalize_optional_path(item.get("qmt_dir") or item.get("python_dir")),
                    "qmt_trade_dir": normalize_optional_path(
                        item.get("qmt_trade_dir")
                        or item.get("trade_qmt_dir")
                        or item.get("advanced_qmt_dir")
                        or item.get("qmt_trade_core_dir")
                    ),
                    "enabled": parse_config_bool(item.get("enabled"), True),
                    "market_routing_enabled": parse_config_bool(item.get("market_routing_enabled"), False),
                    "market_bridges": normalize_market_bridge_config(
                        item.get("market_bridges") or {},
                        account_id=account_id,
                        account_type=account_type,
                        parent_bridge_id=bridge_id,
                        enabled=parse_config_bool(item.get("market_routing_enabled"), False),
                        default_qmt_dir=item.get("qmt_dir") or item.get("python_dir"),
                    ),
                    "qmt_auto_login": normalize_qmt_auto_login_settings(item.get("qmt_auto_login")),
                    "qmt_vm": normalize_qmt_vm_settings(item.get("qmt_vm")),
                    "qmt_proxy": normalize_qmt_proxy_settings(item.get("qmt_proxy")),
                    "updated_at": float(item.get("updated_at") or 0),
                }
        return result

    def _normalize_account_configs(self, value):
        result = {}
        if isinstance(value, list):
            items = value
        elif isinstance(value, dict):
            items = []
            for key, item in value.items():
                if isinstance(item, dict):
                    row = dict(item)
                    row.setdefault("account_key", key)
                    items.append(row)
        else:
            items = []
        for item in items:
            if not isinstance(item, dict):
                continue
            account_id = str(item.get("account_id") or "").strip()
            if not account_id:
                continue
            account_type = normalize_account_type(item.get("account_type") or "STOCK")
            bridge_id = normalize_bridge_id(item.get("bridge_id") or DEFAULT_BRIDGE_ID)
            qmt_dir = normalize_optional_path(item.get("qmt_dir") or item.get("python_dir"))
            qmt_trade_dir = normalize_optional_path(
                item.get("qmt_trade_dir")
                or item.get("trade_qmt_dir")
                or item.get("advanced_qmt_dir")
                or item.get("qmt_trade_core_dir")
            )
            account_key = str(item.get("account_key") or "").strip() or account_key_for(account_id, account_type, bridge_id)
            result[account_key] = {
                "account_key": account_key,
                "account_id": account_id,
                "account_type": account_type,
                "account_type_label": account_type_label(account_type),
                "display_name": str(item.get("display_name") or item.get("account_name") or ""),
                "bridge_id": bridge_id,
                "qmt_dir": qmt_dir,
                "qmt_trade_dir": qmt_trade_dir,
                "mode": normalize_transport_mode(item.get("mode") or "ctypes"),
                "qmt_strategy": normalize_strategy_settings(item.get("qmt_strategy")),
                "qmt_auto_login": normalize_qmt_auto_login_settings(item.get("qmt_auto_login")),
                "qmt_terminal_owner_key": str(item.get("qmt_terminal_owner_key") or ""),
                "qmt_vm": normalize_qmt_vm_settings(item.get("qmt_vm")),
                "qmt_proxy": normalize_qmt_proxy_settings(item.get("qmt_proxy")),
                "qmt_runtime": normalize_qmt_runtime_settings(item.get("qmt_runtime")),
                "notification_webhook": normalize_webhook(item.get("notification_webhook")),
                "data_provider": bool(item.get("data_provider")),
                "enabled": item.get("enabled", True) is not False,
                "market_routing_enabled": parse_config_bool(item.get("market_routing_enabled"), False),
                "market_bridges": normalize_market_bridge_config(
                    item.get("market_bridges") or {},
                    account_id=account_id,
                    account_type=account_type,
                    parent_bridge_id=bridge_id,
                    enabled=parse_config_bool(item.get("market_routing_enabled"), False),
                    default_qmt_dir=item.get("qmt_dir") or item.get("python_dir"),
                ),
                "updated_at": float(item.get("updated_at") or 0),
            }
        return result


WEB_CONFIG = None


def current_bridges():
    if WEB_CONFIG is not None:
        return WEB_CONFIG.bridges()
    return dict(ENV_BRIDGES)


def configured_default_account_id():
    if WEB_CONFIG is not None:
        info = WEB_CONFIG.setup_info()
        account_id = str(info.get("default_account_id") or "").strip()
        if account_id:
            return account_id
        return DEFAULT_ACCOUNT_ID if not info.get("account_configs") else ""
    return DEFAULT_ACCOUNT_ID


def configured_default_account_type():
    if WEB_CONFIG is not None:
        info = WEB_CONFIG.setup_info()
        return normalize_account_type(info.get("default_account_type") or "STOCK")
    return "STOCK"


def configured_default_account_key():
    if WEB_CONFIG is not None:
        info = WEB_CONFIG.setup_info()
        return str(info.get("default_account_key") or "").strip()
    return ""


def bridge_config(bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    bridges = current_bridges()
    if bridge_id not in bridges:
        raise ValueError("unknown bridge_id: %s" % bridge_id)
    return bridges[bridge_id]


def bridge_channels(bridge_id=None):
    return bridge_config(bridge_id)["channels"]


def normalize_transport_mode(value):
    value = str(value or "ctypes").strip().lower()
    if value == "lite_advanced":
        return value
    if value in ("pipe", "ctypes", "named_pipe", "named-pipe", "universal", "universal_ctypes"):
        return "ctypes"
    if value in ("lite", "extreme", "extreme_lite", "lite_extreme", "lite_extreme_pipe", "extreme_pipe", "cfquant_lite", "ultimate"):
        return "lite"
    if value in ("socket", "tcp", "normal", "default"):
        return "socket"
    raise ValueError("unknown transport mode: %s" % value)


def is_ctypes_transport_mode(mode):
    return normalize_transport_mode(mode) in ("ctypes", "lite", "lite_advanced")


def is_advanced_transport_mode(mode):
    return normalize_transport_mode(mode) in ("socket", "lite_advanced")


def transport_client_mode(mode):
    return "ctypes" if is_ctypes_transport_mode(mode) else "socket"


def transport_mode_label(mode):
    mode = normalize_transport_mode(mode)
    if mode == "lite_advanced":
        return "高级模式"
    if mode == "lite":
        return "极致模式"
    return "通用模式" if mode == "ctypes" else "高级模式"


def transport_mode_detail_label(mode):
    mode = normalize_transport_mode(mode)
    if mode == "lite_advanced":
        return "ctypes 行情回调 / 独立交易双端"
    if mode == "lite":
        return "纯 ctypes 自包含版"
    return "ctypes 通用版" if mode == "ctypes" else "TCP 普通/极速双桥"


def transport_mode_summary(mode):
    mode = normalize_transport_mode(mode)
    return {
        "mode": mode,
        "label": transport_mode_label(mode),
        "detail_label": transport_mode_detail_label(mode),
        "request_scope": "ctypes 行情回调端 + 交易端" if mode == "lite_advanced" else ("纯 ctypes 单文件双通道" if mode == "lite" else ("单文件双通道" if mode == "ctypes" else "普通桥 + 交易桥")),
    }


def _advanced_mode_readiness(bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    cfg = get_cfquant_config()
    probe_client = SocketRpcClient(
        host=cfg.get("host") or TCP_HOST,
        port=cfg.get("port") or TCP_PORT,
        token=cfg.get("token") or "cfquant",
        client_id=new_id("cfquant_advanced_probe"),
    )
    try:
        try:
            probe_client.start()
            snapshot = probe_bridge_status(bridge_id=bridge_id, client=probe_client)
        except Exception as error:
            channels = bridge_channels(bridge_id)
            snapshot = {
                "normal": {
                    "online": False,
                    "channel": channels["normal"],
                    "error": str(error),
                },
                "trade": {
                    "online": False,
                    "channel": channels["trade"],
                    "error": str(error),
                },
            }
    finally:
        probe_client.close()
    normal = snapshot.get("normal") or {}
    trade = snapshot.get("trade") or {}
    missing = []
    if not normal.get("online"):
        missing.append("普通通道")
    if not trade.get("online"):
        missing.append("交易通道")
    return {
        "bridge_id": bridge_id,
        "bridge_name": bridge_config(bridge_id)["name"],
        "ready": not missing,
        "missing": missing,
        "status": snapshot,
    }


def cached_advanced_mode_readiness(bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    snapshot = STATUS_MONITOR.latest(bridge_id=bridge_id, mode="socket")
    normal = snapshot.get("normal") or {}
    trade = snapshot.get("trade") or {}
    missing = []
    if not normal.get("online"):
        missing.append("普通通道")
    if not trade.get("online"):
        missing.append("交易通道")
    return {
        "bridge_id": bridge_id,
        "bridge_name": bridge_config(bridge_id)["name"],
        "ready": not missing,
        "missing": missing,
        "status": snapshot,
        "cached": True,
    }


def resolve_bridge_id(account_id=None, bridge_id=None, account_type=None, account_key=None):
    account_id = str(account_id or "").strip()
    account_key = str(account_key or "").strip()
    raw_bridge_id = str(bridge_id or "").strip()
    requested_bridge_id = normalize_bridge_id(raw_bridge_id) if raw_bridge_id else ""
    if account_id or account_key:
        runtime = WEB_CONFIG.account_config(
            account_id=account_id,
            account_type=account_type,
            bridge_id=bridge_id,
            account_key=account_key,
        ) if WEB_CONFIG is not None else None
        if runtime and runtime.get("bridge_id"):
            runtime_bridge_id = normalize_bridge_id(runtime.get("bridge_id"))
            if (
                requested_bridge_id
                and requested_bridge_id != runtime_bridge_id
                and account_config_has_market_bridge(
                    runtime,
                    requested_bridge_id,
                    account_id=account_id,
                    account_type=account_type or runtime.get("account_type") or "STOCK",
                    parent_bridge_id=runtime_bridge_id,
                )
            ):
                return requested_bridge_id
            return runtime_bridge_id
        if requested_bridge_id and WEB_CONFIG is not None:
            for row_key, row in WEB_CONFIG.account_configs().items():
                if not isinstance(row, dict):
                    continue
                if not account_config_is_enabled(row):
                    continue
                if account_key and account_key not in (str(row_key or "").strip(), str(row.get("account_key") or "").strip()):
                    continue
                if account_id and str(row.get("account_id") or "").strip() != account_id:
                    continue
                if account_type not in (None, "") and normalize_account_type(row.get("account_type") or "STOCK") != normalize_account_type(account_type):
                    continue
                if account_config_has_market_bridge(
                    row,
                    requested_bridge_id,
                    account_id=account_id,
                    account_type=account_type or row.get("account_type") or "STOCK",
                    parent_bridge_id=row.get("bridge_id") or DEFAULT_BRIDGE_ID,
                ):
                    return requested_bridge_id
        if WEB_CONFIG is not None:
            pair_key = account_key or account_key_for(account_id, account_type or "STOCK", bridge_id or DEFAULT_BRIDGE_ID)
            pair = WEB_CONFIG.account_pairs().get(pair_key)
            if not pair and account_id:
                for row in WEB_CONFIG.account_pairs().values():
                    if not isinstance(row, dict):
                        continue
                    if not account_config_is_enabled(row):
                        continue
                    if str(row.get("account_id") or "").strip() != account_id:
                        continue
                    if account_type not in (None, "") and normalize_account_type(row.get("account_type") or "STOCK") != normalize_account_type(account_type):
                        continue
                    pair = row
                    break
            if pair and account_config_is_enabled(pair) and pair.get("bridge_id"):
                return normalize_bridge_id(pair.get("bridge_id"))
    if requested_bridge_id:
        return requested_bridge_id
    return DEFAULT_BRIDGE_ID


def resolve_account_mode(account_id=None, requested_mode=None, account_type=None, bridge_id=None, account_key=None):
    requested_mode = str(requested_mode or "").strip()
    if requested_mode:
        return normalize_transport_mode(requested_mode)
    account_id = str(account_id or "").strip()
    if (account_id or account_key) and WEB_CONFIG is not None:
        runtime = WEB_CONFIG.account_config(
            account_id=account_id,
            account_type=account_type,
            bridge_id=bridge_id,
            account_key=account_key,
        )
        if runtime and runtime.get("mode"):
            return normalize_transport_mode(runtime.get("mode"))
    return WEB_CONFIG.transport_mode() if WEB_CONFIG is not None else "ctypes"


def account_market_route_config(account_id=None, account_type=None, bridge_id=None, account_key=None):
    if WEB_CONFIG is None:
        return {}, {}
    config = WEB_CONFIG.account_config(
        account_id=account_id,
        account_type=account_type,
        bridge_id=bridge_id,
        account_key=account_key,
    ) or {}
    if config and not account_config_is_enabled(config):
        return config, {}
    enabled = parse_config_bool(config.get("market_routing_enabled"), False)
    routes = normalize_market_bridge_config(
        config.get("market_bridges") or {},
        account_id=str(config.get("account_id") or account_id or "").strip(),
        account_type=normalize_account_type(config.get("account_type") or account_type or "STOCK"),
        parent_bridge_id=config.get("bridge_id") or bridge_id,
        enabled=enabled,
        default_qmt_dir=config.get("qmt_dir") or config.get("python_dir"),
    )
    if not enabled:
        routes = {}
    return config, routes


def account_market_route_entries(account_id=None, account_type=None, bridge_id=None, account_key=None):
    requested_bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    config, routes = account_market_route_config(
        account_id=account_id,
        account_type=account_type,
        bridge_id=requested_bridge_id,
        account_key=account_key,
    )
    if not parse_config_bool((config or {}).get("market_routing_enabled"), False):
        return config or {}, []
    base_bridge_id = normalize_bridge_id((config or {}).get("bridge_id") or requested_bridge_id)
    if requested_bridge_id and requested_bridge_id != base_bridge_id:
        return config or {}, []
    entries = []
    for market in MARKET_ROUTE_MARKETS:
        route = (routes or {}).get(market) or {}
        if route.get("enabled", True) is False:
            continue
        child_bridge_id = normalize_bridge_id(route.get("bridge_id") or "")
        if child_bridge_id:
            entries.append({
                "market": market,
                "bridge_id": child_bridge_id,
                "route": route,
            })
    return config or {}, entries


def account_related_bridge_ids(account_id=None, account_type=None, bridge_id=None, account_key=None, include_base=True):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    config, entries = account_market_route_entries(
        account_id=account_id,
        account_type=account_type,
        bridge_id=bridge_id,
        account_key=account_key,
    )
    result = []

    def add(value):
        value = normalize_bridge_id(value or "")
        if value and value not in result:
            result.append(value)

    if include_base:
        add((config or {}).get("bridge_id") or bridge_id)
    if entries:
        for entry in entries:
            add(entry.get("bridge_id"))
    elif not include_base:
        add(bridge_id)
    return result


def action_supports_market_routing(action, params=None):
    action = str(action or "").strip()
    if action in MARKET_ROUTE_TRADE_ACTIONS:
        return True
    return False


def resolve_market_route_for_request(
    account_id=None,
    account_type=None,
    account_key=None,
    bridge_id=None,
    action=None,
    params=None,
    route_market=None,
):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    meta = {
        "enabled": False,
        "matched": False,
        "market": "",
        "base_bridge_id": bridge_id,
        "bridge_id": bridge_id,
        "route": None,
    }
    if not action_supports_market_routing(action, params):
        return bridge_id, meta
    config, routes = account_market_route_config(
        account_id=account_id,
        account_type=account_type,
        bridge_id=bridge_id,
        account_key=account_key,
    )
    meta["enabled"] = parse_config_bool(config.get("market_routing_enabled"), False)
    if not routes:
        return bridge_id, meta
    market = normalize_market_code(route_market) or request_params_market(params)
    meta["market"] = market
    if market not in MARKET_ROUTE_MARKETS:
        return bridge_id, meta
    route = routes.get(market) or {}
    if route.get("enabled", True) is False:
        return bridge_id, meta
    target_bridge_id = normalize_bridge_id(route.get("bridge_id") or "")
    if not target_bridge_id:
        return bridge_id, meta
    meta.update({
        "matched": True,
        "bridge_id": target_bridge_id,
        "route": route,
    })
    return target_bridge_id, meta


def enabled_account_configs():
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    result = {}
    for account_id, config in configs.items():
        if not isinstance(config, dict):
            continue
        if not account_config_is_enabled(config):
            continue
        result[str(config.get("account_key") or account_id)] = config
    return result


def account_identity_is_ambiguous(bridge_id, account_id):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    account_id = str(account_id or "").strip()
    if not account_id:
        return False
    types = set()
    for config in enabled_account_configs().values():
        if normalize_bridge_id(config.get("bridge_id") or DEFAULT_BRIDGE_ID) != bridge_id:
            continue
        if str(config.get("account_id") or "").strip() != account_id:
            continue
        types.add(normalize_account_type(config.get("account_type") or "STOCK"))
    return len(types) > 1


def configured_runtime_modes():
    configs = enabled_account_configs()
    modes = set()
    for config in configs.values():
        modes.add(normalize_transport_mode(config.get("mode") or "ctypes"))
    if not modes:
        modes.add(WEB_CONFIG.transport_mode() if WEB_CONFIG is not None else "ctypes")
    return modes


def bridge_has_tcp_account(bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    configs = enabled_account_configs()
    if not configs:
        return (WEB_CONFIG.transport_mode() if WEB_CONFIG is not None else "ctypes") == "socket"
    for config in configs.values():
        if normalize_transport_mode(config.get("mode") or "ctypes") != "socket":
            continue
        if normalize_bridge_id(config.get("bridge_id") or DEFAULT_BRIDGE_ID) == bridge_id:
            return True
    return False


def tcp_runtime_enabled():
    return "socket" in configured_runtime_modes()


def default_runtime_client_mode():
    modes = configured_runtime_modes()
    if modes == {"lite_advanced"}:
        return "lite_advanced"
    if modes == {"socket"}:
        return "socket"
    if modes == {"lite"}:
        return "lite"
    return "ctypes"


def xtdata_action_requires_normal_bridge(action, params=None):
    action = str(action or "")
    if not action.startswith("xtdata."):
        return False
    params = params if isinstance(params, dict) else {}
    if params.get("callback_event") or params.get("callback_positions"):
        return True
    # Advanced mode has separate QMT data directories. Historical reads must
    # use the same instance that receives downloads, even if trade returns {}.
    if action in ("xtdata.get_market_data", "xtdata.get_market_data_ex"):
        return params.get("period") not in L2_PERIODS
    method = action.split(".", 1)[1]
    return action in NORMAL_QMT_ACTIONS or method.startswith(XTDATA_NORMAL_METHOD_PREFIXES)


def xtdata_prefers_tcp_trade_channel(action, mode=None, params=None):
    action = str(action or "")
    mode = normalize_transport_mode(mode or default_runtime_client_mode())
    return (
        mode == "socket"
        and action.startswith("xtdata.")
        and not xtdata_action_requires_normal_bridge(action, params=params)
    )


def default_channel_for_action(action, mode=None, default="normal", params=None):
    default = normalize_channel(default, "normal")
    if xtdata_prefers_tcp_trade_channel(action, mode=mode, params=params):
        return "trade"
    return default


def action_channel_attempts(action, requested_channel, selected_channel, mode=None, params=None):
    selected_channel = normalize_channel(selected_channel, "normal")
    attempts = [selected_channel]
    if (
        xtdata_prefers_tcp_trade_channel(action, mode=mode, params=params)
        and selected_channel == "trade"
        and not str(requested_channel or "").strip()
    ):
        attempts.append("normal")
    return list(dict.fromkeys(attempts))


def forced_channel_for_action(action, mode=None, params=None):
    action = str(action or "")
    mode = normalize_transport_mode(mode or default_runtime_client_mode())
    if mode == "lite_advanced":
        if action.startswith(("xtdata.", "qmt_inner.")) or action in (
            "xttrader.subscribe", "xttrader.unsubscribe", "cfquant.account_subscription_status",
        ):
            return "normal"
        if action.startswith("xttrader.") or action in CFTRADER_BATCH_ACTIONS or action == "cfquant.query_info":
            return "trade"
    if xtdata_action_requires_normal_bridge(action, params=params):
        return "normal"
    if mode == "socket" and (action.startswith("xttrader.") or action in CFTRADER_BATCH_ACTIONS
                           or action == "cfquant.account_subscription_status"):
        return "trade"
    return None


def account_cache_channel_for_sections(
    account_id,
    requested_channel=None,
    default="normal",
    mode=None,
    account_type=None,
    bridge_id=None,
    account_key=None,
    sections=None,
):
    sections = sections or []
    mode = normalize_transport_mode(mode or resolve_account_mode(account_id, account_type=account_type, bridge_id=bridge_id, account_key=account_key))
    for section in sections:
        action = ACCOUNT_ACTIONS.get(str(section or "").strip().lower())
        forced = forced_channel_for_action(action, mode=mode)
        if forced:
            return forced
        default = default_channel_for_action(action, mode=mode, default=default)
    if is_ctypes_transport_mode(mode):
        return normalize_channel(default, "normal")
    return normalize_channel(requested_channel, default)


def route_channel_for_account(account_id, requested_channel=None, default="normal", mode=None, account_type=None, bridge_id=None, account_key=None, action=None, params=None):
    default = normalize_channel(default, "normal")
    mode = normalize_transport_mode(mode or resolve_account_mode(account_id, account_type=account_type, bridge_id=bridge_id, account_key=account_key))
    forced = forced_channel_for_action(action, mode=mode, params=params)
    if forced:
        return forced
    default = default_channel_for_action(action, mode=mode, default=default, params=params)
    if is_ctypes_transport_mode(mode):
        return default
    return normalize_channel(requested_channel, default)


def callback_channels():
    channels = []
    for bridge in current_bridges().values():
        channel = bridge["channels"]["callback"]
        if channel not in channels:
            channels.append(channel)
    return channels


def is_pipe_client_closed_error(error):
    text = str(error or "").strip().lower()
    if not text:
        return False
    closed_markers = (
        "cfquant pipe client closed",
        "cfquant pipe connection closed",
        "cfquant pipe receive connection closed",
        "cfquant pipe receive connection missing",
        "cfquant pipe client not started",
    )
    return any(marker in text for marker in closed_markers)


MARKET_TIMING_ACTIONS = frozenset(("xtdata.get_full_tick", "xtdata.get_market_data", "xtdata.get_market_data_ex"))
_market_timing_attempts = ContextVar("market_timing_attempts", default=None)
_account_timing_attempts = ContextVar("account_timing_attempts", default=None)


class GlobalTxClient(object):
    def __init__(self):
        self._lock = threading.RLock()
        self._clients = {}
        self._callbacks = {}
        self.client_id = os.environ.get("CFQUANT_WEB_CLIENT_ID") or new_id("cfquant_web")
        self._cooldown_until = {}
        self._last_error = {}

    def start(self, mode=None):
        self._get_client(mode).start()

    def request(
        self, bridge_id, channel_key, action, params=None, timeout=8.0,
        mark_offline_on_timeout=False, ignore_cooldown=False, mode=None,
    ):
        monitor = TRADING_MONITOR
        notification_service = globals().get("MONITOR_NOTIFICATIONS")
        notification_enabled = bool(notification_service and notification_service.is_enabled())
        if not monitored_request(action) or (not monitor.enabled and not notification_enabled):
            return self._request(bridge_id, channel_key, action, params, timeout,
                                 mark_offline_on_timeout, ignore_cooldown, mode)
        started = time.perf_counter()
        result, error = None, None
        try:
            result = self._request(bridge_id, channel_key, action, params, timeout,
                                   mark_offline_on_timeout, ignore_cooldown, mode)
            return result
        except Exception as exc:
            error = exc
            raise
        finally:
            if monitored_request(action):
                try:
                    monitor_params = dict(params or {}, account_id=_external_account_id(params),
                                          account_type=_external_account_type(params))
                    elapsed_ms = (time.perf_counter() - started) * 1000
                    if monitor.enabled:
                        monitor.record_request(bridge_id, action, monitor_params,
                            elapsed_ms, result=result, error=error)
                    _record_monitor_notification("record_request", bridge_id, action, monitor_params,
                        elapsed_ms, result=result, error=error)
                except Exception as exc:
                    safe_print("trading monitor request capture failed: %s" % exc)

    def _request(
        self,
        bridge_id,
        channel_key,
        action,
        params=None,
        timeout=8.0,
        mark_offline_on_timeout=False,
        ignore_cooldown=False,
        mode=None,
    ):
        channels = bridge_channels(bridge_id)
        if channel_key not in ("normal", "trade"):
            raise ValueError("unknown channel: %s" % channel_key)
        mode = normalize_transport_mode(mode or resolve_account_mode())
        cooldown_key = (mode, normalize_bridge_id(bridge_id), channel_key)
        if not ignore_cooldown:
            self._check_cooldown(cooldown_key)
        last_error = None
        for attempt in range(2):
            client = self._get_client(mode)
            request_options = {}
            timing_attempts = _market_timing_attempts.get()
            if action in ACCOUNT_ACTIONS.values():
                timing_attempts = _account_timing_attempts.get()
            if timing_attempts is not None and (action in MARKET_TIMING_ACTIONS or action in ACCOUNT_ACTIONS.values()):
                response_meta = {"bridge_id": normalize_bridge_id(bridge_id), "channel": channel_key, "mode": mode}
                timing_attempts.append(response_meta)
                request_options["response_meta"] = response_meta
            try:
                result = client.request(
                    action,
                    dict(params or {}, bridge_id=bridge_id, _center_transport_mode=mode),
                    timeout=timeout,
                    request_channel=channels[channel_key],
                    **request_options,
                )
                self._cooldown_until.pop(cooldown_key, None)
                self._last_error.pop(cooldown_key, None)
                return result
            except CfquantError as e:
                last_error = e
                if is_pipe_client_closed_error(e):
                    self._drop_client(mode, client)
                    if attempt == 0 and is_readonly_request(action) and not action.endswith("_async"):
                        continue
                    # A disconnected sender may already have delivered a write.
                    # Never retry an order, cancel, subscription or download here.
                raise
            except CfquantTimeout as e:
                # A subscription acknowledgement can wait behind quote traffic.
                # Do not freeze the trading channel because a renewal was late.
                if (mark_offline_on_timeout and action not in ACCOUNT_ACTIONS.values()
                        and not action.startswith('xtdata.download_')
                        and action not in ("xttrader.subscribe", "cfquant.account_subscription_status")):
                    self._mark_failed(cooldown_key, e)
                raise
            except Exception as e:
                last_error = e
                self._mark_failed(cooldown_key, e)
                self._drop_client(mode, client)
                raise
        if last_error is not None:
            raise last_error

    def close(self, mode=None):
        modes = [normalize_transport_mode(mode)] if mode else ["ctypes", "lite", "lite_advanced", "socket"]
        with self._lock:
            clients = [self._clients.pop(item, None) for item in modes]
        for client in clients:
            if client is None:
                continue
            try:
                client.close()
            except Exception:
                pass

    def _drop_client(self, mode, client=None):
        mode = normalize_transport_mode(mode)
        with self._lock:
            current = self._clients.get(mode)
            if client is not None and current is not client:
                return False
            current = self._clients.pop(mode, None)
        if current is None:
            return False
        try:
            current.close()
        except Exception:
            pass
        return True

    def channel_reconnected(self, bridge_id, mode, channel):
        with self._lock:
            for key in list(self._cooldown_until):
                if key[1:] == (bridge_id, channel) and (key[0] == 'socket') == (mode == 'socket'):
                    self._cooldown_until.pop(key, None)
                    self._last_error.pop(key, None)

    def _check_cooldown(self, cooldown_key):
        now = time.time()
        cooldown_until = self._cooldown_until.get(cooldown_key, 0)
        if now < cooldown_until:
            last_error = self._last_error.get(cooldown_key, "previous connection failed")
            raise RuntimeError(
                "mode %s bridge %s channel %s is in reconnect cooldown %.1fs: %s"
                % (cooldown_key[0], cooldown_key[1], cooldown_key[2], cooldown_until - now, last_error)
            )

    def _get_client(self, mode=None):
        mode = normalize_transport_mode(mode or default_runtime_client_mode())
        client_mode = transport_client_mode(mode)
        with self._lock:
            client = self._clients.get(mode)
            if client is None:
                from cfquant.center_client import CenterRpcClient
                cfg = get_cfquant_config()
                client = CenterRpcClient(
                    timeout=cfg.get("timeout"),
                    client_id="%s_%s" % (self.client_id, mode),
                )
                self._clients[mode] = client
                for event, callbacks in self._callbacks.items():
                    for callback in callbacks:
                        client.add_callback(event, callback)
            return client

    def _mark_failed(self, cooldown_key, error=None):
        self._cooldown_until[cooldown_key] = time.time() + RECONNECT_COOLDOWN_SECONDS
        if error is not None:
            self._last_error[cooldown_key] = str(error)

    def add_callback(self, event, callback):
        if callback is None:
            return
        with self._lock:
            callbacks = self._callbacks.setdefault(event, [])
            if callback not in callbacks:
                callbacks.append(callback)
            clients = list(self._clients.values())
        for client in clients:
            client.add_callback(event, callback)

    def remove_callback(self, event, callback):
        with self._lock:
            callbacks = self._callbacks.get(event) or []
            if callback in callbacks:
                callbacks.remove(callback)
            clients = list(self._clients.values())
        for client in clients:
            client.remove_callback(event, callback)


def account_request(
    account_id,
    bridge_id,
    requested_channel,
    action,
    params=None,
    default_channel="normal",
    timeout=8.0,
    mark_offline_on_timeout=True,
    ignore_cooldown=False,
    account_type=None,
    account_key=None,
    route_market=None,
):
    account_id = str(account_id or "").strip()
    request_params = params if isinstance(params, dict) else {}
    request_account = request_params.get("account") if isinstance(request_params.get("account"), dict) else {}
    account_type = normalize_account_type(account_type or request_account.get("account_type") or request_params.get("account_type") or "STOCK")
    bridge_id = resolve_bridge_id(account_id=account_id, bridge_id=bridge_id, account_type=account_type, account_key=account_key)
    base_bridge_id = bridge_id
    base_config = WEB_CONFIG.account_config(
        account_id=account_id,
        account_type=account_type,
        bridge_id=base_bridge_id,
        account_key=account_key,
    ) if WEB_CONFIG is not None else None
    if base_config and not account_config_is_enabled(base_config):
        raise ValueError("account disabled: %s" % (account_id or account_key or "--"))
    resolved_account_key = str(
        account_key
        or (base_config or {}).get("account_key")
        or account_key_for(account_id, account_type, base_bridge_id)
    ).strip()
    bridge_id, market_route = resolve_market_route_for_request(
        account_id=account_id,
        account_type=account_type,
        account_key=resolved_account_key,
        bridge_id=base_bridge_id,
        action=action,
        params=request_params,
        route_market=route_market,
    )
    preferred_mode = resolve_account_mode(account_id, account_type=account_type, bridge_id=base_bridge_id, account_key=resolved_account_key)
    modes = [preferred_mode]
    if preferred_mode == "socket" and action not in CFTRADER_BATCH_ACTIONS and not action.startswith("qmt_inner."):
        modes.append("ctypes")
    attempts = []
    last_error = None
    for mode in modes:
        selected_channel = route_channel_for_account(
            account_id,
            requested_channel=requested_channel,
            default=default_channel,
            mode=mode,
            account_type=account_type,
            bridge_id=bridge_id,
            account_key=resolved_account_key,
            action=action,
            params=request_params,
        )
        for channel in action_channel_attempts(
            action,
            requested_channel,
            selected_channel,
            mode=mode,
            params=request_params,
        ):
            started = time.perf_counter()
            try:
                result = CLIENTS.request(
                    bridge_id,
                    channel,
                    action,
                    params,
                    timeout=timeout,
                    mark_offline_on_timeout=mark_offline_on_timeout,
                    ignore_cooldown=ignore_cooldown,
                    mode=mode,
                )
                return {
                    "result": result,
                    "mode": mode,
                    "channel": channel,
                    "bridge_id": bridge_id,
                    "base_bridge_id": base_bridge_id,
                    "market_route": market_route,
                    "account_id": account_id,
                    "account_type": account_type,
                    "account_key": resolved_account_key,
                    "fallback": bool(attempts),
                    "fallback_reason": str(last_error or ""),
                    "attempts": attempts + [{
                        "mode": mode,
                        "channel": channel,
                        "ok": True,
                        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                    }],
                }
            except Exception as error:
                last_error = error
                if action.startswith("qmt_inner."):
                    # Includes native orders and stateful subscriptions. Never
                    # replay them on a different transport after a lost response.
                    raise
                attempts.append({
                    "mode": mode,
                    "channel": channel,
                    "ok": False,
                    "error": str(error),
                    "latency_ms": round((time.perf_counter() - started) * 1000, 2),
                })
                if (action == "cfquant.account_subscription_status" and
                        str(error).startswith("unsupported action: cfquant.account_subscription_status")):
                    # Preserve legacy capability negotiation for the SDK.
                    raise
                # The QMT managed-runtime gate rejected the request before
                # dispatch. Preserve its structured, safe-to-retry outcome
                # and do not hide it behind a transport fallback.
                if getattr(error, "dispatched", None) is False:
                    raise
    detail = "; ".join(
        "%s/%s: %s" % (row["mode"], row["channel"], row.get("error") or "")
        for row in attempts
    )
    if getattr(last_error, "dispatched", None) is False:
        raise last_error
    raise CfquantError(
        "%s failed for account %s: %s" % (action, account_id or "--", detail or "no route attempted"),
        details=dict(getattr(last_error, "error_details", {}) or {},
                     action=action, bridge_id=bridge_id, account_id=account_id, attempts=attempts),
    )


def account_cftrader_batch_request(account_id, bridge_id, requested_channel, action, params,
                                  default_channel="trade", timeout=12.0, account_type=None, account_key=None):
    asynchronous = action.endswith("_async")
    cancel_batch = action in CFTRADER_BATCH_CANCEL_ACTIONS
    if cancel_batch:
        items = prepare_batch_cancel_request(params, asynchronous)
        params = dict(params, cancels=items)
        params.pop("orders", None)
        params.pop("order_ids", None)
        list_name = "cancels"
        row_builder = batch_cancel_result_rows
        validator = validate_batch_cancel_response
        operation = "cancel"
    else:
        items = prepare_batch_request(params, asynchronous)
        params = dict(params, orders=items)
        list_name = "orders"
        row_builder = batch_result_rows
        validator = validate_batch_response
        operation = "order"
    _, market_routes = account_market_route_config(
        account_id=account_id, account_type=account_type, bridge_id=bridge_id, account_key=account_key,
    )
    # Preserve input order when independently routed SH/SZ terminals alternate.
    # Each consecutive segment is sent as one batch to its destination QMT.
    segments = []
    for index, item in enumerate(items):
        market = request_params_market(item) if market_routes else None
        if market_routes:
            if cancel_batch and not market:
                raise ValueError("No market for cancels[%s]; include market or stock_code for independent QMT market route" % index)
            route = market_routes.get(market) or {}
            if not route.get("bridge_id") or route.get("enabled", True) is False:
                raise ValueError("No enabled QMT market route for %s[%s]" % (list_name, index))
        if not segments or segments[-1][0] != market:
            segments.append((market, []))
        segments[-1][1].append(index)
    combined = row_builder(items, params.get("seqs") if asynchronous else None)
    routes = []
    deadline = time.monotonic() + timeout
    submit_ms = 0.0
    request_error = None
    for market, indices in segments:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        body = dict(params)
        body[list_name] = [items[index] for index in indices]
        if asynchronous:
            body["seqs"] = [params["seqs"][index] for index in indices]
        try:
            routed = account_request(
                account_id, bridge_id, requested_channel, action, body,
                default_channel=default_channel, timeout=remaining, mark_offline_on_timeout=True,
                account_type=account_type, account_key=account_key, route_market=market,
            )
            response = validator(routed["result"], body, asynchronous)
            submit_ms += float(response.get("qmt_submit_ms") or 0)
            routes.append({key: value for key, value in routed.items() if key != "result"})
            for index, row in zip(indices, response["results"]):
                combined[index] = dict(row, index=index)
        except Exception as error:
            request_error = error
            rows = [combined[index] for index in indices]
            if getattr(error, "dispatched", None) is False:
                batch_rejected(rows, error)
            else:
                batch_unknown(rows, error)
            break
        if response["unknown"] or (params.get("stop_on_error", False) and response["failed"]):
            break
    result = batch_result(params["account"], params["batch_id"], asynchronous, combined, operation=operation)
    result["qmt_submit_ms"] = round(submit_ms, 3)
    if request_error is not None:
        result["request_error"] = str(request_error) or type(request_error).__name__
        details = getattr(request_error, "error_details", None)
        if isinstance(details, dict):
            for key in ("code", "stage", "dispatched", "safe_to_retry", "retry_when", "runtime_instance_id"):
                if key in details:
                    result["error_" + key if key in ("code", "stage") else key] = details[key]
    meta = dict(routes[0]) if routes else {}
    return dict(meta, result=result, groups=routes)


def account_batch_order_request(
    account_id,
    bridge_id,
    requested_channel,
    params=None,
    default_channel="trade",
    timeout=12.0,
    account_type=None,
    account_key=None,
):
    request_params = params if isinstance(params, dict) else {}
    orders = request_params.get("orders") if isinstance(request_params.get("orders"), list) else []
    groups = split_orders_by_market(orders)
    _, market_routes = account_market_route_config(
        account_id=account_id,
        account_type=account_type,
        bridge_id=bridge_id,
        account_key=account_key,
    )
    if len(groups) <= 1 or not market_routes:
        market = next(iter(groups.keys())) if groups else ""
        return account_request(
            account_id,
            bridge_id,
            requested_channel,
            "xttrader.order_stock_batch",
            request_params,
            default_channel=default_channel,
            timeout=timeout,
            mark_offline_on_timeout=True,
            account_type=account_type,
            account_key=account_key,
            route_market=market,
        )

    combined_results = [None] * len(orders)
    group_results = []
    attempts = []
    started = time.perf_counter()
    first_route = None
    for market in MARKET_ROUTE_MARKETS:
        entries = groups.get(market) or []
        if not entries:
            continue
        route = market_routes.get(market) or {}
        if not route.get("bridge_id"):
            raise RuntimeError("market route %s has no bridge_id" % market)
        group_orders = [row for _index, row in entries]
        group_params = dict(request_params)
        group_params["orders"] = group_orders
        route_result = account_request(
            account_id,
            bridge_id,
            requested_channel,
            "xttrader.order_stock_batch",
            group_params,
            default_channel=default_channel,
            timeout=timeout,
            mark_offline_on_timeout=True,
            account_type=account_type,
            account_key=account_key,
            route_market=market,
        )
        if first_route is None:
            first_route = route_result
        raw_result = route_result.get("result")
        raw_results = raw_result.get("results") if isinstance(raw_result, dict) else raw_result if isinstance(raw_result, list) else None
        if isinstance(raw_results, list):
            for local_index, item in enumerate(raw_results):
                if local_index >= len(entries):
                    break
                original_index = entries[local_index][0]
                if isinstance(item, dict):
                    combined = dict(item)
                    combined["index"] = original_index
                    combined.setdefault("market", market)
                    combined.setdefault("bridge_id", route_result.get("bridge_id"))
                    combined_results[original_index] = combined
                else:
                    combined_results[original_index] = {
                        "ok": True,
                        "index": original_index,
                        "market": market,
                        "bridge_id": route_result.get("bridge_id"),
                        "result": item,
                    }
        else:
            for original_index, _row in entries:
                combined_results[original_index] = {
                    "ok": True,
                    "index": original_index,
                    "market": market,
                    "bridge_id": route_result.get("bridge_id"),
                    "result": raw_result,
                }
        meta = dict(route_result)
        meta.pop("result", None)
        group_results.append({
            "market": market,
            "bridge_id": route_result.get("bridge_id"),
            "channel": route_result.get("channel"),
            "mode": route_result.get("mode"),
            "count": len(entries),
            "route": meta,
        })
        attempts.extend(route_result.get("attempts") or [])

    route = dict(first_route or {})
    route.update({
        "result": {
            "ok": all(item is not None and (not isinstance(item, dict) or item.get("ok", True)) for item in combined_results),
            "market_routing": True,
            "results": combined_results,
            "groups": group_results,
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        },
        "market_route": {
            "enabled": True,
            "matched": True,
            "mixed": True,
            "groups": group_results,
        },
        "attempts": attempts,
    })
    return route


def data_provider_candidates():
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    preferred = WEB_CONFIG.data_provider_account_key() if WEB_CONFIG is not None else ""
    default_account_key = configured_default_account_key()
    result = []
    if preferred and preferred in configs and account_config_is_enabled(configs[preferred]):
        result.append(configs[preferred])
    if default_account_key in configs and account_config_is_enabled(configs[default_account_key]):
        if default_account_key not in [row.get("account_key") for row in result]:
            result.append(configs[default_account_key])
    for account_key, config in configs.items():
        if not isinstance(config, dict):
            continue
        if account_config_is_enabled(config) and account_key not in [row.get("account_key") for row in result]:
            result.append(config)
    if not result and not configs:
        default_account_id = configured_default_account_id()
        if default_account_id:
            result.append({
                "account_key": account_key_for(default_account_id, configured_default_account_type(), DEFAULT_BRIDGE_ID),
                "account_id": default_account_id,
                "account_type": configured_default_account_type(),
                "bridge_id": DEFAULT_BRIDGE_ID,
            })
    return result


def active_data_provider_info():
    candidates = data_provider_candidates()
    selected = candidates[0] if candidates else {}
    provider_key = WEB_CONFIG.data_provider_account_key() if WEB_CONFIG is not None else ""
    selected_key = str(selected.get("account_key") or "").strip()
    configured = bool(provider_key and selected_key == provider_key)
    return {
        "account_key": selected_key,
        "account_id": str(selected.get("account_id") or "").strip(),
        "account_type": normalize_account_type(selected.get("account_type") or "STOCK"),
        "display_name": str(selected.get("display_name") or selected.get("account_name") or "").strip(),
        "bridge_id": normalize_bridge_id(selected.get("bridge_id") or DEFAULT_BRIDGE_ID),
        "mode": normalize_transport_mode(selected.get("mode") or "ctypes"),
        "source": "configured_data_provider" if configured else ("fallback_data_provider" if selected else "none"),
        "configured_account_key": str(provider_key or "").strip(),
    }


def internal_runtime_route_info():
    """Expose the active quote route and its binding identity."""
    provider = active_data_provider_info()
    bridge_id = provider["bridge_id"]
    mode = provider["mode"]
    try:
        status = STATUS_MONITOR.latest(bridge_id, mode=mode)
    except Exception:
        status = {}
    normal_status = status.get("normal") if isinstance(status.get("normal"), dict) else {}
    return {
        "available": bool(provider["account_key"]),
        "source": provider["source"],
        "account_key": provider["account_key"],
        "account_id": provider["account_id"],
        "account_type": provider["account_type"],
        "display_name": provider["display_name"],
        "configured_account_key": provider["configured_account_key"],
        "bridge_id": bridge_id,
        "mode": mode,
        "transport": transport_client_mode(mode),
        "channel": str(normal_status.get("channel") or ""),
        "online": bool(normal_status.get("online")),
        "checked_at": status.get("checked_at"),
    }


def data_account_route_candidates(account_id, account_type, account_key, bridge_id=None, params=None):
    account_id = str(account_id or "").strip()
    account_type = normalize_account_type(account_type or "STOCK")
    account_key = str(account_key or "").strip()
    target_bridge_id = resolve_bridge_id(
        account_id=account_id,
        bridge_id=bridge_id,
        account_type=account_type,
        account_key=account_key,
    )
    if WEB_CONFIG is not None:
        requested_config = WEB_CONFIG.account_config(
            account_id=account_id,
            account_type=account_type,
            bridge_id=target_bridge_id,
            account_key=account_key,
        )
        if requested_config and not account_config_is_enabled(requested_config):
            return []
    if not account_key and WEB_CONFIG is not None:
        direct_config = WEB_CONFIG.account_config(
            account_id=account_id,
            account_type=account_type,
            bridge_id=target_bridge_id,
        ) or {}
        account_key = str(direct_config.get("account_key") or "").strip()
        if not account_key:
            for row in WEB_CONFIG.account_configs().values():
                if not isinstance(row, dict):
                    continue
                if not account_config_is_enabled(row):
                    continue
                if str(row.get("account_id") or "").strip() != account_id:
                    continue
                if normalize_account_type(row.get("account_type") or "STOCK") != account_type:
                    continue
                if account_config_has_market_bridge(
                    row,
                    target_bridge_id,
                    account_id=account_id,
                    account_type=account_type,
                    parent_bridge_id=row.get("bridge_id") or DEFAULT_BRIDGE_ID,
                ):
                    account_key = str(row.get("account_key") or "").strip()
                    break
    config, entries = account_market_route_entries(
        account_id=account_id,
        account_type=account_type,
        bridge_id=target_bridge_id,
        account_key=account_key,
    )
    account_key = account_key or (config or {}).get("account_key") or account_key_for(account_id, account_type, target_bridge_id)
    requested_markets = data_request_markets(params)
    candidates = []
    seen = set()

    def add(candidate_bridge_id, market="", market_routing=False):
        candidate_bridge_id = normalize_bridge_id(candidate_bridge_id or "")
        if not candidate_bridge_id or candidate_bridge_id in seen:
            return
        seen.add(candidate_bridge_id)
        candidates.append({
            "bridge_id": candidate_bridge_id,
            "market": normalize_market_code(market),
            "market_routing": bool(market_routing),
            "base_bridge_id": normalize_bridge_id((config or {}).get("bridge_id") or target_bridge_id),
            "account_key": account_key,
        })

    if entries:
        by_market = {entry.get("market"): entry for entry in entries}
        for market in requested_markets:
            entry = by_market.get(market)
            if entry:
                add(entry.get("bridge_id"), market=market, market_routing=True)
        for entry in entries:
            add(entry.get("bridge_id"), market=entry.get("market"), market_routing=True)
        add((config or {}).get("bridge_id") or target_bridge_id, market="", market_routing=False)
    else:
        add(target_bridge_id, market="", market_routing=False)
    return candidates


def trading_dates_count(value):
    # HTTP form fields may be strings; keep numeric values intact so the
    # calendar validates booleans and fractional counts instead of truncating.
    return int(value) if isinstance(value, str) else value


def local_trading_dates_request(action, params, bridge_id=None):
    if action != "xtdata.get_trading_dates" or "market" not in (params or {}):
        return None
    from cfquant.trading_calendar import get_trading_dates as calendar_dates

    return {
        "result": calendar_dates(
            params["market"], params.get("start_time", ""),
            params.get("end_time", ""), trading_dates_count(params.get("count", -1)),
        ),
        "source": "pandas_market_calendars",
        "mode": "local",
        "channel": "local",
        "bridge_id": normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID),
        "fallback": False,
        "fallback_reason": "",
        "attempts": [],
    }


def routed_xtdata_account_request(
    account_id,
    bridge_id,
    requested_channel,
    action,
    params=None,
    default_channel="normal",
    timeout=12.0,
    mark_offline_on_timeout=True,
    ignore_cooldown=False,
    account_type=None,
    account_key=None,
):
    account_id = str(account_id or "").strip()
    account_type = normalize_account_type(account_type or "STOCK")
    account_key = str(account_key or "").strip()
    local = local_trading_dates_request(action, params, bridge_id)
    if local is not None:
        local.update(account_id=account_id, account_type=account_type, account_key=account_key)
        return local
    attempts = []
    last_error = None
    candidates = data_account_route_candidates(
        account_id,
        account_type,
        account_key,
        bridge_id=bridge_id,
        params=params,
    )
    for candidate in candidates:
        candidate_bridge_id = candidate.get("bridge_id")
        candidate_account_key = str(candidate.get("account_key") or account_key or "").strip()
        started = time.perf_counter()
        try:
            route = account_request(
                account_id,
                candidate_bridge_id,
                requested_channel,
                action,
                params,
                default_channel=default_channel,
                timeout=timeout,
                mark_offline_on_timeout=mark_offline_on_timeout,
                ignore_cooldown=ignore_cooldown,
                account_type=account_type,
                account_key=candidate_account_key,
                route_market=candidate.get("market") or None,
            )
            if attempts:
                route["fallback"] = True
                route["fallback_reason"] = str(last_error or "")
                route["attempts"] = attempts + list(route.get("attempts") or [])
            route["data_route"] = candidate
            route["data_route_market"] = candidate.get("market") or ""
            route["data_route_market_routing"] = bool(candidate.get("market_routing"))
            return route
        except Exception as error:
            last_error = error
            attempts.append({
                "bridge_id": candidate_bridge_id,
                "market": candidate.get("market") or "",
                "market_routing": bool(candidate.get("market_routing")),
                "ok": False,
                "error": str(error),
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            })
    detail = "; ".join(
        "%s%s: %s" % (
            row.get("bridge_id") or "-",
            ("/%s" % row.get("market")) if row.get("market") else "",
            row.get("error") or "",
        )
        for row in attempts
    )
    raise RuntimeError(
        "%s failed for account %s: %s" % (action, account_id or "--", detail or str(last_error or "no route attempted"))
    )


def data_provider_request(
    action,
    params,
    requested_channel=None,
    default_channel="normal",
    timeout=12.0,
    bridge_id=None,
):
    local = local_trading_dates_request(action, params, bridge_id)
    if local is not None:
        return local
    attempts = []
    last_error = None
    for account in data_provider_candidates():
        account_id = str(account.get("account_id") or "").strip()
        account_type = normalize_account_type(account.get("account_type") or "STOCK")
        account_key = str(account.get("account_key") or "").strip()
        target_bridge_id = bridge_id or account.get("bridge_id")
        try:
            route = routed_xtdata_account_request(
                account_id,
                target_bridge_id,
                requested_channel,
                action,
                params,
                default_channel=default_channel,
                timeout=timeout,
                mark_offline_on_timeout=True,
                ignore_cooldown=True,
                account_type=account_type,
                account_key=account_key,
            )
            route["data_provider"] = account_id
            route["data_provider_account_type"] = account_type
            route["data_provider_account_key"] = route.get("account_key") or account_key
            route["provider_fallback"] = bool(attempts)
            route["provider_attempts"] = attempts + [{
                "account_id": account_id,
                "account_type": account_type,
                "account_key": route.get("account_key") or account_key,
                "bridge_id": route.get("bridge_id"),
                "market": route.get("data_route_market") or "",
                "market_routing": bool(route.get("data_route_market_routing")),
                "ok": True,
                "mode": route["mode"],
                "channel": route["channel"],
            }]
            return route
        except Exception as error:
            last_error = error
            attempts.append({
                "account_id": account_id,
                "account_type": account_type,
                "account_key": account_key,
                "bridge_id": normalize_bridge_id(target_bridge_id or DEFAULT_BRIDGE_ID),
                "ok": False,
                "error": str(error),
            })
    detail = "; ".join(
        "%s/%s/%s: %s" % (
            row["account_id"],
            row.get("account_type") or "STOCK",
            row.get("bridge_id") or "-",
            row.get("error") or "",
        )
        for row in attempts
    )
    raise RuntimeError(
        "%s failed for all data providers: %s" % (action, detail or str(last_error or "no provider"))
    )


def account_route_status(account_id, bridge_id=None, account_type=None, account_key=None):
    account_id = str(account_id or "").strip() or configured_default_account_id()
    account_type = normalize_account_type(account_type or configured_default_account_type())
    bridge_id = resolve_bridge_id(account_id=account_id, bridge_id=bridge_id, account_type=account_type, account_key=account_key)
    config = WEB_CONFIG.account_config(account_id=account_id, account_type=account_type, bridge_id=bridge_id, account_key=account_key) if WEB_CONFIG else {}
    account_key = account_key or (config or {}).get("account_key") or account_key_for(account_id, account_type, bridge_id)
    if config and not account_config_is_enabled(config):
        preferred_mode = normalize_transport_mode((config or {}).get("mode") or (WEB_CONFIG.transport_mode() if WEB_CONFIG else "ctypes"))
        return {
            "account_id": account_id,
            "account_type": account_type,
            "account_type_label": account_type_label(account_type),
            "account_key": account_key,
            "bridge_id": bridge_id,
            "enabled": False,
            "disabled": True,
            "preferred_mode": preferred_mode,
            "effective_mode": preferred_mode,
            "fallback": False,
            "qmt_dir": (config or {}).get("qmt_dir", ""),
            "data_provider": False,
            "ready": False,
            "native_ready": False,
            "status": {},
            "market_routing_enabled": False,
            "market_routing_ready": False,
            "market_routes": {},
            "modes": {},
        }
    preferred_mode = resolve_account_mode(account_id, account_type=account_type, bridge_id=bridge_id, account_key=account_key)
    ctypes_status = STATUS_MONITOR.latest(bridge_id=bridge_id, mode="ctypes")
    if preferred_mode == "socket":
        advanced = cached_advanced_mode_readiness(bridge_id)
    else:
        advanced = {
            "bridge_id": bridge_id,
            "bridge_name": bridge_config(bridge_id)["name"],
            "ready": False,
            "missing": [],
            "skipped": True,
            "reason": "当前账号为通用/极致模式，QMT 请求通过命名管道；SDK 通过 A 内置 TCP 接入",
            "status": {},
        }
    advanced_status = advanced.get("status") or {}
    ctypes_ready = bool(
        (ctypes_status.get("normal") or {}).get("online")
        and (ctypes_status.get("trade") or {}).get("online")
    )
    advanced_ready = bool(advanced.get("ready"))
    effective_mode = preferred_mode
    fallback = False
    if preferred_mode == "socket" and not advanced_ready and ctypes_ready:
        effective_mode = "ctypes"
        fallback = True
    selected = advanced_status if effective_mode == "socket" else ctypes_status
    market_config, market_routes = account_market_route_config(
        account_id=account_id,
        account_type=account_type,
        bridge_id=bridge_id,
        account_key=account_key,
    )
    market_route_statuses = {}
    for market, route in market_routes.items():
        if route.get("enabled", True) is False:
            continue
        child_bridge_id = normalize_bridge_id(route.get("bridge_id") or "")
        if not child_bridge_id:
            continue
        try:
            child_ctypes_status = STATUS_MONITOR.latest(bridge_id=child_bridge_id, mode="ctypes")
        except Exception as e:
            market_route_statuses[market] = {
                "market": market,
                "bridge_id": child_bridge_id,
                "base_bridge_id": bridge_id,
                "qmt_dir": normalize_optional_path(route.get("qmt_dir")),
                "preferred_mode": preferred_mode,
                "effective_mode": preferred_mode,
                "fallback": False,
                "ready": False,
                "status": {},
                "error": str(e),
                "modes": {},
            }
            continue
        child_ctypes_ready = bool((child_ctypes_status.get("trade") or {}).get("online"))
        if preferred_mode == "socket":
            try:
                child_advanced = cached_advanced_mode_readiness(child_bridge_id)
                child_advanced_status = child_advanced.get("status") or {}
                child_advanced_ready = bool((child_advanced_status.get("trade") or {}).get("online"))
            except Exception as e:
                child_advanced = {"ready": False, "status": {}, "skipped": True, "reason": str(e)}
                child_advanced_status = {}
                child_advanced_ready = False
        else:
            child_advanced = {"ready": False, "status": {}, "skipped": True, "reason": ""}
            child_advanced_status = {}
            child_advanced_ready = False
        child_effective_mode = preferred_mode
        child_fallback = False
        if preferred_mode == "socket" and not child_advanced_ready and child_ctypes_ready:
            child_effective_mode = "ctypes"
            child_fallback = True
        child_selected = child_advanced_status if child_effective_mode == "socket" else child_ctypes_status
        market_route_statuses[market] = {
            "market": market,
            "bridge_id": child_bridge_id,
            "base_bridge_id": bridge_id,
            "qmt_dir": normalize_optional_path(route.get("qmt_dir")),
            "preferred_mode": preferred_mode,
            "effective_mode": child_effective_mode,
            "fallback": child_fallback,
            "ready": child_advanced_ready if child_effective_mode == "socket" else child_ctypes_ready,
            "status": child_selected,
            "modes": {
                "ctypes": {"ready": child_ctypes_ready, "status": child_ctypes_status},
                "socket": {
                    "ready": child_advanced_ready,
                    "status": child_advanced_status,
                    "skipped": bool(child_advanced.get("skipped")),
                    "reason": child_advanced.get("reason") or "",
                },
            },
        }
    market_routing_ready = bool(market_route_statuses) and all(
        row.get("ready") for row in market_route_statuses.values()
    )
    native_ready = advanced_ready if effective_mode == "socket" else ctypes_ready
    account_ready = native_ready or market_routing_ready
    return {
        "account_id": account_id,
        "account_type": account_type,
        "account_type_label": account_type_label(account_type),
        "account_key": account_key,
        "bridge_id": bridge_id,
        "enabled": True,
        "disabled": False,
        "preferred_mode": preferred_mode,
        "effective_mode": effective_mode,
        "fallback": fallback,
        "qmt_dir": (config or {}).get("qmt_dir", ""),
        "data_provider": account_key == (WEB_CONFIG.data_provider_account_key() if WEB_CONFIG else ""),
        "ready": account_ready,
        "native_ready": native_ready,
        "status": selected,
        "market_routing_enabled": parse_config_bool((market_config or {}).get("market_routing_enabled"), False),
        "market_routing_ready": market_routing_ready,
        "market_routes": market_route_statuses,
        "modes": {
            "ctypes": {"ready": ctypes_ready, "status": ctypes_status},
            "socket": {
                "ready": advanced_ready,
                "status": advanced_status,
                "skipped": bool(advanced.get("skipped")),
                "reason": advanced.get("reason") or "",
            },
        },
    }


def binding_status_snapshot():
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    configured_rows = {_qmt_auto_login_session_key(row): row for row in configs.values() if isinstance(row, dict)}
    pairs = WEB_CONFIG.account_pairs() if WEB_CONFIG is not None else {}
    entries = []
    known_keys = set()

    def append_entry(account_key, account_id, account_type, bridge_id, enabled=True):
        account_key = str(account_key or "").strip()
        account_id = str(account_id or "").strip()
        account_type = normalize_account_type(account_type or "STOCK")
        bridge_id = str(bridge_id or "").strip()
        if not account_id:
            return
        if not account_key:
            account_key = account_key_for(account_id, account_type, bridge_id or DEFAULT_BRIDGE_ID)
        if account_key in known_keys:
            return
        known_keys.add(account_key)
        entries.append({
            "account_key": account_key,
            "account_id": account_id,
            "account_type": account_type,
            "bridge_id": bridge_id,
            "enabled": parse_config_bool(enabled, True),
        })

    for raw_key, config in configs.items():
        config = config if isinstance(config, dict) else {}
        account_id = str(config.get("account_id") or raw_key or "").strip()
        account_type = normalize_account_type(config.get("account_type") or "STOCK")
        bridge_id = str(config.get("bridge_id") or DEFAULT_BRIDGE_ID).strip()
        append_entry(config.get("account_key") or raw_key, account_id, account_type, bridge_id, account_config_is_enabled(config))

    for raw_key, pair in pairs.items():
        if isinstance(pair, dict):
            account_id = str(pair.get("account_id") or raw_key or "").strip()
            account_type = normalize_account_type(pair.get("account_type") or "STOCK")
            bridge_id = str(pair.get("bridge_id") or "").strip()
            account_key = pair.get("account_key") or raw_key
        else:
            account_id = str(raw_key or "").strip()
            account_type = "STOCK"
            bridge_id = str(pair or "").strip()
            account_key = account_key_for(account_id, account_type, bridge_id or DEFAULT_BRIDGE_ID)
        append_entry(account_key, account_id, account_type, bridge_id, account_config_is_enabled(pair) if isinstance(pair, dict) else True)

    rows = []
    for entry in entries:
        try:
            status = account_route_status(
                entry["account_id"],
                bridge_id=entry["bridge_id"] or None,
                account_type=entry["account_type"],
                account_key=entry["account_key"],
            )
            rows.append(dict(entry, status=status))
        except Exception as error:
            rows.append(dict(entry, error=str(error)))
        rows[-1]["qmt_strategy_deploy"] = QMT_STRATEGY_RECOVERY.decorate(
            entry["account_key"], QMT_STRATEGIES.status(entry["account_key"]))
        rows[-1]["qmt_auto_login"] = _qmt_auto_login_binding_status(configured_rows.get(entry["account_key"], entry))
    now = time.time()
    provider = active_data_provider_info()
    return {
        "bindings": rows,
        "active_data_provider_account_key": provider["account_key"],
        "active_data_provider_account_id": provider["account_id"],
        "active_data_provider_account_type": provider["account_type"],
        "active_data_provider_source": provider["source"],
        "cached": True,
        "checked_at": now,
        "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
    }


class PipeHubManager(object):
    def __init__(self):
        self._lock = threading.RLock()
        self._process = None
        self._status = None
        self._last_error = ""
        self._status_cache = None
        self._status_cache_at = 0.0

    def _python_exe(self):
        return runtime_python_executable()

    def _entry_path(self):
        entry = os.path.abspath(PIPE_HUB_ENTRY)
        return entry if os.path.isfile(entry) else ""

    def _command(self):
        entry = self._entry_path()
        if entry:
            return [self._python_exe(), entry]
        return [self._python_exe(), "-m", PIPE_HUB_MODULE]

    def _command_matches(self, command_line):
        command_line = str(command_line or "").lower()
        if os.environ.get("CFQUANT_CENTER_PARENT_PID") and any(name in command_line for name in (
                "cfquant.center_runtime", "center_restart.py", "cfquant_web_server.py", "cfquant serve", "cfquant.exe")):
            return True
        entry = self._entry_path()
        if entry and os.path.basename(entry).lower() in command_line:
            return True
        return PIPE_HUB_MODULE.lower() in command_line

    def status(self, force=False):
        with self._lock:
            now_monotonic = time.monotonic()
            if (
                not force
                and self._status_cache is not None
                and now_monotonic - self._status_cache_at < PIPE_HUB_STATUS_CACHE_SECONDS
            ):
                return dict(self._status_cache)

            data = self._read_status_file()
            if data:
                self._status = data
            running = False
            process_pid = None
            if self._process is not None and getattr(self._process, "poll", lambda: 1)() is None:
                process_pid = self._process.pid
                running = True
            if not running:
                try:
                    status_pid = int((self._status or {}).get("pid") or 0)
                except Exception:
                    status_pid = 0
                if status_pid:
                    status_details = process_details_by_pid([status_pid])
                    status_command = (status_details.get(status_pid) or {}).get("command_line") or ""
                    owned_parent = (status_pid == int(os.environ.get("CFQUANT_CENTER_PARENT_PID") or 0)
                                    and status_pid == os.getppid())
                    if status_command and (owned_parent or self._command_matches(status_command)):
                        process_pid = status_pid
                        running = True
            if not running:
                entry_name = os.path.basename(self._entry_path() or PIPE_HUB_MODULE).lower()
                module_name = PIPE_HUB_MODULE.lower()
                rows = run_powershell_json(
                    "$name='%s'; $module='%s'; "
                    "$rows=@(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | "
                    "Where-Object { $_.Name -like 'python*.exe' -and $_.CommandLine -and ($_.CommandLine.ToLower().Contains($name) -or $_.CommandLine.ToLower().Contains($module)) } | "
                    "ForEach-Object { [pscustomobject]@{ pid=$_.ProcessId; command_line=$_.CommandLine } }); "
                    "if ($null -eq $rows) { '[]' } else { @($rows) | ConvertTo-Json -Compress }"
                    % (entry_name.replace("'", "''"), module_name.replace("'", "''")),
                    timeout=5.0,
                )
                for row in rows:
                    try:
                        candidate_pid = int(row.get("pid") or 0)
                    except Exception:
                        candidate_pid = 0
                    if candidate_pid:
                        process_pid = candidate_pid
                        running = True
                        break
            result = {
                "running": running,
                "pipe_name": (self._status or {}).get("pipe_name") or normalize_pipe_name(os.environ.get("CFQUANT_PIPE_NAME") or DEFAULT_PIPE_NAME),
                "status_file": PIPE_HUB_STATUS_FILE,
                "process_pid": process_pid,
                "last_error": self._last_error,
                "status": self._status or {},
                "entry": self._entry_path() or PIPE_HUB_MODULE,
                "checked_at": time.time(),
            }
            self._status_cache = result
            self._status_cache_at = now_monotonic
            return dict(result)

    def start(self):
        with self._lock:
            if self._process is not None and getattr(self._process, "poll", lambda: 1)() is None:
                return self.status(force=True)
            current = self.status(force=True)
            if current.get("running"):
                return current
            command = self._command()
            creationflags = 0
            if os.name == "nt":
                creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
                creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)
            popen_kwargs = {"creationflags": creationflags, "close_fds": False if os.name == "nt" else True}
            if os.name == "nt":
                hidden_kwargs = _hidden_subprocess_kwargs()
                popen_kwargs.update(hidden_kwargs)
                popen_kwargs["creationflags"] = creationflags | int(hidden_kwargs.get("creationflags") or 0)
            env = os.environ.copy()
            env.setdefault("PYTHONDONTWRITEBYTECODE", "1")
            env.setdefault("CFQUANT_LOG_DIR", LOG_DIR)
            env.setdefault("CFQUANT_LOG_RETENTION_DAYS", str(LOG_RETENTION_DAYS))
            env.setdefault("CFQUANT_PIPE_HUB_STATUS_FILE", PIPE_HUB_STATUS_FILE)
            env.setdefault("CFQUANT_RUNTIME_DIR", RUNTIME_DIR)
            env.setdefault("CFQUANT_WEB_CONFIG_FILE", WEB_CONFIG_FILE)
            stdout = open(PIPE_HUB_STDOUT_LOG, "a", encoding="utf-8", buffering=1)
            stderr = open(PIPE_HUB_STDERR_LOG, "a", encoding="utf-8", buffering=1)
            try:
                self._process = subprocess.Popen(
                    command,
                    cwd=STATE_DIR if os.path.isdir(STATE_DIR) else BASE_DIR,
                    stdin=subprocess.DEVNULL,
                    stdout=stdout,
                    stderr=stderr,
                    env=env,
                    **popen_kwargs
                )
            finally:
                try:
                    stdout.close()
                    stderr.close()
                except Exception:
                    pass
            time.sleep(0.8)
            return self.status(force=True)

    def stop(self):
        if os.environ.get("CFQUANT_CENTER_PARENT_PID"):
            return {"stopped": False, "deferred": True, "reason": "管道由 A 管理，将随中心服务一起停止或重启"}
        with self._lock:
            process = self._process
            self._process = None
        pid = int(self.status().get("process_pid") or 0)
        if process is not None and getattr(process, "poll", lambda: 1)() is None:
            try:
                process.terminate()
            except Exception:
                pass
            try:
                process.wait(timeout=5)
            except Exception:
                try:
                    process.kill()
                except Exception:
                    pass
        elif pid > 0:
            try:
                completed = subprocess.run(
                    ["taskkill", "/PID", str(pid), "/T", "/F"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=6.0,
                    **_hidden_subprocess_kwargs()
                )
                if completed.returncode != 0:
                    self._last_error = (completed.stderr or completed.stdout or "").strip()
            except Exception as e:
                self._last_error = str(e)
        return self.status(force=True)

    def _read_status_file(self):
        if not os.path.isfile(PIPE_HUB_STATUS_FILE):
            return {}
        try:
            with open(PIPE_HUB_STATUS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception as e:
            self._last_error = str(e)
            return {}


PIPE_HUB = PipeHubManager()


CLIENTS = GlobalTxClient()


def _external_account_id(params):
    params = params or {}
    account = params.get("account") if isinstance(params.get("account"), dict) else {}
    return str(
        account.get("account_id")
        or account.get("m_strAccountID")
        or params.get("account_id")
        or params.get("m_strAccountID")
        or ""
    ).strip()


def _external_account_type(params):
    params = params or {}
    account = params.get("account") if isinstance(params.get("account"), dict) else {}
    return normalize_account_type(account.get("account_type") or params.get("account_type") or "STOCK")


def _external_account_key(params):
    params = params or {}
    account = params.get("account") if isinstance(params.get("account"), dict) else {}
    return str(account.get("account_key") or params.get("account_key") or "").strip()


def _external_default_channel(action):
    action = str(action or "")
    mode = default_runtime_client_mode()
    forced = forced_channel_for_action(action, mode=mode)
    if forced:
        return forced
    if xtdata_prefers_tcp_trade_channel(action, mode=mode):
        return "trade"
    if action in {
        "xttrader.order_stock",
        "xttrader.order_stock_async",
        "xttrader.order_stock_batch",
        "xttrader.cancel_order_stock",
        "xttrader.cancel_order_stock_async",
        "xttrader.cancel_order_stock_sysid",
        "xttrader.cancel_order_stock_sysid_async",
    }:
        return "trade"
    if action.startswith("xtdata."):
        return "normal"
    if action.startswith("xttrader."):
        return "trade"
    return "trade"


def build_tcp_registry():
    core_info = current_core_version_info()
    configs = enabled_account_configs() if WEB_CONFIG is not None else {}
    accounts = {}
    for account_key, row in configs.items():
        if not isinstance(row, dict):
            continue
        account_id = str(row.get("account_id") or "").strip()
        account_type = normalize_account_type(row.get("account_type") or "STOCK")
        key = str(row.get("account_key") or account_key or account_key_for(account_id, account_type, row.get("bridge_id"))).strip()
        accounts[key] = {
            "account_key": key,
            "account_id": account_id,
            "account_type": account_type,
            "account_type_label": account_type_label(account_type),
            "bridge_id": normalize_bridge_id(row.get("bridge_id") or DEFAULT_BRIDGE_ID),
            "mode": normalize_transport_mode(row.get("mode") or "ctypes"),
            "enabled": True,
            "data_provider": bool(row.get("data_provider")),
        }
    now = time.time()
    return {
        "schema": "cfquant.tcp.registry",
        "version": core_info["version"],
        "core_version": core_info["version"],
        "core_version_info": core_info,
        "web_version": WEB_VERSION,
        "frontend_version": WEB_VERSION,
        "updated_at": now,
        "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
        "discovery_key": TCP_DISCOVERY_KEY,
        "web_request_channel": APPLICATION_REQUEST_CHANNEL,
        "transport_mode": WEB_CONFIG.transport_mode() if WEB_CONFIG is not None else "ctypes",
        "default_account_id": configured_default_account_id(),
        "default_account_type": configured_default_account_type(),
        "default_account_key": configured_default_account_key(),
        "data_provider_account_id": WEB_CONFIG.data_provider_account_id() if WEB_CONFIG is not None else "",
        "data_provider_account_type": WEB_CONFIG.setup_info().get("data_provider_account_type") if WEB_CONFIG is not None else "STOCK",
        "data_provider_account_key": WEB_CONFIG.data_provider_account_key() if WEB_CONFIG is not None else "",
        "accounts": accounts,
        "bridges": current_bridges(),
        "web_route": {
            "enabled": True,
            "request_channel": APPLICATION_REQUEST_CHANNEL,
            "transport": "center",
            "description": "外部 cfquant 通过 TCP 连接中心 A，由 A 进行账号路由。",
        },
        "direct_fallback_transport": "ctypes",
        "features": {
            "account_routing": True,
            "mode_auto_detect": True,
            "advanced_fallback_to_ctypes": True,
            "quote_event_forward": True,
            "trader_event_forward": True,
        },
    }


class _WebSubscriptionAdapter(object):
    """Route durable subscription control to the selected normal QMT bridge."""
    def prepare(self, spec):
        params = dict(spec.get("params") or {})
        account = params.get("account") if isinstance(params.get("account"), dict) else {}
        account_id = str(params.get("account_id") or account.get("account_id") or configured_default_account_id() or "")
        account_type = params.get("account_type") or account.get("account_type") or "STOCK"
        # An account or account_key is enough to resolve the owning QMT. Keep
        # bridge_id empty unless the caller explicitly selected one; filling in
        # DEFAULT_BRIDGE_ID here would turn an account route into a forced
        # internal-channel route during managed subscription recovery.
        bridge_id = params.get("bridge_id") or account.get("bridge_id") or ""
        route = dict(account_id=account_id, account_type=account_type, account_key=params.get("account_key") or account.get("account_key") or "", bridge_id=bridge_id)
        result = dict(spec)
        result["route"] = route
        return result

    def control(self, spec, **params):
        route = spec.get("route") or self.prepare(spec)["route"]
        payload = dict(params)
        if "spec_payload" in payload:
            payload["spec"] = payload.pop("spec_payload")
        payload.update(route)
        return account_request(route["account_id"], route["bridge_id"], "normal",
                               "cfquant.managed_subscription", payload,
                               default_channel="normal", timeout=12.0,
                               mark_offline_on_timeout=False,
                               account_type=route["account_type"], account_key=route["account_key"])["result"]

    def emit(self, client, event, payload, subscription_id):
        # Application route owns the external response channel; it will reject stale
        # client IDs after a connection generation changes.
        APPLICATION_ROUTE._push_event(client, event, payload, subscription_id)


_SUBSCRIPTION_MANAGER = None
_SUBSCRIPTION_MANAGER_LOCK = threading.Lock()


def _subscription_manager():
    global _SUBSCRIPTION_MANAGER
    with _SUBSCRIPTION_MANAGER_LOCK:
        if _SUBSCRIPTION_MANAGER is None:
            path = os.path.join(RUNTIME_DB_DIR, "subscriptions.sqlite3")
            store = SubscriptionStore(path)
            _SUBSCRIPTION_MANAGER = SubscriptionManager(store, _WebSubscriptionAdapter())
        return _SUBSCRIPTION_MANAGER


def send_user_notification(body):
    if not isinstance(body, dict):
        raise ValueError("推送参数必须是对象")
    message, title = body.get("message"), body.get("title", "")
    timeout = validate_message(message, title, body.get("timeout", 8))
    explicit = any(body.get(key) is not None for key in ("webhook_url", "provider", "secret"))
    if explicit:
        if not body.get("webhook_url") or not body.get("provider"):
            raise ValueError("调用时覆盖推送配置必须同时提供 webhook_url 和 provider")
        target = normalize_webhook(dict(enabled=True, provider=body["provider"],
            url=body["webhook_url"], secret=body.get("secret")))
        account_key = None
    else:
        if WEB_CONFIG is None:
            raise ValueError("账号绑定配置尚未初始化")
        target, account_key = WEB_CONFIG.account_webhook(account_id=body.get("account_id"),
            account_type=body.get("account_type"), bridge_id=body.get("bridge_id"), account_key=body.get("account_key"))
    result = send_webhook(target, message, title=title, timeout=timeout)
    result["source"] = "explicit" if explicit else "account"
    if account_key:
        result["account_key"] = account_key
    return result


def route_application_request(msg):
    action = str(msg.get("action") or "")
    params = msg.get("params") or {}
    if not isinstance(params, dict):
        params = {}
    if action == "cfquant.notify.send":
        return send_user_notification(params), {"route": "notification"}
    if action == "cfquant.subscriptions":
        manager = _subscription_manager()
        return manager.handle(params, msg.get("client_id") or msg.get("reply_channel")), {"route": "subscription_manager"}
    if action in ALGO_ACTIONS:
        return algorithm_request(action, params), {"route": "algorithm_service"}
    if action in ("cfquant.registry", "cfquant.discovery", "cfquant.runtime"):
        return build_tcp_registry(), {"route": "registry"}
    if action == "cfquant.ping":
        return {
            "pong": True,
            "via": "center",
            "ts": time.time(),
            "web_request_channel": APPLICATION_REQUEST_CHANNEL,
            "version": current_core_version(),
        }, {"route": "center"}
    if action == "cfquant.status":
        account_id = _external_account_id(params)
        account_type = _external_account_type(params)
        account_key = _external_account_key(params)
        if account_id:
            return account_route_status(account_id, bridge_id=params.get("bridge_id"), account_type=account_type, account_key=account_key), {"route": "account_status"}
        return build_tcp_registry(), {"route": "registry"}

    default_channel = normalize_channel(params.get("default_channel") or _external_default_channel(action), "normal")
    requested_channel = params.get("channel") or params.get("request_channel")
    account_id = _external_account_id(params)
    account_type = _external_account_type(params)
    account_key = _external_account_key(params)
    timeout = float(params.get("timeout") or msg.get("timeout") or 12.0)
    if action.startswith("qmt_inner."):
        # Bind event forwarding to the actual external requester, never a
        # caller-supplied destination. Native APIs always use the normal strategy.
        params = dict(params, _inner_client_id=msg.get("client_id") or msg.get("reply_channel"))
        # An omitted account means "use the current quote source". Resolve the
        # provider before account_request so native QMT calls follow the same
        # source selection as the shared行情/data services. An explicit
        # account, account_key or bridge remains an intentional route override.
        if not account_id and not account_key and not params.get("bridge_id"):
            provider = next(iter(data_provider_candidates()), None)
            if provider:
                account_id = str(provider.get("account_id") or "").strip()
                account_type = normalize_account_type(provider.get("account_type") or "STOCK")
                account_key = str(provider.get("account_key") or "").strip()
                params.update(account_id=account_id, account_type=account_type, account_key=account_key)
        route = account_request(account_id, params.get("bridge_id"), "normal", action, params,
                                default_channel="normal", timeout=timeout,
                                account_type=account_type, account_key=account_key)
        meta = dict(route)
        meta.pop("result", None)
        meta["route"] = "qmt_inner"
        return route["result"], meta
    if action.startswith("xttrader.") or action in CFTRADER_BATCH_ACTIONS or action == "cfquant.account_subscription_status":
        account_id = account_id or configured_default_account_id()
        if action in CFTRADER_BATCH_ACTIONS:
            route = account_cftrader_batch_request(
                account_id, params.get("bridge_id"), requested_channel, action, params,
                default_channel=default_channel, timeout=timeout, account_type=account_type, account_key=account_key,
            )
        elif action == "xttrader.order_stock_batch":
            route = account_batch_order_request(
                account_id,
                params.get("bridge_id"),
                requested_channel,
                params,
                default_channel=default_channel,
                timeout=timeout,
                account_type=account_type,
                account_key=account_key,
            )
        else:
            route = account_request(
                account_id,
                params.get("bridge_id"),
                requested_channel,
                action,
                params,
                default_channel=default_channel,
                timeout=timeout,
                mark_offline_on_timeout=True,
                account_type=account_type,
                account_key=account_key,
            )
        meta = dict(route)
        meta.pop("result", None)
        meta["route"] = "account"
        return route["result"], meta
    if action.startswith("xtdata."):
        if account_id:
            route = routed_xtdata_account_request(
                account_id,
                params.get("bridge_id"),
                requested_channel,
                action,
                params,
                default_channel=default_channel,
                timeout=timeout,
                mark_offline_on_timeout=True,
                account_type=account_type,
                account_key=account_key,
            )
        else:
            route = data_provider_request(
                action,
                params,
                requested_channel=requested_channel,
                default_channel=default_channel,
                timeout=timeout,
                bridge_id=params.get("bridge_id"),
            )
        meta = dict(route)
        meta.pop("result", None)
        meta["route"] = "data"
        return route["result"], meta
    raise ValueError("unsupported external center action: %s" % action)


class ApplicationRouteServer(object):
    def __init__(self, request_channel=APPLICATION_REQUEST_CHANNEL, discovery_key=TCP_DISCOVERY_KEY):
        self.request_channel = request_channel
        self.discovery_key = discovery_key
        self.running = False
        self.tx = None
        self.thread = None
        self._lock = threading.RLock()
        self._quote_event_routes = {}
        self._quote_routes = {}
        self._quote_sequence = int(new_id("quote").rsplit("_", 1)[-1], 16)
        self._account_subscribers = {}
        self._trader_event_dedupe = {}
        self._trader_event_dedupe_ttl = float(os.environ.get("CFQUANT_TCP_TRADER_EVENT_DEDUPE_SECONDS", "2.0") or 2.0)
        self._last_registry_put = 0.0
        self._executor = None
        self._subscription_probe_executor = None

    def start(self):
        with self._lock:
            if self.running:
                return
            self.running = True
            CLIENTS.add_callback("quote", self._on_quote_event)
            CLIENTS.add_callback("__event__", self._on_client_event)
            self.thread = threading.Thread(target=self._loop)
            self.thread.daemon = True
            self.thread.start()
        safe_print("cfquant TCP 统一路由已启动 channel=%s registry=%s" % (self.request_channel, self.discovery_key))

    def close(self):
        self.running = False
        with self._lock:
            tx, self.tx = self.tx, None
            executor, self._executor = self._executor, None
            probe_executor, self._subscription_probe_executor = self._subscription_probe_executor, None
        if executor is not None:
            executor.close()
        if probe_executor is not None:
            probe_executor.close()
        CLIENTS.remove_callback("quote", self._on_quote_event)
        CLIENTS.remove_callback("__event__", self._on_client_event)
        with self._lock:
            quote_routes = list(self._quote_routes.values())
            self._quote_routes.clear()
            self._quote_event_routes.clear()
            self._trader_event_dedupe.clear()
            self._account_subscribers.clear()
        for row in quote_routes:
            try:
                self._release_external_quote(row, timeout=2.0)
            except Exception as error:
                safe_print("cfquant quote cleanup failed: %s" % error)
        if tx is not None:
            try:
                tx.close()
            except Exception:
                pass

    def publish_registry(self, force=False):
        self._expire_shared_quote_clients()
        tx = self.tx
        if tx is None:
            return False
        now = time.time()
        if not force and now - self._last_registry_put < TCP_REGISTRY_INTERVAL_SECONDS:
            return False
        registry = build_tcp_registry()
        try:
            tx.put(self.discovery_key, registry)
            tx.put("%s.version" % self.discovery_key, registry.get("version"))
            tx.put("%s.web_request_channel" % self.discovery_key, self.request_channel)
            tx.put("%s.transport_mode" % self.discovery_key, registry.get("transport_mode"))
            self._last_registry_put = now
            return True
        except Exception as e:
            safe_print("cfquant TCP 注册信息写入失败: %s" % e)
            return False

    def _loop(self):
        while self.running:
            tx = None
            try:
                tx = SocketTransport(TCP_HOST, TCP_PORT, get_cfquant_config()["token"], show=False)
                tx.start_tx()
                tx.start_txg(self.request_channel)
                self.tx = tx
                self.publish_registry(force=True)
                while self.running and self.tx is tx:
                    self.publish_registry()
                    try:
                        raw = tx.Q.get(timeout=1.0)
                    except queue.Empty:
                        continue
                    if raw is None:
                        break
                    self._enqueue_raw(raw, tx)
            except Exception as e:
                if self.running:
                    safe_print("cfquant TCP 统一路由异常: %s，1秒后重试" % e)
                    time.sleep(1)
            finally:
                if self.tx is tx:
                    self.tx = None
                if tx is not None:
                    try:
                        tx.close()
                    except Exception:
                        pass

    def _enqueue_raw(self, raw, tx):
        msg = loads_message(raw)
        if not msg or msg.get("type") != "request":
            return
        entered = time.perf_counter()
        client_id = msg.get("client_id") or msg.get("reply_channel")
        keys = [("client", client_id)]
        action = str(msg.get("action") or "")
        if action.startswith("xttrader.") or action in CFTRADER_BATCH_ACTIONS or action in ALGO_ACTIONS:
            params = msg.get("params") or {}
            # All clients addressing the same account retain arrival ordering.
            keys.append(("account", _external_account_id(params) or configured_default_account_id(),
                         _external_account_type(params)))

        def reject(error):
            if client_id and self.tx is tx:
                tx.push("response", pack_response(msg.get("id"), ok=False, error=error), client_id)

        def run():
            if self.tx is not tx:
                return
            waited = time.perf_counter() - entered
            current = dict(msg, _web_queue_ms=round(waited * 1000, 3))
            if is_readonly_request(action):
                remaining = float(msg.get("timeout") or 12.0) - waited
                if remaining <= 0:
                    reject(TimeoutError("read-only request expired in Web route queue"))
                    return
                current["timeout"] = remaining
                params = dict(current.get("params") or {})
                if "timeout" in params:
                    params["timeout"] = min(float(params["timeout"]), remaining)
                current["params"] = params
            self._handle_raw(current, response_tx=tx)

        with self._lock:
            if self.tx is not tx:
                return
            if action == "cfquant.account_subscription_status":
                # Read-only control traffic must not wait behind a slow native
                # query on the same client/account or occupy business workers.
                if self._subscription_probe_executor is None:
                    self._subscription_probe_executor = KeyedExecutor(workers=2, max_pending=128)
                executor = self._subscription_probe_executor
            else:
                if self._executor is None:
                    self._executor = KeyedExecutor(
                        workers=int(os.environ.get("CFQUANT_WEB_ROUTE_WORKERS", "8")),
                        max_pending=int(os.environ.get("CFQUANT_WEB_ROUTE_MAX_PENDING", "1024")))
                executor = self._executor
        try:
            executor.submit(keys, run, reject)
        except Exception as error:
            reject(error)

    def _handle_raw(self, raw, response_tx=None):
        response_tx = response_tx if response_tx is not None else self.tx
        msg = raw if isinstance(raw, dict) else loads_message(raw)
        if not msg or msg.get("type") != "request":
            return
        request_id = msg.get("id")
        client_id = msg.get("client_id") or msg.get("reply_channel")
        action = str(msg.get("action") or "")
        params = msg.get("params") if isinstance(msg.get("params"), dict) else {}
        if action == "cfquant.quote_heartbeat":
            touched = []
            with self._lock:
                for subscribe_id in params.get("subscribe_ids", []):
                    row = self._quote_routes.get((str(subscribe_id), client_id))
                    if row and row.get("shared_lease_id") is not None:
                        row["lease_deadline"] = time.monotonic() + 45
                        touched.append(subscribe_id)
            if client_id and response_tx is self.tx:
                response_tx.push("response", pack_response(request_id, ok=True, result={"subscribe_ids": touched}), client_id)
            return
        if action in ("xtdata.subscribe_whole_quote", "xtdata.subscribe_whole_quote_latency"):
            return self._handle_shared_whole_quote(msg, response_tx)
        callback_event = params.get("callback_event")
        quote_subscribe = action in (
            "xtdata.subscribe_quote", "xtdata.subscribe_whole_quote", "xtdata.subscribe_whole_quote_latency",
            "xtdata.subscribe_l2thousand", "xtdata.subscribe_l2thousand_queue",
        )
        # QMT may emit a first snapshot before returning its subscription ID.
        quote_route = None
        if quote_subscribe and client_id:
            with self._lock:
                self._quote_sequence += 1
                quote_route = {"subscribe_id": self._quote_sequence, "client_id": client_id,
                               "callback_event": callback_event or "quote:%s" % self._quote_sequence,
                               "transport": response_tx}
                callback_event = "quote:%s" % new_id("web_subscription")
                self._quote_event_routes[callback_event] = quote_route
            msg = dict(msg, params=dict(params, callback_event=callback_event))
        try:
            if action == "cfquant.account_subscription_status" and not self._has_external_account_subscription(msg):
                # The upstream Web client is shared by external callers. Its
                # QMT registration alone cannot prove THIS caller has a route.
                result, meta = {"subscribed": False}, {"route": "center"}
            elif action == "xtdata.unsubscribe_quote":
                with self._lock:
                    row = self._quote_routes.get((str(params.get("subscribe_id")), client_id))
                if row is None:
                    raise ValueError("unknown quote subscription for this client")
                result = self._release_external_quote(row, timeout=float(msg.get("timeout") or 12.0))
                meta = row["route"]
            else:
                result, meta = route_application_request(msg)
            if quote_route is not None:
                native_id = result.get("subscribe_id") if isinstance(result, dict) else result
                if native_id is None or isinstance(native_id, bool) or int(native_id) <= 0:
                    raise RuntimeError("QMT quote subscription failed: %r" % native_id)
                quote_route.update(native_id=native_id, route=dict(meta), wire_event=callback_event)
                result = dict(result) if isinstance(result, dict) else {}
                result.update(subscribe_id=quote_route["subscribe_id"], callback_event=quote_route["callback_event"])
                with self._lock:
                    abandoned = response_tx is not self.tx
                    if not abandoned:
                        self._quote_routes[(str(quote_route["subscribe_id"]), client_id)] = quote_route
                if abandoned:
                    self._release_external_quote(quote_route, timeout=2.0)
                    raise RuntimeError("Web route connection closed during quote subscription")
            meta = dict(meta, web_queue_ms=msg.get("_web_queue_ms", 0))
            response = pack_response(request_id, ok=True, result=result, meta=meta)
            if response_tx is self.tx:
                self._remember_external_subscription(action, msg, result)
        except Exception as e:
            if quote_subscribe and callback_event:
                with self._lock:
                    self._quote_event_routes.pop(callback_event, None)
            response = pack_response(request_id, ok=False, error=e,
                                     meta={"route": "center", "web_queue_ms": msg.get("_web_queue_ms", 0)})
            safe_print("cfquant TCP 统一路由请求失败 action=%s id=%s error=%s" % (action, request_id, e))
        response_tx = response_tx if response_tx is not None else self.tx
        if client_id and response_tx is not None and response_tx is self.tx:
            try:
                response_tx.push("response", response, client_id)
            except Exception as e:
                safe_print("cfquant TCP 统一路由回包失败 client=%s error=%s" % (client_id, e))

    def _release_external_quote(self, row, timeout):
        if "shared_lease_id" in row:
            return PROJECT_QUOTES.release(row["shared_lease_id"])
        route = row["route"]
        return CLIENTS.request(
            route["bridge_id"], route["channel"], "xtdata.unsubscribe_quote",
            {"subscribe_id": row["native_id"]}, timeout=timeout,
            ignore_cooldown=True, mode=route.get("mode"),
        )

    def _handle_shared_whole_quote(self, msg, response_tx):
        params = msg.get("params") or {}
        client_id = msg.get("client_id") or msg.get("reply_channel")
        try:
            if not client_id:
                raise ValueError("client_id is required")
            key = "sdk:%s:%s" % (client_id, params.get("shared_lease_key") or msg.get("id"))
            with self._lock:
                existing = next((row for row in self._quote_routes.values() if row.get("shared_key") == key), None)
                self._quote_sequence += 1
                external_id = existing["subscribe_id"] if existing else self._quote_sequence
            callback_event = params.get("callback_event") or "quote:%s" % external_id
            diagnostic = msg.get("action") == "xtdata.subscribe_whole_quote_latency"
            def callback(data):
                self._push_event(client_id, callback_event, data, external_id, plain_quote=not diagnostic)
            lease = PROJECT_QUOTES.acquire(key, params.get("code_list", []), callback,
                                           purpose="sdk", source=params, diagnostic=diagnostic)
            route = PROJECT_QUOTES.status()["source"]
            row = dict(subscribe_id=external_id, client_id=client_id, callback_event=callback_event,
                       shared_lease_id=lease, shared_key=key, wire_event=callback_event, route=route)
            if params.get("lease_timeout"):
                row["lease_deadline"] = time.monotonic() + 45
            with self._lock:
                if response_tx is not self.tx:
                    PROJECT_QUOTES.release(lease)
                    raise RuntimeError("SDK route closed during subscription")
                self._quote_routes[(str(external_id), client_id)] = row
            response = pack_response(msg.get("id"), ok=True,
                                     result=dict(subscribe_id=external_id, callback_event=callback_event,
                                                 shared=True, publish_existing=False), meta=route)
        except Exception as error:
            response = pack_response(msg.get("id"), ok=False, error=error)
        if client_id and response_tx is self.tx:
            response_tx.push("response", response, client_id)

    def _expire_shared_quote_clients(self):
        with self._lock:
            expired = [(key, row) for key, row in self._quote_routes.items()
                       if row.get("shared_lease_id") is not None and row.get("lease_deadline", float("inf")) < time.monotonic()]
        for key, row in expired:
            try:
                with self._lock:
                    if self._quote_routes.get(key) is not row or row.get("lease_deadline", float("inf")) >= time.monotonic():
                        continue
                    self._release_external_quote(row, timeout=2)
                    self._quote_routes.pop(key, None)
            except Exception as error:
                safe_print("expired SDK quote lease cleanup failed: %s" % error)

    def _has_external_account_subscription(self, msg):
        params = msg.get("params") or {}
        client_id = msg.get("client_id") or msg.get("reply_channel")
        account_id = _external_account_id(params) or configured_default_account_id()
        account_type = _external_account_type(params)
        account_key = _external_account_key(params)
        bridge_id = params.get("bridge_id") or resolve_bridge_id(
            account_id=account_id, account_type=account_type, account_key=account_key)
        keys = account_subscription_keys(account_id, account_type, bridge_id, account_key)
        with self._lock:
            return bool(client_id) and any(client_id in self._account_subscribers.get(key, ()) for key in keys)

    def _remember_external_subscription(self, action, msg, result):
        client_id = msg.get("client_id") or msg.get("reply_channel")
        params = msg.get("params") or {}
        if not client_id:
            return
        if action == "xtdata.unsubscribe_quote":
            if result is False or (isinstance(result, (int, float)) and result < 0):
                return
            subscribe_id = str(params.get("subscribe_id") or "")
            if subscribe_id:
                with self._lock:
                    row = self._quote_routes.pop((subscribe_id, client_id), None)
                    if row:
                        self._quote_event_routes.pop(row["wire_event"], None)
        elif action == "xttrader.subscribe":
            if result is False or (isinstance(result, (int, float)) and result < 0):
                return
            account_id = _external_account_id(params) or configured_default_account_id()
            account_type = _external_account_type(params)
            bridge_id = params.get("bridge_id") or resolve_bridge_id(account_id=account_id, account_type=account_type)
            account_key = _external_account_key(params)
            account_keys = account_subscription_keys(
                account_id,
                account_type,
                bridge_id,
                account_key,
            )
            if account_id:
                with self._lock:
                    for item_key in account_keys:
                        self._account_subscribers.setdefault(item_key, set()).add(client_id)
        elif action == "xttrader.unsubscribe":
            account_id = _external_account_id(params)
            account_type = _external_account_type(params)
            account_key = _external_account_key(params)
            account_keys = []
            if account_id:
                bridge_id = params.get("bridge_id") or resolve_bridge_id(account_id=account_id, account_type=account_type, account_key=account_key)
                account_keys = account_subscription_keys(
                    account_id,
                    account_type,
                    bridge_id,
                    account_key,
                )
            with self._lock:
                if account_keys:
                    for item_key in account_keys:
                        subscribers = self._account_subscribers.get(item_key)
                        if subscribers:
                            subscribers.discard(client_id)
                            if not subscribers:
                                self._account_subscribers.pop(item_key, None)
                elif account_key:
                    subscribers = self._account_subscribers.get(account_key)
                    if subscribers:
                        subscribers.discard(client_id)
                        if not subscribers:
                            self._account_subscribers.pop(account_key, None)
                else:
                    for subscribers in self._account_subscribers.values():
                        subscribers.discard(client_id)

    def _on_quote_event(self, msg):
        if not isinstance(msg, dict):
            return
        subscribe_id = str(msg.get("subscription_id") or msg.get("subscribe_id") or "")
        event = msg.get("event") or "quote:%s" % subscribe_id
        with self._lock:
            route = self._quote_event_routes.get(event)
        if route and ("native_id" in route or route.get("transport", self.tx) is self.tx):
            meta = msg.get("meta")
            plain_quote = isinstance(meta, dict) and meta.get("quote_json_plain") is True
            self._push_event(route["client_id"], route["callback_event"], msg.get("data"), route["subscribe_id"],
                             plain_quote=plain_quote)

    def _on_client_event(self, msg):
        if not isinstance(msg, dict):
            return
        event = str(msg.get("event") or "")
        if event == "cfquant.managed_subscription":
            data = msg.get("data")
            if isinstance(data, dict):
                try:
                    _subscription_manager().on_event(data)
                except Exception as error:
                    safe_print("cfquant managed subscription event failed: %s" % error)
            return
        if event.startswith("qmt_inner:"):
            client_id = (msg.get("meta") or {}).get("inner_client_id")
            if client_id:
                self._push_event(client_id, event, msg.get("data"))
            return
        if not event.startswith("trader:"):
            return
        account_id = CallbackEventStore.event_account_id_static(msg)
        account_type = CallbackEventStore.event_account_type_static(msg)
        bridge_id = CallbackEventStore.event_bridge_id_static(msg) or DEFAULT_BRIDGE_ID
        if not account_id and isinstance(msg.get("data"), dict):
            account_id = _external_account_id(msg.get("data"))
            account_type = _external_account_type(msg.get("data"))
        account_keys = account_subscription_keys(account_id, account_type, bridge_id, msg.get("account_key")) if account_id else []
        with self._lock:
            client_ids_set = set()
            for account_key in account_keys:
                client_ids_set.update(self._account_subscribers.get(account_key, set()))
            client_ids = sorted(client_ids_set)
        for client_id in client_ids:
            if self._should_push_trader_event(client_id, event, msg):
                self._push_event(client_id, event, msg.get("data"))

    def _should_push_trader_event(self, client_id, event, msg):
        ttl = max(0.0, float(self._trader_event_dedupe_ttl or 0.0))
        if ttl <= 0:
            return True
        key = self._trader_event_dedupe_key(client_id, event, msg)
        now = time.time()
        with self._lock:
            if len(self._trader_event_dedupe) > 4096:
                cutoff = now - ttl
                self._trader_event_dedupe = {
                    item_key: seen_at
                    for item_key, seen_at in self._trader_event_dedupe.items()
                    if seen_at >= cutoff
                }
            last_seen = self._trader_event_dedupe.get(key)
            if last_seen is not None and now - last_seen < ttl:
                return False
            self._trader_event_dedupe[key] = now
            return True

    def _trader_event_dedupe_key(self, client_id, event, msg):
        account_id = CallbackEventStore.event_account_id_static(msg)
        account_type = CallbackEventStore.event_account_type_static(msg)
        bridge_id = CallbackEventStore.event_bridge_id_static(msg) or DEFAULT_BRIDGE_ID
        data = msg.get("data") if isinstance(msg, dict) else None
        if not account_id and isinstance(data, dict):
            account_id = _external_account_id(data)
            account_type = _external_account_type(data)
        key_payload = {
            "client_id": str(client_id or ""),
            "event": str(event or ""),
            "bridge_id": normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID),
            "account_id": str(account_id or ""),
            "account_type": normalize_account_type(account_type) if account_type not in (None, "") else "",
            "data": data,
        }
        raw = json.dumps(to_jsonable(key_payload), ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def _push_event(self, client_id, event, data=None, subscription_id=None, plain_quote=False):
        tx = self.tx
        if tx is None or not client_id:
            return
        try:
            if plain_quote:
                try:
                    # Preserve the plain-JSON marker across the optional Web
                    # route, without repeating the generic object conversion.
                    payload = pack_whole_quote_event(event, data, client_id, subscription_id)
                except (TypeError, ValueError):
                    payload = pack_event(event, data=data, client_id=client_id, subscription_id=subscription_id)
            else:
                payload = pack_event(event, data=data, client_id=client_id, subscription_id=subscription_id)
            tx.push("event", payload, client_id)
        except Exception as e:
            safe_print("cfquant TCP 统一路由事件转发失败 client=%s event=%s error=%s" % (client_id, event, e))


APPLICATION_ROUTE = ApplicationRouteServer()


def safe_print(message):
    line = versioned_message(message)
    printed_to_log = False
    try:
        print(line)
        printed_to_log = getattr(sys, "stdout", None) is _LOG_FP
    except Exception:
        pass
    if printed_to_log:
        return
    try:
        if _LOG_FP is not None:
            _LOG_FP.write(line + "\n")
    except Exception:
        pass


class RuntimeVersionRegistry(object):
    def __init__(self, ttl_seconds=RUNTIME_REPORT_TTL_SECONDS, persist_file=None):
        self.ttl_seconds = float(ttl_seconds)
        self.persist_file = os.path.abspath(persist_file or QMT_RUNTIME_VERSION_FILE)
        self._lock = threading.RLock()
        self._reports = {}
        self._load_persisted()

    def update_from_status(self, bridge_id, channel_key, status, mode="", source="cfquant.status"):
        if not isinstance(status, dict):
            return None
        runtime = status.get("runtime") if isinstance(status.get("runtime"), dict) else {}
        version = self._first_value(
            runtime,
            status,
            keys=("core_version", "version", "runtime_core_version", "qmt_runtime_core_version"),
        )
        if not version:
            return None
        report = self._build_report(
            bridge_id=bridge_id or runtime.get("bridge_id") or status.get("bridge_id"),
            channel_key=channel_key,
            version=version,
            source=source,
            mode=mode or runtime.get("transport") or status.get("transport") or "",
            runtime=runtime,
            status=status,
        )
        return self._remember(report)

    def update_from_event(self, event):
        if not isinstance(event, dict):
            return None
        data = event.get("data") if isinstance(event.get("data"), dict) else {}
        meta = event.get("meta") if isinstance(event.get("meta"), dict) else {}
        event_name = str(event.get("event") or data.get("event") or "")
        schema = str(data.get("schema") or "")
        if event_name != "cfquant.runtime" and schema != "cfquant.qmt.runtime":
            return None
        version = self._first_value(
            data,
            keys=("core_version", "version", "runtime_core_version", "qmt_runtime_core_version"),
        )
        if not version:
            return None
        report = self._build_report(
            bridge_id=data.get("bridge_id") or event.get("bridge_id") or meta.get("bridge_id"),
            channel_key=data.get("channel_key") or data.get("channel") or data.get("request_channel") or "",
            version=version,
            source=str(meta.get("source") or "qmt_runtime_report"),
            mode=data.get("transport") or "",
            runtime=data,
            status={},
        )
        return self._remember(report)

    def latest(self, bridge_id=None):
        bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
        with self._lock:
            rows = [
                dict(row)
                for (item_bridge_id, _channel), row in self._reports.items()
                if item_bridge_id == bridge_id
            ]
        if not rows:
            return self._empty_report(bridge_id)
        for row in rows:
            row.update(module_source_state(
                row.get("module_file"), row.get("module_loaded_sha256"), row.get("started_at"),
            ))
        rows.sort(key=lambda item: float(item.get("reported_at") or 0), reverse=True)
        latest = dict(rows[0])
        age = max(0.0, time.time() - float(latest.get("reported_at") or 0))
        latest["age_seconds"] = round(age, 1)
        latest["ttl_seconds"] = self.ttl_seconds
        latest["stale"] = age > self.ttl_seconds
        latest["reported"] = not latest["stale"]
        latest["has_report"] = True
        latest["saved"] = True
        latest["saved_version"] = latest.get("version") or ""
        latest["saved_core_version"] = latest.get("core_version") or latest.get("version") or ""
        latest["saved_reported_at"] = latest.get("reported_at") or 0
        latest["saved_reported_at_text"] = latest.get("reported_at_text") or ""
        latest["persist_file"] = self.persist_file
        latest["message"] = (
            "QMT 运行时版本已上报"
            if latest["reported"] else
            "QMT 运行时版本上报已过期，请确认对应 QMT 桥接脚本正在运行"
        )
        restart_channels = [row.get("channel_key") for row in rows if row.get("restart_required")]
        latest["restart_required"] = bool(restart_channels)
        latest["restart_channels"] = restart_channels
        if restart_channels:
            latest["message"] += "；桥接文件已变更或晚于运行实例启动，请完整重启对应 QMT 进程（%s）" % ", ".join(restart_channels)
        latest["reports"] = rows[:6]
        return latest

    def _remember(self, report):
        bridge_id = normalize_bridge_id(report.get("bridge_id") or DEFAULT_BRIDGE_ID)
        channel_key = str(report.get("channel_key") or report.get("request_channel") or "runtime").strip() or "runtime"
        report["bridge_id"] = bridge_id
        report["channel_key"] = channel_key
        with self._lock:
            existing = self._reports.get((bridge_id, channel_key))
            if existing and self._report_timestamp(report) <= self._report_timestamp(existing):
                # Marker files remain on disk after QMT restarts. Do not let
                # an older process report replace the active channel report.
                return dict(existing)
            self._reports[(bridge_id, channel_key)] = dict(report)
            self._persist_locked()
        return dict(report)

    def _load_persisted(self):
        try:
            if not os.path.isfile(self.persist_file):
                return
            with open(self.persist_file, "r", encoding="utf-8") as f:
                payload = json.load(f)
            rows = payload.get("reports") if isinstance(payload, dict) else []
            if not isinstance(rows, list):
                return
            with self._lock:
                for row in rows:
                    if not isinstance(row, dict) or not row.get("version"):
                        continue
                    bridge_id = normalize_bridge_id(row.get("bridge_id") or DEFAULT_BRIDGE_ID)
                    channel_key = str(row.get("channel_key") or row.get("request_channel") or "runtime").strip() or "runtime"
                    item = dict(row)
                    item["bridge_id"] = bridge_id
                    item["channel_key"] = channel_key
                    item["loaded_from_disk"] = True
                    existing = self._reports.get((bridge_id, channel_key))
                    if not existing or self._report_timestamp(item) > self._report_timestamp(existing):
                        self._reports[(bridge_id, channel_key)] = item
        except Exception as e:
            safe_print("qmt runtime version persistence load failed: %s" % e)

    def _persist_locked(self):
        try:
            os.makedirs(os.path.dirname(self.persist_file), exist_ok=True)
            rows = sorted(
                [dict(row) for row in self._reports.values() if row.get("version")],
                key=lambda item: float(item.get("reported_at") or 0),
                reverse=True,
            )[:64]
            now = time.time()
            payload = {
                "schema": "cfquant.qmt.runtime_versions",
                "updated_at": now,
                "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
                "reports": rows,
            }
            temp_path = self.persist_file + ".tmp"
            with open(temp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True)
            os.replace(temp_path, self.persist_file)
        except Exception as e:
            safe_print("qmt runtime version persistence write failed: %s" % e)

    def _build_report(self, bridge_id, channel_key, version, source, mode, runtime, status):
        now = time.time()
        runtime = runtime if isinstance(runtime, dict) else {}
        status = status if isinstance(status, dict) else {}
        request_channel = self._first_value(runtime, status, keys=("request_channel", "callback_event_channel"))
        reported_at = self._first_number(
            runtime,
            status,
            keys=("reported_at", "marker_written_at", "marker_mtime", "checked_at"),
        ) or now
        reported_at_text = self._first_value(
            runtime,
            status,
            keys=("reported_at_text", "marker_written_at_text", "marker_mtime_text", "checked_at_text"),
        ) or time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(reported_at))
        return {
            "bridge_id": normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID),
            "channel_key": str(channel_key or "").strip(),
            "request_channel": request_channel,
            "version": str(version or "").strip(),
            "core_version": str(version or "").strip(),
            "source": source,
            "mode": str(mode or "").strip(),
            "transport": self._first_value(runtime, status, keys=("transport",)),
            "report_schema": self._first_value(runtime, status, keys=("report_schema", "schema")),
            "runtime_mode": self._first_value(
                runtime,
                status,
                keys=("runtime_mode", "qmt_runtime_mode", "transport_mode"),
            ),
            "entry_version": self._first_value(
                runtime,
                status,
                keys=("entry_version", "runtime_entry_version", "qmt_runtime_entry_version"),
            ),
            "entry_script": self._first_value(
                runtime,
                status,
                keys=("entry_script", "qmt_runtime_entry_script"),
            ),
            "bridge": self._first_value(runtime, status, keys=("bridge",)),
            "account_id": self._first_value(runtime, status, keys=("account_id",)),
            "account_type": self._first_value(runtime, status, keys=("account_type",)),
            "account_key": self._first_value(runtime, status, keys=("account_key",)),
            "pid": self._first_value(runtime, status, keys=("pid",)),
            "python": self._first_value(runtime, status, keys=("python",)),
            "entry_file": self._first_value(runtime, status, keys=("entry_file", "qmt_runtime_entry_file")),
            "core_dir": self._first_value(runtime, status, keys=("core_dir",)),
            "version_file": self._first_value(runtime, status, keys=("version_file",)),
            "module_file": self._first_value(runtime, status, keys=("module_file",)),
            "module_loaded_sha256": self._first_value(runtime, status, keys=("module_loaded_sha256",)),
            "pipe_name": self._first_value(runtime, status, keys=("pipe_name",)),
            "market": self._first_value(runtime, status, keys=("market",)),
            "market_role": self._first_value(runtime, status, keys=("market_role",)),
            "marker_file": self._first_value(runtime, status, keys=("marker_file", "marker_primary_file")),
            "marker_dir": self._first_value(runtime, status, keys=("marker_dir",)),
            "marker_written_at": self._first_value(runtime, status, keys=("marker_written_at",)),
            "marker_written_at_text": self._first_value(runtime, status, keys=("marker_written_at_text",)),
            "reason": self._first_value(runtime, status, keys=("reason",)),
            "started_at": runtime.get("started_at") or status.get("started_at") or 0,
            "started_at_text": runtime.get("started_at_text") or status.get("started_at_text") or "",
            "reported_at": reported_at,
            "reported_at_text": reported_at_text,
            "reported": True,
            "stale": False,
            "has_report": True,
            "message": "QMT 运行时版本已上报",
        }

    def _empty_report(self, bridge_id):
        return {
            "bridge_id": normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID),
            "version": "",
            "core_version": "",
            "reported": False,
            "has_report": False,
            "stale": False,
            "age_seconds": None,
            "ttl_seconds": self.ttl_seconds,
            "reports": [],
            "saved": False,
            "saved_version": "",
            "saved_core_version": "",
            "saved_reported_at": 0,
            "saved_reported_at_text": "",
            "persist_file": self.persist_file,
            "message": "未收到 QMT 运行时版本上报，请先运行对应 QMT 桥接脚本后再查看",
        }

    def _first_value(self, *items, keys):
        for item in items:
            if not isinstance(item, dict):
                continue
            for key in keys:
                value = item.get(key)
                if value not in (None, ""):
                    return str(value).strip()
        return ""

    def _first_number(self, *items, keys):
        for item in items:
            if not isinstance(item, dict):
                continue
            for key in keys:
                value = item.get(key)
                if value in (None, ""):
                    continue
                try:
                    return float(value)
                except Exception:
                    continue
        return 0.0

    @staticmethod
    def _report_timestamp(report):
        try:
            return float((report or {}).get("reported_at") or 0)
        except Exception:
            return 0.0


RUNTIME_VERSIONS = RuntimeVersionRegistry()


def ctypes_bridge_status(bridge_id=DEFAULT_BRIDGE_ID):
    bridge_id = normalize_bridge_id(bridge_id)
    read_qmt_runtime_marker_reports(bridge_id)
    channels = bridge_channels(bridge_id)
    hub = PIPE_HUB.status()
    hub_status = hub.get("status") or {}
    connected_channels = set(hub_status.get("qmt_channels") or [])
    rx_raw = hub_status.get("qmt_rx_channels")
    tx_raw = hub_status.get("qmt_tx_channels")
    ready_raw = hub_status.get("qmt_ready_channels")
    has_directional_channels = isinstance(rx_raw, list) or isinstance(tx_raw, list) or isinstance(ready_raw, list)
    rx_channels = set(rx_raw or [])
    tx_channels = set(tx_raw or [])
    ready_channels = set(ready_raw or [])
    hub_running = bool(hub.get("running"))

    def pipe_channel_ready(channel):
        if has_directional_channels:
            return channel in ready_channels or (channel in rx_channels and channel in tx_channels)
        return channel in connected_channels

    def pipe_channel_online(channel):
        return bool(hub_running and pipe_channel_ready(channel))

    now = time.time()
    normal_online = pipe_channel_online(channels["normal"])
    trade_online = pipe_channel_online(channels["trade"])
    result = {
        "bridge_id": bridge_id,
        "bridge_name": bridge_config(bridge_id)["name"],
        "runtime_report": RUNTIME_VERSIONS.latest(bridge_id),
        "normal": {
            "online": normal_online,
            "channel": channels["normal"],
            "probe_action": "pipe_hub.status",
            "status": {
                "bridge": "PipeNormalQmtBridge",
                "transport": "pipe",
                "pipe_name": hub.get("pipe_name"),
                "request_channel": channels["normal"],
                "pipe_connected": normal_online,
                "pipe_ready_channel": pipe_channel_ready(channels["normal"]),
                "pipe_rx_connected": channels["normal"] in rx_channels,
                "pipe_tx_connected": channels["normal"] in tx_channels,
            },
        },
        "trade": {
            "online": trade_online,
            "channel": channels["trade"],
            "probe_action": "pipe_hub.status",
            "status": {
                "bridge": "PipeTradeBridge",
                "transport": "pipe",
                "pipe_name": hub.get("pipe_name"),
                "request_channel": channels["trade"],
                "pipe_connected": trade_online,
                "pipe_ready_channel": pipe_channel_ready(channels["trade"]),
                "pipe_rx_connected": channels["trade"] in rx_channels,
                "pipe_tx_connected": channels["trade"] in tx_channels,
            },
        },
        "checked_at": now,
        "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
        "monitor": {
            "running": True,
            "interval_seconds": 0,
            "cached": False,
            "ready": True,
            "transport_mode": "ctypes",
            "pipe_hub": hub,
        },
    }
    for channel_name in ("normal", "trade"):
        row = result[channel_name]
        channel_state = (hub_status.get("qmt_channel_states") or {}).get(row.get("channel")) or {}
        tx_meta = channel_state.get("tx") or {}
        telemetry = tx_meta.get("telemetry")
        if isinstance(telemetry, dict):
            row["telemetry"] = dict(telemetry)
        if tx_meta.get("process_id"):
            row["process_id"] = tx_meta.get("process_id")
        if tx_meta.get("telemetry_error"):
            row["telemetry_error"] = tx_meta.get("telemetry_error")
        row["latency_ms"] = 0
        if not row["online"]:
            row["error"] = "ctypes PipeHub channel is offline"
    return result


class WebSocketCallbackClient(object):
    def __init__(self, sock, bridge_id="", account_id="", account_type="", account_key="", event_name="", event_prefix="", job_id=""):
        self.sock = sock
        self.bridge_id = normalize_bridge_id(bridge_id) if bridge_id else ""
        self.account_id = str(account_id or "").strip()
        self.account_type = normalize_account_type(account_type) if account_type not in ("", None) else ""
        self.account_key = str(account_key or "").strip()
        self.event_name = str(event_name or "").strip()
        self.event_prefix = str(event_prefix or "").strip()
        self.job_id = str(job_id or "").strip()
        self._lock = threading.RLock()
        self.alive = True
        self._sender = OrderedSender(self._write_frame, self._send_failed,
                                    max_bytes=int(os.environ.get("CFQUANT_WS_SEND_MAX_BYTES", 128 * 1024 * 1024)))

    def matches(self, event):
        if self.bridge_id:
            event_bridge_id = normalize_bridge_id(CallbackEventStore.event_bridge_id_static(event) or "default")
            bridge_ids = account_related_bridge_ids(
                account_id=self.account_id,
                account_type=self.account_type or None,
                bridge_id=self.bridge_id,
                account_key=self.account_key,
            ) if (self.account_id or self.account_key) else [self.bridge_id]
            if event_bridge_id not in bridge_ids:
                return False
        if self.account_id and CallbackEventStore.event_account_id_static(event) != self.account_id:
            return False
        if self.account_type:
            event_type = CallbackEventStore.event_account_type_static(event)
            if event_type and event_type != self.account_type:
                return False
            if not event_type and self.bridge_id and self.account_id and account_identity_is_ambiguous(self.bridge_id, self.account_id):
                return False
        event_name = str(event.get("event") or "")
        if self.event_name and event_name != self.event_name:
            return False
        if self.event_prefix and not event_name.startswith(self.event_prefix):
            return False
        if self.job_id and CallbackEventStore.event_job_id_static(event) != self.job_id:
            return False
        return True

    def send_json(self, payload):
        self.send_frame(self._frame(web_json_bytes(payload)))

    def send_frame(self, frame):
        if not self.alive:
            raise RuntimeError("websocket is closed")
        self._sender.submit(frame)

    def _write_frame(self, frame):
        with self._lock:
            self.sock.sendall(frame)

    def _send_failed(self, error):
        safe_print("websocket send failed: %s" % error)
        self.close()

    def close(self):
        self.alive = False
        self._sender.close()
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            self.sock.close()
        except Exception:
            pass

    def _frame(self, payload):
        length = len(payload)
        header = bytearray([0x81])
        if length < 126:
            header.append(length)
        elif length <= 0xFFFF:
            header.append(126)
            header.extend(length.to_bytes(2, "big"))
        else:
            header.append(127)
            header.extend(length.to_bytes(8, "big"))
        return bytes(header) + payload


class WebSocketCallbackManager(object):
    def __init__(self):
        self._lock = threading.RLock()
        self._clients = set()

    def add(self, client):
        with self._lock:
            self._clients.add(client)

    def remove(self, client):
        with self._lock:
            self._clients.discard(client)
        client.close()

    def broadcast(self, event):
        dead = []
        frame = None
        with self._lock:
            clients = list(self._clients)
        for client in clients:
            if not client.alive or not client.matches(event):
                continue
            try:
                if frame is None:
                    frame = client._frame(web_json_bytes({"type": "callback", "event": event}))
                client.send_frame(frame)
            except Exception:
                dead.append(client)
        for client in dead:
            self.remove(client)

    def count(self):
        with self._lock:
            return len(self._clients)


WS_CALLBACKS = WebSocketCallbackManager()


class WebSocketQuoteClient(WebSocketCallbackClient):
    def __init__(self, sock, subscribe_id=None):
        WebSocketCallbackClient.__init__(self, sock)
        self.subscribe_id = str(subscribe_id or "").strip()

    def matches(self, event):
        if self.subscribe_id and str(event.get("subscribe_id") or "") != self.subscribe_id:
            return False
        return True


class WebSocketQuoteManager(object):
    def __init__(self):
        self._lock = threading.RLock()
        self._clients = set()
        self.on_empty = None

    def add(self, client):
        with self._lock:
            self._clients.add(client)

    def remove(self, client):
        with self._lock:
            self._clients.discard(client)
            empty = not self._clients
        client.close()
        if empty and callable(self.on_empty):
            try:
                self.on_empty()
            except Exception as e:
                safe_print("websocket quotes empty callback failed: %s" % e)

    def broadcast(self, event):
        return self.broadcast_encoded(event)

    def broadcast_encoded(self, event, encoded=None):
        dead = []
        frame = None
        with self._lock:
            clients = list(self._clients)
        for client in clients:
            if not client.alive or not client.matches(event):
                continue
            try:
                if frame is None:
                    raw = encoded if encoded is not None else web_json_bytes({"type": "quote", "event": event})
                    frame = client._frame(raw)
                client.send_frame(frame)
            except Exception:
                dead.append(client)
        for client in dead:
            self.remove(client)

    def count(self, subscribe_id=None):
        with self._lock:
            if subscribe_id is None:
                return len(self._clients)
            return sum(1 for client in self._clients if client.alive and client.matches({"subscribe_id": subscribe_id}))


WS_QUOTES = WebSocketQuoteManager()


class QuoteSubscriptionStore(object):
    def __init__(self, max_events=1000, diagnostic=False, manager=None, shared_service=None):
        self.diagnostic = diagnostic
        self.manager = manager or WS_QUOTES
        self._pending_diagnostics = {}
        self.max_events = int(max_events)
        self._lock = threading.RLock()
        self._subscribe_lock = threading.RLock()
        self._subscriptions = {}
        self._events = QuoteHistory(self.max_events, int(os.environ.get("CFQUANT_WEB_QUOTE_HISTORY_BYTES", 64 * 1024 * 1024)))
        self._history_error = ""
        self._seq = 0
        self._callback_registered = False
        self._pending_single = {}
        self._whole_subscribe_id = None
        self._whole_subscribed_at = 0
        self._idle_release_timer = None
        self._shared_service = shared_service

    def start(self):
        with self._lock:
            if self._callback_registered:
                return
            if not self.diagnostic:
                CLIENTS.add_callback("quote", self._on_single_quote)
            self._callback_registered = True

    def _on_single_quote(self, message):
        event = message.get("event")
        with self._lock:
            if event in self._pending_single:
                self._pending_single[event] = message
                return
            row = self._subscriptions.get(str(message.get("subscription_id") or message.get("subscribe_id")))
            if not row or row.get("kind") != "quote" or row.get("callback_event") != event:
                return
        self._on_quote(message)

    def close(self):
        with self._lock:
            self._cancel_idle_release_locked()
            self._events.clear()
            self._pending_diagnostics.clear()
            diagnostic_ids = list(self._subscriptions)
            if self._callback_registered:
                if not self.diagnostic:
                    CLIENTS.remove_callback("quote", self._on_single_quote)
                self._callback_registered = False
        for subscribe_id in diagnostic_ids:
            try:
                self.unsubscribe({"subscribe_id": subscribe_id, "timeout": 2.0})
            except Exception as error:
                safe_print("quote diagnostic cleanup failed id=%s error=%s" % (subscribe_id, error))

    def subscribe_whole(self, body):
        with self._subscribe_lock:
            return self._subscribe_shared_whole(body or {})

    def _subscribe_shared_whole(self, body):
        markets = self._normalize_markets(body.get("markets", body.get("code_list", ["SH", "SZ", "BJ"])))
        service = self._shared_service or PROJECT_QUOTES
        self.start()
        resume_id = str(body.get("resume_subscribe_id") or "").strip()
        if resume_id:
            with self._lock:
                row = self._subscriptions.get(resume_id)
                if row and "shared_lease_id" in row:
                    if row["markets"] != markets:
                        raise ValueError("cannot resume a quote subscription with another scope")
                    # Reserve time for the browser's WebSocket handshake even
                    # if an old socket disconnects during this request.
                    row["connect_deadline"] = time.time() + 8
                    self._schedule_idle_release_locked()
                    return dict(row, shared=True, already_subscribed=True)
        requested_source = {
            key: body.get(key)
            for key in ("bridge_id", "channel", "account_id", "account_type", "account_key")
            if body.get(key)
        }
        pending, identity = [], []
        callback_lock = threading.Lock()
        def receive(data):
            with callback_lock:
                if not identity:
                    pending.append(data)
                    return
                subscribe_id = identity[0]
            received = data.get("shared_received_at_ms") if self.diagnostic and isinstance(data, dict) else None
            self._on_quote(dict(subscription_id=subscribe_id, event="quote:" + subscribe_id, data=data), received)
        lease = service.acquire("web:" + new_id("quote"), markets, receive, purpose="web", source=requested_source,
                                diagnostic=self.diagnostic, reuse_source=True)
        subscribe_id = str(lease)
        source = service.status()["source"]
        source_reused = any(source.get(key) and str(source[key]) != str(value)
                            for key, value in requested_source.items())
        with self._lock:
            row = dict(subscribe_id=subscribe_id, shared_lease_id=lease,
                       kind="whole_quote_latency" if self.diagnostic else "whole_quote", markets=markets,
                       callback_event="quote:" + subscribe_id,
                       created_at=time.time(), event_count=0, publish_existing=False,
                       bridge_id=source.get("bridge_id", DEFAULT_BRIDGE_ID), channel=source.get("channel", "normal"),
                       mode=source.get("mode"), account_id=source.get("account_id", ""),
                       account_type=source.get("account_type", ""), account_key=source.get("account_key", ""),
                       source_reused=source_reused,
                       requested_bridge_id=str(body.get("bridge_id") or "").strip())
            if resume_id:
                row["connect_deadline"] = time.time() + 8
            self._subscriptions[subscribe_id] = row
            self._whole_subscribe_id = subscribe_id
            self._whole_subscribed_at = row["created_at"]
            self._schedule_idle_release_locked()
        with callback_lock:
            identity.append(subscribe_id)
            queued = list(pending)
            pending.clear()
        for data in queued:
            receive(data)
        return dict(row, shared=True, already_subscribed=False)

    def unsubscribe(self, body):
        with self._subscribe_lock:
            return self._unsubscribe(body)

    def _unsubscribe(self, body):
        subscribe_id = str((body or {}).get("subscribe_id") or "").strip()
        if not subscribe_id:
            raise ValueError("subscribe_id is required")
        with self._lock:
            row = dict(self._subscriptions.get(subscribe_id) or {})
        if parse_bool((body or {}).get("shared_only")) and "shared_lease_id" not in row:
            # An expired shared ID belongs to this service, not to QMT's
            # native ID namespace. Never forward it as a native unsubscribe.
            return dict(subscribe_id=subscribe_id, result=False, already_released=True)
        if "shared_lease_id" in row:
            result = (self._shared_service or PROJECT_QUOTES).release(row["shared_lease_id"])
            with self._lock:
                self._remove_subscription_locked(subscribe_id)
            return dict(row, result=result)
        bridge_id = normalize_bridge_id(
            row.get("bridge_id") or (body or {}).get("bridge_id") or DEFAULT_BRIDGE_ID
        )
        channel = row.get("channel") or (body or {}).get("channel") or "normal"
        account_id = row.get("account_id") or ""
        account_type = row.get("account_type") or ""
        account_key = row.get("account_key") or ""
        result = self._request_unsubscribe(
            bridge_id,
            channel,
            subscribe_id,
            account_id=account_id,
            account_type=account_type,
            account_key=account_key,
            timeout=request_timeout_value((body or {}).get("timeout"), default=8.0, maximum=60.0),
        )
        with self._lock:
            self._remove_subscription_locked(subscribe_id)
        return {
            "subscribe_id": subscribe_id,
            "bridge_id": bridge_id,
            "channel": channel,
            "account_id": account_id,
            "account_type": account_type,
            "account_key": account_key,
            "result": result,
        }

    def release_idle_whole_subscription(self, reason="", grace_seconds=0):
        with self._subscribe_lock:
            return self._release_idle_whole_subscription(reason, grace_seconds)

    def _release_idle_whole_subscription(self, reason, grace_seconds):
        with self._lock:
            rows = [dict(row) for row in self._subscriptions.values() if "shared_lease_id" in row]
        released = []
        for row in rows:
            try:
                connected = self.manager.count(row["subscribe_id"])
            except TypeError:
                connected = self.manager.count()
            if (connected or time.time() < row.get("connect_deadline", 0)
                    or time.time() - row["created_at"] < grace_seconds):
                continue
            self.unsubscribe({"subscribe_id": row["subscribe_id"]})
            released.append(row["subscribe_id"])
        return {"released": bool(released), "subscribe_ids": released, "reason": reason}

    def _request_unsubscribe(self, bridge_id, channel, subscribe_id, account_id="", account_type="", account_key="", timeout=8.0):
        route = account_request(
            account_id,
            bridge_id,
            channel,
            "xtdata.unsubscribe_quote",
            {"subscribe_id": subscribe_id},
            timeout=timeout,
            default_channel="normal",
            ignore_cooldown=True,
            account_type=account_type or "STOCK",
            account_key=account_key,
        )
        return route["result"]

    def _remove_subscription_locked(self, subscribe_id):
        subscribe_id = str(subscribe_id or "")
        row = self._subscriptions.pop(subscribe_id, None)
        if row and row.get("kind") == "quote":
            self._clear_events_locked(subscribe_id)
        if str(subscribe_id) == str(self._whole_subscribe_id):
            self._whole_subscribe_id = None
            self._whole_subscribed_at = 0
            self._clear_events_locked(subscribe_id)
            self._cancel_idle_release_locked()
            if not self.diagnostic and self._subscriptions:
                self._whole_subscribe_id = next(iter(self._subscriptions))
                self._whole_subscribed_at = self._subscriptions[self._whole_subscribe_id]["created_at"]
                self._schedule_idle_release_locked()

    def _clear_events_locked(self, subscribe_id=None):
        self._history_error = ""
        self._events.clear(str(subscribe_id) if subscribe_id else None)
        if not subscribe_id:
            self._seq = 0

    def _schedule_idle_release_locked(self):
        self._cancel_idle_release_locked()
        timer = threading.Timer(
            8.0,
            lambda: self.release_idle_whole_subscription(
                reason="no websocket client after subscribe",
                grace_seconds=0,
            ),
        )
        timer.daemon = True
        self._idle_release_timer = timer
        timer.start()

    def _cancel_idle_release_locked(self):
        timer = self._idle_release_timer
        self._idle_release_timer = None
        if timer:
            try:
                timer.cancel()
            except Exception:
                pass

    def latest(self, since=0, limit=200, subscribe_id=None):
        subscribe_id = str(subscribe_id or "").strip()
        with self._lock:
            if self._history_error:
                raise OSError("quote history unavailable: %s" % self._history_error)
            return self._events.latest(since, limit, subscribe_id)

    def status(self):
        with self._lock:
            return {
                "subscriptions": list(self._subscriptions.values()),
                "whole_subscribe_id": self._whole_subscribe_id,
                "event_count": len(self._events),
                "history": self._events.status(),
                "history_error": self._history_error,
                "websocket_clients": self.manager.count(),
                "shared_feed": (self._shared_service or PROJECT_QUOTES).status(),
            }

    def _on_quote(self, data, received_at_ms=None):
        received_at_ms = time.time() * 1000.0 if received_at_ms is None else received_at_ms
        payload = data.get("data") if isinstance(data, dict) else None
        diagnostic = isinstance(payload, dict) and payload.get("schema") == QUOTE_LATENCY_SCHEMA
        if diagnostic != self.diagnostic:
            return
        event = self._normalize_event(data)
        with self._lock:
            if self.diagnostic and event.get("event") in self._pending_diagnostics:
                # QMT may publish synchronously while subscribe is still running.
                # Keep one latest frame and its original callback-entry timestamp.
                self._pending_diagnostics[event["event"]] = (data, received_at_ms)
                return
            subscribe_id = str(event.get("subscribe_id") or "")
            if subscribe_id and subscribe_id not in self._subscriptions:
                return
            if not subscribe_id and not self._subscriptions:
                return
            if self.diagnostic:
                row = self._subscriptions.get(subscribe_id) or {}
                if event.get("event") != row.get("callback_event"):
                    return
                report = latency_report(payload, received_at_ms)
                event["latency"] = report
                # Preserve the complete batch. Only the browser's DOM is paged;
                # all symbols and their original fields remain available for export.
                event["data"] = payload["quotes"]
                event["code_count"] = report["code_count"]
            self._seq += 1
            event["seq"] = self._seq
            event["received_at"] = received_at_ms / 1000.0
            if subscribe_id and subscribe_id in self._subscriptions:
                self._subscriptions[subscribe_id]["event_count"] = self._subscriptions[subscribe_id].get("event_count", 0) + 1
                self._subscriptions[subscribe_id]["last_event_at"] = event["received_at"]
            envelope = {"type": "quote", "event": event}
            if isinstance(event.get("meta"), dict) and event["meta"].get("quote_json_plain") is True:
                # The wire decoder already produced JSON-compatible quote data.
                # Avoid another walk over every symbol; unusual additions still
                # take web_json_bytes' compatibility fallback.
                envelope = JsonReadyResponse(envelope)
            encoded = web_json_bytes(envelope)
            if not self._history_error:
                try:
                    self._events.append(event, encoded)
                except Exception as error:
                    self._history_error = str(error)
                    safe_print("quote history failed; live delivery continues: %s" % error)
        if hasattr(self.manager, "broadcast_encoded"):
            self.manager.broadcast_encoded(event, encoded)
        else:
            self.manager.broadcast(event)
        self.release_idle_whole_subscription(reason="no websocket clients during quote", grace_seconds=8)

    def _normalize_event(self, data):
        if not isinstance(data, dict):
            return {"data": data}
        event = dict(data)
        if "data" not in event:
            event = {"data": event}
        payload = event.get("data")
        if isinstance(payload, dict):
            event.setdefault("code_count", len(payload))
        if event.get("subscription_id") is not None and event.get("subscribe_id") is None:
            event["subscribe_id"] = event.get("subscription_id")
        if event.get("subscribe_id") is not None:
            event["subscribe_id"] = str(event.get("subscribe_id"))
        elif event.get("event"):
            name = str(event.get("event") or "")
            if name.startswith("quote:"):
                event["subscribe_id"] = name.split(":", 1)[1]
        return event

    def _normalize_markets(self, value):
        if isinstance(value, str):
            return [item.strip() for item in value.replace("，", ",").split(",") if item.strip()]
        elif isinstance(value, (list, tuple, set)):
            return list(value)
        return value


_CENTER_QUOTE_SUBSCRIPTIONS = {}
_CENTER_QUOTE_LOCK = threading.RLock()


def _shared_quote_subscribe(params, source):
    from cfquant.market_channel import ChannelSubscription
    from cfquant.bridge_center import CenterRoutes
    route = CenterRoutes(WEB_CONFIG_FILE).quote_route()
    for key in ('bridge_id', 'account_id', 'account_key'):
        if source.get(key) and route.get(key) != source[key]:
            raise ValueError('all_gp_hq uses the configured quote provider; requested source differs')
    event = params['callback_event']
    def receive(message):
        PROJECT_QUOTES._on_quote(dict(message, event=event))
    subscription = ChannelSubscription(receive, event=True, config=get_cfquant_config())
    identity = int(uuid.uuid4().hex[:12], 16)
    with _CENTER_QUOTE_LOCK:
        _CENTER_QUOTE_SUBSCRIPTIONS[identity] = subscription
    try:
        subscription.start()
    except BaseException:
        with _CENTER_QUOTE_LOCK:
            _CENTER_QUOTE_SUBSCRIPTIONS.pop(identity, None)
        raise
    route.update(channel='normal', mode='center', _resolved=True)
    return dict(route, result=dict(subscribe_id=identity))


def _shared_quote_unsubscribe(handle):
    with _CENTER_QUOTE_LOCK:
        subscription = _CENTER_QUOTE_SUBSCRIPTIONS.pop(handle['subscribe_id'], None)
    if subscription:
        subscription.close()
    return True


def _shared_quote_probe(handle):
    with _CENTER_QUOTE_LOCK:
        subscription = _CENTER_QUOTE_SUBSCRIPTIONS.get(handle['subscribe_id'])
    return dict(ready=bool(subscription and subscription.status()['connected'] and not subscription.closed.is_set()),
                lease_keys=[handle['shared_lease_key']] if subscription else [])


def _whole_quote_queue_status():
    with _CENTER_QUOTE_LOCK:
        subscriptions = list(_CENTER_QUOTE_SUBSCRIPTIONS.items())
    return {str(key): subscription.status() for key, subscription in subscriptions}


PROJECT_QUOTES = ProjectQuoteService(
    _shared_quote_subscribe, _shared_quote_unsubscribe, _shared_quote_probe,
    lambda event, callback: CLIENTS.add_callback(event, callback),
    lambda event, callback: CLIENTS.remove_callback(event, callback),
)
_ALGO_ENGINE = None
_ALGO_ENGINE_LOCK = threading.Lock()


def _algo_trade_request(account, action, params):
    if action.startswith("xttrader.query_") and params.get("stock_code"):
        _, routes = account_market_route_config(account_id=account["account_id"],
            account_type=account.get("account_type"), bridge_id=account.get("bridge_id"),
            account_key=account.get("account_key"))
        if routes:
            market = params["stock_code"].rsplit(".", 1)[-1]
            target = routes.get(market) or {}
            if not target.get("bridge_id") or target.get("enabled", True) is False:
                raise ValueError("No enabled algorithm query route for " + market)
            mode = resolve_account_mode(account["account_id"], account_type=account.get("account_type"),
                                        bridge_id=account.get("bridge_id"), account_key=account.get("account_key"))
            channel = route_channel_for_account(account["account_id"], default="trade", mode=mode,
                account_type=account.get("account_type"), bridge_id=target["bridge_id"],
                account_key=account.get("account_key"), action=action, params=params)
            return CLIENTS.request(target["bridge_id"], channel, action, params, timeout=12, mode=mode)
    request = account_cftrader_batch_request if action in CFTRADER_BATCH_ACTIONS else account_request
    route = request(account["account_id"], account.get("bridge_id"), None, action, params,
                            default_channel="trade", timeout=12, account_type=account.get("account_type", "STOCK"),
                            account_key=account.get("account_key", ""))
    return route["result"]


def _algo_market_request(action, params):
    return data_provider_request(action, params, default_channel="normal")["result"]


def algorithm_engine():
    global _ALGO_ENGINE
    with _ALGO_ENGINE_LOCK:
        if _ALGO_ENGINE is None:
            store = AlgoStore(os.path.join(RUNTIME_DB_DIR, "algorithm_tasks.sqlite3"))
            broker = PlanningBroker(_algo_trade_request, _algo_market_request)
            _ALGO_ENGINE = SmartOrderEngine(PROJECT_QUOTES, broker, store)
            CLIENTS.add_callback("__event__", _ALGO_ENGINE.notify)
            _ALGO_ENGINE.start()
        return _ALGO_ENGINE


def algorithm_request(action, params):
    if action not in ALGO_ACTIONS:
        raise ValueError("unknown algorithm action")
    if action == "cftrader.calculate_position":
        return calculate_position(**params)
    account_id = _external_account_id(params) or configured_default_account_id()
    account_type = normalize_account_type(_external_account_type(params))
    account_key = _external_account_key(params)
    bridge_id = resolve_bridge_id(account_id=account_id, account_type=account_type,
                                  bridge_id=(params.get("account") or {}).get("bridge_id") or params.get("bridge_id"),
                                  account_key=account_key)
    account = dict(account_id=account_id, account_type=account_type, bridge_id=bridge_id,
                   account_key=account_key or account_key_for(account_id, account_type, bridge_id))
    engine = algorithm_engine()
    if action in ("cftrader.order_condition", "cftrader.preview_order_plan"):
        options = {key: value for key, value in params.items()
                   if key not in ("account_id", "account_type", "account_key", "bridge_id", "channel", "timeout")}
        return getattr(engine, action.split(".")[1])(dict(options, account=account))
    if action in ("cftrader.submit_order_plan", "cftrader.cancel_order_plan"):
        return getattr(engine, action.split(".")[1])(params.get("plan_id"), account)
    if action == "cftrader.query_order_plan":
        result = engine.query(params.get("plan_id"), account)
        if result.get("kind") != "plan":
            raise ValueError("order plan not found")
        return result
    if action == "cftrader.list_order_plans":
        return [row for row in engine.list(account) if row.get("kind") == "plan"]
    if action == "cftrader.order_algo":
        options = {key: value for key, value in params.items()
                   if key not in ("account_id", "account_type", "account_key", "bridge_id", "channel", "timeout")}
        return engine.submit(dict(options, account=account))
    if action == "cftrader.list_algos":
        return engine.list(account)
    if action == "cftrader.query_algo":
        return engine.query(params.get("algo_id"), account)
    return engine.control(params.get("algo_id"), account, action.split(".", 1)[1].split("_", 1)[0])


QUOTES = QuoteSubscriptionStore()
WS_LATENCY_QUOTES = WebSocketQuoteManager()
LATENCY_QUOTES = QuoteSubscriptionStore(max_events=2, diagnostic=True, manager=WS_LATENCY_QUOTES)
WS_LATENCY_QUOTES.on_empty = lambda: LATENCY_QUOTES.release_idle_whole_subscription(
    reason="no diagnostic websocket clients", grace_seconds=0)


def _release_quote_subscription_on_empty():
    QUOTES.release_idle_whole_subscription(reason="no websocket quote clients", grace_seconds=0)


WS_QUOTES.on_empty = _release_quote_subscription_on_empty


class CallbackEventStore(object):
    def __init__(self, channels=None, max_events=500, retry_interval=3.0, legacy_pipe=False):
        # The global store is constructed before WEB_CONFIG. Resolve saved
        # binding channels when starting, after configuration has been loaded.
        self._follow_config = channels is None
        self._legacy_pipe = legacy_pipe
        self.channels = list(channels or [])
        self.max_events = int(max_events)
        self._retry_interval = float(retry_interval)
        self._lock = threading.RLock()
        self._lifecycle_lock = threading.RLock()
        self._listener_lock = threading.RLock()
        self._events = []
        self._seq = 0
        self._tx = None
        self._thread = None
        self._retry_thread = None
        self._stop_event = threading.Event()
        self._retry_event = threading.Event()
        self._running = False
        self._pipe_clients = {}
        self._pipe_errors = {}
        self._mode = None

    def start(self, channels=None):
        with self._lifecycle_lock:
            if self._running:
                self._retry_event.set()
                return
            if channels is not None:
                self.channels = list(channels)
            elif self._follow_config:
                self.channels = callback_channels()
            self.channels = list(dict.fromkeys(str(c or "").strip() for c in self.channels if str(c or "").strip()))
            self._mode = "mixed" if self._legacy_pipe else "socket"
            self._running = True
            self._stop_event = threading.Event()
            self._retry_event = threading.Event()
            CLIENTS.add_callback("__event__", self._on_client_event)
            if self._legacy_pipe:
                self._retry_thread = threading.Thread(
                    target=self._maintain_pipe_listeners, args=(self._stop_event, self._retry_event),
                    name="cfquant-callback-reconnect", daemon=True,
                )
            # TCP has its own connection lifecycle. Keep it separate
            # so an unavailable TCP endpoint cannot stall Pipe listener repair.
            self._thread = threading.Thread(
                target=self._start_tcp_client, args=(self._stop_event, tuple(self.channels)),
                name="cfquant-callback-tcp", daemon=True,
            )
            if self._retry_thread is not None:
                self._retry_thread.start()
            self._thread.start()
            safe_print("cfquant callback listeners started mode=%s channels=%s" % (self._mode, ",".join(self.channels)))

    def close(self):
        with self._lifecycle_lock:
            self._running = False
            self._stop_event.set()
            self._retry_event.set()
            try:
                CLIENTS.remove_callback("__event__", self._on_client_event)
            except Exception:
                pass
            with self._listener_lock:
                for client in self._pipe_clients.values():
                    client.remove_callback("__event__", self._on_channel_event)
                    try:
                        client.close()
                    except Exception:
                        pass
                self._pipe_clients = {}
                self._pipe_errors = {}
                tx, self._tx = self._tx, None
            if tx is not None:
                try:
                    tx.close()
                except Exception:
                    pass
            for thread in (self._retry_thread, self._thread):
                if thread is not None and thread is not threading.current_thread():
                    thread.join(timeout=3.0)
            self._retry_thread = self._thread = None

    def refresh_channels(self, channels):
        channels = channels if channels is not None else callback_channels()
        channels = list(dict.fromkeys(str(c or "").strip() for c in channels if str(c or "").strip()))
        with self._lifecycle_lock:
            if channels == self.channels and self._running:
                # Same configuration does not mean the connections are alive.
                self._retry_event.set()
                return
            self.close()
            self.start(channels=channels)

    def _maintain_pipe_listeners(self, stop_event, retry_event):
        while not stop_event.is_set():
            retry_event.clear()
            try:
                self._start_pipe_clients(stop_event)
            except Exception as error:
                safe_print("cfquant callback listener recovery failed: %s" % error)
                _record_monitor_notification("record_system_error", "callback listener recovery failed: %s" % error,
                                              {"component": "callback_listener"})
            retry_event.wait(self._retry_interval)

    def attach_pipe_client(self, client):
        if client is None:
            return
        try:
            client.add_callback("__event__", self._on_client_event)
        except Exception as e:
            safe_print("callback pipe attach failed: %s" % e)

    def detach_pipe_client(self, client):
        if client is None:
            return
        try:
            client.remove_callback("__event__", self._on_client_event)
        except Exception:
            pass

    def latest(self, since=0, limit=200, bridge_id=None, account_id=None, account_type=None, account_key=None, event_name=None, event_prefix=None, job_id=None):
        bridge_id = normalize_bridge_id(bridge_id) if bridge_id else None
        account_id = str(account_id or "").strip()
        account_type = normalize_account_type(account_type) if account_type not in ("", None) else ""
        account_key = str(account_key or "").strip()
        event_name = str(event_name or "").strip()
        event_prefix = str(event_prefix or "").strip()
        job_id = str(job_id or "").strip()
        with self._lock:
            rows = [row for row in self._events if row.get("seq", 0) > since]
            if bridge_id:
                bridge_ids = account_related_bridge_ids(
                    account_id=account_id,
                    account_type=account_type or None,
                    bridge_id=bridge_id,
                    account_key=account_key,
                ) if (account_id or account_key) else [bridge_id]
                rows = [
                    row
                    for row in rows
                    if normalize_bridge_id(self.event_bridge_id_static(row) or "default") in bridge_ids
                ]
            if account_id:
                rows = [
                    row
                    for row in rows
                    if self._event_account_id(row) == account_id
                ]
            if account_type:
                rows = [
                    row
                    for row in rows
                    if self.event_account_type_static(row) in ("", account_type)
                ]
            if event_name:
                rows = [
                    row
                    for row in rows
                    if str(row.get("event") or "") == event_name
                ]
            if event_prefix:
                rows = [
                    row
                    for row in rows
                    if str(row.get("event") or "").startswith(event_prefix)
                ]
            if job_id:
                rows = [
                    row
                    for row in rows
                    if self.event_job_id_static(row) == job_id
                ]
            return rows[-int(limit):]

    def _loop(self, tx, stop_event):
        while not stop_event.is_set() and getattr(tx, "run_on", True):
            try:
                raw = tx.Q.get(timeout=0.5)
                if stop_event.is_set():
                    return
                event = self._parse(raw)
                if event:
                    self._append(event, source="channel")
            except queue.Empty:
                continue
            except Exception as e:
                if not stop_event.is_set():
                    safe_print("callback listener error: %s" % e)
                    _record_monitor_notification("record_system_error", "callback listener error: %s" % e,
                                                  {"component": "callback_listener"})
                stop_event.wait(0.2)

    def _parse(self, raw):
        if isinstance(raw, bytes):
            raw = raw.decode("utf-8", errors="replace")
        if not isinstance(raw, str):
            return None
        key, value = raw.split("|", 1) if "|" in raw else ("", raw)
        msg = loads_message(raw)
        if isinstance(msg, dict) and msg.get("type") == "event":
            event = dict(msg)
            event["data"] = decode_value(event.get("data"))
            if key:
                event.setdefault("key", key)
            return event
        try:
            payload = json.loads(value)
        except Exception:
            payload = {"raw": value}
        if isinstance(payload, dict):
            payload.setdefault("key", key)
            return payload
        return {"key": key, "data": payload}

    def _append(self, event, source="client"):
        with self._lock:
            self._seq += 1
            row = dict(event)
            meta = row.get("meta") if isinstance(row.get("meta"), dict) else {}
            if not row.get("bridge_id") and meta.get("bridge_id"):
                row["bridge_id"] = meta.get("bridge_id")
            if not row.get("account_id"):
                account_id = self.event_account_id_static(row)
                if account_id:
                    row["account_id"] = account_id
            if not row.get("account_type"):
                account_type = self.event_account_type_static(row)
                if account_type:
                    row["account_type"] = account_type
                else:
                    inferred = self._infer_account_type(row)
                    if inferred:
                        row["account_type"] = inferred
            if row.get("account_id") and row.get("account_type") and row.get("bridge_id") and not row.get("account_key"):
                row["account_key"] = account_key_for(row.get("account_id"), row.get("account_type"), row.get("bridge_id"))
            row["seq"] = self._seq
            row["received_at"] = time.time()
            try:
                RUNTIME_VERSIONS.update_from_event(row)
            except Exception as e:
                safe_print("runtime version report parse failed: %s" % e)
            self._events.append(row)
            if len(self._events) > self.max_events:
                self._events = self._events[-self.max_events:]
        try:
            ACCOUNT_CACHE.update_from_event(row)
        except Exception as e:
            safe_print("account cache callback update failed: %s" % e)
        try:
            TRADING_MONITOR.record_callback(row)
        except Exception as e:
            safe_print("trading monitor callback capture failed: %s" % e)
        _record_monitor_notification("record_callback", row)
        WS_CALLBACKS.broadcast(row)
        if source == "channel":
            self._forward_to_application_route(row)

    def _forward_to_application_route(self, row):
        event = str(row.get("event") or "")
        if not event.startswith("trader:"):
            return
        try:
            APPLICATION_ROUTE._on_client_event(row)
        except Exception as e:
            safe_print("callback event forward to TCP route failed event=%s error=%s" % (event, e))

    def _on_client_event(self, event):
        if not isinstance(event, dict):
            return
        if event.get("type") != "event":
            return
        if not self._legacy_pipe and str(event.get('event') or '').startswith('trader:'):
            # The bridge event channel already delivers these to Web once.
            return
        self._append(event, source="client")

    def _normalize_channel_event(self, event):
        data = event.get("data") if isinstance(event, dict) else None
        if not isinstance(data, dict):
            return event
        if data.get("type") != "event" or not data.get("event"):
            return event
        if event.get("event") and data.get("event") != event.get("event"):
            return event
        if not isinstance(data.get("data"), dict):
            return event
        normalized = dict(data)
        if event.get("client_id") and not normalized.get("client_id"):
            normalized["client_id"] = event.get("client_id")
        if event.get("subscription_id") and not normalized.get("subscription_id"):
            normalized["subscription_id"] = event.get("subscription_id")
        if isinstance(event.get("meta"), dict) and not normalized.get("meta"):
            normalized["meta"] = event.get("meta")
        return normalized

    def _on_channel_event(self, event):
        if not isinstance(event, dict):
            return
        if event.get("type") != "event":
            return
        event = self._normalize_channel_event(event)
        self._append(event, source="channel")

    def _start_tcp_client(self, stop_event, channels):
        if not channels:
            return
        while not stop_event.is_set():
            tx = None
            try:
                if tcp_server_reachable():
                    tx = SocketTransport(TCP_HOST, TCP_PORT, get_cfquant_config()["token"], show=False)
                    with self._listener_lock:
                        if stop_event.is_set():
                            return
                        self._tx = tx
                    tx.start_tx()
                    if stop_event.is_set():
                        return
                    tx.start_txg("@".join(channels))
                    if not stop_event.is_set():
                        safe_print("cfquant callback TCP listener started count=%s channels=%s" % (len(channels), ",".join(channels)))
                        self._loop(tx, stop_event)
            except Exception as e:
                if not stop_event.is_set():
                    safe_print("cfquant callback TCP listener start failed: %s" % e)
            finally:
                with self._listener_lock:
                    if self._tx is tx:
                        self._tx = None
                if tx is not None:
                    try:
                        tx.close()
                    except Exception:
                        pass
            stop_event.wait(self._retry_interval)

    def _start_pipe_clients(self, stop_event):
        from cfquant.pipe_client import PipeRpcClient

        cfg = get_cfquant_config()
        pipe_name = os.environ.get("CFQUANT_PIPE_NAME") or cfg.get("pipe_name") or DEFAULT_PIPE_NAME
        # Bound a background connection attempt so shutdown is responsive even
        # with many bindings whose PipeHub is not available yet.
        connect_timeout_ms = min(int(cfg.get("pipe_connect_timeout_ms") or 3000), 1000)
        timeout = cfg.get("timeout")
        for channel in self.channels:
            with self._listener_lock:
                if stop_event.is_set():
                    return
                client = self._pipe_clients.get(channel)
                created = client is None
                if created:
                    client = PipeRpcClient(
                        pipe_name=pipe_name, request_channel=channel, timeout=timeout,
                        client_id=channel, connect_timeout_ms=connect_timeout_ms,
                    )
                    client.add_callback("__event__", self._on_channel_event)
                try:
                    # start() is idempotent for a live receiver, and reconnects
                    # a disconnected receiver without re-registering callbacks.
                    client.start()
                    self._pipe_clients[channel] = client
                    recovered = self._pipe_errors.pop(channel, None) is not None
                    if created or recovered:
                        safe_print("cfquant callback pipe listener ready channel=%s" % channel)
                except Exception as e:
                    self._pipe_clients.pop(channel, None)
                    try:
                        client.close()
                    except Exception:
                        pass
                    detail = str(e)
                    if self._pipe_errors.get(channel) != detail:
                        safe_print("callback pipe client start failed channel=%s error=%s; will retry" % (channel, e))
                    self._pipe_errors[channel] = detail

    def _event_account_id(self, event):
        return self.event_account_id_static(event)

    @staticmethod
    def event_account_id_static(event):
        data = event.get("data") if isinstance(event, dict) else {}
        candidates = [
            event.get("account_id"),
            data.get("account_id") if isinstance(data, dict) else None,
            data.get("m_strAccountID") if isinstance(data, dict) else None,
            data.get("m_strAccountId") if isinstance(data, dict) else None,
            data.get("m_strAccount") if isinstance(data, dict) else None,
            data.get("m_accountID") if isinstance(data, dict) else None,
        ]
        for value in candidates:
            if value:
                return str(value).strip()
        return ""

    @staticmethod
    def event_account_type_static(event):
        data = event.get("data") if isinstance(event, dict) else {}
        meta = event.get("meta") if isinstance(event, dict) and isinstance(event.get("meta"), dict) else {}
        candidates = [
            event.get("account_type") if isinstance(event, dict) else None,
            meta.get("account_type"),
            data.get("account_type") if isinstance(data, dict) else None,
            data.get("m_nAccountType") if isinstance(data, dict) else None,
            data.get("m_strAccountType") if isinstance(data, dict) else None,
        ]
        for value in candidates:
            if value not in (None, ""):
                try:
                    return normalize_account_type(value)
                except Exception:
                    continue
        return ""

    def _infer_account_type(self, event):
        bridge_id = normalize_bridge_id(self.event_bridge_id_static(event) or DEFAULT_BRIDGE_ID)
        account_id = self.event_account_id_static(event)
        if not account_id:
            return ""
        matches = []
        for config in enabled_account_configs().values():
            if str(config.get("account_id") or "").strip() != account_id:
                continue
            candidate_bridge_ids = [normalize_bridge_id(config.get("bridge_id") or DEFAULT_BRIDGE_ID)]
            if parse_config_bool(config.get("market_routing_enabled"), False):
                market_routes = normalize_market_bridge_config(
                    config.get("market_bridges") or {},
                    account_id=config.get("account_id") or "",
                    account_type=config.get("account_type") or "STOCK",
                    parent_bridge_id=config.get("bridge_id") or DEFAULT_BRIDGE_ID,
                    enabled=True,
                    default_qmt_dir=config.get("qmt_dir") or config.get("python_dir"),
                )
                for route in market_routes.values():
                    child_bridge_id = normalize_bridge_id(route.get("bridge_id") or "")
                    if child_bridge_id and child_bridge_id not in candidate_bridge_ids:
                        candidate_bridge_ids.append(child_bridge_id)
            if bridge_id in candidate_bridge_ids:
                matches.append(normalize_account_type(config.get("account_type") or "STOCK"))
        unique = sorted(set(matches))
        return unique[0] if len(unique) == 1 else ""

    @staticmethod
    def event_bridge_id_static(event):
        if not isinstance(event, dict):
            return ""
        meta = event.get("meta") if isinstance(event.get("meta"), dict) else {}
        data = event.get("data") if isinstance(event.get("data"), dict) else {}
        candidates = [
            event.get("bridge_id"),
            meta.get("bridge_id"),
            data.get("bridge_id"),
        ]
        for value in candidates:
            if value:
                return str(value).strip()
        return ""

    @staticmethod
    def event_job_id_static(event):
        if not isinstance(event, dict):
            return ""
        meta = event.get("meta") if isinstance(event.get("meta"), dict) else {}
        data = event.get("data") if isinstance(event.get("data"), dict) else {}
        candidates = [
            event.get("job_id"),
            event.get("download_job_id"),
            meta.get("job_id"),
            meta.get("download_job_id"),
            data.get("job_id"),
            data.get("download_job_id"),
        ]
        for value in candidates:
            if value:
                return str(value).strip()
        return ""


CALLBACKS = CallbackEventStore()
TRADING_MONITOR = TradingMonitor(os.path.join(RUNTIME_DB_DIR, "trading_monitor.sqlite3"),
    settings_path=os.path.join(RUNTIME_CONFIG_DIR, "trading_monitor.json"),
    account_type_normalizer=normalize_account_type)


def _monitor_notification_heartbeat():
    """Return a small, credential-free snapshot for optional heartbeat notices."""
    snapshot = {"timestamp": time.time()}
    try:
        snapshot["trading_monitor"] = TRADING_MONITOR.health()
    except Exception:
        pass
    pipe_hub = globals().get("PIPE_HUB")
    if pipe_hub is not None:
        try:
            snapshot["pipe_hub"] = pipe_hub.status()
        except Exception:
            pass
    status_monitor = globals().get("STATUS_MONITOR")
    if status_monitor is not None:
        try:
            snapshot["channels"] = {
                bridge_id: status_monitor.latest(bridge_id)
                for bridge_id in current_bridges()
            }
        except Exception:
            pass
    return snapshot


MONITOR_NOTIFICATIONS = MonitorNotificationService(
    os.path.join(RUNTIME_CONFIG_DIR, "monitor_notifications.json"),
    heartbeat_provider=_monitor_notification_heartbeat,
)


def _record_monitor_notification(method, *args, **kwargs):
    service = globals().get("MONITOR_NOTIFICATIONS")
    if service is None:
        return False
    try:
        return bool(getattr(service, method)(*args, **kwargs))
    except Exception as error:
        safe_print("monitor notification event failed method=%s error=%s" % (method, error))
        return False


def refresh_monitor_accounts(configs=None):
    """Publish only binding identities; never expose paths or credentials to monitoring."""
    if configs is None:
        if WEB_CONFIG is not None:
            with WEB_CONFIG._lock:
                refresh_monitor_accounts(WEB_CONFIG.account_configs())
            return
        configs = {}
    accounts = []
    for key, config in configs.items():
        if not isinstance(config, dict) or not config.get('account_id'):
            continue
        bridge = normalize_bridge_id(config.get('bridge_id') or DEFAULT_BRIDGE_ID)
        accounts.append({
            'account_key': str(config.get('account_key') or key),
            'account_id': str(config['account_id']),
            'account_type': normalize_account_type(config.get('account_type')),
            'bridge_id': bridge,
            'bridge_ids': list(dict.fromkeys([bridge] + account_config_market_bridge_ids(config))),
            'display_name': str(config.get('display_name') or config.get('account_name') or ''),
            'binding_enabled': account_config_is_enabled(config),
        })
    TRADING_MONITOR.update_accounts(accounts)


def normalize_optional_path(value):
    value = str(value or "").strip().strip('"').strip("'")
    if not value:
        return ""
    return os.path.abspath(os.path.expandvars(os.path.expanduser(value)))


def normalize_python_executable(value, allow_empty=False):
    raw = str(value or "").strip().strip('"').strip("'")
    if not raw:
        if allow_empty:
            return ""
        raise ValueError("Python executable is required")
    path = normalize_optional_path(raw)
    if os.path.isdir(path):
        candidates = [os.path.join(path, "python.exe"), os.path.join(path, "pythonw.exe"), os.path.join(path, "python")]
        path = next((candidate for candidate in candidates if os.path.isfile(candidate)), path)
    if not os.path.isfile(path):
        raise ValueError("Python executable not found: %s" % raw)
    name = os.path.basename(path).lower()
    if name not in ("python.exe", "pythonw.exe", "python"):
        raise ValueError("path must point to python.exe or a Python executable: %s" % raw)
    return path


def runtime_python_executable():
    # The EXE launches this service with the bundled Python. User preferences
    # select only the SDK installation target, never the application runtime.
    return sys.executable


def install_python_sdk(executable):
    """Install this release in the user's environment before saving its path."""
    if not os.path.isfile(os.path.join(BASE_DIR, "pyproject.toml")):
        raise RuntimeError("当前程序缺少 SDK 安装源，无法安装 CFQuant SDK")
    requirements = _editable_install.run_requirements_install(
        BASE_DIR, python_exe=executable, timeout=SOURCE_EDITABLE_INSTALL_TIMEOUT_SECONDS)
    if not requirements["ok"]:
        raise RuntimeError("CFQuant SDK 依赖检查或安装失败：%s" % requirements["message"])
    result = _editable_install._run_pip_command(
        _editable_install.source_install_args(BASE_DIR, python_exe=executable,
                                               no_deps=os.path.isfile(os.path.join(BASE_DIR, "requirements.txt"))),
        BASE_DIR,
        timeout=SOURCE_EDITABLE_INSTALL_TIMEOUT_SECONDS,
    )
    if not result.get("ok"):
        raise RuntimeError("CFQuant SDK 安装失败：%s" % (result.get("output") or result.get("error") or "pip 安装失败"))
    return result


def cleanup_files_by_age(root_dir, patterns=None, retention_days=LOG_RETENTION_DAYS, recursive=True):
    root_dir = os.path.abspath(root_dir)
    patterns = patterns or ["*"]
    result = {
        "root": root_dir,
        "exists": os.path.isdir(root_dir),
        "patterns": list(patterns),
        "recursive": bool(recursive),
        "scanned_files": 0,
        "kept_files": 0,
        "deleted_files": 0,
        "failed_files": 0,
        "deleted_bytes": 0,
        "errors": [],
    }
    if not result["exists"]:
        return result
    cutoff = time.time() - max(1, int(retention_days)) * 86400
    for current_root, dirs, files in os.walk(root_dir):
        if not recursive:
            dirs[:] = []
        for name in files:
            if not any(fnmatch.fnmatch(name, pattern) for pattern in patterns):
                continue
            path = os.path.join(current_root, name)
            result["scanned_files"] += 1
            try:
                stat_result = os.stat(path)
                if stat_result.st_mtime >= cutoff:
                    result["kept_files"] += 1
                    continue
                size = stat_result.st_size
                os.remove(path)
                result["deleted_files"] += 1
                result["deleted_bytes"] += size
            except Exception as e:
                result["failed_files"] += 1
                if len(result["errors"]) < 100:
                    result["errors"].append("%s: %s" % (path, e))
    return result


def cleanup_cfquant_local_logs(retention_days=LOG_RETENTION_DAYS):
    if os.environ.get("CFQUANT_DATA_ROOT"):
        from cfquant.data_storage import cleanup
        return cleanup(os.environ["CFQUANT_DATA_ROOT"])
    targets = [
        (LOG_DIR, ["*.log", "*.csv", "*.txt"], True),
        (BASE_DIR, ["*.log"], False),
        (os.path.join(BASE_DIR, "log_data"), ["*.log", "*.csv", "*.txt"], True),
        (os.path.join(BASE_DIR, "tx_log"), ["*.log", "*.csv", "*.txt"], True),
    ]
    started = time.time()
    results = [
        cleanup_files_by_age(path, patterns=patterns, retention_days=retention_days, recursive=recursive)
        for path, patterns, recursive in targets
    ]
    return {
        "retention_days": int(retention_days),
        "ran_at": started,
        "ran_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(started)),
        "targets": results,
        "scanned_files": sum(item.get("scanned_files", 0) for item in results),
        "deleted_files": sum(item.get("deleted_files", 0) for item in results),
        "failed_files": sum(item.get("failed_files", 0) for item in results),
        "deleted_bytes": sum(item.get("deleted_bytes", 0) for item in results),
    }


WEB_CONFIG = WebRuntimeConfig(WEB_CONFIG_FILE)
ACCESS_KEYS = ApiAccessStore(
    os.path.join(RUNTIME_CONFIG_DIR, "api_keys.sqlite3"),
    os.path.join(RUNTIME_DIR, "audit", "api_keys.sqlite3"),
)
refresh_monitor_accounts()
UPDATER = None


class JsonReadyResponse(dict):
    """Internal marker: the payload has already passed Web JSON conversion."""


def web_json_bytes(payload):
    if isinstance(payload, JsonReadyResponse):
        try:
            return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")
        except (TypeError, ValueError):
            pass  # A caller may have added an unconverted value after ok().
    return json.dumps(to_jsonable(payload), ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def ok(data=None):
    started = time.perf_counter()
    converted = to_jsonable(data)
    if isinstance(converted, dict) and isinstance(converted.get("timing"), dict):
        converted["timing"].setdefault("web", {})["result_convert_ms"] = round((time.perf_counter() - started) * 1000, 3)
    return JsonReadyResponse(ok=True, data=converted)


def fail(error, status=400):
    result = {"ok": False, "error": versioned_message(error), "status": status, "cfquant_version": CORE_VERSION}
    timing = getattr(error, "market_timing", None)
    if timing is not None:
        result["timing"] = timing
    return result


def is_project_update_trade_write_path(path):
    path = str(path or "")
    return path in PROJECT_UPDATE_TRADE_WRITE_PATHS or path.startswith("/api/cftrader/")


def to_jsonable(value, depth=0):
    if depth > 40:
        return str(value)
    if value is None or isinstance(value, (str, bool)):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, bytes):
        try:
            return value.decode("utf-8")
        except Exception:
            return base64.b64encode(value).decode("ascii")
    if isinstance(value, dict):
        return {
            jsonable_key(key): to_jsonable(row, depth + 1)
            for key, row in value.items()
        }
    if isinstance(value, (list, tuple, set)):
        return [to_jsonable(row, depth + 1) for row in value]

    type_name = value.__class__.__name__
    if type_name == "DataFrame" and hasattr(value, "to_dict"):
        if depth <= 38 and getattr(value.index, "is_unique", False):
            rows = dataframe_numeric_rows(value)
            if rows is not None:
                columns = [jsonable_key(column) for column in value.columns] if rows else []
                return {
                    jsonable_key(index): {
                        column: to_jsonable(cell, depth + 3)
                        for column, cell in zip(columns, row)
                    }
                    for index, row in zip(value.index, rows)
                }
        return to_jsonable(value.to_dict(orient="index"), depth + 1)
    if type_name == "Series" and hasattr(value, "to_dict"):
        return to_jsonable(value.to_dict(), depth + 1)

    if hasattr(value, "item"):
        try:
            item = value.item()
            if item is not value:
                return to_jsonable(item, depth + 1)
        except Exception:
            pass
    if hasattr(value, "tolist") and not isinstance(value, (str, bytes, bytearray)):
        try:
            listed = value.tolist()
            if listed is not value:
                return to_jsonable(listed, depth + 1)
        except Exception:
            pass
    if hasattr(value, "isoformat"):
        try:
            return value.isoformat()
        except Exception:
            pass
    return str(value)


def jsonable_key(value):
    safe = to_jsonable(value)
    if safe is None:
        return ""
    if isinstance(safe, str):
        return safe
    if isinstance(safe, (int, float, bool)):
        return str(safe)
    return str(safe)


def qmt_entry_manual_update_info(entry_files=None, required=False, reason=""):
    entry_files = [str(item) for item in (entry_files or []) if str(item or "").strip()]
    return {
        "required": bool(required),
        "reason": reason or (
            "本次更新包含 QMT 入口脚本变更"
            if required else
            "未检测到 QMT 入口脚本变更"
        ),
        "entry_files": entry_files,
        "message": (
            "QMT 入口启动文件需要用户手动更新后再启动。"
            "QMT 里的入口策略文件通常是加密文件，Web 无法自动覆盖；"
            "请根据当前模式手动更新对应入口文件，然后在 QMT 侧重新启动桥接脚本。"
            if required else
            "本次未检测到 QMT 入口脚本变更；如果只更新了核心包，仍需在 QMT 侧重启正在运行的桥接脚本。"
        ),
        "mode_files": {
            "通用模式": ["CFQUANT_CTYPE_ALL_LOWLAT.py"],
            "极致模式": ["CFQUANT_LITE.py"],
            "高级模式": ["CFQUANT.py", "CFQUANT_TRADE_LOWLAT.py"],
        },
    }


def qmt_restart_required_info(reason="", entry_info=None):
    entry_info = entry_info or qmt_entry_manual_update_info()
    return {
        "required": True,
        "reason": reason or "QMT 核心包已更新",
        "message": (
            "更新已写入文件系统，系统已检查并启动对应 QMT；请登录 QMT，"
            "如果已经登录可以忽略此提示。"
        ),
        "entry_manual_update": entry_info,
    }


def qmt_restart_not_required_info(reason="", entry_info=None):
    entry_info = entry_info or qmt_entry_manual_update_info()
    return {
        "required": False,
        "reason": reason or "未检测到需要 QMT 重启的变更",
        "message": "本次 Web 项目更新未检测到 QMT 入口脚本变更，QMT 侧无需因为本次 Web 更新单独重启。",
        "entry_manual_update": entry_info,
    }


def file_content_equal(path_a, path_b):
    try:
        if not os.path.isfile(path_a) or not os.path.isfile(path_b):
            return False
        if os.path.getsize(path_a) != os.path.getsize(path_b):
            return False
        hash_a = hashlib.sha256()
        hash_b = hashlib.sha256()
        with open(path_a, "rb") as fa, open(path_b, "rb") as fb:
            while True:
                chunk_a = fa.read(1024 * 1024)
                chunk_b = fb.read(1024 * 1024)
                if chunk_a != chunk_b:
                    return False
                if not chunk_a:
                    break
                hash_a.update(chunk_a)
                hash_b.update(chunk_b)
        return hash_a.digest() == hash_b.digest()
    except Exception:
        return False


class UpdateDownloadError(RuntimeError):
    """A remote source is unavailable; another download source may be tried."""


_UPDATE_PROGRESS = threading.local()


@contextmanager
def qmt_update_maintenance():
    """Exclude launches before stopping QMT, through installation and reload handoff."""
    global QMT_UPDATE_OWNER, QMT_UPDATE_DEPTH
    owner = threading.get_ident()
    with QMT_AUTO_LOGIN_LOCK:
        if QMT_UPDATE_OWNER is not None and QMT_UPDATE_OWNER != owner:
            raise ProjectUpdateBusyError("已有更新正在执行，请等待完成")
        QMT_UPDATE_OWNER = owner
        QMT_UPDATE_DEPTH += 1
    try:
        yield
    finally:
        with QMT_AUTO_LOGIN_LOCK:
            QMT_UPDATE_DEPTH -= 1
            if QMT_UPDATE_DEPTH == 0:
                QMT_UPDATE_OWNER = None


def _qmt_update_is_paused():
    with QMT_AUTO_LOGIN_LOCK:
        return QMT_UPDATE_OWNER is not None or bool(WEB_RESTART_REQUEST)


@contextmanager
def _qmt_launch_guard():
    # Hold the same lock used to enter maintenance through process creation.
    with QMT_AUTO_LOGIN_LOCK:
        if _qmt_update_is_paused():
            raise ProjectUpdateBusyError("更新维护期间暂停启动 QMT，请等待更新及服务重启完成")
        yield


@contextmanager
def _web_update_request_guard(path):
    with PROJECT_UPDATER.trade_request(path):
        if path.startswith(("/api/project-updates/", "/api/updates/")):
            with qmt_update_maintenance():
                if path.startswith("/api/updates/"):
                    with PROJECT_UPDATER._operation("qmt-update"):
                        yield
                else:
                    yield
        else:
            yield


def _report_update_progress(**progress):
    callback = getattr(_UPDATE_PROGRESS, "callback", None)
    if callback is not None:
        callback(progress)


def _download_update_archive(request, timeout, source):
    """Stream to staging storage; only network failures permit a source fallback."""
    # Python 3.8-3.10 SpooledTemporaryFile lacks seekable(), which ZipFile
    # requires when opening archive members, even after the spool rolls over.
    # A regular temporary file supports ZIP seeking and keeps memory bounded.
    archive = tempfile.TemporaryFile(mode="w+b")
    try:
        received, digest, started = 0, hashlib.sha256(), time.monotonic()
        _report_update_progress(phase="download", source=source, completed_bytes=0,
                               total_bytes=None, bytes_per_second=0, message="正在连接%s下载源" % source)
        try:
            response = urllib.request.urlopen(request, timeout=timeout)
        except Exception as error:
            raise UpdateDownloadError(str(error) or repr(error)) from error
        with response:
            length = response.headers.get("Content-Length")
            total = int(length) if length and str(length).isdigit() else None
            while True:
                try:
                    chunk = response.read(256 * 1024)
                except Exception as error:
                    raise UpdateDownloadError(str(error) or repr(error)) from error
                if not chunk:
                    break
                archive.write(chunk)
                digest.update(chunk)
                received += len(chunk)
                _report_update_progress(phase="download", source=source, completed_bytes=received,
                    total_bytes=total, bytes_per_second=received / max(0.001, time.monotonic() - started),
                    message="正在从%s下载更新包" % source)
            if not received or (total is not None and received != total):
                raise UpdateDownloadError("下载包不完整：已收到 %s 字节，预期 %s" % (received, total or "未知"))
        archive.seek(0)
        return archive, received, digest.hexdigest()
    except BaseException:
        archive.close()
        raise


class CfquantUpdater(object):
    BACKUP_KEEP = 2

    def __init__(self, config):
        self.config = config
        self._lock = threading.RLock()
        self._remote_cache = {}
        self._remote_lock = threading.RLock()

    def status(self, bridge_id=None, repo_url=None, ref=None):
        bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
        bridge = bridge_config(bridge_id)
        python_dir = normalize_optional_path(bridge.get("python_dir"))
        _bridge, target_specs, missing_trade = self._configured_target_specs(bridge_id)
        qmt_trade_dir = next(
            (spec.get("python_dir") for spec in target_specs if spec.get("role") == "trade"),
            "",
        )
        repo_url = str(repo_url or DEFAULT_UPDATE_REPO_URL).strip()
        ref = str(ref or DEFAULT_UPDATE_REF).strip()
        result = {
            "bridge_id": bridge_id,
            "bridge_name": bridge.get("name") or bridge_id,
            "python_dir": python_dir,
            "qmt_trade_dir": qmt_trade_dir,
            "advanced_mode": bool(qmt_trade_dir or missing_trade),
            "configured": bool(python_dir),
            "ready": False,
            "errors": [],
            "warnings": [],
            "targets": {},
            "secondary_targets": [],
            "backups": [],
            "current_version": "",
            "runtime_version": "",
            "runtime_reported": False,
            "runtime_report": RUNTIME_VERSIONS.latest(bridge_id),
            "file_version": "",
            "latest_qmt_core_version": "",
            "qmt_builtin_version": "",
            "qmt_saved_report": {},
            "qmt_runtime_stale": False,
            "version_source": "",
            "last_update": {},
            "version_status": self._build_version_status(None, "", {}, repo_url, ref),
            "default_repo_url": repo_url,
            "default_official_site_url": DEFAULT_OFFICIAL_SITE_URL,
            "default_ref": ref,
        }
        if not python_dir:
            result["errors"].append("桥接端未设置 QMT 核心目录")
            return result
        try:
            target = self._target_paths(python_dir)
            result["targets"] = target
            result["backups"] = self._list_backups(target["backup_dir"])
            file_version = self._read_version(target["current_core"])
            runtime_report = refresh_runtime_version_report(bridge_id)
            runtime_version = runtime_report.get("version") if runtime_report.get("reported") else ""
            latest_qmt_version = runtime_report.get("version") if runtime_report.get("has_report") else ""
            result["file_version"] = file_version
            result["runtime_report"] = runtime_report
            result["runtime_reported"] = bool(runtime_report.get("reported"))
            result["runtime_version"] = runtime_version
            result["current_version"] = runtime_version
            result["latest_qmt_core_version"] = latest_qmt_version
            result["qmt_builtin_version"] = latest_qmt_version
            result["qmt_saved_report"] = runtime_report if runtime_report.get("has_report") else {}
            result["qmt_runtime_stale"] = bool(runtime_report.get("stale"))
            result["version_source"] = "qmt_runtime" if runtime_version else ""
            result["last_update"] = self._read_install_meta(target["updates_dir"])
            result["version_status"] = self._build_version_status(
                target,
                result["current_version"],
                result["last_update"],
                repo_url,
                ref,
                runtime_report=runtime_report,
                file_version=file_version,
            )
            if not runtime_version:
                result["warnings"].append(runtime_report.get("message") or "未收到 QMT 运行时版本上报，请先运行对应 QMT 桥接脚本后再查看")
            if not os.path.isdir(target["python_dir"]):
                result["errors"].append("QMT 核心目录不存在: %s" % target["python_dir"])
            if not os.path.isdir(target["project_dir"]):
                result["errors"].append("项目目录不存在: %s" % target["project_dir"])
            if not os.path.isdir(target["current_core"]):
                result["errors"].append("核心代码目录不存在: %s" % target["current_core"])
            if os.path.isfile(target["entry_file"]):
                result["entry_file"] = target["entry_file"]
            else:
                result["warnings"].append("未找到 QMT 入口脚本 CFQUANT.py，核心包更新仍可继续")
            for spec in target_specs[1:]:
                secondary_dir = normalize_optional_path(spec.get("python_dir"))
                secondary_status = {
                    "role": spec.get("role") or "trade",
                    "python_dir": secondary_dir,
                    "account_keys": list(spec.get("account_keys") or []),
                    "ready": False,
                    "errors": [],
                }
                if not secondary_dir:
                    secondary_status["errors"].append("高级模式未设置极速交易端 QMT 核心目录")
                else:
                    secondary_target = self._target_paths(secondary_dir)
                    secondary_status.update({
                        "configured_dir": secondary_target.get("configured_dir"),
                        "resolved_python_dir": secondary_target.get("python_dir"),
                        "project_dir": secondary_target.get("project_dir"),
                        "current_core": secondary_target.get("current_core"),
                    })
                    if not os.path.isdir(secondary_target["python_dir"]):
                        secondary_status["errors"].append(
                            "极速交易端 QMT 核心目录不存在: %s" % secondary_target["python_dir"]
                        )
                    if not os.path.isdir(secondary_target["project_dir"]):
                        secondary_status["errors"].append(
                            "极速交易端项目目录不存在: %s" % secondary_target["project_dir"]
                        )
                    if not os.path.isdir(secondary_target["current_core"]):
                        secondary_status["errors"].append(
                            "极速交易端核心代码目录不存在: %s" % secondary_target["current_core"]
                        )
                secondary_status["ready"] = not secondary_status["errors"]
                result["secondary_targets"].append(secondary_status)
                result["errors"].extend(secondary_status["errors"])
            for item in missing_trade:
                result["errors"].append(
                    "高级模式账号 %s 未设置极速交易端 QMT 核心目录"
                    % (item.get("account_id") or item.get("account_key") or "unknown")
                )
            result["ready"] = not result["errors"]
        except Exception as e:
            result["errors"].append(str(e))
        return result

    def update_from_github(self, bridge_id, repo_url, ref=""):
        repo_url = str(repo_url or "").strip()
        ref = str(ref or "").strip()
        if not repo_url:
            raise ValueError("repo_url is required")
        with self._lock:
            with tempfile.TemporaryDirectory(prefix="cfquant_update_") as work_dir:
                source_dir = os.path.join(work_dir, "source")
                fetched = self._fetch_github(repo_url, ref, source_dir)
                return self._install_source(bridge_id, source_dir, {
                    "source": "github",
                    "repo_url": repo_url,
                    "ref": ref,
                    "fetch": fetched,
                })

    def update_from_official(self, bridge_id, site_url="", fallback_repo_url="", fallback_ref=""):
        site_url = normalize_official_site_url(site_url)
        fallback_repo_url = str(fallback_repo_url or DEFAULT_UPDATE_REPO_URL).strip()
        fallback_ref = str(fallback_ref or DEFAULT_UPDATE_REF).strip()
        with self._lock:
            with tempfile.TemporaryDirectory(prefix="cfquant_update_") as work_dir:
                source_dir, meta = self._fetch_update_source(
                    site_url, fallback_repo_url, fallback_ref, work_dir,
                )
                return self._install_source(bridge_id, source_dir, meta)

    def _fetch_update_source(self, site_url, repo_url, ref, work_dir, on_fallback=None):
        # Only remote failures trigger fallback. Installation/rollback and local
        # filesystem errors must never silently switch the selected release.
        source_dir = os.path.join(work_dir, "source")
        _report_update_progress(phase="download", source="官网", message="正在连接官网发布服务")
        try:
            fetched = self._fetch_official_package(site_url, source_dir)
        except UpdateDownloadError as e:
            official_error = str(e) or repr(e)
        else:
            return source_dir, {
                "source": "official_site", "site_url": site_url,
                "fetch": fetched,
            }
        if not repo_url:
            raise UpdateDownloadError("官网下载失败且未配置 GitHub 回退源: %s" % official_error)
        safe_print("official site download failed, fallback to GitHub: %s" % official_error)
        if on_fallback is not None:
            on_fallback(official_error)
        _report_update_progress(phase="download", source="GitHub", fallback_reason=official_error,
                                completed_bytes=0, total_bytes=None, bytes_per_second=0,
                                message="官网下载未成功，已切换到 GitHub")
        source_dir = os.path.join(work_dir, "github_source")
        try:
            fetched = self._fetch_github(repo_url, ref, source_dir)
        except Exception as e:
            raise RuntimeError("官网下载失败: %s；GitHub 回退失败: %s" % (
                official_error, str(e) or repr(e),
            )) from e
        return source_dir, {
            "source": "github_fallback", "repo_url": repo_url, "ref": ref,
            "official_site_error": official_error, "fetch": fetched,
        }

    def update_from_zip(self, bridge_id, filename, content):
        content = content or b""
        if not content:
            raise ValueError("zip content is empty")
        with self._lock:
            with tempfile.TemporaryDirectory(prefix="cfquant_update_") as work_dir:
                zip_path = os.path.join(work_dir, "upload.zip")
                with open(zip_path, "wb") as f:
                    f.write(content)
                source_dir = os.path.join(work_dir, "source")
                self._safe_extract_zip(zip_path, source_dir)
                return self._install_source(bridge_id, source_dir, {
                    "source": "zip",
                    "filename": filename,
                    "size": len(content),
                })

    def install_local_core_to_qmt_dir(
        self,
        qmt_dir,
        bridge_id=None,
        qmt_role="normal",
        account_keys=None,
        source_dir=None,
    ):
        configured_dir = normalize_optional_path(qmt_dir)
        bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
        result = {
            "bridge_id": bridge_id,
            "qmt_role": str(qmt_role or "normal"),
            "account_keys": list(account_keys or []),
            "configured_dir": configured_dir,
            "qmt_dir": configured_dir,
            "python_dir": "",
            "project_dir": "",
            "current_core": "",
            "source_core": "",
            "updated": False,
            "skipped": False,
            "backup": None,
            "removed_backups": [],
            "current_version": "",
            "qmt_restart_required": qmt_restart_not_required_info(
                reason="尚未执行 QMT 核心包自动同步"
            ),
            "error": "",
            "warning": "",
            "message": "",
        }
        if not configured_dir:
            result.update({
                "skipped": True,
                "warning": "QMT 目录未填写，已跳过 cfquant 核心包自动同步",
                "message": "QMT 目录未填写，已跳过 cfquant 核心包自动同步",
            })
            return result

        target = None
        current = ""
        temp_new = ""
        backup = None
        installed = False
        moved_backup = ""
        timings = result["timings_ms"] = {}
        started = time.monotonic()
        stage = "resolve"

        def begin_stage(name, message):
            nonlocal stage, started
            now = time.monotonic()
            timings[stage] = round((now - started) * 1000, 1)
            stage, started = name, now
            _report_update_progress(phase="deploy", message=message, completed_files=None, total_files=None)

        try:
            self._lock.acquire()
            try:
                target = self._target_paths(configured_dir)
                target["bridge_id"] = bridge_id
                target["qmt_role"] = str(qmt_role or "normal")
                target["account_keys"] = list(account_keys or [])
                result.update({
                    "python_dir": target.get("python_dir") or "",
                    "project_dir": target.get("project_dir") or "",
                    "current_core": target.get("current_core") or "",
                    "script_dir": target.get("script_dir") or "",
                    "layout": target.get("layout") or "",
                })
                python_dir = normalize_optional_path(target.get("python_dir"))
                if not python_dir or not os.path.isdir(python_dir):
                    raise RuntimeError("QMT 核心目录不存在: %s" % (python_dir or configured_dir))
                if os.path.basename(os.path.normpath(python_dir)).lower() != "bin.x64":
                    raise RuntimeError(
                        "自动同步仅支持 QMT 的 bin.x64 目录，请填写 QMT 安装目录或 bin.x64: %s"
                        % python_dir
                    )

                source_root = normalize_optional_path(source_dir or BASE_DIR)
                source_core = self._find_source_core(source_root)
                if not source_core:
                    raise RuntimeError("本地项目中未找到 cfquant 核心目录: %s" % source_root)
                self._validate_core_dir(source_core)
                result["source_core"] = source_core

                current = target["current_core"]
                if os.path.isfile(current):
                    raise RuntimeError("目标路径已存在但不是目录: %s" % current)
                begin_stage("compare", "正在比对 QMT 核心文件")
                if self._core_content_equal(source_core, current):
                    result.update({
                        "skipped": True,
                        "current_version": self._read_version(current),
                        "qmt_restart_required": qmt_restart_not_required_info(
                            reason="QMT 核心包已是当前项目版本"
                        ),
                        "message": "QMT 核心包已是当前项目版本，无需重复复制",
                    })
                    return result

                os.makedirs(target["updates_dir"], exist_ok=True)
                os.makedirs(target["backup_dir"], exist_ok=True)
                begin_stage("stage", "正在准备新版 QMT 核心")
                temp_new = os.path.join(
                    target["updates_dir"],
                    "new_core_%s" % uuid.uuid4().hex,
                )
                self._copy_core(source_core, temp_new, report=True)
                self._validate_core_dir(temp_new)
                begin_stage("backup", "正在备份 QMT 旧核心")
                if os.path.isdir(current):
                    destination = os.path.join(target["backup_dir"], self._timestamp() + "_auto_" + uuid.uuid4().hex)
                    try:
                        os.replace(current, destination)
                    except OSError:
                        begin_stage("backup_copy", "正在复制备份 QMT 旧核心")
                        backup = self._backup_current_core(target, label="auto_" + uuid.uuid4().hex)
                        self._remove_tree(current)
                    else:
                        moved_backup = destination
                begin_stage("switch", "正在切换 QMT 核心版本")
                os.replace(temp_new, current)
                installed = True
                if moved_backup:
                    os.utime(moved_backup, None)
                    backup = self._backup_info(moved_backup)
                meta = {
                    "source": "local_account_binding",
                    "reason": "保存账号配置时自动同步 cfquant 核心包",
                    "bridge_id": bridge_id,
                    "qmt_role": str(qmt_role or "normal"),
                }
                self._write_install_meta(target, meta, source_core, backup)
                begin_stage("prune", "正在清理 QMT 历史备份")
                removed = self._prune_backups(target["backup_dir"])
                result.update({
                    "updated": True,
                    "backup": backup,
                    "removed_backups": removed,
                    "current_version": self._read_version(current),
                    "qmt_restart_required": qmt_restart_required_info(
                        reason="QMT 核心包自动同步完成",
                        entry_info=qmt_entry_manual_update_info(
                            reason="账号保存只自动同步 cfquant 核心包，不会覆盖 QMT 入口策略文件"
                        ),
                    ),
                    "message": "cfquant 核心包已自动同步到 %s" % current,
                })
                return result
            except Exception:
                if moved_backup:
                    if installed:
                        os.replace(current, temp_new)
                    os.replace(moved_backup, current)
                elif backup:
                    self._restore_backup_dir(backup, current)
                elif installed:
                    self._remove_tree(current)
                if temp_new:
                    self._remove_tree(temp_new)
                raise
            finally:
                self._lock.release()
                timings[stage] = round((time.monotonic() - started) * 1000, 1)
                if getattr(_UPDATE_PROGRESS, "callback", None) is not None:
                    safe_print("QMT core deploy role=%s timings_ms=%s" % (qmt_role, timings))
        except Exception as e:
            result["error"] = str(e)
            result["qmt_restart_required"] = qmt_restart_not_required_info(
                reason="QMT 核心包自动同步失败"
            )
            result["message"] = "cfquant 核心包自动同步失败: %s" % e
            safe_print(
                "cfquant QMT core auto deploy failed bridge_id=%s role=%s qmt_dir=%s error=%s"
                % (bridge_id, qmt_role, configured_dir, e)
            )
            return result

    def install_local_entry_script_to_qmt_dir(
        self,
        qmt_dir,
        entry_script,
        bridge_id=None,
        qmt_role="normal",
        account_keys=None,
        source_dir=None,
    ):
        """Replace one bound QMT entry script with the current project copy.

        The caller must stop the target QMT before invoking this method.  The
        old file is kept in a per-target entry backup and is restored if the
        replacement fails.
        """
        configured_dir = normalize_optional_path(qmt_dir)
        bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
        entry_script = _normalize_qmt_entry_script_name(entry_script)
        result = {
            "bridge_id": bridge_id,
            "qmt_role": str(qmt_role or "normal"),
            "account_keys": list(account_keys or []),
            "configured_dir": configured_dir,
            "qmt_dir": configured_dir,
            "python_dir": "",
            "script_dir": "",
            "entry_script": entry_script,
            "entry_file": "",
            "updated": False,
            "skipped": False,
            "backup": "",
            "error": "",
            "warning": "",
            "message": "",
        }
        if not configured_dir:
            result.update(
                skipped=True,
                warning="QMT directory is empty; entry script sync was skipped",
                message="QMT directory is empty; entry script sync was skipped",
            )
            return result

        target = None
        source_path = ""
        entry_file = ""
        temp_file = ""
        backup_file = ""
        try:
            with self._lock:
                target = self._target_paths(configured_dir)
                result.update({
                    "python_dir": target.get("python_dir") or "",
                    "script_dir": target.get("script_dir") or "",
                })
                script_dir = normalize_optional_path(target.get("script_dir"))
                if not script_dir or not os.path.isdir(script_dir):
                    raise RuntimeError("QMT entry script directory does not exist: %s" % (script_dir or configured_dir))
                source_root = normalize_optional_path(source_dir or BASE_DIR)
                source_root = self._find_source_project_root(source_root) or source_root
                source_path = os.path.abspath(os.path.join(source_root, "qmt_scripts", *entry_script.split("/")))
                if not os.path.isfile(source_path):
                    raise RuntimeError("QMT entry script not found in update source: %s" % entry_script)
                entry_source = read_entry_source(source_path)
                entry_bytes = Path(source_path).read_bytes()
                if os.path.basename(entry_script).startswith(("CFQUANT_LITE", "CFQUANT_CTYPE_ALL_LOWLAT")):
                    market = os.path.splitext(os.path.basename(entry_script))[0].rsplit("_", 1)[-1]
                    config_name = "cfquant_bridge_config_%s.json" % market if market in ("SH", "SZ") else QMT_BRIDGE_CONFIG_FILENAME
                    config_path = Path(target["python_dir"]) / config_name
                    if config_path.is_file():
                        identity = json.loads(config_path.read_text(encoding="utf-8"))
                        if not isinstance(identity, dict):
                            raise ValueError("QMT account configuration must be a JSON object")
                        identity.pop("managed_strategy", None)
                        entry_bytes = configured_pipe_source(entry_source, identity).replace("\r\n", "\n").replace("\n", "\r\n").encode("gbk")
                entry_file = os.path.abspath(os.path.join(script_dir, os.path.basename(entry_script)))
                result["entry_file"] = entry_file
                if os.path.isfile(entry_file) and Path(entry_file).read_bytes() == entry_bytes:
                    result.update(
                        skipped=True,
                        message="QMT entry script is already the current version",
                    )
                    return result

                entry_backup_dir = os.path.join(target["updates_dir"], "entry_backups")
                os.makedirs(entry_backup_dir, exist_ok=True)
                if os.path.isfile(entry_file):
                    backup_file = os.path.join(
                        entry_backup_dir,
                        "%s_%s_%s" % (
                            self._timestamp(),
                            uuid.uuid4().hex[:8],
                            os.path.basename(entry_script),
                        ),
                    )
                    shutil.copy2(entry_file, backup_file)
                temp_file = os.path.join(
                    script_dir,
                    ".cfquant_entry_%s_%s.tmp" % (uuid.uuid4().hex, os.path.basename(entry_script)),
                )
                Path(temp_file).write_bytes(entry_bytes)
                os.replace(temp_file, entry_file)
                result.update({
                    "updated": True,
                    "backup": backup_file,
                    "source_file": source_path,
                    "message": "QMT entry script synchronized: %s" % entry_file,
                })
                return result
        except Exception as e:
            try:
                if temp_file and os.path.exists(temp_file):
                    os.remove(temp_file)
                if backup_file and os.path.isfile(backup_file) and entry_file:
                    shutil.copy2(backup_file, entry_file)
            except Exception as restore_error:
                safe_print("QMT entry script restore failed: %s" % restore_error)
            result["error"] = str(e)
            result["message"] = "QMT entry script sync failed: %s" % e
            safe_print(
                "cfquant QMT entry sync failed bridge_id=%s role=%s qmt_dir=%s entry=%s error=%s"
                % (bridge_id, qmt_role, configured_dir, entry_script, e)
            )
            return result

    def _rollback_legacy(self, bridge_id, backup_name=None):
        with self._lock:
            target = self._require_ready_target(bridge_id)
            backups = self._list_backups(target["backup_dir"])
            if not backups:
                raise RuntimeError("没有可回滚的备份")
            if backup_name:
                backup_name = os.path.basename(str(backup_name))
                selected = next((row for row in backups if row["name"] == backup_name), None)
                if selected is None:
                    raise RuntimeError("backup not found: %s" % backup_name)
            else:
                selected = backups[0]
            current = target["current_core"]
            rollback_backup = self._backup_current_core(target, label="rollback")
            restored = False
            try:
                if os.path.isdir(current):
                    self._remove_tree(current)
                shutil.copytree(selected["path"], current, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
                restored = True
            except Exception:
                if not restored:
                    self._restore_backup_dir(rollback_backup, current)
                raise
            removed = self._prune_backups(target["backup_dir"])
            entry_info = qmt_entry_manual_update_info(reason="QMT 核心包回滚未检测入口脚本变更")
            return {
                "bridge_id": target["bridge_id"],
                "python_dir": target["python_dir"],
                "restored_backup": selected,
                "rollback_backup": rollback_backup,
                "removed_backups": removed,
                "current_version": self._read_version(current),
                "backups": self._list_backups(target["backup_dir"]),
                "qmt_restart_required": qmt_restart_required_info(
                    reason="QMT 核心包已回滚",
                    entry_info=entry_info,
                ),
                "entry_manual_update": entry_info,
            }

    def rollback(self, bridge_id, backup_name=None):
        with self._lock:
            targets = self._require_ready_targets(bridge_id)
            selected_name = os.path.basename(str(backup_name)) if backup_name else ""
            primary_backups = self._list_backups(targets[0]["backup_dir"])
            if not primary_backups:
                raise RuntimeError("没有可回滚的备份: %s" % targets[0]["python_dir"])
            primary_selected = next(
                (row for row in primary_backups if row["name"] == selected_name),
                None,
            ) if selected_name else primary_backups[0]
            if primary_selected is None:
                raise RuntimeError("backup not found: %s" % selected_name)
            primary_index = primary_backups.index(primary_selected)
            selected_rows = []
            for index, target in enumerate(targets):
                backups = self._list_backups(target["backup_dir"])
                if not backups:
                    raise RuntimeError("没有可回滚的备份: %s" % target["python_dir"])
                if index == 0:
                    selected = primary_selected
                elif selected_name:
                    selected = next(
                        (row for row in backups if row["name"] == selected_name),
                        None,
                    )
                    if selected is None and primary_index < len(backups):
                        selected = backups[primary_index]
                else:
                    selected = backups[0]
                if selected is None:
                    raise RuntimeError(
                        "backup not found for %s: %s" % (target["python_dir"], selected_name)
                    )
                selected_rows.append((target, selected))
            rollback_rows = []
            try:
                for target, selected in selected_rows:
                    current = target["current_core"]
                    rollback_backup = self._backup_current_core(target, label="rollback")
                    try:
                        if os.path.isdir(current):
                            self._remove_tree(current)
                        shutil.copytree(
                            selected["path"],
                            current,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
                        )
                        rollback_rows.append((target, selected, rollback_backup))
                    except Exception:
                        self._restore_backup_dir(rollback_backup, current)
                        raise
            except Exception:
                for target, _selected, rollback_backup in reversed(rollback_rows):
                    self._restore_backup_dir(rollback_backup, target["current_core"])
                raise
            primary_target, primary_selected, primary_rollback = rollback_rows[0]
            target_results = [
                {
                    "qmt_role": target.get("qmt_role") or "normal",
                    "account_keys": list(target.get("account_keys") or []),
                    "python_dir": target["python_dir"],
                    "configured_dir": target.get("configured_dir"),
                    "restored_backup": selected,
                    "rollback_backup": rollback_backup,
                    "current_version": self._read_version(target["current_core"]),
                    "backups": self._list_backups(target["backup_dir"]),
                }
                for target, selected, rollback_backup in rollback_rows
            ]
            removed = []
            for target, _selected, _rollback_backup in rollback_rows:
                removed.extend(self._prune_backups(target["backup_dir"]))
            entry_info = qmt_entry_manual_update_info(
                reason="QMT 核心包回滚未检测入口脚本变更"
            )
            return {
                "bridge_id": primary_target["bridge_id"],
                "python_dir": primary_target["python_dir"],
                "qmt_trade_dir": (
                    targets[1].get("configured_dir") if len(targets) > 1 else ""
                ),
                "restored_backup": primary_selected,
                "rollback_backup": primary_rollback,
                "removed_backups": removed,
                "current_version": self._read_version(primary_target["current_core"]),
                "backups": self._list_backups(primary_target["backup_dir"]),
                "target_results": target_results,
                "qmt_restart_required": qmt_restart_required_info(
                    reason="QMT 核心包已回滚",
                    entry_info=entry_info,
                ),
                "entry_manual_update": entry_info,
            }

    def _target_paths(self, python_dir):
        configured_dir = normalize_optional_path(python_dir)
        python_dir = self._resolve_qmt_core_dir(configured_dir)
        script_dir = self._resolve_qmt_script_dir(configured_dir, python_dir)
        single_project_dir = python_dir
        single_core = os.path.join(python_dir, "cfquant")
        legacy_project_dir = os.path.join(python_dir, "cfquant")
        legacy_core = os.path.join(legacy_project_dir, "cfquant")
        if self._looks_like_core(single_core):
            layout = "single"
            project_dir = single_project_dir
            current_core = single_core
            updates_dir = os.path.join(python_dir, ".cfquant_updates")
        elif self._looks_like_core(legacy_core):
            layout = "nested"
            project_dir = legacy_project_dir
            current_core = legacy_core
            updates_dir = os.path.join(legacy_project_dir, ".updates")
        else:
            layout = "single"
            project_dir = single_project_dir
            current_core = single_core
            updates_dir = os.path.join(python_dir, ".cfquant_updates")
        return {
            "layout": layout,
            "configured_dir": configured_dir,
            "python_dir": python_dir,
            "script_dir": script_dir,
            "project_dir": project_dir,
            "current_core": current_core,
            "updates_dir": updates_dir,
            "backup_dir": os.path.join(updates_dir, "backups"),
            "entry_file": os.path.join(script_dir or python_dir, "CFQUANT.py"),
        }

    def _resolve_qmt_core_dir(self, configured_dir):
        configured_dir = normalize_optional_path(configured_dir)
        if not configured_dir:
            return ""
        base_name = os.path.basename(configured_dir).lower()
        if base_name == "python":
            sibling_bin = os.path.join(os.path.dirname(configured_dir), "bin.x64")
            if os.path.isdir(sibling_bin):
                return sibling_bin
        child_bin = os.path.join(configured_dir, "bin.x64")
        if os.path.isdir(child_bin):
            return child_bin
        return configured_dir

    def _resolve_qmt_script_dir(self, configured_dir, core_dir):
        configured_dir = normalize_optional_path(configured_dir)
        core_dir = normalize_optional_path(core_dir)
        if not configured_dir:
            return ""
        if os.path.basename(configured_dir).lower() == "python":
            return configured_dir
        sibling_python = os.path.join(os.path.dirname(core_dir or configured_dir), "python")
        if os.path.isdir(sibling_python):
            return sibling_python
        child_python = os.path.join(configured_dir, "python")
        if os.path.isdir(child_python):
            return child_python
        return configured_dir

    def _path_key(self, path):
        path = normalize_optional_path(path)
        if not path:
            return ""
        return os.path.normcase(os.path.abspath(os.path.normpath(path)))

    def _configured_target_specs(self, bridge_id):
        bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
        bridge = bridge_config(bridge_id)
        primary_dir = normalize_optional_path(bridge.get("python_dir"))
        specs = [{
            "role": "normal",
            "python_dir": primary_dir,
            "account_keys": [],
        }]
        missing_trade = []
        configs = self.config.account_configs() if self.config is not None else {}
        seen_dirs = {self._path_key(primary_dir)} if primary_dir else set()
        for account_key, row in configs.items():
            if not isinstance(row, dict):
                continue
            if normalize_bridge_id(row.get("bridge_id") or DEFAULT_BRIDGE_ID) != bridge_id:
                continue
            if row.get("enabled", True) is False:
                continue
            if not is_advanced_transport_mode(row.get("mode") or "ctypes"):
                continue
            trade_dir = normalize_optional_path(
                row.get("qmt_trade_dir")
                or row.get("trade_qmt_dir")
                or row.get("advanced_qmt_dir")
                or row.get("qmt_trade_core_dir")
            )
            if not trade_dir:
                missing_trade.append({
                    "account_key": str(account_key or ""),
                    "account_id": str(row.get("account_id") or ""),
                })
                continue
            trade_key = self._path_key(trade_dir)
            if trade_key in seen_dirs:
                if trade_key == self._path_key(primary_dir):
                    missing_trade.append({
                        "account_key": str(account_key or ""),
                        "account_id": str(row.get("account_id") or ""),
                        "reason": "trade directory is the same as normal directory",
                    })
                else:
                    for spec in specs:
                        if self._path_key(spec.get("python_dir")) == trade_key:
                            spec.setdefault("account_keys", []).append(str(account_key or ""))
                            break
                continue
            seen_dirs.add(trade_key)
            specs.append({
                "role": "trade",
                "python_dir": trade_dir,
                "account_keys": [str(account_key or "")],
                "account_id": str(row.get("account_id") or ""),
            })
        return bridge, specs, missing_trade

    def _require_ready_targets(self, bridge_id):
        bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
        _bridge, specs, missing_trade = self._configured_target_specs(bridge_id)
        if not specs or not specs[0].get("python_dir"):
            raise RuntimeError("桥接端未设置 QMT 核心目录")
        if missing_trade:
            accounts = ", ".join(
                item.get("account_id") or item.get("account_key") or "unknown"
                for item in missing_trade
            )
            raise RuntimeError("高级模式需要设置独立的极速交易端 QMT 核心目录: %s" % accounts)
        targets = []
        for spec in specs:
            target = self._target_paths(spec.get("python_dir"))
            target["bridge_id"] = bridge_id
            target["qmt_role"] = spec.get("role") or "normal"
            target["account_keys"] = list(spec.get("account_keys") or [])
            target["account_id"] = spec.get("account_id") or ""
            if not os.path.isdir(target["python_dir"]):
                raise RuntimeError("QMT 核心目录不存在: %s" % target["python_dir"])
            if not os.path.isdir(target["project_dir"]):
                raise RuntimeError("项目目录不存在: %s" % target["project_dir"])
            if not os.path.isdir(target["current_core"]):
                raise RuntimeError("核心代码目录不存在: %s" % target["current_core"])
            targets.append(target)
        return targets

    def _require_ready_target(self, bridge_id):
        return self._require_ready_targets(bridge_id)[0]

    def _require_ready_target_legacy(self, bridge_id):
        bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
        bridge = bridge_config(bridge_id)
        python_dir = normalize_optional_path(bridge.get("python_dir"))
        if not python_dir:
            raise RuntimeError("桥接端未设置 QMT 核心目录")
        target = self._target_paths(python_dir)
        target["bridge_id"] = bridge_id
        if not os.path.isdir(target["python_dir"]):
            raise RuntimeError("QMT 核心目录不存在: %s" % target["python_dir"])
        if not os.path.isdir(target["project_dir"]):
            raise RuntimeError("项目目录不存在: %s" % target["project_dir"])
        if not os.path.isdir(target["current_core"]):
            raise RuntimeError("核心代码目录不存在: %s" % target["current_core"])
        return target

    def _install_source_legacy(self, bridge_id, source_dir, meta):
        target = self._require_ready_target(bridge_id)
        source_core = self._find_source_core(source_dir)
        if not source_core:
            raise RuntimeError("源码中未找到 cfquant 核心目录")
        self._validate_core_dir(source_core)
        entry_info = self._entry_update_info(source_dir)
        os.makedirs(target["backup_dir"], exist_ok=True)
        backup = self._backup_current_core(target)
        temp_new = os.path.join(target["updates_dir"], "new_core_%s" % self._timestamp())
        current = target["current_core"]
        installed = False
        try:
            self._copy_core(source_core, temp_new)
            if os.path.isdir(current):
                self._remove_tree(current)
            os.replace(temp_new, current)
            installed = True
            self._write_install_meta(target, meta, source_core, backup)
            removed = self._prune_backups(target["backup_dir"])
            return {
                "bridge_id": target["bridge_id"],
                "layout": target.get("layout"),
                "python_dir": target["python_dir"],
                "updated": True,
                "source": meta,
                "source_core": source_core,
                "backup": backup,
                "removed_backups": removed,
                "current_version": self._read_version(current),
                "backups": self._list_backups(target["backup_dir"]),
                "qmt_restart_required": qmt_restart_required_info(
                    reason="QMT 核心包已更新",
                    entry_info=entry_info,
                ),
                "entry_manual_update": entry_info,
            }
        except Exception:
            if not installed:
                self._remove_tree(temp_new)
            else:
                self._remove_tree(temp_new)
            self._restore_backup_dir(backup, current)
            raise

    def _install_source(self, bridge_id, source_dir, meta):
        targets = self._require_ready_targets(bridge_id)
        source_core = self._find_source_core(source_dir)
        if not source_core:
            raise RuntimeError("源码中未找到 cfquant 核心目录")
        self._validate_core_dir(source_core)
        entry_info = self._entry_update_info(source_dir)
        target_results = []
        completed = []
        try:
            for target in targets:
                _report_update_progress(phase="install", completed_files=len(completed), total_files=len(targets),
                                        message="正在备份并安装 QMT 核心包")
                os.makedirs(target["backup_dir"], exist_ok=True)
                backup = self._backup_current_core(target)
                temp_new = os.path.join(
                    target["updates_dir"],
                    "new_core_%s_%s" % (self._timestamp(), target.get("qmt_role") or "normal"),
                )
                current = target["current_core"]
                try:
                    self._copy_core(source_core, temp_new)
                    if os.path.isdir(current):
                        self._remove_tree(current)
                    os.replace(temp_new, current)
                    self._write_install_meta(target, meta, source_core, backup)
                    removed = self._prune_backups(target["backup_dir"])
                    result = {
                        "qmt_role": target.get("qmt_role") or "normal",
                        "account_keys": list(target.get("account_keys") or []),
                        "bridge_id": target["bridge_id"],
                        "layout": target.get("layout"),
                        "python_dir": target["python_dir"],
                        "configured_dir": target.get("configured_dir"),
                        "updated": True,
                        "source": meta,
                        "source_core": source_core,
                        "backup": backup,
                        "removed_backups": removed,
                        "current_version": self._read_version(current),
                        "backups": self._list_backups(target["backup_dir"]),
                    }
                    target_results.append(result)
                    completed.append((target, backup))
                    _report_update_progress(phase="install", completed_files=len(completed), total_files=len(targets),
                                            message="正在安装 QMT 核心包")
                except Exception:
                    self._remove_tree(temp_new)
                    self._restore_backup_dir(backup, current)
                    raise
        except Exception:
            for target, backup in reversed(completed):
                self._restore_backup_dir(backup, target["current_core"])
            raise
        primary = target_results[0]
        return {
            "bridge_id": primary["bridge_id"],
            "layout": primary.get("layout"),
            "python_dir": primary["python_dir"],
            "qmt_trade_dir": (
                targets[1].get("configured_dir") if len(targets) > 1 else ""
            ),
            "updated": True,
            "updated_targets": [row.get("python_dir") for row in target_results],
            "target_results": target_results,
            "source": meta,
            "source_core": source_core,
            "backup": primary["backup"],
            "removed_backups": primary["removed_backups"],
            "current_version": primary["current_version"],
            "backups": primary["backups"],
            "qmt_restart_required": qmt_restart_required_info(
                reason="QMT 核心包已更新",
                entry_info=entry_info,
            ),
            "entry_manual_update": entry_info,
        }

    def _build_version_status(self, target, current_version, last_update, repo_url, ref, runtime_report=None, file_version=""):
        current = self._current_version_info(target, current_version, last_update, runtime_report=runtime_report, file_version=file_version)
        remote = self._remote_version_info(repo_url, ref)
        matches_remote = None
        compare_version = current.get("runtime_version") or current.get("latest_qmt_core_version") or ""
        version_comparison = _compare_project_versions(compare_version, remote.get("version"))
        runtime_comparison = _compare_project_versions(current.get("runtime_version"), remote.get("version"))
        saved_qmt_comparison = _compare_project_versions(current.get("latest_qmt_core_version"), remote.get("version"))
        file_comparison = _compare_project_versions(current.get("file_version"), remote.get("version"))
        current_commit = (current.get("commit") or "").lower()
        remote_commit = (remote.get("commit") or "").lower()
        if current_commit and remote_commit:
            matches_remote = current_commit == remote_commit
        elif remote.get("version") and compare_version:
            matches_remote = version_comparison == "same"
        return {
            "current": current,
            "remote": remote,
            "matches_remote": matches_remote,
            "comparison": version_comparison,
            "runtime_comparison": runtime_comparison,
            "saved_qmt_comparison": saved_qmt_comparison,
            "file_comparison": file_comparison,
            "compare_version": compare_version,
            "compare_source": "qmt_runtime" if current.get("runtime_version") else ("qmt_saved_report" if current.get("latest_qmt_core_version") else ""),
        }

    def _current_version_info(self, target, current_version, last_update, runtime_report=None, file_version=""):
        last_update = last_update if isinstance(last_update, dict) else {}
        runtime_report = runtime_report if isinstance(runtime_report, dict) else {}
        source = last_update.get("source") if isinstance(last_update.get("source"), dict) else {}
        fetch = source.get("fetch") if isinstance(source.get("fetch"), dict) else {}
        commit = str(fetch.get("commit") or source.get("commit") or last_update.get("commit") or "").strip()
        source_name = "last_update" if commit else ""
        if not commit and target:
            commit = self._git_commit_near(target.get("project_dir") or target.get("python_dir") or "")
            if commit:
                source_name = "git"
        updated_at_text = str(last_update.get("updated_at_text") or "").strip()
        runtime_version = str(current_version or "").strip()
        runtime_reported = bool(runtime_report.get("reported") and runtime_report.get("version"))
        latest_qmt_core_version = str(runtime_report.get("version") or "").strip() if runtime_report.get("has_report") else ""
        return {
            "version": runtime_version,
            "runtime_version": runtime_version,
            "runtime_reported": runtime_reported,
            "runtime_report": runtime_report,
            "file_version": str(file_version or "").strip(),
            "latest_qmt_core_version": latest_qmt_core_version,
            "qmt_builtin_version": latest_qmt_core_version,
            "qmt_saved_reported_at_text": runtime_report.get("reported_at_text") or "",
            "qmt_runtime_stale": bool(runtime_report.get("stale")),
            "commit": commit,
            "short_commit": self._short_commit(commit),
            "source": "qmt_runtime" if runtime_reported else source_name,
            "updated_at_text": updated_at_text,
            "message": (
                "QMT 运行时版本已上报"
                if runtime_reported else
                (runtime_report.get("message") or "未收到 QMT 运行时版本上报，请先运行对应 QMT 桥接脚本后再查看")
            ),
        }

    def _remote_version_info(self, repo_url, ref):
        repo_url = str(repo_url or "").strip()
        ref = str(ref or "").strip()
        site_url = normalize_official_site_url()
        cache_key = "%s#%s#%s" % (site_url, repo_url, ref)
        now = time.time()
        with self._remote_lock:
            cached = self._remote_cache.get(cache_key)
            if cached and now - float(cached.get("checked_at") or 0) < UPDATE_REMOTE_CACHE_SECONDS:
                result = dict(cached)
                result["cached"] = True
                return result
        result = {
            "repo_url": repo_url,
            "ref": ref,
            "remote_ref": "",
            "version": "",
            "core_version": "",
            "web_version": "",
            "commit": "",
            "short_commit": "",
            "checked_at": now,
            "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
            "cached": False,
            "error": "",
            "source": "",
            "site_url": site_url,
            "download_url": "",
            "sha256": "",
            "fallback_error": "",
        }
        try:
            release = official_release_info(site_url)
            core_version = str(release.get("core_version") or release.get("version") or "")
            result.update({
                "version": core_version,
                "core_version": core_version,
                "web_version": str(release.get("web_version") or ""),
                "source": "cfquant.org",
                "download_url": str(release.get("download_url") or ""),
                "sha256": str(release.get("sha256") or ""),
                "checked_at": now,
                "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
                "error": "" if release.get("version") else "官网未返回版本号",
            })
        except Exception as e:
            result["fallback_error"] = str(e) or repr(e)
        if result.get("error") or not result.get("version"):
            if not repo_url:
                result["error"] = "官网不可用且未配置 GitHub 仓库: %s" % (result.get("fallback_error") or "")
            else:
                result.update(self._github_remote_version_info(repo_url, ref, now, result.get("fallback_error") or ""))
        with self._remote_lock:
            self._remote_cache[cache_key] = dict(result)
        return result

    def _github_remote_version_info(self, repo_url, ref, now, official_error=""):
        result = {
            "repo_url": repo_url,
            "ref": ref,
            "remote_ref": "",
            "version": "",
            "commit": "",
            "short_commit": "",
            "checked_at": now,
            "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
            "cached": False,
            "error": "",
            "source": "github",
            "site_url": normalize_official_site_url(),
            "download_url": "",
            "sha256": "",
            "fallback_error": official_error,
        }
        if not repo_url:
            result["error"] = "未配置 GitHub 仓库"
            return result
        errors = []

        # Use GitHub's public HTTPS API first. A Windows ``git ls-remote``
        # call can invoke Git Credential Manager and open a login dialog even
        # though this check only needs public metadata.
        api_result, api_error = self._github_api_version_info(repo_url, ref, now)
        if api_result:
            return api_result
        if api_error:
            errors.append("github api: %s" % api_error)

        git_env = _noninteractive_git_env()
        for ref_name in self._remote_ref_candidates(ref):
            try:
                completed = subprocess.run(
                    [
                        "git",
                        "-c", "credential.interactive=false",
                        "-c", "credential.guiPrompt=false",
                        "ls-remote", repo_url, ref_name,
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=UPDATE_REMOTE_TIMEOUT_SECONDS,
                    stdin=subprocess.DEVNULL,
                    env=git_env,
                    **_hidden_subprocess_kwargs()
                )
                output = (completed.stdout or "").strip()
                if completed.returncode == 0 and output:
                    first = output.splitlines()[0].split()
                    if first:
                        result["commit"] = first[0]
                        result["short_commit"] = self._short_commit(first[0])
                        result["remote_ref"] = first[1] if len(first) > 1 else ref_name
                        result["source"] = "github"
                        break
                message = (completed.stderr or completed.stdout or "").strip()
                errors.append("%s: %s" % (ref_name, message or ("exit %s" % completed.returncode)))
            except Exception as e:
                errors.append("%s: %s" % (ref_name, str(e) or repr(e)))
        if not result["commit"]:
            result["error"] = "; ".join(errors) or "未获取到远端版本"
        return result

    def _github_api_version_info(self, repo_url, ref, now):
        """Query a public GitHub commit without starting Git."""
        parsed = urllib.parse.urlsplit(str(repo_url or "").strip())
        host = (parsed.hostname or "").lower()
        if host not in ("github.com", "www.github.com"):
            return None, ""
        path = (parsed.path or "").strip("/")
        if path.lower().endswith(".git"):
            path = path[:-4].rstrip("/")
        parts = [urllib.parse.unquote(item) for item in path.split("/") if item]
        if len(parts) != 2 or not all(parts):
            return None, "GitHub repository URL is invalid"

        api_ref = str(ref or "").strip()
        if api_ref.endswith("^{}"):
            api_ref = api_ref[:-3]
        for prefix in ("refs/heads/", "refs/tags/"):
            if api_ref.startswith(prefix):
                api_ref = api_ref[len(prefix):]
                break
        api_ref = api_ref or "HEAD"
        api_url = "https://api.github.com/repos/%s/%s/commits/%s" % (
            urllib.parse.quote(parts[0], safe=""),
            urllib.parse.quote(parts[1], safe=""),
            urllib.parse.quote(api_ref, safe=""),
        )
        try:
            request = urllib.request.Request(
                api_url,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": "cfquant-web/%s" % current_core_version(),
                },
                method="GET",
            )
            with urllib.request.urlopen(request, timeout=UPDATE_REMOTE_TIMEOUT_SECONDS) as response:
                payload = json.loads(response.read(1024 * 1024).decode("utf-8", errors="replace"))
            commit = str(payload.get("sha") or "").strip()
            if not commit:
                return None, "GitHub API returned no commit"
            return {
                "repo_url": repo_url,
                "ref": ref,
                "remote_ref": ref or api_ref,
                "version": "",
                "commit": commit,
                "short_commit": self._short_commit(commit),
                "checked_at": now,
                "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
                "cached": False,
                "error": "",
                "source": "github_api",
                "site_url": normalize_official_site_url(),
                "download_url": "",
                "sha256": "",
                "fallback_error": "",
            }, ""
        except Exception as e:
            return None, str(e) or repr(e)

    def _remote_ref_candidates(self, ref):
        ref = str(ref or "").strip()
        if not ref:
            return ["HEAD"]
        candidates = []
        if ref.startswith("refs/"):
            candidates.append(ref)
        else:
            candidates.extend(["refs/heads/%s" % ref, "refs/tags/%s^{}" % ref, "refs/tags/%s" % ref, ref])
        result = []
        for item in candidates:
            if item not in result:
                result.append(item)
        return result

    def _git_commit_near(self, path):
        path = normalize_optional_path(path)
        if not path:
            return ""
        current = os.path.abspath(path)
        if os.path.isfile(current):
            current = os.path.dirname(current)
        for _ in range(8):
            if os.path.isdir(os.path.join(current, ".git")):
                try:
                    completed = subprocess.run(
                        ["git", "-C", current, "rev-parse", "HEAD"],
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        text=True,
                        encoding="utf-8",
                        errors="replace",
                        timeout=10,
                        stdin=subprocess.DEVNULL,
                        env=_noninteractive_git_env(),
                        **_hidden_subprocess_kwargs()
                    )
                    if completed.returncode == 0:
                        return (completed.stdout or "").strip()
                except Exception:
                    return ""
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
        return ""

    def _short_commit(self, commit):
        commit = str(commit or "").strip()
        return commit[:7] if len(commit) >= 7 else commit

    def _fetch_github(self, repo_url, ref, output_dir):
        # Interactive updates use archive streaming so progress reflects bytes
        # received instead of waiting silently for a buffered git subprocess.
        if getattr(_UPDATE_PROGRESS, "callback", None) is not None:
            return self._fetch_github_zip(repo_url, ref, output_dir)
        errors = []
        clone_cmd = [
            "git",
            "-c", "credential.interactive=false",
            "-c", "credential.guiPrompt=false",
            "clone", "--depth", "1",
        ]
        if ref:
            clone_cmd.extend(["--branch", ref])
        clone_cmd.extend([repo_url, output_dir])
        try:
            completed = subprocess.run(
                clone_cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                stdin=subprocess.DEVNULL,
                env=_noninteractive_git_env(),
                **_hidden_subprocess_kwargs()
            )
            if completed.returncode == 0:
                return {
                    "method": "git",
                    "commit": self._git_current_commit(output_dir),
                    "stdout": completed.stdout[-1000:],
                    "stderr": completed.stderr[-1000:],
                }
            git_error = (completed.stderr or completed.stdout or "").strip()
            errors.append("git clone: %s" % (git_error or ("exit %s" % completed.returncode)))
            safe_print("git clone failed: %s" % git_error)
        except Exception as e:
            message = str(e) or repr(e)
            errors.append("git clone: %s" % message)
            safe_print("git clone unavailable: %s" % message)
        # This is a dedicated temporary source directory. A failed clone may
        # leave files behind; do not mix them into the subsequent ZIP source.
        self._remove_tree(output_dir)
        return self._fetch_github_zip(repo_url, ref, output_dir, errors)

    def _fetch_github_zip(self, repo_url, ref, output_dir, errors=None):
        errors = list(errors or [])
        owner, repo = self._parse_github_repo(repo_url)
        owner_q = urllib.parse.quote(owner)
        repo_q = urllib.parse.quote(repo)
        if ref:
            ref_q = urllib.parse.quote(ref)
            candidates = [
                ("zip-codeload-heads", "https://codeload.github.com/%s/%s/zip/refs/heads/%s" % (owner_q, repo_q, ref_q)),
                ("zip-codeload-tags", "https://codeload.github.com/%s/%s/zip/refs/tags/%s" % (owner_q, repo_q, ref_q)),
                ("zip-heads", "https://github.com/%s/%s/archive/refs/heads/%s.zip" % (owner_q, repo_q, ref_q)),
                ("zip-tags", "https://github.com/%s/%s/archive/refs/tags/%s.zip" % (owner_q, repo_q, ref_q)),
            ]
        else:
            candidates = [
                ("zip-codeload-main", "https://codeload.github.com/%s/%s/zip/refs/heads/main" % (owner_q, repo_q)),
                ("zip-codeload-master", "https://codeload.github.com/%s/%s/zip/refs/heads/master" % (owner_q, repo_q)),
                ("zip-main", "https://github.com/%s/%s/archive/refs/heads/main.zip" % (owner_q, repo_q)),
                ("zip-master", "https://github.com/%s/%s/archive/refs/heads/master.zip" % (owner_q, repo_q)),
            ]
        for method, archive_url in candidates:
            try:
                return self._download_github_archive(archive_url, output_dir, method)
            except UpdateDownloadError as e:
                errors.append("%s %s: %s" % (method, archive_url, str(e) or repr(e)))
        raise UpdateDownloadError("GitHub fetch failed: %s" % "; ".join(errors))

    def _fetch_official_package(self, site_url, output_dir):
        try:
            release = official_release_info(site_url)
            download_url = str(release.get("download_url") or "").strip()
            if not download_url:
                raise RuntimeError("官网未返回项目包下载地址")
            request = urllib.request.Request(
                download_url,
                headers={"User-Agent": "cfquant-updater/%s" % current_core_version()},
            )
        except Exception as e:
            raise UpdateDownloadError("官网发布信息或包下载失败: %s" % (str(e) or repr(e))) from e
        archive, received, actual_sha256 = _download_update_archive(request, 90, "官网")
        # Extract directly into the dedicated staging directory. Moving freshly
        # extracted directories with os.replace can fail on Windows (WinError 5).
        # The archive stays outside that tree, so names in it cannot overwrite it.
        with archive:
            _report_update_progress(phase="verify", message="正在校验官网下载包")
            expected_sha256 = str(release.get("sha256") or "").strip().lower()
            if expected_sha256 and actual_sha256.lower() != expected_sha256:
                raise RuntimeError("官网包 SHA256 校验失败")
            self._safe_extract_zip(archive, output_dir)
        return {
            "method": "official-site-zip",
            "site_url": normalize_official_site_url(site_url),
            "url": download_url,
            "version": str(release.get("version") or ""),
            "bytes": received,
            "sha256": actual_sha256,
            "release": {
                "title": release.get("title") or "",
                "version": release.get("version") or "",
                "updated_at": release.get("updated_at") or "",
                "channel": release.get("channel") or "",
            },
        }

    def _git_current_commit(self, repo_dir):
        try:
            completed = subprocess.run(
                ["git", "-C", repo_dir, "rev-parse", "HEAD"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=10,
                stdin=subprocess.DEVNULL,
                env=_noninteractive_git_env(),
                **_hidden_subprocess_kwargs()
            )
            if completed.returncode == 0:
                return (completed.stdout or "").strip()
        except Exception:
            pass
        return ""

    def _download_github_archive(self, url, output_dir, method):
        req = urllib.request.Request(url, headers={"User-Agent": "cfquant-updater"})
        archive, received, digest = _download_update_archive(req, 60, "GitHub")
        with archive:
            self._safe_extract_zip(archive, output_dir)
        return {"method": method, "url": url, "bytes": received, "sha256": digest}

    def _parse_github_repo(self, repo_url):
        value = str(repo_url or "").strip()
        value = re.sub(r"\.git$", "", value)
        patterns = [
            r"github\.com[:/]+([^/\s]+)/([^/\s#?]+)",
            r"^([^/\s]+)/([^/\s#?]+)$",
        ]
        for pattern in patterns:
            match = re.search(pattern, value)
            if match:
                return match.group(1), match.group(2)
        raise ValueError("无法识别 GitHub 仓库地址: %s" % repo_url)

    def _safe_extract_zip(self, zip_path, output_dir):
        os.makedirs(output_dir, exist_ok=True)
        root = os.path.abspath(output_dir)
        with zipfile.ZipFile(zip_path, "r") as zf:
            for info in zf.infolist():
                name = info.filename.replace("\\", "/")
                if not name or name.endswith("/"):
                    continue
                if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
                    raise RuntimeError("zip contains absolute path: %s" % info.filename)
                target = os.path.abspath(os.path.join(root, name))
                if not target.startswith(root + os.sep) and target != root:
                    raise RuntimeError("zip path escapes target: %s" % info.filename)
            entries = zf.infolist()
            _report_update_progress(phase="extract", message="正在解压更新包", completed_files=0, total_files=len(entries))
            for index, info in enumerate(entries, 1):
                zf.extract(info, root)
                _report_update_progress(phase="extract", message="正在解压更新包", completed_files=index, total_files=len(entries))

    def _find_source_core(self, source_dir):
        source_dir = os.path.abspath(source_dir)
        candidates = [
            os.path.join(source_dir, "cfquant", "cfquant"),
            os.path.join(source_dir, "cfquant"),
        ]
        for candidate in candidates:
            if self._looks_like_core(candidate):
                return os.path.abspath(candidate)
        for root, dirs, files in os.walk(source_dir):
            if ".git" in dirs:
                dirs.remove(".git")
            if "__pycache__" in dirs:
                dirs.remove("__pycache__")
            if self._looks_like_core(root):
                parent = os.path.basename(os.path.dirname(root)).lower()
                base = os.path.basename(root).lower()
                if base == "cfquant" and parent == "cfquant":
                    return os.path.abspath(root)
        for root, dirs, files in os.walk(source_dir):
            if ".git" in dirs:
                dirs.remove(".git")
            if "__pycache__" in dirs:
                dirs.remove("__pycache__")
            if self._looks_like_core(root):
                return os.path.abspath(root)
        return ""

    def _find_source_project_root(self, source_dir):
        source_dir = os.path.abspath(source_dir)
        if self._looks_like_project_root(source_dir):
            return source_dir
        for root, dirs, files in os.walk(source_dir):
            if ".git" in dirs:
                dirs.remove(".git")
            if "__pycache__" in dirs:
                dirs.remove("__pycache__")
            if self._looks_like_project_root(root):
                return os.path.abspath(root)
        return ""

    def _looks_like_project_root(self, path):
        return (
            os.path.isfile(os.path.join(path, "cfquant_web_server.py"))
            and os.path.isdir(os.path.join(path, "qmt_scripts"))
            and self._looks_like_core(os.path.join(path, "cfquant"))
        )

    def _entry_update_info(self, source_dir):
        project_root = self._find_source_project_root(source_dir)
        if not project_root:
            return qmt_entry_manual_update_info(reason="更新源未包含 QMT 入口脚本目录")
        changed = []
        available = []
        for filename in QMT_ENTRY_SCRIPT_NAMES:
            source_path = os.path.join(project_root, "qmt_scripts", filename)
            if not os.path.isfile(source_path):
                continue
            available.append(filename)
            local_path = os.path.join(BASE_DIR, "qmt_scripts", filename)
            if not file_content_equal(source_path, local_path):
                changed.append(filename)
        return qmt_entry_manual_update_info(
            entry_files=changed,
            required=bool(changed),
            reason=(
                "更新源中的 QMT 入口脚本与当前项目不一致"
                if changed else
                "更新源包含 QMT 入口脚本，但与当前项目一致"
                if available else
                "更新源未包含 QMT 入口脚本"
            ),
        )

    def _looks_like_core(self, path):
        if not os.path.isdir(path):
            return False
        required = ["__init__.py", "client.py", "protocol.py"]
        return all(os.path.isfile(os.path.join(path, name)) for name in required)

    def _validate_core_dir(self, path):
        if not self._looks_like_core(path):
            raise RuntimeError("核心目录结构不完整: %s" % path)
        entries = os.listdir(path)
        if any(name in entries for name in QMT_ENTRY_SCRIPT_NAMES):
            raise RuntimeError("源码核心目录包含入口脚本，已拒绝覆盖")

    def _copy_core(self, source_core, target_core, report=False):
        self._remove_tree(target_core)
        completed = 0

        def copy_file(source, destination):
            nonlocal completed
            copied = shutil.copy2(source, destination)
            completed += 1
            _report_update_progress(phase="deploy", completed_files=completed, total_files=None,
                                    message="正在准备 QMT 核心：%s" % os.path.basename(source))
            return copied

        shutil.copytree(
            source_core,
            target_core,
            copy_function=copy_file if report else shutil.copy2,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".mypy_cache"),
        )

    def _core_content_equal(self, source_core, target_core):
        if not self._looks_like_core(source_core) or not self._looks_like_core(target_core):
            return False
        ignored_dirs = {"__pycache__", ".pytest_cache", ".mypy_cache"}
        ignored_suffixes = (".pyc", ".pyo")

        def ignored_file(name):
            lowered = str(name or "").lower()
            return (
                lowered == str(QMT_BRIDGE_CONFIG_FILENAME).lower()
                or (lowered.startswith("cfquant_bridge_config_") and lowered.endswith(".json"))
            )

        def walk_files(root):
            rows = []
            for current_root, dirs, files in os.walk(root):
                dirs[:] = [name for name in dirs if name not in ignored_dirs]
                for name in files:
                    if name.endswith(ignored_suffixes) or ignored_file(name):
                        continue
                    path = os.path.join(current_root, name)
                    rows.append(os.path.relpath(path, root).replace("\\", "/"))
            rows.sort()
            return rows

        source_files = walk_files(source_core)
        target_files = walk_files(target_core)
        if source_files != target_files:
            return False
        for index, rel_path in enumerate(source_files):
            _report_update_progress(phase="deploy", completed_files=index, total_files=len(source_files),
                                    message="正在比对 QMT 核心：%s" % os.path.basename(rel_path))
            if not file_content_equal(
                os.path.join(source_core, rel_path.replace("/", os.sep)),
                os.path.join(target_core, rel_path.replace("/", os.sep)),
            ):
                return False
        return True

    def _backup_current_core(self, target, label="backup"):
        os.makedirs(target["backup_dir"], exist_ok=True)
        name = "%s_%s" % (self._timestamp(), label)
        dest = os.path.join(target["backup_dir"], name)
        shutil.copytree(
            target["current_core"],
            dest,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache", ".mypy_cache"),
        )
        return self._backup_info(dest)

    def _restore_backup_dir(self, backup, current):
        path = backup.get("path") if isinstance(backup, dict) else ""
        if not path or not os.path.isdir(path):
            return
        try:
            if os.path.isdir(current):
                self._remove_tree(current)
            shutil.copytree(path, current, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        except Exception as e:
            safe_print("backup restore failed: %s" % e)

    def _write_install_meta(self, target, meta, source_core, backup):
        meta_path = os.path.join(target["updates_dir"], "last_update.json")
        payload = {
            "updated_at": time.time(),
            "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "bridge_id": target.get("bridge_id"),
            "python_dir": target.get("python_dir"),
            "source": meta,
            "source_core": source_core,
            "backup": backup,
        }
        os.makedirs(target["updates_dir"], exist_ok=True)
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, sort_keys=True)

    def _read_install_meta(self, updates_dir):
        meta_path = os.path.join(updates_dir, "last_update.json")
        if not os.path.isfile(meta_path):
            return {}
        try:
            with open(meta_path, "r", encoding="utf-8", errors="replace") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception as e:
            return {"error": str(e)}

    def _list_backups(self, backup_dir):
        if not os.path.isdir(backup_dir):
            return []
        rows = []
        for name in os.listdir(backup_dir):
            path = os.path.join(backup_dir, name)
            if os.path.isdir(path):
                rows.append(self._backup_info(path))
        rows.sort(key=lambda row: row.get("created_at") or 0, reverse=True)
        return rows

    def _backup_info(self, path):
        stat_result = os.stat(path)
        return {
            "name": os.path.basename(path),
            "path": os.path.abspath(path),
            "created_at": stat_result.st_mtime,
            "created_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat_result.st_mtime)),
            "version": self._read_version(path),
        }

    def _prune_backups(self, backup_dir):
        rows = self._list_backups(backup_dir)
        removed = []
        for row in rows[self.BACKUP_KEEP:]:
            try:
                self._remove_tree(row["path"])
                removed.append(row)
            except Exception as e:
                safe_print("backup prune failed %s: %s" % (row.get("path"), e))
        return removed

    def _read_version(self, core_dir):
        for filename in ("version.py", "__init__.py"):
            path = os.path.join(core_dir, filename)
            if not os.path.isfile(path):
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    text = f.read(8192)
                match = re.search(r"__version__\s*=\s*['\"]([^'\"]+)['\"]", text)
                if match:
                    return match.group(1)
            except Exception:
                continue
        return ""

    def _remove_tree(self, path):
        if not path or not os.path.exists(path):
            return
        def onerror(func, failed_path, exc_info):
            try:
                os.chmod(failed_path, stat.S_IWRITE)
                func(failed_path)
            except Exception:
                raise
        shutil.rmtree(path, onerror=onerror)

    def _timestamp(self):
        return time.strftime("%Y%m%d_%H%M%S")


class ProjectUpdateBusyError(RuntimeError):
    pass


class CfquantProjectUpdater(object):
    BACKUP_KEEP = PROJECT_UPDATE_BACKUP_KEEP
    EXCLUDED_DIR_NAMES = {
        ".git",
        ".cfquant_project_updates",
        ".cfquant_updates",
        ".updates",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".idea",
        ".vscode",
        ".playwright-cli",
        ".local_archive",
        ".pytest_basetemp",
        ".pytest_tmp",
        ".tmp_pytest",
        "build",
        "dist",
        "official_site",
        "pip_library_dev",
        "private_docs",
        "reports",
        "temp",
        "test_dir",
        "node_modules",
        "log",
        "log_data",
        "tx_log",
        "runtime",
        "pic",
        "remotion_intro",
    }
    EXCLUDED_DIR_PREFIXES = (
        ".pytest-",
        ".pytest_",
        ".tmp_pytest",
    )
    PRESERVED_REL_PATHS = {
        "AGENTS.md",
        ".env",
        "cfquant_web_config.json",
        "cfquant_web_config.db",
        "cfquant_web_reset_password.txt",
        "cfquant_hub_status.json",
        "cfquant_pipe_hub_status.json",
        "runtime/config/cfquant_web_config.json",
        "runtime/db/cfquant_web_config.db",
        "runtime/status/cfquant_pipe_hub_status.json",
    }
    EXCLUDED_FILE_PATTERNS = (
        "*.pyc",
        "*.pyo",
        "*.pyd",
        "*.log",
        "*.tmp",
        "*.bak",
        "*.db",
        "*.db-shm",
        "*.db-wal",
        "*.sqlite",
        "*.sqlite3",
        "*.sqlite3-shm",
        "*.sqlite3-wal",
        "*.env",
        ".tmp_*",
    )

    def __init__(self):
        self._operation_condition = threading.Condition(threading.RLock())
        self._operation_state = None
        self._last_operation = None
        self._active_trade_requests = 0

    @contextmanager
    def _operation(self, operation):
        with self._operation_condition:
            if self._operation_state:
                current = self._operation_state
                raise ProjectUpdateBusyError(
                    current.get("message") or "已有项目更新或回滚操作正在执行，请稍后重试"
                )
            started_at = time.time()
            state = {
                "busy": True,
                "operation_id": uuid.uuid4().hex,
                "revision": 0,
                "operation": operation,
                "phase": "preparing",
                "trade_locked": False,
                "started_at": started_at,
                "started_at_text": time.strftime(
                    "%Y-%m-%d %H:%M:%S",
                    time.localtime(started_at),
                ),
                "message": "正在准备项目更新" if operation == "update" else "正在准备项目回滚",
            }
            self._operation_state = state
        previous = getattr(_UPDATE_PROGRESS, "callback", None)
        _UPDATE_PROGRESS.callback = self._report_progress
        try:
            with qmt_update_maintenance():
                yield
        except Exception:
            self._set_operation_phase("error", "更新未完成，请查看失败详情")
            raise
        finally:
            _UPDATE_PROGRESS.callback = previous
            with self._operation_condition:
                self._last_operation = dict(self._operation_state or {}, busy=False)
                self._operation_state = None
                self._operation_condition.notify_all()

    @contextmanager
    def trade_request(self, path):
        if not is_project_update_trade_write_path(path):
            yield
            return
        with self._operation_condition:
            if self._operation_state and self._operation_state.get("trade_locked", True):
                state = self._operation_state
                raise ProjectUpdateBusyError(
                    state.get("message") or "系统更新进行中，网页交易请求已暂时锁定，请稍后重试"
                )
            self._active_trade_requests += 1
        try:
            yield
        finally:
            with self._operation_condition:
                self._active_trade_requests = max(0, self._active_trade_requests - 1)
                self._operation_condition.notify_all()

    def is_busy(self):
        with self._operation_condition:
            return bool(self._operation_state)

    def operation_status(self):
        with self._operation_condition:
            state = dict(self._operation_state or self._last_operation or {})
            if not state:
                return {"busy": False}
            state["active_trade_requests"] = self._active_trade_requests
            state["elapsed_seconds"] = max(0, int(time.time() - state.get("started_at", time.time())))
            return state

    def _set_operation_phase(self, phase, message, trade_locked=None):
        with self._operation_condition:
            if self._operation_state:
                if trade_locked is True and not self._operation_state.get("trade_locked"):
                    self._operation_state["trade_locked"] = True
                    self._operation_state["phase"] = "waiting_trade_requests"
                    self._operation_state["message"] = "正在等待已提交的网页交易请求完成"
                    while self._active_trade_requests:
                        self._operation_condition.wait(0.25)
                self._report_progress(dict(phase=phase, message=message))

    def _report_progress(self, progress):
        with self._operation_condition:
            state = self._operation_state
            if state is None:
                return
            if progress.get("phase") != state.get("phase"):
                for key in ("completed_bytes", "total_bytes", "bytes_per_second", "completed_files", "total_files"):
                    state.pop(key, None)
            state.update(progress)
            state["revision"] += 1
            state["updated_at"] = time.time()

    def status(self, repo_url=None, ref=None, include_remote=True, force=False):
        repo_url = str(repo_url or DEFAULT_UPDATE_REPO_URL).strip()
        ref = str(ref or DEFAULT_UPDATE_REF).strip() or "main"
        errors = []
        warnings = []
        if not self._looks_like_project(BASE_DIR):
            errors.append("当前目录不是完整 cfquant 项目目录: %s" % BASE_DIR)
        try:
            backups = self._list_backups()
        except Exception as e:
            backups = []
            warnings.append("备份读取失败: %s" % e)
        return {
            "target_dir": BASE_DIR,
            "ready": not errors,
            "errors": errors,
            "warnings": warnings,
            "current_version": self._read_project_version(BASE_DIR) or current_core_version(),
            "last_update": self._read_install_meta(),
            "backups": backups,
            "operation": self.operation_status(),
            "version_info": project_version_info(
                include_remote=include_remote,
                repo_url=repo_url,
                ref=ref,
                force_remote=force,
            ),
            "default_repo_url": repo_url,
            "default_official_site_url": DEFAULT_OFFICIAL_SITE_URL,
            "default_ref": ref,
            "preserved_paths": sorted(self.PRESERVED_REL_PATHS),
            "excluded_dirs": sorted(self.EXCLUDED_DIR_NAMES),
        }

    def update_from_github(self, repo_url, ref=""):
        repo_url = str(repo_url or "").strip()
        ref = str(ref or "").strip()
        if not repo_url:
            raise ValueError("repo_url is required")
        with self._operation("update"):
            self._set_operation_phase("download", "正在从 GitHub 下载完整项目版本")
            with tempfile.TemporaryDirectory(prefix="cfquant_project_update_") as work_dir:
                source_dir = os.path.join(work_dir, "source")
                fetched = UPDATER._fetch_github(repo_url, ref, source_dir)
                return self._install_source(source_dir, {
                    "source": "github",
                    "repo_url": repo_url,
                    "ref": ref,
                    "fetch": fetched,
                })

    def update_from_official(self, site_url="", fallback_repo_url="", fallback_ref=""):
        with self._operation("update"):
            return self._update_from_official(site_url, fallback_repo_url, fallback_ref)

    def ensure_latest(self, auto_close_qmt=False):
        from cfquant.management import summarize_update_status
        if not isinstance(auto_close_qmt, bool):
            raise ValueError("auto_close_qmt must be a bool")
        with self._operation("update"):
            self._set_operation_phase("check", "正在检查最新项目版本")
            check = summarize_update_status(self.status(include_remote=True, force=True))
            result = {
                "status": "check_failed", "message": "无法确认远端版本，请稍后重试",
                "updated": False, "current_version": check["current_version"],
                "running_version": check["running_version"], "latest_version": check["latest_version"],
                "restart_required": check["restart_required"], "check": check, "update": None,
            }
            if check["available"] is None:
                return result
            if not check["available"]:
                if check["reason"] == "local_newer":
                    result.update(status="local_newer", message="本地版本高于远端版本，无需更新")
                elif check["restart_required"]:
                    result.update(status="restart_required", message="已安装最新版本，需重启后台服务生效")
                else:
                    result.update(status="up_to_date", message="已是最新版本")
                return result
            if not _RUNNING_FROM_SOURCE:
                raise RuntimeError("Use RuntimeManager.ensure_installed() to update an isolated service")
            # Entry scripts are replaced during a project update, so every
            # bound QMT must be stopped before any project or QMT file changes.
            qmt_update_preflight(body={"auto_close_qmt": True}, rows=WEB_CONFIG.account_configs().values())
            update = self._update_from_official()
            complete = update.get("update_completed", True)
            result.update(status="updated" if complete else "update_incomplete",
                          message="已更新，需重启后台服务生效" if complete else "服务文件已更新，部分 QMT 部署未完成，请检查详情",
                          updated=True, restart_required=True, update=update,
                          current_version=update.get("current_version") or check["current_version"])
            return result

    def _update_from_official(self, site_url="", fallback_repo_url="", fallback_ref=""):
        """Download/install with the caller holding the project operation lock."""
        site_url = normalize_official_site_url(site_url)
        fallback_repo_url = str(fallback_repo_url or DEFAULT_UPDATE_REPO_URL).strip()
        fallback_ref = str(fallback_ref or DEFAULT_UPDATE_REF).strip()
        with tempfile.TemporaryDirectory(prefix="cfquant_project_update_") as work_dir:
            self._set_operation_phase("download", "正在从官网下载完整项目版本")
            source_dir, meta = UPDATER._fetch_update_source(
                site_url, fallback_repo_url, fallback_ref, work_dir,
                on_fallback=lambda error: self._set_operation_phase(
                    "download", "官网下载失败，正在从 GitHub 下载回退版本: %s" % error,
                ),
            )
            return self._install_source(source_dir, meta)

    def update_from_zip(self, filename, content):
        content = content or b""
        if not content:
            raise ValueError("zip content is empty")
        with self._operation("update"):
            with tempfile.TemporaryDirectory(prefix="cfquant_project_update_") as work_dir:
                zip_path = os.path.join(work_dir, "upload.zip")
                with open(zip_path, "wb") as f:
                    f.write(content)
                source_dir = os.path.join(work_dir, "source")
                self._set_operation_phase("extract", "正在解压完整项目版本")
                UPDATER._safe_extract_zip(zip_path, source_dir)
                return self._install_source(source_dir, {
                    "source": "zip",
                    "filename": filename,
                    "size": len(content),
                })

    def rollback(self, backup_name=None):
        with self._operation("rollback"):
            backups = self._list_backups()
            if not backups:
                raise RuntimeError("没有可回滚的项目备份")
            if backup_name:
                backup_name = os.path.basename(str(backup_name))
                selected = next((row for row in backups if row["name"] == backup_name), None)
                if selected is None:
                    raise RuntimeError("project backup not found: %s" % backup_name)
            else:
                selected = backups[0]
            self._require_management_support(os.path.join(self._safe_backup_dir(selected), "files"))
            self._set_operation_phase(
                "backup",
                "正在备份当前版本，确保回滚失败时可以恢复",
                trade_locked=True,
            )
            rollback_rel_files = sorted(set(
                self._source_rel_files(BASE_DIR)
                + self._manifest_rel_files(selected)
            ))
            rollback_backup = self._backup_project(
                rollback_rel_files,
                label="rollback",
                managed_rel_files=rollback_rel_files,
            )
            entry_info = self._entry_rollback_info(selected)
            editable_install = None
            try:
                self._set_operation_phase("restore", "正在恢复选中的项目版本")
                self._restore_backup(selected)
                editable_install = {"deferred": True, "attempted": False}
                self._set_operation_phase("deploy", "正在同步回滚后的 cfquant 核心和入口策略到 QMT 目录")
                qmt_core_deploy = auto_deploy_qmt_core_for_all_accounts(
                    source_dir=BASE_DIR,
                    sync_entry_scripts=True,
                )
            except Exception:
                self._restore_backup(rollback_backup)
                raise
            entry_info = _qmt_entry_info_after_auto_sync(entry_info, qmt_core_deploy)
            self._write_rollback_meta(
                selected,
                rollback_backup,
                entry_info,
                editable_install,
                qmt_core_deploy,
            )
            removed = self._prune_backups()
            return {
                "updated": True,
                "target_dir": BASE_DIR,
                "restored_backup": selected,
                "rollback_backup": rollback_backup,
                "removed_backups": removed,
                "current_version": self._read_project_version(BASE_DIR) or current_core_version(),
                "backups": self._list_backups(),
                "editable_install": editable_install,
                "qmt_core_deploy": qmt_core_deploy,
                "update_completed": bool(
                    (qmt_core_deploy.get("summary") or {}).get("ok", True)
                ),
                "qmt_restart_required": qmt_restart_required_info(
                    reason="版本已回滚并同步到已绑定 QMT 目录，请完全退出并重启 QMT",
                    entry_info=entry_info,
                ),
                "entry_manual_update": entry_info,
            }

    def _require_management_support(self, source_root):
        if os.environ.get("CFQUANT_MANAGEMENT_TOKEN_FILE"):
            management_module = os.path.join(source_root, "cfquant", "management.py")
            server_module = os.path.join(source_root, "cfquant_web_server.py")
            supports_management = False
            if os.path.isfile(server_module):
                with open(server_module, encoding="utf-8") as stream:
                    supports_management = "def management_status(" in stream.read()
            if not os.path.isfile(management_module) or not supports_management:
                raise RuntimeError("Target release does not support the management API; service was not changed")

    def _install_source(self, source_dir, meta):
        source_root = self._find_source_project(source_dir)
        if not source_root:
            raise RuntimeError("源码中未找到完整 cfquant 项目目录")
        self._require_management_support(source_root)
        rel_files = self._source_rel_files(source_root)
        if not rel_files:
            raise RuntimeError("源码中没有可更新的项目文件")
        self._set_operation_phase(
            "backup",
            "正在创建当前项目的完整回退点",
            trade_locked=True,
        )
        backup_rel_files = sorted(set(
            self._source_rel_files(BASE_DIR) + rel_files
        ))
        backup = self._backup_project(
            backup_rel_files,
            label="backup",
            managed_rel_files=backup_rel_files,
        )
        copied = []
        changed = []
        editable_install = None
        try:
            self._set_operation_phase("install", "正在覆盖项目源码")
            self._report_progress(dict(phase="install", completed_files=0, total_files=len(rel_files)))
            for rel_path in rel_files:
                src = os.path.join(source_root, rel_path.replace("/", os.sep))
                dst = self._safe_target_path(rel_path)
                if not file_content_equal(src, dst):
                    changed.append(rel_path)
                self._prepare_target_file(dst)
                shutil.copy2(src, dst)
                copied.append(rel_path)
                self._report_progress(dict(phase="install", completed_files=len(copied), total_files=len(rel_files)))
            entry_info = self._entry_update_info(changed)
            editable_install = {"deferred": True, "attempted": False}
            self._set_operation_phase("deploy", "正在同步最新 cfquant 核心和入口策略到 QMT 目录")
            qmt_core_deploy = auto_deploy_qmt_core_for_all_accounts(
                source_dir=BASE_DIR,
                sync_entry_scripts=True,
            )
            qmt_deploy_summary = qmt_core_deploy.get("summary") or {}
            entry_info = _qmt_entry_info_after_auto_sync(entry_info, qmt_core_deploy)
            self._write_install_meta(
                meta,
                source_root,
                backup,
                copied,
                changed,
                entry_info,
                editable_install=editable_install,
                qmt_core_deploy=qmt_core_deploy,
            )
            removed = self._prune_backups()
            return {
                "updated": True,
                "target_dir": BASE_DIR,
                "source_project": source_root,
                "source": meta,
                "backup": backup,
                "copied_files": len(copied),
                "changed_files": len(changed),
                "changed_qmt_entry_files": entry_info.get("entry_files") or [],
                "removed_backups": removed,
                "current_version": self._read_project_version(BASE_DIR) or current_core_version(),
                "backups": self._list_backups(),
                "editable_install": editable_install,
                "qmt_core_deploy": qmt_core_deploy,
                "update_completed": bool(qmt_deploy_summary.get("ok", True)),
                "qmt_restart_required": qmt_restart_required_info(
                    reason=(
                        "版本更新完成，最新 cfquant 核心已同步到所有已绑定 QMT 目录；请完全退出并重启 QMT"
                        if qmt_deploy_summary.get("ok", True) else
                        "Web 已更新，但部分 QMT 目录同步失败；处理失败项后请完全退出并重启 QMT"
                    ),
                    entry_info=entry_info,
                ),
                "entry_manual_update": entry_info,
            }
        except Exception:
            self._restore_backup(backup)
            raise

    def _run_editable_install(self, reason):
        result = _editable_install.run_editable_install(
            BASE_DIR,
            python_exe=runtime_python_executable(),
            timeout=SOURCE_EDITABLE_INSTALL_TIMEOUT_SECONDS,
        )
        result["reason"] = reason
        requirements = result.get("requirements_install") or {}
        if requirements.get("attempted") or requirements.get("skipped"):
            safe_print(
                "cfquant project requirements install reason=%s attempted=%s skipped=%s ok=%s returncode=%s"
                % (
                    reason,
                    requirements.get("attempted"),
                    requirements.get("skipped"),
                    requirements.get("ok"),
                    requirements.get("returncode"),
                )
            )
            if requirements.get("output"):
                safe_print(
                    "cfquant project requirements install output: %s"
                    % requirements["output"][-2000:]
                )
        safe_print(
            "cfquant editable source install reason=%s attempted=%s ok=%s returncode=%s version=%s"
            % (
                reason,
                result.get("attempted"),
                result.get("ok"),
                result.get("returncode"),
                result.get("installed_version") or "",
            )
        )
        if result.get("output"):
            safe_print("cfquant editable source install output: %s" % result["output"][-2000:])
        return result

    def _require_editable_install(self, result):
        if not result:
            raise RuntimeError("cfquant 源码可编辑安装没有返回结果")
        if result.get("skipped"):
            raise RuntimeError(result.get("message") or "未找到 pyproject.toml，无法刷新源码安装")
        if result.get("ok"):
            return
        detail = result.get("message") or "cfquant 源码可编辑安装失败"
        output = str(result.get("output") or "").strip()
        if output:
            detail = "%s\n%s" % (detail, output[-4000:])
        raise RuntimeError(detail)

    def _find_source_project(self, source_dir):
        source_dir = os.path.abspath(source_dir)
        if self._looks_like_project(source_dir):
            return source_dir
        for root, dirs, files in os.walk(source_dir):
            if ".git" in dirs:
                dirs.remove(".git")
            if "__pycache__" in dirs:
                dirs.remove("__pycache__")
            if self._looks_like_project(root):
                return os.path.abspath(root)
        return ""

    def _looks_like_project(self, path):
        return (
            os.path.isfile(os.path.join(path, "cfquant_web_server.py"))
            and os.path.isfile(os.path.join(path, "cfquant", "__init__.py"))
            and os.path.isfile(os.path.join(path, "web_dashboard", "index.html"))
        )

    def _source_rel_files(self, source_root):
        result = []
        for root, dirs, files in os.walk(source_root):
            rel_root = self._relpath(source_root, root)
            dirs[:] = [
                name for name in dirs
                if not self._is_excluded_path(self._join_rel(rel_root, name), is_dir=True)
            ]
            for filename in files:
                rel_path = self._join_rel(rel_root, filename)
                if self._is_excluded_path(rel_path, is_dir=False):
                    continue
                result.append(rel_path)
        result.sort()
        return result

    def _backup_project(self, rel_files=None, label="backup", managed_rel_files=None):
        requested_rel_files = sorted(set(rel_files or []))
        rel_files = sorted(set(
            self._source_rel_files(BASE_DIR) + requested_rel_files
        ))
        managed_rel_files = sorted(set(
            (managed_rel_files or []) + rel_files
        ))
        backup_root = os.path.abspath(self._backup_root())
        os.makedirs(backup_root, exist_ok=True)
        suffix = uuid.uuid4().hex[:10]
        name = "%s_%s_%s" % (time.strftime("%Y%m%d_%H%M%S"), label, suffix)
        backup_dir = os.path.join(backup_root, name)
        temp_dir = os.path.join(backup_root, ".tmp-%s-%s" % (name, uuid.uuid4().hex[:8]))
        files_dir = os.path.join(temp_dir, "files")
        created_at = time.time()
        manifest = {
            "schema": "cfquant.project.backup",
            "format_version": 2,
            "complete": True,
            "created_at": created_at,
            "created_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(created_at)),
            "project_dir": BASE_DIR,
            "label": label,
            "managed_files": [],
            "files": {},
        }
        try:
            os.makedirs(files_dir, exist_ok=True)
            normalized_managed = []
            for rel_path in managed_rel_files:
                normalized = self._normalize_rel(rel_path)
                if not normalized or self._is_excluded_path(normalized, is_dir=False):
                    continue
                if normalized not in normalized_managed:
                    normalized_managed.append(normalized)
            manifest["managed_files"] = sorted(normalized_managed)
            for index, rel_path in enumerate(rel_files, 1):
                rel_path = self._normalize_rel(rel_path)
                if not rel_path or self._is_excluded_path(rel_path, is_dir=False):
                    continue
                src = self._safe_target_path(rel_path)
                existed = os.path.isfile(src)
                item = {
                    "existed": existed,
                    "type": "file" if existed else "missing",
                }
                if existed:
                    dst = self._safe_backup_path(files_dir, rel_path)
                    parent = os.path.dirname(dst)
                    if parent:
                        os.makedirs(parent, exist_ok=True)
                    shutil.copy2(src, dst)
                    try:
                        item["size"] = os.path.getsize(src)
                    except Exception:
                        pass
                manifest["files"][rel_path] = item
                self._report_progress(dict(phase="backup", completed_files=index, total_files=len(rel_files)))
            manifest["file_count"] = len(manifest["files"])
            self._write_json_file(os.path.join(temp_dir, "manifest.json"), manifest)
            os.replace(temp_dir, backup_dir)
            return self._backup_info(backup_dir)
        except Exception:
            self._remove_path(temp_dir)
            raise

    def _restore_backup(self, backup):
        backup_dir = self._safe_backup_dir(backup)
        manifest = self._read_backup_manifest(backup_dir)
        files = manifest.get("files") if isinstance(manifest.get("files"), dict) else {}
        files_dir = os.path.join(backup_dir, "files")
        complete = bool(manifest.get("complete")) and int(manifest.get("format_version") or 0) >= 2
        desired_files = set()
        for index, (rel_path, item) in enumerate(files.items(), 1):
            rel_path = self._normalize_rel(rel_path)
            if not rel_path:
                continue
            if self._is_excluded_path(rel_path, is_dir=False):
                continue
            dst = self._safe_target_path(rel_path)
            existed = bool(item.get("existed")) if isinstance(item, dict) else False
            if existed:
                src = self._safe_backup_path(files_dir, rel_path)
                if not os.path.isfile(src):
                    raise RuntimeError("项目备份文件缺失: %s" % rel_path)
                self._prepare_target_file(dst)
                shutil.copy2(src, dst)
                desired_files.add(rel_path)
            elif complete:
                self._remove_path(dst)
            elif os.path.isfile(dst):
                os.remove(dst)
            self._report_progress(dict(phase="restore", message="正在恢复备份文件",
                                       completed_files=index, total_files=len(files)))
        if complete:
            current_files = set(self._source_rel_files(BASE_DIR))
            stale_files = sorted(current_files - desired_files, reverse=True)
            for rel_path in stale_files:
                self._remove_path(self._safe_target_path(rel_path))

    def _entry_update_info(self, changed_rel_files):
        entry_files = []
        for rel_path in changed_rel_files or []:
            normalized = self._normalize_rel(rel_path)
            if not normalized.lower().startswith("qmt_scripts/"):
                continue
            filename = os.path.basename(normalized)
            if filename in QMT_ENTRY_SCRIPT_NAMES:
                entry_files.append(filename)
        return qmt_entry_manual_update_info(
            entry_files=entry_files,
            required=bool(entry_files),
            reason=(
                "本次 Web 项目更新修改了 QMT 入口脚本"
                if entry_files else
                "本次 Web 项目更新未修改 QMT 入口脚本"
            ),
        )

    def _entry_rollback_info(self, backup):
        backup_dir = self._safe_backup_dir(backup)
        manifest = self._read_backup_manifest(backup_dir)
        files = manifest.get("files") if isinstance(manifest.get("files"), dict) else {}
        files_dir = os.path.join(backup_dir, "files")
        entry_files = []
        for rel_path, item in files.items():
            normalized = self._normalize_rel(rel_path)
            if not normalized.lower().startswith("qmt_scripts/"):
                continue
            filename = os.path.basename(normalized)
            if filename not in QMT_ENTRY_SCRIPT_NAMES:
                continue
            backup_path = self._safe_backup_path(files_dir, normalized)
            current_path = self._safe_target_path(normalized)
            existed = bool(item.get("existed")) if isinstance(item, dict) else False
            if existed and not file_content_equal(backup_path, current_path):
                entry_files.append(filename)
            elif not existed and os.path.isfile(current_path):
                entry_files.append(filename)
        return qmt_entry_manual_update_info(
            entry_files=entry_files,
            required=bool(entry_files),
            reason=(
                "本次 Web 项目回滚会修改 QMT 入口脚本"
                if entry_files else
                "本次 Web 项目回滚未修改 QMT 入口脚本"
            ),
        )

    def _write_install_meta(
        self,
        meta,
        source_root,
        backup,
        copied,
        changed,
        entry_info,
        editable_install=None,
        qmt_core_deploy=None,
    ):
        payload = {
            "updated_at": time.time(),
            "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "project_dir": BASE_DIR,
            "source": meta,
            "source_project": source_root,
            "backup": backup,
            "copied_files": copied,
            "changed_files": changed,
            "entry_manual_update": entry_info,
            "editable_install": editable_install or {},
            "qmt_core_deploy": qmt_core_deploy or {},
            "current_version": self._read_project_version(BASE_DIR) or current_core_version(),
        }
        os.makedirs(PROJECT_UPDATE_DIR, exist_ok=True)
        self._write_json_file(os.path.join(PROJECT_UPDATE_DIR, "last_update.json"), payload)

    def _write_rollback_meta(
        self,
        restored_backup,
        rollback_backup,
        entry_info,
        editable_install,
        qmt_core_deploy,
    ):
        payload = {
            "updated_at": time.time(),
            "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "project_dir": BASE_DIR,
            "operation": "rollback",
            "restored_backup": restored_backup,
            "rollback_backup": rollback_backup,
            "entry_manual_update": entry_info,
            "editable_install": editable_install or {},
            "qmt_core_deploy": qmt_core_deploy or {},
            "current_version": self._read_project_version(BASE_DIR) or current_core_version(),
        }
        os.makedirs(PROJECT_UPDATE_DIR, exist_ok=True)
        self._write_json_file(os.path.join(PROJECT_UPDATE_DIR, "last_update.json"), payload)

    def _read_install_meta(self):
        return self._read_json_file(os.path.join(PROJECT_UPDATE_DIR, "last_update.json"))

    def _manifest_rel_files(self, backup):
        backup_dir = self._safe_backup_dir(backup)
        manifest = self._read_backup_manifest(backup_dir)
        files = manifest.get("files") if isinstance(manifest.get("files"), dict) else {}
        return list(files.keys())

    def _list_backups(self):
        backup_root = self._backup_root()
        if not os.path.isdir(backup_root):
            return []
        rows = []
        for name in os.listdir(backup_root):
            path = os.path.join(backup_root, name)
            if not os.path.isdir(path) or not os.path.isfile(os.path.join(path, "manifest.json")):
                continue
            try:
                rows.append(self._backup_info(path))
            except Exception as error:
                safe_print("project backup ignored %s: %s" % (path, error))
        rows.sort(key=lambda row: row.get("created_at") or 0, reverse=True)
        return rows

    def _backup_info(self, path):
        stat_result = os.stat(path)
        manifest = self._read_backup_manifest(path)
        files = manifest.get("files") if isinstance(manifest.get("files"), dict) else {}
        files_dir = os.path.join(path, "files")
        created_at = manifest.get("created_at")
        if not isinstance(created_at, (int, float)):
            created_at = stat_result.st_mtime
        return {
            "name": os.path.basename(path),
            "path": os.path.abspath(path),
            "created_at": created_at,
            "created_at_text": manifest.get("created_at_text") or time.strftime(
                "%Y-%m-%d %H:%M:%S",
                time.localtime(created_at),
            ),
            "version": self._read_project_version(files_dir),
            "file_count": len(files),
            "label": manifest.get("label") or "",
            "complete": bool(manifest.get("complete")) and int(manifest.get("format_version") or 0) >= 2,
            "managed_file_count": len(manifest.get("managed_files") or files),
        }

    def _prune_backups(self):
        rows = self._list_backups()
        removed = []
        for row in rows[self.BACKUP_KEEP:]:
            try:
                self._remove_path(row["path"])
                removed.append(row)
            except Exception as e:
                safe_print("project backup prune failed %s: %s" % (row.get("path"), e))
        return removed

    def _read_project_version(self, project_dir):
        candidates = [
            os.path.join(project_dir, "cfquant", "version.py"),
            os.path.join(project_dir, "cfquant", "__init__.py"),
        ]
        for path in candidates:
            if not os.path.isfile(path):
                continue
            try:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    text = f.read(8192)
                match = re.search(r"__version__\s*=\s*['\"]([^'\"]+)['\"]", text)
                if match:
                    return match.group(1)
            except Exception:
                continue
        return ""

    def _is_excluded_path(self, rel_path, is_dir=False):
        rel_path = self._normalize_rel(rel_path)
        if not rel_path:
            return False
        parts = [part.lower() for part in rel_path.split("/") if part]
        if any(
            part in self.EXCLUDED_DIR_NAMES
            or part.startswith(self.EXCLUDED_DIR_PREFIXES)
            or (is_dir and part.endswith(".egg-info"))
            for part in parts
        ):
            return True
        if rel_path.lower() in {item.lower() for item in self.PRESERVED_REL_PATHS}:
            return True
        if not is_dir:
            filename = parts[-1] if parts else ""
            if any(fnmatch.fnmatch(filename, pattern.lower()) for pattern in self.EXCLUDED_FILE_PATTERNS):
                return True
        return False

    def _safe_target_path(self, rel_path):
        rel_path = self._normalize_rel(rel_path)
        target = os.path.abspath(os.path.join(BASE_DIR, rel_path.replace("/", os.sep)))
        root = os.path.abspath(BASE_DIR)
        try:
            inside_root = os.path.commonpath([root, target]) == root
        except ValueError:
            inside_root = False
        if target == root or not inside_root:
            raise RuntimeError("项目更新路径越界: %s" % rel_path)
        return target

    def _safe_backup_dir(self, backup):
        backup_dir = backup.get("path") if isinstance(backup, dict) else str(backup or "")
        backup_dir = os.path.abspath(backup_dir)
        backup_root = os.path.abspath(self._backup_root())
        try:
            inside_root = os.path.commonpath([backup_root, backup_dir]) == backup_root
        except ValueError:
            inside_root = False
        if backup_dir == backup_root or not inside_root:
            raise RuntimeError("非法项目备份路径: %s" % backup_dir)
        return backup_dir

    def _safe_backup_path(self, files_dir, rel_path):
        files_dir = os.path.abspath(files_dir)
        normalized = self._normalize_rel(rel_path)
        target = os.path.abspath(os.path.join(files_dir, normalized.replace("/", os.sep)))
        try:
            inside_root = os.path.commonpath([files_dir, target]) == files_dir
        except ValueError:
            inside_root = False
        if not normalized or not inside_root:
            raise RuntimeError("项目备份文件路径越界: %s" % rel_path)
        return target

    def _read_backup_manifest(self, backup_dir):
        manifest_path = os.path.join(backup_dir, "manifest.json")
        manifest = self._read_json_file(manifest_path)
        if manifest.get("schema") != "cfquant.project.backup":
            raise RuntimeError("项目备份清单无效: %s" % backup_dir)
        if not isinstance(manifest.get("files"), dict):
            raise RuntimeError("项目备份清单缺少文件列表: %s" % backup_dir)
        return manifest

    def _prepare_target_file(self, path):
        if os.path.islink(path) or os.path.isdir(path):
            self._remove_path(path)
        elif os.path.exists(path) and not os.path.isfile(path):
            self._remove_path(path)
        parent = os.path.dirname(path)
        if parent:
            if os.path.exists(parent) and not os.path.isdir(parent):
                self._remove_path(parent)
            os.makedirs(parent, exist_ok=True)

    def _remove_path(self, path):
        if not path or not os.path.lexists(path):
            return
        if os.path.islink(path) or os.path.isfile(path):
            os.remove(path)
            return
        if os.path.isdir(path):
            def onerror(func, failed_path, exc_info):
                try:
                    os.chmod(failed_path, stat.S_IWRITE)
                    func(failed_path)
                except Exception:
                    raise
            shutil.rmtree(path, onerror=onerror)

    def _backup_root(self):
        return os.path.join(PROJECT_UPDATE_DIR, "backups")

    def _relpath(self, root, path):
        rel = os.path.relpath(path, root)
        return "" if rel == "." else self._normalize_rel(rel)

    def _join_rel(self, rel_root, name):
        return self._normalize_rel(os.path.join(rel_root, name) if rel_root else name)

    def _normalize_rel(self, path):
        rel = str(path or "").replace("\\", "/").strip("/")
        rel = posixpath.normpath(rel)
        return "" if rel == "." else rel

    def _read_json_file(self, path):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _write_json_file(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)


def _restart_qmt_after_strategy_recovery(job, status):
    """Restart a binding terminal after consecutive checks confirm a stopped model."""
    if WEB_CONFIG is None:
        return None
    row = WEB_CONFIG.account_config_by_key(job.get("account_key"))
    if not row:
        return None
    result = qmt_auto_login_restart_for_account(
        row, row.get("qmt_auto_login"), reason="strategy_recovery"
    )
    pid = int(result.get("restart_pid") or result.get("pid") or 0)
    if not result.get("configured") or not pid:
        return None
    return {
        "qmt_dir": result.get("qmt_dir") or row.get("qmt_dir"),
        "pid": pid,
        "restarted": bool(result.get("restarted")),
        "message": result.get("message", ""),
    }


UPDATER = CfquantUpdater(WEB_CONFIG)
PROJECT_UPDATER = CfquantProjectUpdater()
QMT_STRATEGIES = QmtStrategyManager(
    os.path.join(RUNTIME_CONFIG_DIR, "qmt_strategy_jobs.json"),
    os.path.join(_SOURCE_ROOT, "qmt_scripts"),
    runtime_request=PipeStrategyController(),
)
QMT_STRATEGY_RECOVERY = QmtStrategyRecoveryScheduler(
    QMT_STRATEGIES,
    lambda: WEB_CONFIG.account_configs() if WEB_CONFIG is not None
    and management_qmt_start_policy() is not False else {},
    os.path.join(RUNTIME_STATUS_DIR, "qmt_strategy_recovery.json"),
    terminal_restart=_restart_qmt_after_strategy_recovery,
)


def configure_account_qmt_strategies(row, identity, source_dir=None, force=True):
    identities = [identity]
    if identity.get("trade_identity"):
        identities.append(identity["trade_identity"])
    identities.extend(identity.get("market_identities") or [])
    try:
        QMT_STRATEGIES.reconcile(WEB_CONFIG.account_configs())
        # Explicit binding saves and updates must replace even an unchanged
        # managed slot with a newly built package for the selected mode.
        return QMT_STRATEGIES.configure(
            row, identities, force=force,
            scripts_dir=os.path.join(source_dir or BASE_DIR, "qmt_scripts"),
        )
    except Exception as error:
        detail = str(error or "").strip()
        if not detail or detail in ("策略部署失败", "error"):
            detail = "QMT 策略注入异常"
        try:
            snapshots = qmt_process_snapshots_for_request(row=row)
            running = [item for item in snapshots if item.get("running")]
            if running:
                detail += "；检测到 QMT 仍在运行: %s" % "; ".join(
                    "%s (PID %s)" % (
                        item.get("qmt_dir") or item.get("bin_dir"),
                        ",".join(str(pid) for pid in item.get("pids") or []),
                    ) for item in running
                )
        except Exception as diagnostic_error:
            detail += "；进程诊断失败: %s" % diagnostic_error
        error = RuntimeError(detail)
        return QMT_STRATEGIES.report_error(row["account_key"], error)


ACCOUNT_CONFIGURATION_LOCK = threading.RLock()


def serialized_account_configuration(function):
    @wraps(function)
    def serialized(*args, **kwargs):
        with ACCOUNT_CONFIGURATION_LOCK:
            try:
                return function(*args, **kwargs)
            finally:
                if MANAGEMENT_READY:
                    try:
                        from cfquant.remote_adapter import register_runtime
                        register_runtime(sys.modules[__name__])
                    except Exception:
                        safe_print("cfquant remote resource registry refresh failed")
    return serialized


def qmt_binding_transaction(function):
    """Keep the process watchdog out of the entire stop/deploy/start operation."""
    @wraps(function)
    def save(body):
        with QMT_AUTO_LOGIN_LOCK:
            body = body or {}
            restart_targets = []
            if parse_config_bool(body.get("auto_close_qmt"), False):
                restart_targets = [{"qmt_dir": item["qmt_dir"]}
                                   for item in qmt_process_snapshots_for_request(body=body)
                                   if item.get("running")]
            try:
                result = function(body)
            except Exception:
                # Validation may have failed before stopping, in which case
                # start() observes the live process and does nothing.
                if restart_targets:
                    try:
                        start_qmt_processes_for_request({"targets": restart_targets})
                    except Exception as error:
                        safe_print("绑定保存失败后的 QMT 恢复失败: %s" % error)
                raise
            if restart_targets:
                result["qmt_restart"] = start_qmt_processes_for_request({"targets": restart_targets})
                if result.get("account"):
                    result["qmt_auto_login"] = _qmt_auto_login_binding_status(result["account"])
            return result
    return save


def _write_qmt_bridge_identity_for_dir(row, qmt_dir_override=None, qmt_role="normal"):
    row = row or {}
    bridge_id = normalize_bridge_id(row.get("bridge_id") or DEFAULT_BRIDGE_ID)
    qmt_dir = normalize_optional_path(
        qmt_dir_override if qmt_dir_override is not None else row.get("qmt_dir") or row.get("python_dir")
    )
    account_type = normalize_account_type(row.get("account_type") or "STOCK")
    result = {
        "written": False,
        "qmt_role": qmt_role,
        "bridge_id": bridge_id,
        "account_id": str(row.get("account_id") or ""),
        "account_type": account_type,
        "account_key": str(row.get("account_key") or ""),
        "qmt_dir": qmt_dir,
        "path": "",
        "error": "",
        "warning": "",
    }
    if not qmt_dir:
        result["warning"] = "QMT 核心目录未填写，无法自动写入 ctypes 身份配置"
        return result
    try:
        target = UPDATER._target_paths(qmt_dir) if UPDATER is not None else {"python_dir": qmt_dir, "script_dir": ""}
        core_dir = normalize_optional_path(target.get("python_dir") or qmt_dir)
        if not core_dir or not os.path.isdir(core_dir):
            result["error"] = "QMT 核心目录不存在: %s" % (core_dir or qmt_dir)
            return result
        channels = bridge_channels(bridge_id)
        accounts = []
        if WEB_CONFIG is not None:
            for item in WEB_CONFIG.account_configs().values():
                if not isinstance(item, dict):
                    continue
                if normalize_bridge_id(item.get("bridge_id") or DEFAULT_BRIDGE_ID) != bridge_id:
                    continue
                if not account_config_is_enabled(item):
                    continue
                account_id = str(item.get("account_id") or "").strip()
                if not account_id:
                    continue
                item_type = normalize_account_type(item.get("account_type") or "STOCK")
                accounts.append({
                    "account_key": str(item.get("account_key") or account_key_for(account_id, item_type, bridge_id)),
                    "account_id": account_id,
                    "account_type": item_type,
                    "account_type_label": account_type_label(item_type),
                    "display_name": str(item.get("display_name") or ""),
                    "data_provider": bool(item.get("data_provider")),
                })
        if not accounts and row.get("account_id") and account_config_is_enabled(row):
            accounts.append({
                "account_key": str(row.get("account_key") or account_key_for(row.get("account_id"), account_type, bridge_id)),
                "account_id": str(row.get("account_id") or ""),
                "account_type": account_type,
                "account_type_label": account_type_label(account_type),
                "display_name": str(row.get("display_name") or ""),
                "data_provider": bool(row.get("data_provider")),
            })
        payload = {
            "config_version": 2,
            "bridge_id": bridge_id,
            "account_id": str(row.get("account_id") or ""),
            "account_type": account_type,
            "account_key": str(row.get("account_key") or account_key_for(row.get("account_id"), account_type, bridge_id)),
            "accounts": accounts,
            "enabled": account_config_is_enabled(row),
            "mode": normalize_transport_mode(row.get("mode") or "ctypes"),
            "socket_host": "127.0.0.1" if TCP_HOST in ("0.0.0.0", "::") else TCP_HOST,
            "socket_port": TCP_PORT,
            "socket_token": get_cfquant_config().get("token") or "cfquant",
            "qmt_role": qmt_role,
            "qmt_trade_dir": normalize_optional_path(row.get("qmt_trade_dir")),
            "pipe_name": normalize_pipe_name(os.environ.get("CFQUANT_PIPE_NAME") or DEFAULT_PIPE_NAME),
            "channels": channels,
            "runtime_dir": RUNTIME_DIR,
            "runtime_status_dir": RUNTIME_STATUS_DIR,
            "runtime_marker_dir": QMT_RUNTIME_MARKER_DIR,
            "qmt_runtime_marker_dir": QMT_RUNTIME_MARKER_DIR,
            "qmt_runtime_version_file": QMT_RUNTIME_VERSION_FILE,
            "qmt_log_language": WEB_CONFIG.qmt_log_language() if WEB_CONFIG is not None else "zh",
            **qmt_runtime_identity(row, WEB_CONFIG.qmt_log_enabled() if WEB_CONFIG is not None else True),
            "updated_at": time.time(),
            "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
            "source": "cfquant_web_account_binding",
        }
        path = os.path.join(core_dir, QMT_BRIDGE_CONFIG_FILENAME)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=True, indent=2, sort_keys=True)
        result.update({
            "written": True,
            "path": path,
            "core_dir": core_dir,
            "script_dir": normalize_optional_path(target.get("script_dir")),
            "channels": channels,
            "accounts": accounts,
        })
        return result
    except Exception as e:
        result["error"] = str(e)
        safe_print("cfquant QMT bridge identity write failed bridge_id=%s qmt_dir=%s error=%s" % (bridge_id, qmt_dir, e))
        return result


def write_qmt_bridge_identity(row):
    row = row or {}
    result = _write_qmt_bridge_identity_for_dir(row)
    if not is_advanced_transport_mode(row.get("mode") or "ctypes"):
        return result
    trade_dir = normalize_optional_path(
        row.get("qmt_trade_dir")
        or row.get("trade_qmt_dir")
        or row.get("advanced_qmt_dir")
        or row.get("qmt_trade_core_dir")
    )
    trade_result = _write_qmt_bridge_identity_for_dir(row, trade_dir, qmt_role="trade")
    result["trade_identity"] = trade_result
    if trade_result.get("error") and not result.get("error"):
        result["error"] = "极速交易端 QMT 身份配置写入失败: %s" % trade_result.get("error")
    elif trade_result.get("warning") and not result.get("warning"):
        result["warning"] = "极速交易端 QMT 身份配置未写入: %s" % trade_result.get("warning")
    return result


def write_qmt_market_bridge_identities(row):
    row = row or {}
    if not parse_config_bool(row.get("market_routing_enabled"), False):
        return []
    account_id = str(row.get("account_id") or "").strip()
    account_type = normalize_account_type(row.get("account_type") or "STOCK")
    account_key = str(row.get("account_key") or account_key_for(account_id, account_type, row.get("bridge_id"))).strip()
    parent_bridge_id = normalize_bridge_id(row.get("bridge_id") or DEFAULT_BRIDGE_ID)
    routes = normalize_market_bridge_config(
        row.get("market_bridges") or {},
        account_id=account_id,
        account_type=account_type,
        parent_bridge_id=parent_bridge_id,
        enabled=True,
        default_qmt_dir=row.get("qmt_dir") or row.get("python_dir"),
    )
    accounts = [{
        "account_key": account_key,
        "account_id": account_id,
        "account_type": account_type,
        "account_type_label": account_type_label(account_type),
        "display_name": str(row.get("display_name") or ""),
        "data_provider": bool(row.get("data_provider")),
    }]
    results = []
    for market, route in routes.items():
        if route.get("enabled", True) is False:
            continue
        bridge_id = normalize_bridge_id(route.get("bridge_id") or "")
        qmt_dir = normalize_optional_path(route.get("qmt_dir"))
        filename = str(route.get("config_filename") or (MARKET_ROUTE_CONFIG_FILENAME_TEMPLATE % market))
        position_account_key = str(
            route.get("position_account_key")
            or route.get("query_account_key")
            or route.get("account_unit_key")
            or route.get("qmt_account_key")
            or route.get("market_account_key")
            or ""
        ).strip()
        position_account_id = str(route.get("position_account_id") or route.get("query_account_id") or "").strip()
        if not position_account_key and looks_like_qmt_account_unit_key(position_account_id):
            position_account_key = position_account_id
        result = {
            "written": False,
            "market": market,
            "bridge_id": bridge_id,
            "parent_bridge_id": parent_bridge_id,
            "account_id": account_id,
            "account_type": account_type,
            "account_key": account_key,
            "position_account_key": position_account_key,
            "position_account_id": position_account_id,
            "qmt_dir": qmt_dir,
            "path": "",
            "error": "",
            "warning": "",
        }
        if not bridge_id:
            result["warning"] = "market bridge_id is empty"
            results.append(result)
            continue
        if not qmt_dir:
            result["warning"] = "%s 市场 QMT 目录未填写" % market
            results.append(result)
            continue
        try:
            target = UPDATER._target_paths(qmt_dir) if UPDATER is not None else {"python_dir": qmt_dir, "script_dir": ""}
            core_dir = normalize_optional_path(target.get("python_dir") or qmt_dir)
            if not core_dir or not os.path.isdir(core_dir):
                result["error"] = "QMT core dir does not exist: %s" % (core_dir or qmt_dir)
                results.append(result)
                continue
            channels = bridge_channels(bridge_id)
            payload = {
                "config_version": 3,
                "bridge_id": bridge_id,
                "account_id": account_id,
                "account_type": account_type,
                "account_key": account_key,
                "position_account_key": position_account_key,
                "query_account_key": position_account_key,
                "account_unit_key": position_account_key,
                "qmt_account_key": position_account_key,
                "market_account_key": position_account_key,
                "position_account_id": position_account_id,
                "query_account_id": position_account_id,
                "shareholder_account_id": position_account_id,
                "stock_holder_account_id": position_account_id,
                "accounts": accounts,
                "mode": normalize_transport_mode(row.get("mode") or "ctypes"),
                "pipe_name": normalize_pipe_name(os.environ.get("CFQUANT_PIPE_NAME") or DEFAULT_PIPE_NAME),
                "channels": channels,
                "runtime_dir": RUNTIME_DIR,
                "runtime_status_dir": RUNTIME_STATUS_DIR,
                "runtime_marker_dir": QMT_RUNTIME_MARKER_DIR,
                "qmt_runtime_marker_dir": QMT_RUNTIME_MARKER_DIR,
                "qmt_runtime_version_file": QMT_RUNTIME_VERSION_FILE,
                "market": market,
                "market_role": "trade",
                "market_route_parent_bridge_id": parent_bridge_id,
                "market_routing_enabled": True,
                "qmt_log_language": WEB_CONFIG.qmt_log_language() if WEB_CONFIG is not None else "zh",
                **qmt_runtime_identity(row, WEB_CONFIG.qmt_log_enabled() if WEB_CONFIG is not None else True),
                "updated_at": time.time(),
                "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
                "source": "cfquant_web_account_market_binding",
            }
            path = os.path.join(core_dir, filename)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=True, indent=2, sort_keys=True)
            result.update({
                "written": True,
                "path": path,
                "core_dir": core_dir,
                "script_dir": normalize_optional_path(target.get("script_dir")),
                "channels": channels,
                "accounts": accounts,
            })
        except Exception as e:
            result["error"] = str(e)
            safe_print(
                "cfquant QMT market bridge identity write failed market=%s bridge_id=%s qmt_dir=%s error=%s"
                % (market, bridge_id, qmt_dir, e)
            )
        results.append(result)
    return results


def _qmt_entry_info_after_auto_sync(entry_info, deploy):
    """Turn the legacy manual-update notice into an automatic-sync receipt."""
    entry_info = dict(entry_info or {})
    results = [
        item.get("entry_deploy")
        for item in (deploy or {}).get("results", [])
        if isinstance(item, dict) and isinstance(item.get("entry_deploy"), dict)
    ]
    if (not results or any(item.get("error") for item in results)
            or (deploy or {}).get("summary", {}).get("ok") is False):
        return entry_info
    entry_info.update({
        "required": False,
        "auto_updated": True,
        "reason": "QMT 入口策略已按绑定模式自动覆盖",
        "message": "QMT 入口策略已按绑定目录和运行模式自动覆盖，重启 QMT 后生效",
    })
    return entry_info


def _auto_deploy_qmt_core_result_summary(results):
    results = [item for item in (results or []) if isinstance(item, dict)]
    updated = [item for item in results if item.get("updated")]
    skipped = [item for item in results if item.get("skipped")]
    errors = [item for item in results if item.get("error")]
    warnings = [item for item in results if item.get("warning")]
    entry_updated = [item for item in results if item.get("entry_updated")]
    restart_required = any(
        isinstance(item.get("qmt_restart_required"), dict)
        and item["qmt_restart_required"].get("required")
        for item in results
    ) or bool(entry_updated)
    if errors:
        message = "cfquant 核心包自动同步部分失败：%s" % "；".join(
            "%s(%s)" % (item.get("qmt_role") or item.get("market") or "QMT", item.get("error"))
            for item in errors[:3]
        )
    elif updated or entry_updated:
        message = (
            "cfquant 核心包已自动同步到 %d 个 QMT 目录" % len(updated)
            if updated else
            "cfquant 核心包无需变更"
        )
        if entry_updated:
            message += "，入口策略已覆盖 %d 个绑定目标" % len(entry_updated)
    elif skipped:
        message = "cfquant 核心包无需同步或已跳过"
    elif warnings:
        message = "cfquant 核心包自动同步有提示：%s" % "；".join(
            item.get("warning") or item.get("message") or ""
            for item in warnings[:3]
        )
    else:
        message = "没有可自动同步的 QMT 目录"
    return {
        "ok": not errors,
        "updated_count": len(updated),
        "entry_updated_count": len(entry_updated),
        "skipped_count": len(skipped),
        "error_count": len(errors),
        "warning_count": len(warnings),
        "restart_required": restart_required,
        "message": message,
    }


def _deploy_qmt_entry_for_target(result, target, source_dir=None):
    entry_result = UPDATER.install_local_entry_script_to_qmt_dir(
        target["qmt_dir"], entry_script=target["entry_script"],
        bridge_id=target["bridge_id"], qmt_role=target["qmt_role"],
        account_keys=target["account_keys"], source_dir=source_dir or BASE_DIR,
    )
    result.update(entry_deploy=entry_result, entry_script=target["entry_script"], mode=target["mode"])
    if entry_result.get("error"):
        result["error"] = entry_result["error"]
        result["message"] = entry_result.get("message") or result.get("message")
    elif entry_result.get("updated"):
        result["entry_updated"] = True


def auto_deploy_qmt_core_for_account(row, enabled=True):
    row = row or {}
    enabled = parse_config_bool(enabled, True)
    targets = []

    def add_target(qmt_dir, qmt_role, bridge_id=None, account_keys=None, market=""):
        qmt_dir = normalize_optional_path(qmt_dir)
        if not qmt_dir:
            return
        resolved_dir = qmt_dir
        try:
            if UPDATER is not None:
                target = UPDATER._target_paths(qmt_dir)
                resolved_dir = normalize_optional_path(target.get("python_dir") or qmt_dir)
        except Exception:
            resolved_dir = qmt_dir
        key = os.path.normcase(os.path.abspath(os.path.normpath(resolved_dir)))
        mode = normalize_transport_mode(row.get("mode") or "ctypes")
        entry_script = qmt_entry_script_name_for_target(mode, qmt_role, market)
        key = (key, entry_script)
        for target in targets:
            if target["key"] == key:
                if account_keys:
                    target.setdefault("account_keys", []).extend(
                        item for item in account_keys if item not in target.setdefault("account_keys", [])
                    )
                return
        targets.append({
            "key": key,
            "qmt_dir": qmt_dir,
            "qmt_role": qmt_role,
            "bridge_id": normalize_bridge_id(bridge_id or row.get("bridge_id") or DEFAULT_BRIDGE_ID),
            "account_keys": list(account_keys or []),
            "market": market,
            "mode": mode,
            "entry_script": entry_script,
        })

    account_key = str(row.get("account_key") or "").strip()
    account_keys = [account_key] if account_key else []
    add_target(row.get("qmt_dir") or row.get("python_dir"), "normal", row.get("bridge_id"), account_keys)
    if is_advanced_transport_mode(row.get("mode") or "ctypes"):
        add_target(
            row.get("qmt_trade_dir")
            or row.get("trade_qmt_dir")
            or row.get("advanced_qmt_dir")
            or row.get("qmt_trade_core_dir"),
            "trade",
            row.get("bridge_id"),
            account_keys,
        )
    if parse_config_bool(row.get("market_routing_enabled"), False):
        routes = normalize_market_bridge_config(
            row.get("market_bridges") or {},
            account_id=row.get("account_id"),
            account_type=row.get("account_type") or "STOCK",
            parent_bridge_id=row.get("bridge_id") or DEFAULT_BRIDGE_ID,
            enabled=True,
            default_qmt_dir=row.get("qmt_dir") or row.get("python_dir"),
        )
        for market, route in routes.items():
            if route.get("enabled", True) is False:
                continue
            add_target(
                route.get("qmt_dir"),
                "market_%s" % market,
                route.get("bridge_id") or row.get("bridge_id"),
                account_keys,
                market=market,
            )

    if not enabled:
        results = [{
            "updated": False,
            "skipped": True,
            "warning": "已按请求跳过 cfquant 核心包自动同步",
            "message": "已按请求跳过 cfquant 核心包自动同步",
        }]
        return {
            "enabled": False,
            "results": results,
            "summary": _auto_deploy_qmt_core_result_summary(results),
        }

    results = []
    if not targets:
        result = {
            "updated": False,
            "skipped": True,
            "warning": "QMT 目录未填写，已跳过 cfquant 核心包自动同步",
            "message": "QMT 目录未填写，已跳过 cfquant 核心包自动同步",
        }
        results.append(result)
    else:
        for target in targets:
            if UPDATER is None:
                results.append({
                    "updated": False,
                    "skipped": False,
                    "qmt_role": target.get("qmt_role") or "normal",
                    "bridge_id": target.get("bridge_id") or DEFAULT_BRIDGE_ID,
                    "qmt_dir": target.get("qmt_dir") or "",
                    "error": "更新器未初始化，无法自动同步 cfquant 核心包",
                    "message": "更新器未初始化，无法自动同步 cfquant 核心包",
                })
                continue
            result = UPDATER.install_local_core_to_qmt_dir(
                target.get("qmt_dir"),
                bridge_id=target.get("bridge_id"),
                qmt_role=target.get("qmt_role") or "normal",
                account_keys=target.get("account_keys") or [],
            )
            _deploy_qmt_entry_for_target(result, target)
            if target.get("market"):
                result["market"] = target.get("market")
            results.append(result)
    return {
        "enabled": True,
        "results": results,
        "summary": _auto_deploy_qmt_core_result_summary(results),
    }


QMT_AUTO_LOGIN_LOCK = threading.RLock()
QMT_UPDATE_OWNER = None
QMT_UPDATE_DEPTH = 0


def qmt_auto_login_supported_for_row(row):
    row = row or {}
    text = " ".join(
        str(value or "")
        for value in (
            row.get("display_name"),
            row.get("account_name"),
            row.get("qmt_dir"),
            row.get("python_dir"),
            row.get("broker"),
            row.get("broker_name"),
        )
    )
    return "国金" in text or "guojin" in text.lower()


def _qmt_auto_login_request_enabled(request, row):
    if isinstance(request, dict):
        if "enabled" in request:
            return parse_bool(request.get("enabled"))
        return True
    if request is None:
        return False
    return parse_bool(request)


def _qmt_auto_login_session_key(row):
    row = row or {}
    account_key = str(row.get("account_key") or "").strip()
    if not account_key:
        account_id = str(row.get("account_id") or "").strip()
        account_type = normalize_account_type(row.get("account_type") or "STOCK")
        bridge_id = normalize_bridge_id(row.get("bridge_id") or DEFAULT_BRIDGE_ID)
        account_key = account_key_for(account_id, account_type, bridge_id) if account_id else ""
    scope = str(row.get("_qmt_session_scope") or "")
    return account_key + ("::" + scope if scope else "") if account_key else ""


def _qmt_auto_login_targets(row):
    """Expand a binding once; terminal-scoped restarts must never restart its peer."""
    row = row or {}
    if row.get("_qmt_binding_source_row") or not is_advanced_transport_mode(row.get("mode")):
        return [row]
    targets, seen = [], set()
    for role, directory in (("normal", row.get("qmt_dir") or row.get("python_dir")),
                            ("trade", row.get("qmt_trade_dir"))):
        if not directory:
            continue
        key = _qmt_component_job_key(directory)
        if key in seen:
            continue
        seen.add(key)
        target = dict(row, qmt_dir=directory, qmt_role=role, _qmt_binding_source_row=row)
        if role == "trade":
            target["_qmt_session_scope"] = "runtime-trade"
        targets.append(target)
    return targets or [row]


def _qmt_auto_login_configured_targets(configs):
    seen = set()
    for row in configs.values():
        if isinstance(row, dict) and account_config_is_enabled(row):
            for target in _qmt_auto_login_targets(row):
                directory = target.get("qmt_dir") or target.get("python_dir")
                if not directory:
                    continue
                key = _qmt_component_job_key(directory)
                if key not in seen:
                    seen.add(key)
                    yield qmt_terminal_binding(configs, directory) or target


def _qmt_terminal_login_target(row):
    if not row.get("account_key"):
        return row
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    return qmt_terminal_binding(configs, row.get("qmt_dir") or row.get("python_dir")) or row


def _qmt_terminal_trading_accounts(directory):
    root = os.path.normcase(str(qmt_root(directory)))
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    identities = {(str(row.get("account_id") or ""), normalize_account_type(row.get("account_type") or "STOCK"))
                  for row in configs.values() if account_config_is_enabled(row) and root in _qmt_vm_roots(row)}
    return [dict(account_id=account, account_type=kind) for account, kind in sorted(identities) if account]


def _qmt_auto_login_aggregate(targets):
    """Preserve the primary-terminal response fields and expose both outcomes."""
    result = dict(targets[0])
    result["targets"] = targets
    for field in ("configured", "login_succeeded", "effective_auto_fill_credentials"):
        if any(field in target for target in targets):
            result[field] = all(bool(target.get(field)) for target in targets)
    for field in ("started", "restarted", "deferred", "dependency_error", "login_degraded"):
        if any(field in target for target in targets):
            result[field] = any(bool(target.get(field)) for target in targets)
    result["message"] = "；".join(
        "%s：%s" % ("交易端" if target.get("qmt_role") == "trade" else "普通端",
                    target.get("message") or target.get("login_state") or "尚未启动")
        for target in targets)
    failed = next((target for target in targets if target.get("error")), None)
    pending = next((target for target in targets if not target.get("login_succeeded")), None)
    selected = failed or pending or targets[0]
    for field in ("state", "login_state", "login_phase", "compatibility_warning"):
        if field in selected:
            result[field] = selected[field]
    result["error"] = "；".join(
        "%s：%s" % ("交易端" if target.get("qmt_role") == "trade" else "普通端", target["error"])
        for target in targets if target.get("error"))
    return result


def _qmt_auto_login_binding_status(row):
    targets = [_qmt_terminal_login_target(target) for target in _qmt_auto_login_targets(row)]
    if len(targets) == 1:
        return _qmt_auto_login_saved_session(targets[0])
    return _qmt_auto_login_aggregate([
        dict(_qmt_auto_login_saved_session(target), qmt_role=original.get("qmt_role", "normal"), qmt_dir=target["qmt_dir"])
        for original, target in zip(_qmt_auto_login_targets(row), targets)])


def _qmt_auto_login_read_state_locked():
    try:
        with open(QMT_AUTO_LOGIN_STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _qmt_auto_login_write_state_locked(data):
    data = data if isinstance(data, dict) else {}
    os.makedirs(os.path.dirname(QMT_AUTO_LOGIN_STATE_FILE), exist_ok=True)
    temporary = "%s.%s.tmp" % (QMT_AUTO_LOGIN_STATE_FILE, os.getpid())
    with open(temporary, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
    os.replace(temporary, QMT_AUTO_LOGIN_STATE_FILE)


def _qmt_auto_login_update_session(row, updates):
    key = _qmt_auto_login_session_key(row)
    if not key:
        return {}
    with QMT_AUTO_LOGIN_LOCK:
        state = _qmt_auto_login_read_state_locked()
        sessions = state.setdefault("sessions", {})
        session = sessions.get(key) if isinstance(sessions.get(key), dict) else {}
        session.update(updates or {})
        session.update({
            "account_key": key,
            "account_id": str((row or {}).get("account_id") or ""),
            "account_type": normalize_account_type((row or {}).get("account_type") or "STOCK"),
            "bridge_id": normalize_bridge_id((row or {}).get("bridge_id") or DEFAULT_BRIDGE_ID),
            "updated_at": time.time(),
            "updated_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime()),
        })
        sessions[key] = session
        _qmt_auto_login_write_state_locked(state)
        return json.loads(json.dumps(session, ensure_ascii=False))


def _qmt_auto_login_saved_session(row):
    key = _qmt_auto_login_session_key(row)
    if not key:
        return {}
    with QMT_AUTO_LOGIN_LOCK:
        state = _qmt_auto_login_read_state_locked()
        session = (state.get("sessions") or {}).get(key)
        return json.loads(json.dumps(session, ensure_ascii=False)) if isinstance(session, dict) else {}


def _qmt_proxy_for_process(paths):
    """Return a child-process environment and a redacted proxy status."""
    settings = paths.get("qmt_proxy") if isinstance(paths, dict) else None
    account_key = str(paths.get("account_key") or "").strip() if isinstance(paths, dict) else ""
    if settings is None and WEB_CONFIG is not None:
        try:
            target = os.path.normcase(os.path.abspath(paths.get("bin_dir") or ""))
            for candidate in WEB_CONFIG.account_configs().values():
                roots = account_qmt_roots(candidate)
                if any(target == os.path.normcase(os.path.abspath(root)) for root in roots):
                    settings = candidate.get("qmt_proxy")
                    account_key = account_key or str(candidate.get("account_key") or "").strip()
                    break
        except Exception:
            settings = None
    settings = normalize_qmt_proxy_settings(settings)
    password = str(paths.get("qmt_proxy_password") or "") if isinstance(paths, dict) else ""
    if settings.get("password_saved") and not password and account_key and WEB_CONFIG is not None:
        try:
            password = QmtProxyCredentialStore(WEB_CONFIG.path).password(account_key)
        except Exception:
            password = ""
    environment = os.environ.copy()
    environment.update(qmt_proxy_environment(settings, password))
    return environment, {
        "enabled": bool(settings.get("enabled")),
        "type": settings.get("type", "none"),
        "bypass": list(settings.get("bypass") or []),
        "udp_policy": settings.get("udp_policy", "direct"),
        "environment_applied": True,
        "native_qmt_support": "version-dependent",
    }


def _qmt_auto_login_bin_dir(qmt_dir):
    configured = normalize_optional_path(qmt_dir)
    if not configured:
        raise ValueError("QMT 目录为空，无法配置自动启动")
    candidates = []
    try:
        if UPDATER is not None:
            target = UPDATER._target_paths(configured)
            candidates.append(normalize_optional_path(target.get("python_dir") or ""))
    except Exception:
        pass
    candidates.append(configured)
    candidates.append(os.path.join(configured, "bin.x64"))
    if os.path.basename(configured).lower() == "python":
        candidates.append(os.path.join(os.path.dirname(configured), "bin.x64"))
    seen = set()
    for candidate in candidates:
        candidate = normalize_optional_path(candidate)
        if not candidate:
            continue
        key = os.path.normcase(os.path.abspath(candidate))
        if key in seen:
            continue
        seen.add(key)
        if os.path.isfile(os.path.join(candidate, "XtItClient.exe")):
            return candidate
    raise FileNotFoundError("QMT 目录缺少 XtItClient.exe: %s" % configured)


def _qmt_auto_login_paths(bin_dir):
    bin_dir = _qmt_auto_login_bin_dir(bin_dir)
    return {
        "bin_dir": bin_dir,
        "exe_path": os.path.join(bin_dir, "XtItClient.exe"),
        "link_path": os.path.join(bin_dir, "linkMini"),
        "link_lower_path": os.path.join(bin_dir, "linkmini"),
        "copy_path": os.path.join(bin_dir, "linkMini_copy"),
        "capture_script_path": os.path.join(bin_dir, QMT_AUTO_LOGIN_CAPTURE_SCRIPT_NAME),
    }


def _qmt_auto_login_capture_script_content():
    return "\r\n".join([
        "@echo off",
        "title cfquant capture QMT linkMini",
        "cd /d \"%~dp0\"",
        ":loop",
        "if exist linkMini (",
        "    copy /Y linkMini linkMini_copy >nul",
        "    echo finish",
        "    goto end",
        ")",
        "if exist linkmini (",
        "    copy /Y linkmini linkMini_copy >nul",
        "    echo finish",
        "    goto end",
        ")",
        "timeout /t 1 /nobreak >nul",
        "goto loop",
        ":end",
        "",
    ])


def _qmt_auto_login_write_capture_script(paths):
    path = paths["capture_script_path"]
    content = _qmt_auto_login_capture_script_content()
    with open(path, "w", encoding="ascii", newline="") as f:
        f.write(content)
    return path


def _qmt_auto_login_processes(bin_dir, strict=False):
    paths = _qmt_auto_login_paths(bin_dir)
    exe_key = os.path.normcase(os.path.abspath(paths["exe_path"]))
    rows = []
    if psutil is not None:
        for process in psutil.process_iter(["pid", "name"]):
            try:
                if str(process.info.get("name") or "").lower() != "xtitclient.exe":
                    continue
                exe = process.exe() or ""
                if os.path.normcase(os.path.abspath(exe)) != exe_key:
                    continue
                rows.append({
                    "pid": int(process.info.get("pid") or process.pid),
                    "name": process.info.get("name") or "XtItClient.exe",
                    "executable_path": exe,
                })
            except (psutil.NoSuchProcess, psutil.ZombieProcess):
                continue
            except Exception:
                if strict:
                    raise RuntimeError("无法确认对应 QMT 的进程状态，请检查进程访问权限；已停止启动") from None
                continue
    elif strict:
        raise RuntimeError("缺少 psutil，无法确认旧 QMT 是否退出；已停止启动")
    if strict:
        return rows
    if rows:
        return rows
    script = r"""
$target = %s
@(Get-CimInstance Win32_Process -Filter "Name='XtItClient.exe'" | ForEach-Object {
  if ($_.ExecutablePath -and ([System.IO.Path]::GetFullPath($_.ExecutablePath).ToLowerInvariant() -eq $target.ToLowerInvariant())) {
    [pscustomobject]@{ pid=$_.ProcessId; name=$_.Name; executable_path=$_.ExecutablePath }
  }
}) | ConvertTo-Json -Compress
""" % json.dumps(os.path.abspath(paths["exe_path"]))
    return run_powershell_json(script, timeout=3.0)


def qmt_process_snapshot(qmt_dir):
    """Return QMT processes whose executable belongs to the configured directory."""
    configured = normalize_optional_path(qmt_dir)
    result = {
        "qmt_dir": configured,
        "bin_dir": "",
        "exe_path": "",
        "running": False,
        "processes": [],
        "pids": [],
        "error": "",
    }
    if not configured:
        return result
    try:
        paths = _qmt_auto_login_paths(configured)
        processes = _qmt_auto_login_processes(paths["bin_dir"])
    except Exception as error:
        result["error"] = str(error)
        return result
    result.update({
        "qmt_dir": configured,
        "bin_dir": paths["bin_dir"],
        "exe_path": paths["exe_path"],
        "processes": processes or [],
    })
    result["pids"] = [int(row.get("pid") or 0) for row in result["processes"] if row.get("pid")]
    result["running"] = bool(result["processes"])
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    root = os.path.normcase(str(qmt_root(configured)))
    result["affected_accounts"] = [
        {key: row.get(key, "") for key in ("account_key", "account_id", "account_type", "display_name")}
        for row in configs.values() if account_config_is_enabled(row) and root in _qmt_vm_roots(row)
    ]
    return result


def _qmt_vm_settings_for_qmt_dir(qmt_dir):
    """Find the binding VM/MAC settings associated with a QMT directory."""
    if WEB_CONFIG is None:
        return normalize_qmt_vm_settings(None)
    target = os.path.normcase(str(qmt_root(qmt_dir)))
    matches = []
    for row in WEB_CONFIG.account_configs().values():
        if not isinstance(row, dict) or not account_config_is_enabled(row):
            continue
        if target in _qmt_vm_roots(row):
            matches.append(row)
    if len({_qmt_vm_effective_settings(row) for row in matches}) > 1:
        raise ValueError("此 QMT 目录的绑定存在不同的虚拟机与 MAC 设置，请先统一配置")
    return normalize_qmt_vm_settings(matches[0].get("qmt_vm") if matches else None, strict=True)


def qmt_process_snapshots_for_request(body=None, row=None):
    """Collect process status for every QMT directory used by an account."""
    body = body or {}
    row = row or {}
    source = dict(row or {})
    source.update({
        key: value for key, value in (body or {}).items()
        if key in {
            "qmt_dir", "python_dir", "qmt_trade_dir", "trade_qmt_dir",
            "advanced_qmt_dir", "market_bridges", "market_routes",
        } and value not in (None, "")
    })
    values = [
        source.get("qmt_dir") or source.get("python_dir"),
        source.get("qmt_trade_dir") or source.get("trade_qmt_dir") or source.get("advanced_qmt_dir"),
    ]
    market_bridges = source.get("market_bridges") or source.get("market_routes") or []
    if isinstance(market_bridges, dict):
        market_bridges = list(market_bridges.values())
    if isinstance(market_bridges, list):
        for market in market_bridges:
            if isinstance(market, dict):
                values.append(market.get("qmt_dir") or market.get("python_dir"))
    snapshots = []
    seen = set()
    for value in values:
        configured = normalize_optional_path(value)
        if not configured:
            continue
        key = os.path.normcase(str(qmt_root(configured)))
        if key in seen:
            continue
        seen.add(key)
        snapshots.append(qmt_process_snapshot(configured))
    return snapshots


def qmt_process_preflight(body=None, row=None):
    """Reject configuration mutations while a configured QMT instance is active."""
    body = body or {}
    row = row or {}
    enabled = parse_config_bool(body.get("enabled"), True) if "enabled" in body else (
        account_config_is_enabled(row) if row else True
    )
    if not enabled and not parse_config_bool(body.get('auto_close_qmt'), False):
        return []
    snapshots = qmt_process_snapshots_for_request(body=body, row=row)
    running = [item for item in snapshots if item.get("running")]
    if running and parse_config_bool(body.get("auto_close_qmt"), False):
        stop_result = stop_qmt_processes_for_request({
            "targets": [{"qmt_dir": item.get("qmt_dir") or item.get("bin_dir")} for item in running]
        })
        deadline = time.time() + 8.0
        while time.time() < deadline:
            snapshots = qmt_process_snapshots_for_request(body=body, row=row)
            running = [item for item in snapshots if item.get("running")]
            if not running:
                return snapshots
            time.sleep(0.25)
    if running:
        details = "; ".join(
            "%s (PID %s)" % (item.get("qmt_dir") or item.get("bin_dir"), ",".join(str(pid) for pid in item.get("pids") or []))
            for item in running
        )
        raise QmtRunningError("QMT is running for configured directory; close it before strategy deployment: %s" % details)
    return snapshots


def qmt_python_runtime_binding_status(qmt_dir, account_id=""):
    """Read the account's selected QMT Python runtime without network I/O."""
    configured = normalize_optional_path(qmt_dir)
    if not configured:
        return {
            "state": "qmt_directory_missing",
            "account_id": str(account_id or ""),
            "python_library_downloaded": False,
            "selected_runtime": None,
            "runtimes": {},
        }
    try:
        return QmtPythonRuntime(configured, account_id=account_id or None).binding_status()
    except Exception as error:
        # Binding should still be able to save a row when an old or partially
        # removed QMT directory cannot be inspected.  Surface the diagnostic
        # in the response instead of turning a read-only check into a save
        # failure.
        return {
            "state": "inspection_failed",
            "account_id": str(account_id or ""),
            "python_library_downloaded": False,
            "selected_runtime": None,
            "runtimes": {},
            "error": str(error),
        }


class QmtRunningError(RuntimeError):
    """A caller must close QMT or explicitly opt in to auto_close_qmt."""


def qmt_update_preflight(body=None, rows=None):
    """Check all QMT roots touched by an update before any file replacement."""
    body = dict(body or {})
    rows = list(rows or [])
    if rows:
        targets = []
        for row in rows:
            targets.append({
                "qmt_dir": row.get("qmt_dir") or row.get("python_dir"),
                "qmt_trade_dir": row.get("qmt_trade_dir") or row.get("trade_qmt_dir") or row.get("advanced_qmt_dir"),
                "market_bridges": row.get("market_bridges") or row.get("market_routes"),
            })
        body["targets"] = targets
        # qmt_process_snapshots_for_request accepts the flattened directory
        # fields; use one preflight per account so market routes are included.
        snapshots = []
        for row in rows:
            snapshots.extend(qmt_process_preflight(body=body, row=row))
        return snapshots
    return qmt_process_preflight(body=body)


def stop_qmt_processes_for_request(body):
    body = body or {}
    targets = body.get("targets") or []
    if not isinstance(targets, (list, tuple, dict, str, bytes)):
        raise ValueError("targets must be a list of QMT directories")
    if isinstance(targets, (str, bytes)):
        targets = [{"qmt_dir": targets}]
    if isinstance(targets, dict):
        targets = [targets]
    results = []
    for target in targets:
        qmt_dir = (target.get("qmt_dir") or target.get("path")) if isinstance(target, dict) else target
        configured = normalize_optional_path(qmt_dir)
        if not configured:
            continue
        paths = _qmt_auto_login_paths(configured)
        before = qmt_process_snapshot(configured)
        with QMT_AUTO_LOGIN_LOCK:
            # Cancel this terminal's worker when it is actually stopped. A
            # conditional update that finds no new release must preserve login.
            QMT_COMPONENT_JOBS.pop(_qmt_component_job_key(paths["bin_dir"]), None)
            stop = _qmt_auto_login_stop_xtitclient({}, paths, session={})
        after = qmt_process_snapshot(configured)
        results.append({
            "qmt_dir": configured,
            "bin_dir": paths["bin_dir"],
            "exe_path": paths["exe_path"],
            "before": before,
            "stop": stop,
            "after": after,
            "stopped": bool(before.get("running")) and not bool(after.get("running")),
        })
    return {"targets": results}


def start_qmt_processes_for_request(body):
    body = body or {}
    targets = body.get("targets") or []
    if not isinstance(targets, (list, tuple, dict, str, bytes)):
        raise ValueError("targets must be a list of QMT directories")
    if isinstance(targets, (str, bytes)):
        targets = [{"qmt_dir": targets}]
    if isinstance(targets, dict):
        targets = [targets]
    results, seen = [], set()
    for target in targets:
        qmt_dir = (target.get("qmt_dir") or target.get("path")) if isinstance(target, dict) else target
        configured = normalize_optional_path(qmt_dir)
        if not configured:
            continue
        key = _qmt_component_job_key(configured)
        if key in seen:
            continue
        seen.add(key)
        paths = _qmt_auto_login_paths(configured)
        before = qmt_process_snapshot(configured)
        launch = {"started": False, "reason": "target QMT is already running"}
        if not before.get("running"):
            policy = management_qmt_start_policy()
            managed = None
            configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
            for candidate in _qmt_auto_login_configured_targets(configs):
                settings = normalize_qmt_auto_login_settings(candidate.get("qmt_auto_login"))
                directory = candidate.get("qmt_dir") or candidate.get("python_dir")
                if (directory and account_config_is_enabled(candidate) and policy is not False
                        and (policy is True or settings["enabled"])
                        and _qmt_component_job_key(directory) == _qmt_component_job_key(configured)):
                    managed = candidate
                    break
            if managed is not None:
                launch = qmt_auto_login_apply_for_account(managed, reason="process_start")
                if launch.get("error"):
                    raise RuntimeError(launch["error"])
            else:
                with QMT_AUTO_LOGIN_LOCK:
                    _qmt_apply_pending_python_runtime({}, paths)
                    QMT_STRATEGIES.prepare_for_start(paths["bin_dir"])
                    launch = _qmt_auto_login_start_xtitclient(paths, use_link=False)
            time.sleep(0.5)
        after = qmt_process_snapshot(configured)
        results.append({
            "qmt_dir": configured,
            "bin_dir": paths["bin_dir"],
            "exe_path": paths["exe_path"],
            "before": before,
            "launch": launch,
            "after": after,
            "started": bool((launch or {}).get("pid")) or bool(after.get("running")),
        })
    return {"targets": results}


def _qmt_auto_login_pid_matches(pid, bin_dir):
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    paths = _qmt_auto_login_paths(bin_dir)
    exe_key = os.path.normcase(os.path.abspath(paths["exe_path"]))
    details = process_details_by_pid([pid])
    detail = details.get(pid) or {}
    executable = detail.get("executable_path") or ""
    if executable and os.path.normcase(os.path.abspath(executable)) == exe_key:
        return True
    return any(int(row.get("pid") or 0) == pid for row in _qmt_auto_login_processes(bin_dir))


def _qmt_auto_login_pid_running(pid):
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0:
        return False
    if psutil is not None:
        try:
            return bool(psutil.pid_exists(pid))
        except Exception:
            pass
    return bool(process_details_by_pid([pid]))


def _qmt_auto_login_start_capture(paths):
    if os.path.isfile(paths["copy_path"]):
        return {"started": False, "reason": "linkMini_copy already exists", "pid": 0}
    script_path = _qmt_auto_login_write_capture_script(paths)
    creationflags = 0
    if os.name == "nt":
        creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    process = subprocess.Popen(
        ["cmd.exe", "/c", script_path] if os.name == "nt" else [script_path],
        cwd=paths["bin_dir"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=creationflags if os.name == "nt" else 0,
        close_fds=False if os.name == "nt" else True,
    )
    return {"started": True, "pid": process.pid, "script_path": script_path}


@_qmt_launch_guard()
def _qmt_auto_login_start_xtitclient(paths, use_link=False):
    vm_settings = normalize_qmt_vm_settings(
        paths.get("qmt_vm") if "qmt_vm" in paths else _qmt_vm_settings_for_qmt_dir(paths["bin_dir"]), strict=True,
    )
    if qmt_vm_settings_enabled(vm_settings):
        restart_arg = str(QMT_AUTO_LOGIN_RESTART_ARG or "").strip()
        process_env, proxy_status = _qmt_proxy_for_process(paths)
        proxy_env = {key: process_env[key] for key in (
            "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
            "http_proxy", "https_proxy", "all_proxy", "no_proxy",
        ) if key in process_env}
        launch = start_feature_process(paths["bin_dir"], vm_settings,
                                       qmt_args=[restart_arg] if use_link and restart_arg else [],
                                       env=proxy_env)
        return {
            "pid": int(launch.get("qmt_pid") or 0),
            "launcher_pid": int(launch.get("launcher_pid") or 0),
            "command": [paths["exe_path"]] + ([restart_arg] if use_link and restart_arg else []),
            "exe_path": paths["exe_path"],
            "bin_dir": paths["bin_dir"],
            "qmt_vm": vm_settings,
            "proxy": proxy_status,
            "managed_hooks": True,
        }
    command = [paths["exe_path"]]
    restart_arg = str(QMT_AUTO_LOGIN_RESTART_ARG or "").strip()
    if use_link and restart_arg:
        command.append(restart_arg)
    process_env, proxy_status = _qmt_proxy_for_process(paths)
    creationflags = 0
    if os.name == "nt":
        creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    process = subprocess.Popen(
        command,
        cwd=paths["bin_dir"],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=process_env,
        creationflags=creationflags if os.name == "nt" else 0,
        close_fds=False if os.name == "nt" else True,
    )
    return {
        "pid": process.pid,
        "command": command,
        "exe_path": paths["exe_path"],
        "bin_dir": paths["bin_dir"],
        "proxy": proxy_status,
    }


def _qmt_auto_login_stop_xtitclient(row, paths, session=None):
    # Enumerate live executable paths instead of trusting PIDs from old sessions.
    pids = [int(process["pid"]) for process in _qmt_auto_login_processes(paths["bin_dir"], strict=True)]
    results = []
    for pid in pids:
        # A process may have exited between enumeration and termination.
        if not any(int(process["pid"]) == pid for process in _qmt_auto_login_processes(paths["bin_dir"], strict=True)):
            continue
        completed = subprocess.run(
            ["taskkill", "/PID", str(pid), "/T", "/F"] if os.name == "nt" else ["kill", "-TERM", str(pid)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8.0,
            **(_hidden_subprocess_kwargs() if os.name == "nt" else {})
        )
        results.append({
            "pid": pid,
            "returncode": completed.returncode,
            "stdout": (completed.stdout or "").strip(),
            "stderr": (completed.stderr or "").strip(),
        })
    deadline = time.monotonic() + 8.0
    while _qmt_auto_login_processes(paths["bin_dir"], strict=True):
        if time.monotonic() >= deadline:
            raise RuntimeError("旧 QMT 进程未完全退出，已停止重启，请检查进程权限")
        time.sleep(0.2)
    return {"requested_pids": pids, "results": results, "exit_confirmed": True}


def _qmt_auto_login_copy_current_link(paths):
    source = ""
    for candidate in (paths["link_path"], paths["link_lower_path"]):
        if os.path.isfile(candidate):
            source = candidate
            break
    if not source:
        return {"copied": False, "source": "", "copy_path": paths["copy_path"]}
    shutil.copy2(source, paths["copy_path"])
    return {"copied": True, "source": source, "copy_path": paths["copy_path"]}


def qmt_auto_login_prepare_for_account(row, request=None):
    row = row or {}
    enabled = _qmt_auto_login_request_enabled(request, row)
    result = {
        "enabled": bool(enabled),
        "prepared": False,
        "supported": qmt_auto_login_supported_for_row(row),
        "account_key": _qmt_auto_login_session_key(row),
        "account_id": str(row.get("account_id") or ""),
        "qmt_dir": normalize_optional_path(row.get("qmt_dir") or row.get("python_dir")),
        "message": "",
    }
    if not enabled:
        result["message"] = "QMT 自动登录配置未启用"
        return result
    try:
        paths = _qmt_auto_login_paths(result["qmt_dir"])
        session = _qmt_auto_login_saved_session(row)
        existing_capture_pid = int((session or {}).get("capture_pid") or 0)
        if not os.path.isfile(paths["copy_path"]) and _qmt_auto_login_pid_running(existing_capture_pid):
            capture = {
                "started": False,
                "pid": existing_capture_pid,
                "reason": "capture script already running",
                "script_path": paths["capture_script_path"],
            }
        else:
            capture = _qmt_auto_login_start_capture(paths)
        running = _qmt_auto_login_processes(paths["bin_dir"])
        if running:
            launch = {
                "started": False,
                "pid": int(running[0].get("pid") or 0),
                "reason": "target QMT is already running",
                "processes": running,
                "exe_path": paths["exe_path"],
                "bin_dir": paths["bin_dir"],
            }
        else:
            launch = _qmt_auto_login_start_xtitclient(dict(paths, qmt_vm=row.get("qmt_vm")), use_link=False)
        token_exists = os.path.isfile(paths["copy_path"])
        if token_exists:
            message = "已发现 linkMini_copy，可直接执行重启验证"
        elif launch.get("started") is False and launch.get("reason") == "target QMT is already running":
            message = "已检测到绑定目录 QMT 正在运行，并启动捕获脚本等待保存自动登录令牌"
        else:
            message = "已启动 QMT 登录窗口并等待保存自动登录令牌"
        result.update({
            "prepared": True,
            "bin_dir": paths["bin_dir"],
            "exe_path": paths["exe_path"],
            "capture_script_path": paths["capture_script_path"],
            "capture": capture,
            "capture_pid": capture.get("pid") or 0,
            "launch": launch,
            "launch_pid": launch.get("pid") or 0,
            "launcher_pid": launch.get("launcher_pid") or 0,
            "token_exists": token_exists,
            "token_path": paths["copy_path"],
            "message": message,
        })
        _qmt_auto_login_update_session(row, {
            "enabled": True,
            "state": "waiting_login" if not token_exists else "token_ready",
            "qmt_dir": result["qmt_dir"],
            "bin_dir": paths["bin_dir"],
            "exe_path": paths["exe_path"],
            "capture_script_path": paths["capture_script_path"],
            "capture_pid": capture.get("pid") or 0,
            "launch_pid": launch.get("pid") or 0,
            "launcher_pid": launch.get("launcher_pid") or 0,
            "token_path": paths["copy_path"],
            "token_exists": token_exists,
            "message": result["message"],
        })
    except Exception as error:
        result.update({
            "prepared": False,
            "error": str(error),
            "message": "QMT 自动登录配置失败: %s" % error,
        })
        _qmt_auto_login_update_session(row, {
            "enabled": True,
            "state": "error",
            "qmt_dir": result["qmt_dir"],
            "error": str(error),
            "message": result["message"],
        })
    return result


def qmt_auto_login_complete_for_account(row):
    row = row or {}
    session = _qmt_auto_login_saved_session(row)
    qmt_dir = normalize_optional_path(session.get("qmt_dir") or row.get("qmt_dir") or row.get("python_dir"))
    paths = _qmt_auto_login_paths(qmt_dir)
    copy_result = _qmt_auto_login_copy_current_link(paths)
    if not os.path.isfile(paths["copy_path"]):
        result = {
            "ok": False,
            "completed": False,
            "account_key": _qmt_auto_login_session_key(row),
            "qmt_dir": qmt_dir,
            "bin_dir": paths["bin_dir"],
            "token_path": paths["copy_path"],
            "error": "未捕获到 linkMini_copy；请先完成 QMT 登录并勾选自动登录",
            "message": "未捕获到 linkMini_copy；请先完成 QMT 登录并勾选自动登录",
        }
        _qmt_auto_login_update_session(row, {
            "state": "waiting_login",
            "qmt_dir": qmt_dir,
            "bin_dir": paths["bin_dir"],
            "token_exists": False,
            "error": result["error"],
            "message": result["message"],
        })
        return result
    stop = _qmt_auto_login_stop_xtitclient(row, paths, session=session)
    shutil.copy2(paths["copy_path"], paths["link_path"])
    restart = _qmt_auto_login_start_xtitclient(dict(paths, qmt_vm=row.get("qmt_vm")), use_link=True)
    result = {
        "ok": True,
        "completed": True,
        "account_key": _qmt_auto_login_session_key(row),
        "account_id": str(row.get("account_id") or ""),
        "qmt_dir": qmt_dir,
        "bin_dir": paths["bin_dir"],
        "token_path": paths["copy_path"],
        "link_path": paths["link_path"],
        "copied_current_link": copy_result,
        "stop": stop,
        "restart": restart,
        "restart_pid": restart.get("pid") or 0,
        "launcher_pid": restart.get("launcher_pid") or 0,
        "message": "已按 PID/目录关闭 QMT，并用 linkMini_copy 重新启动自动登录验证",
    }
    _qmt_auto_login_update_session(row, {
        "enabled": True,
        "state": "restarted",
        "qmt_dir": qmt_dir,
        "bin_dir": paths["bin_dir"],
        "exe_path": paths["exe_path"],
        "token_path": paths["copy_path"],
        "link_path": paths["link_path"],
        "token_exists": True,
        "restart_pid": restart.get("pid") or 0,
        "launcher_pid": restart.get("launcher_pid") or 0,
        "last_stop": stop,
        "message": result["message"],
        "error": "",
    })
    return result


QMT_AUTO_LOGIN_REMINDER = "项目先结束对应目录的旧 QMT 进程，确认退出后重新启动；清空登录框中的旧账号和密码，填入绑定中保存的账号和密码再登录。计划重启仅在 A 股交易日执行，默认北京时间 09:00。请先完成 QMT 内的 Python 库下载。"
QMT_COMPONENT_JOBS = {}


def _qmt_component_job_key(directory):
    from cfquant.qmt_credentials import directory_key
    return directory_key(directory)


def _qmt_component_login_preflight(paths, settings):
    if not parse_config_bool(settings.get("auto_fill_credentials"), True):
        return
    from cfquant.qmt_component_login import verify_environment
    from cfquant.qmt_credentials import QmtCredentialStore
    credential_dir = paths.get("credential_dir") or paths["bin_dir"]
    validate_qmt_auto_login_credentials(WEB_CONFIG.path, credential_dir, dict(settings, enabled=True))
    if not QmtCredentialStore(WEB_CONFIG.path).password(credential_dir, settings.get("login_account", "")):
        raise ValueError("请在绑定中重新保存 QMT 登录密码后启用自动重启")
    verify_environment(paths["bin_dir"])


def _qmt_manual_login_status(reason):
    """Runtime-only fallback; never change the saved automation preference."""
    return {
        "state": "manual_login_required", "login_state": "manual_login_required", "login_phase": "",
        "login_succeeded": False, "login_attempts": [], "login_degraded": True,
        "effective_auto_fill_credentials": False, "compatibility_warning": str(reason),
        "message": "QMT 已启动，请手动登录；本次已暂停自动填写账号密码，原设置保留。原因：%s" % reason,
        "error": "",
    }


def _qmt_bootstrap_graceful_exit(row, paths, pid, should_cancel=lambda: False, timeout=30.0):
    """Preserve QMT's first-login config; never force-kill on this path."""
    from cfquant.qmt_native_worker import IsolatedLoginBackend, QmtAutomationCancelled
    if should_cancel():
        raise QmtAutomationCancelled("QMT 首次初始化已取消")
    running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
    if not running:
        return {"exit_confirmed": True}
    if not pid or {item["pid"] for item in running} != {pid}:
        raise RuntimeError("QMT 进程已改变，已停止首次初始化，请重新启动此绑定")
    backend = IsolatedLoginBackend(paths["bin_dir"], timeout=5, expected_pid=pid,
                                   should_cancel=should_cancel)
    try:
        backend.request_exit((row.get("qmt_auto_login") or {}).get("login_account", ""))
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if should_cancel():
                raise QmtAutomationCancelled("QMT 首次初始化已取消")
            running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
            if not running:
                return {"requested_pids": [pid], "exit_confirmed": True, "graceful": True}
            if {item["pid"] for item in running} != {pid}:
                raise RuntimeError("QMT 进程已改变，已停止首次初始化，请重新启动此绑定")
            try:
                backend.confirm_exit()
            except Exception:
                # A successful exit can detach the native session before its reply.
                if _qmt_auto_login_processes(paths["bin_dir"], strict=True):
                    raise
            time.sleep(0.2)
        raise RuntimeError("QMT 尚未正常退出，请处理退出确认窗口，正常退出后在绑定页面重新启动")
    finally:
        backend.close()


def _qmt_apply_pending_python_runtime(row, paths, *, require_config=False):
    """Apply only this terminal's saved account choices, while it is stopped."""
    accounts = {str(row.get("account_id") or "")}
    accounts.update(item["account_id"] for item in _qmt_terminal_trading_accounts(paths["bin_dir"]))
    pending, deferred, configs = [], False, {}
    for account in sorted(accounts - {""}):
        manager = QmtPythonRuntime(paths["bin_dir"], account_id=account)
        choice = manager.pending_account_switch()
        if not choice:
            continue
        runtime = choice["runtime"]
        binding = manager.validate_selection(runtime, allow_missing_account_config=not require_config)
        if not binding["runtimes"][runtime]["installed"]:
            raise RuntimeError("所选 QMT Python 运行库缺失，请重新下载后启动")
        if not binding["config_exists"]:
            deferred = True
            continue
        config_key = os.path.normcase(binding["config"])
        if config_key in configs and configs[config_key] != runtime:
            raise RuntimeError("同一 QMT 登录用户的 Python 选择不一致，请统一所选运行环境后重试")
        configs[config_key] = runtime
        pending.append((manager, runtime))
    switched = []
    if pending:
        if _qmt_auto_login_processes(paths["bin_dir"], strict=True):
            raise RuntimeError("QMT 尚未退出，不能应用 Python 执行器配置")
        for manager, runtime in pending:
            switched.append(manager.switch_account(runtime))
    return {"pending": deferred, "switched": switched}


def _qmt_complete_strategy_bootstrap(row, paths, pid, should_cancel):
    """Continue the saved binding after its first successful automatic login."""
    def phase(name, message):
        with QMT_AUTO_LOGIN_LOCK:
            if should_cancel():
                return False
            _qmt_auto_login_update_session(row, {
                "strategy_bootstrap_phase": name, "strategy_bootstrap_error": "",
                "strategy_deploy_message": message, "message": message,
            })
            return True

    try:
        if not phase("closing", "首次登录成功，正在正常退出 QMT 并保存账号配置"):
            return
        _qmt_bootstrap_graceful_exit(row, paths, pid, should_cancel=should_cancel)
        # Serialize offline configuration and the second launch with other starts.
        with QMT_AUTO_LOGIN_LOCK:
            if not phase("configuring", "正在配置所选 Python 执行器和 QMT 策略账户"):
                return
            preparation = QMT_STRATEGIES.prepare_for_start(paths["bin_dir"]) or {}
            if preparation.get("waiting_account"):
                raise RuntimeError("首次登录后仍未识别到策略账户，请核对资金账号和账户类型后重新保存绑定")
            if not phase("restarting", "策略账户已配置，正在再次启动并登录 QMT"):
                return
            result = qmt_auto_login_apply_for_account(row, reason="strategy-bootstrap-final")
            if result.get("error") or not result.get("configured"):
                raise RuntimeError(result.get("message") or "QMT 第二次启动未完成，请在绑定页面重新启动")
    except Exception as error:
        with QMT_AUTO_LOGIN_LOCK:
            if not should_cancel():
                message = "QMT 首次初始化未完成：%s" % error
                _qmt_auto_login_update_session(row, {
                    "strategy_bootstrap_phase": "error", "strategy_bootstrap_error": message,
                    "strategy_deploy_message": message, "message": message, "error": message,
                })


def _qmt_component_login_worker(row, paths, pid, config_path):
    from cfquant.qmt_component_login import login_running_qmt
    from cfquant.qmt_native_worker import QmtAutomationError, QmtAutomationTimeout, QmtLoginUnsupported
    from cfquant.qmt_dependencies import QmtDependencyError
    from cfquant.qmt_credentials import QmtCredentialStore
    from cfquant.qmt_update import manage_qmt_startup
    settings = normalize_qmt_auto_login_settings(row.get("qmt_auto_login"))
    # Legacy saved bindings lack the field; their default is still “否”, but
    # the native watcher must run when a real XtItClient is present so that the
    # updater's No/install prompts cannot block login. Test doubles without a
    # client executable keep the established direct-login path.
    update_configured = bool(settings.get("auto_update", False) or (
        (settings["auto_fill_credentials"] or "auto_update" in settings) and
        Path(paths["bin_dir"]).joinpath("XtItClient.exe").is_file()
    ))
    if not settings["auto_fill_credentials"] and not update_configured:
        return
    account = settings.get("login_account", "")
    key = _qmt_component_job_key(paths["bin_dir"])
    last_phase = None
    manual_reason = str(paths.get("login_compatibility_warning") or "")
    manual_pid = pid if manual_reason else None

    def should_cancel():
        with QMT_AUTO_LOGIN_LOCK:
            if QMT_COMPONENT_JOBS.get(key) is not threading.current_thread():
                return True
            session = _qmt_auto_login_saved_session(row)
            return (session.get("pid") != pid or session.get("enabled") is False
                    or parse_config_bool(session.get("auto_fill_credentials"), settings["auto_fill_credentials"]) != settings["auto_fill_credentials"]
                    or parse_config_bool(session.get("auto_update"), settings.get("auto_update", False)) != settings.get("auto_update", False))

    def on_pid(new_pid):
        nonlocal pid
        with QMT_AUTO_LOGIN_LOCK:
            if should_cancel():
                return
            pid = new_pid
            threading.current_thread().qmt_pid = pid
            _qmt_auto_login_update_session(row, {"pid": pid, "restart_pid": pid})

    def on_wait(phase):
        nonlocal last_phase
        with QMT_AUTO_LOGIN_LOCK:
            if phase == last_phase or should_cancel():
                return
            last_phase = phase
            if phase == "manual_login_required":
                _qmt_auto_login_update_session(row, _qmt_manual_login_status(manual_reason))
                return
            message = {
                "captcha_solved": "QMT 已自动读取并填写验证码后继续登录",
                "captcha_restart": "QMT 需要验证码，无法自动读取，将重启客户端并重试登录",
                "waiting_ready": "等待 QMT 完成启动、版本检查或更新，登录按钮可用后将自动重试",
                "logging_in": "已提交 QMT 登录，正在等待登录成功",
                "update_skipped": "已按配置选择不立即升级，继续等待 QMT 登录",
                "update_downloading": "已同意 QMT 更新，正在等待客户端下载升级包",
                "update_installing": "QMT 正在安装更新，安装完成后将自动重启",
                "update_restarting": "QMT 安装完成，正在等待安装程序退出并重启客户端",
                "update_background": "已拒绝立即升级，正在监测客户端后台下载及后续提示",
            }.get(phase, "正在处理 QMT 启动")
            status = {
                "state": "logging_in", "login_state": "logging_in", "login_phase": phase,
                "login_succeeded": False, "message": message, "error": "",
                "login_degraded": bool(manual_reason), "compatibility_warning": manual_reason,
                "effective_auto_fill_credentials": settings["auto_fill_credentials"] and not manual_reason,
            }
            if manual_reason:
                status.update(_qmt_manual_login_status(manual_reason))
                status["login_phase"] = phase
                status["message"] += "；" + message
            _qmt_auto_login_update_session(row, status)

    def restart_after_challenge(current_pid=None, attempt=1):
        """Restart this binding when the login dialog still requires a captcha."""
        if should_cancel():
            return None
        with QMT_AUTO_LOGIN_LOCK:
            if should_cancel():
                return None
            stop = _qmt_auto_login_stop_xtitclient(
                row, paths, session=_qmt_auto_login_saved_session(row)
            )
            if should_cancel():
                return None
            launch = _qmt_auto_login_start_xtitclient(
                dict(paths, qmt_vm=row.get("qmt_vm")), use_link=False
            )
            running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
            new_pid = _qmt_auto_login_first_pid(running, launch)
            if not new_pid:
                return None
            on_pid(new_pid)
            _qmt_auto_login_update_session(row, {
                "login_state": "logging_in", "login_phase": "captcha_restart",
                "login_succeeded": False, "last_captcha_restart": {
                    "attempt": int(attempt or 1), "pid": new_pid, "stop": stop,
                }, "message": "QMT 需要验证码，已结束旧进程并重新启动登录",
                "error": "",
            })
            return {"pid": new_pid, "stop": stop, "launch": launch}

    def call_login(current_pid, *, before_poll=None):
        """Call login_running_qmt while remaining compatible with older hosts."""
        nonlocal manual_reason, manual_pid
        if manual_pid != current_pid:
            manual_reason, manual_pid = "", None
        if manual_reason:
            on_wait("manual_login_required")
            return {"outcome": "manual_login_required", "login_succeeded": False, "attempts": []}
        from cfquant.qmt_component_login import login_running_qmt
        kwargs = {
            "expected_pid": current_pid, "startup_timeout": None,
            "should_cancel": should_cancel, "on_wait": on_wait,
        }
        kwargs.update(login_environment=settings.get("login_environment", "live"),
                      trading_account=row.get("account_id", ""),
                      account_type=row.get("account_type", "STOCK"))
        if before_poll is not None:
            kwargs["before_poll"] = before_poll
        try:
            parameters = list(inspect.signature(login_running_qmt).parameters.values())
            if any(parameter.name == "trading_accounts" or parameter.kind == inspect.Parameter.VAR_KEYWORD
                   for parameter in parameters):
                accounts = _qmt_terminal_trading_accounts(paths["bin_dir"])
                if len(accounts) > 1:
                    kwargs["trading_accounts"] = accounts
            supports_challenge = any(
                parameter.name == "on_challenge" or parameter.kind == inspect.Parameter.VAR_KEYWORD
                for parameter in parameters
            )
        except (TypeError, ValueError):
            supports_challenge = True
        if supports_challenge:
            kwargs.update(on_challenge=restart_after_challenge, challenge_retries=1)
        try:
            return login_running_qmt(
                paths["bin_dir"], account,
                lambda: QmtCredentialStore(config_path).password(paths.get("credential_dir") or paths["bin_dir"], account),
                **kwargs,
            )
        except QmtLoginUnsupported as error:
            manual_reason, manual_pid = str(error), current_pid
            on_wait("manual_login_required")
            return {"outcome": "manual_login_required", "login_succeeded": False, "attempts": []}

    try:
        def login(current_pid, before_poll):
            return call_login(current_pid, before_poll=before_poll)
        if update_configured:
            def launch_after_update():
                launch = _qmt_auto_login_start_xtitclient(
                    dict(paths, qmt_vm=row.get("qmt_vm")), use_link=False)
                _qmt_auto_login_update_session(row, {"launcher_pid": launch.get("launcher_pid", 0)})
                return launch
            launch_options = {"launch_client": launch_after_update}
            result = manage_qmt_startup(
                paths["bin_dir"], pid, login if settings["auto_fill_credentials"] else None,
                auto_update=settings.get("auto_update", False), should_cancel=should_cancel, on_wait=on_wait, on_pid=on_pid,
                current_pid=lambda: pid,
                **launch_options,
            )
        else:
            # Keep the established login path for test doubles and clients
            # without a real executable. A real binding uses the native watcher
            # above even when its default policy is to decline updates.
            result = call_login(pid) if settings["auto_fill_credentials"] else {
                "outcome": "client_login", "login_succeeded": False, "attempts": []
            }
        outcome = result["outcome"]
        descriptions = {
            "logged_in": "QMT 已自动登录，等待已配置的策略连接",
            "already_logged_in": "QMT 已登录，等待已配置的策略连接",
            "password_required": "请在绑定设置中填写 QMT 登录账号和密码",
            "credential_error": "QMT 密码被拒绝，请修改绑定中保存的密码",
            "network_error": "QMT 服务器连接失败，交易时段将由登录巡检确认是否需要重启",
            "challenge": "QMT 需要验证码或其他人工验证",
            "timeout": "QMT 登录超时，交易时段将由登录巡检确认是否需要重启",
            "startup_timeout": "QMT 登录界面未就绪，请检查客户端启动状态",
            "login_not_ready": "QMT 正在登录或登录按钮尚未就绪",
            "login_environment_unverified": "国信 iQuant 已打开，但无法确认实盘或仿真环境，请通过本绑定重新启动登录",
            "trading_account_required": "国信平台已登录，请在绑定中填写目标资金账号",
            "trading_account_not_found": "国信平台已登录，但账号管理中未找到本绑定的资金账号及账号类型，请核对登录环境和绑定",
            "trading_account_login_failed": "国信资金账号登录失败，请检查账号密码、权限及客户端提示",
            "trading_account_pending": "国信平台已登录，目标资金账号尚未登录成功，请检查账号管理",
            "account_type_unsupported": "国信资金账号类型暂不支持自动登录",
            "account_ui_unsupported": "国信账号管理界面与已适配版本不一致，请手动检查资金账号登录状态",
            "process_exited": "QMT 已退出，自动登录已停止，请重新启动该绑定 QMT",
            "client_login": "由 QMT 自行登录，未自动填写账号密码或点击登录；连接状态以策略回连为准",
            "update_manual_required": "QMT 出现尚未适配的更新或安装提示，请手动处理后重启此绑定",
            "update_timeout": "QMT 更新等待超过 30 分钟，请检查下载或安装进度",
            "update_incomplete": "QMT 更新程序已退出，但未确认安装完成，请检查后重启此绑定",
            "update_restart_failed": "QMT 更新完成，但旧进程未退出，请检查后重启此绑定",
            "update_restart_limit": "QMT 更新后重复提示升级，已停止自动重启，请检查客户端版本",
            "update_dialog_changed": "QMT 更新窗口发生变化，已停止自动操作，请检查客户端",
            "update_command_failed": "QMT 更新窗口未响应，请检查客户端后重试",
            "update_process_changed": "QMT 更新进程与绑定不一致，已停止自动操作",
        }
        message = descriptions.get(outcome, "QMT 自动登录未完成")
        pending = _qmt_auto_login_saved_session(row).get("strategy_deploy_message")
        if pending and (result.get("login_succeeded") or outcome == "client_login"):
            message += "；" + pending
        updates = {"state": "logged_in" if result.get("login_succeeded") else "client_login" if outcome == "client_login" else "login_failed",
                   "login_state": outcome, "login_phase": "", "login_succeeded": bool(result.get("login_succeeded")),
                   "login_attempts": result.get("attempts", []), "message": message,
                   "update_count": result.get("update_count", 0),
                   "challenge_restarts": result.get("challenge_restarts", 0),
                   "challenge_restart_failed": bool(result.get("challenge_restart_error")),
                   "error": "" if result.get("login_succeeded") or outcome == "client_login" else message}
        if outcome == "challenge":
            if result.get("challenge_restart_error"):
                updates["message"] = updates["error"] = "验证码恢复时关闭或重新启动 QMT 失败，请检查进程权限后重试"
            elif result.get("challenge_restarts"):
                updates["message"] = updates["error"] = "QMT 重开一次后仍需要验证码或其他人工验证，请手动完成登录"
        updates.update(login_degraded=False, compatibility_warning="",
                       effective_auto_fill_credentials=settings["auto_fill_credentials"])
        if outcome == "manual_login_required":
            updates.update(_qmt_manual_login_status(manual_reason))
            if pending:
                updates["message"] += "；" + pending
    except QmtAutomationTimeout as error:
        updates = {"state": "login_failed", "login_state": "component_timeout", "login_phase": "",
                   "login_succeeded": False, "error": str(error), "message": str(error)}
    except (QmtAutomationError, QmtDependencyError) as error:
        updates = {"state": "login_failed", "login_state": "component_unavailable", "login_phase": "",
                   "login_succeeded": False, "error": str(error), "message": str(error)}
    except Exception:
        # Native exceptions and credential providers must never echo supplied data.
        updates = {"state": "login_failed", "login_state": "component_error", "login_phase": "", "login_succeeded": False,
                   "error": "QMT 组件登录失败，请检查客户端版本、登录账号及自动登录依赖",
                   "message": "QMT 组件登录失败，请检查客户端版本、登录账号及自动登录依赖"}
    # Do not let a stale worker overwrite a later process's state.
    if updates.get("error"):
        updates.update(login_degraded=False, compatibility_warning="",
                       effective_auto_fill_credentials=False)
    with QMT_AUTO_LOGIN_LOCK:
        if QMT_COMPONENT_JOBS.get(key) is not threading.current_thread():
            return
        if not should_cancel():
            bootstrap_phase = _qmt_auto_login_saved_session(row).get("strategy_bootstrap_phase")
            if updates.get("login_succeeded"):
                try:
                    for switched in paths.get("python_runtime_switches", []):
                        manager = QmtPythonRuntime(paths["bin_dir"], account_id=switched["account_id"])
                        try:
                            manager.verify_account_runtime(switched["runtime"])
                        except Exception:
                            # Retain the requested version for the next explicit start.
                            manager.defer_account_switch(switched["runtime"])
                            raise
                except Exception as error:
                    updates.update(error=str(error), message=str(error), state="python_runtime_error")
            if bootstrap_phase == "restarting" and updates.get("login_succeeded") and not updates.get("error"):
                updates.update(strategy_bootstrap_phase="complete", strategy_bootstrap_error="",
                               message="QMT 首次初始化已完成，已重新登录，等待托管策略连接")
            elif bootstrap_phase in ("waiting_login", "restarting") and updates.get("error"):
                updates.update(strategy_bootstrap_phase="error", strategy_bootstrap_error=updates["error"])
            elif bootstrap_phase in ("waiting_login", "restarting") and updates.get("login_degraded"):
                updates.update(strategy_bootstrap_phase="", strategy_bootstrap_error="",
                               strategy_deploy_message="请完成手动登录，正常退出后在绑定页面重新启动以继续配置策略")
                updates["message"] = _qmt_manual_login_status(updates.get("compatibility_warning"))["message"]
                updates["message"] += "；" + updates["strategy_deploy_message"]
            _qmt_auto_login_update_session(row, updates)
    try:
        if (paths.get("strategy_bootstrap_pending") and updates.get("login_succeeded")
                and not updates.get("error") and not should_cancel()):
            _qmt_complete_strategy_bootstrap(row, paths, pid, should_cancel)
    finally:
        with QMT_AUTO_LOGIN_LOCK:
            if QMT_COMPONENT_JOBS.get(key) is threading.current_thread():
                QMT_COMPONENT_JOBS.pop(key, None)


def _qmt_queue_component_login(row, paths, pid):
    key = _qmt_component_job_key(paths["bin_dir"])
    job = QMT_COMPONENT_JOBS.get(key)
    if job and job.is_alive():
        return False
    worker = threading.Thread(target=_qmt_component_login_worker,
                              args=(dict(row), dict(paths), pid, WEB_CONFIG.path),
                              name="qmt-component-login-%s" % pid, daemon=True)
    worker.qmt_pid = pid
    QMT_COMPONENT_JOBS[key] = worker
    worker.start()
    return True


def _qmt_auto_login_first_pid(processes, launch=None):
    launch = launch if isinstance(launch, dict) else {}
    try:
        pid = int(launch.get("pid") or 0)
    except Exception:
        pid = 0
    if pid > 0:
        return pid
    for process in processes or []:
        try:
            pid = int(process.get("pid") or 0)
        except Exception:
            pid = 0
        if pid > 0:
            return pid
    return 0


def qmt_auto_login_apply_for_account(row, request=None, restart=False, reason="save", strategy_deploy=None):
    targets = [_qmt_terminal_login_target(target) for target in _qmt_auto_login_targets(row)]
    def apply(target):
        settings = request if target.get("account_key") == row.get("account_key") else target.get("qmt_auto_login")
        return _qmt_auto_login_apply_for_target(target, settings, restart, reason, strategy_deploy)
    if len(targets) > 1:
        return _qmt_auto_login_aggregate([
            dict(apply(target), qmt_role=original.get("qmt_role", "normal"))
            for original, target in zip(_qmt_auto_login_targets(row), targets)])
    return apply(targets[0])


def _qmt_auto_login_apply_for_target(row, request=None, restart=False, reason="save", strategy_deploy=None):
    from cfquant.qmt_native_worker import QmtAutomationTimeout
    if _qmt_update_is_paused():
        return {"configured": False, "deferred": True, "login_state": "maintenance",
                "message": "更新维护期间暂停启动 QMT", "qmt_dir": (row or {}).get("qmt_dir", "")}
    row = row or {}
    requested_restart = bool(restart)
    settings = normalize_qmt_auto_login_settings(request, existing=row.get("qmt_auto_login"))
    policy = management_qmt_start_policy()
    if policy is not None:
        settings["enabled"] = policy
    qmt_dir = normalize_optional_path(row.get("qmt_dir") or row.get("python_dir"))
    result = {
        "enabled": bool(settings["enabled"]),
        "auto_fill_credentials": settings["auto_fill_credentials"],
        "auto_update": settings.get("auto_update", False),
        "login_degraded": False,
        "compatibility_warning": "",
        "effective_auto_fill_credentials": settings["auto_fill_credentials"],
        "configured": False,
        "started": False,
        "restarted": False,
        "pid": 0,
        "launch_pid": 0,
        "restart_pid": 0,
        "launcher_pid": 0,
        "account_key": _qmt_auto_login_session_key(row),
        "account_id": str(row.get("account_id") or ""),
        "qmt_dir": qmt_dir,
        "restart_times": list(settings["restart_times"]),
        "reminder": QMT_AUTO_LOGIN_REMINDER,
        "message": "",
    }
    if not settings["auto_fill_credentials"]:
        result["reminder"] = "已关闭自动输入账号和密码。请在 QMT 内开启自动登录；仅记住密码的客户端仍需手动点击登录。在线情况以绑定连接状态为准。"
        if qmt_dir:
            # Cancel an existing login even when deployment defers this launch.
            with QMT_AUTO_LOGIN_LOCK:
                QMT_COMPONENT_JOBS.pop(_qmt_component_job_key(qmt_dir), None)
    if not settings["enabled"]:
        result["message"] = "QMT 自动启动未启用"
        result["effective_auto_fill_credentials"] = False
        _qmt_auto_login_update_session(row, {
            "enabled": False,
            "state": "disabled",
            "login_state": "disabled", "login_phase": "", "login_succeeded": False,
            "login_degraded": False, "compatibility_warning": "",
            "effective_auto_fill_credentials": False,
            "strategy_bootstrap_phase": "", "strategy_bootstrap_error": "",
            "qmt_dir": qmt_dir,
            "restart_times": list(settings["restart_times"]),
            "message": result["message"],
            "error": "",
        })
        return result
    deploy_targets = (strategy_deploy or {}).get("targets") if isinstance(strategy_deploy, dict) else None
    if isinstance(deploy_targets, list) and any(
        isinstance(target, dict) and target.get("state") == "waiting_exit"
        for target in deploy_targets
    ):
        result.update({
            "configured": False,
            "deferred": True,
            "message": "策略部署正在等待 QMT 完全退出，暂不自动启动；部署完成后再启动 QMT",
        })
        _qmt_auto_login_update_session(row, {
            "enabled": True,
            "state": "waiting_deploy",
            "qmt_dir": qmt_dir,
            "restart_times": list(settings["restart_times"]),
            "message": result["message"],
            "error": "",
        })
        return result
    try:
        with QMT_AUTO_LOGIN_LOCK:
            if _qmt_update_is_paused():
                raise ProjectUpdateBusyError("更新维护期间暂停启动 QMT")
            paths = _qmt_auto_login_paths(qmt_dir)
            paths = dict(paths, qmt_vm=normalize_qmt_vm_settings(row.get("qmt_vm"), strict=True))
            source = row.get("_qmt_binding_source_row")
            if source:
                # Both terminals use this binding's account/password. Read the
                # authoritative encrypted entry so password changes cannot leave
                # a stale copy under the trade directory.
                paths["credential_dir"] = source.get("qmt_dir") or source.get("python_dir")
            _proxy_env, proxy_status = _qmt_proxy_for_process(dict(paths, qmt_proxy=row.get("qmt_proxy"),
                account_key=_qmt_auto_login_session_key(row.get("_qmt_binding_source_row") or row)))
            if qmt_vm_settings_enabled(paths["qmt_vm"]):
                preflight_feature_process(paths["bin_dir"], paths["qmt_vm"])
            if settings["auto_fill_credentials"]:
                from cfquant.qmt_native_worker import QmtLoginUnsupported
                try:
                    _qmt_component_login_preflight(paths, settings)
                except QmtAutomationTimeout as error:
                    # Credentials have already been validated. Only an absent
                    # terminal's exit recovery may defer the native preflight;
                    # QtLoginBackend repeats compatibility checks before input.
                    if (reason != "process_exit" or requested_restart or error.operation != "open"
                            or _qmt_auto_login_processes(paths["bin_dir"], strict=True)):
                        raise
                    result["login_preflight_deferred"] = True
                except QmtLoginUnsupported as error:
                    paths["login_compatibility_warning"] = str(error)
            manual_reason = str(paths.get("login_compatibility_warning") or "")
            key = _qmt_component_job_key(paths["bin_dir"])
            running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
            if reason == "process_exit" and running:
                # Another start may have won the race after the watchdog scan.
                result.update(configured=True, pid=_qmt_auto_login_first_pid(running, None),
                              message="QMT 已恢复运行，无需再次启动")
                return result
            job = QMT_COMPONENT_JOBS.get(key)
            session = _qmt_auto_login_saved_session(row)
            # If compatibility changed while a worker was active, replace that
            # worker so its cancellation check stops any credential submission.
            same_login_mode = bool(manual_reason) == bool(session.get("login_degraded"))
            if (settings["auto_fill_credentials"] and not restart and job and job.is_alive()
                    and same_login_mode
                    and any(process["pid"] == getattr(job, "qmt_pid", None) for process in running)):
                result.update(configured=True, login_state="logging_in", message="该 QMT 正在启动登录，请等待本次操作完成")
                for field in ("strategy_bootstrap_phase", "strategy_bootstrap_error",
                              "strategy_deploy_deferred", "strategy_deploy_message"):
                    if field in session:
                        result[field] = session[field]
                if manual_reason:
                    result.update(_qmt_manual_login_status(manual_reason))
                    result["pid"] = job.qmt_pid
                return result
            # Credential automation needs a fresh process. Manual fallback
            # keeps the running terminal unless a restart was explicitly requested.
            restart = bool(restart or (running and not manual_reason))
            QMT_COMPONENT_JOBS.pop(key, None)
            stop = None
            if restart:
                stop = _qmt_auto_login_stop_xtitclient(row, paths, session=_qmt_auto_login_saved_session(row))
            running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
            if restart and running:
                raise RuntimeError("旧 QMT 进程未完全退出，已停止重启，避免重复启动")
            launch = None
            preparation = {}
            python_preparation = {}
            if not running:
                python_preparation = _qmt_apply_pending_python_runtime(
                    row, paths, require_config=reason == "strategy-bootstrap-final")
                paths["python_runtime_switches"] = python_preparation["switched"]
                if (requested_restart and os.path.exists(paths.get("exe_path") or "")
                        and (row.get("qmt_strategy") or {}).get("enabled")):
                    # A manual or scheduled QMT restart must rebuild the
                    # managed package after the old process has exited.  This
                    # keeps the injected strategy code in lockstep with the
                    # current Web source even when no Web restart occurred.
                    binding_row = row.get("_qmt_binding_source_row") or row
                    identity = write_qmt_bridge_identity(binding_row)
                    identity["market_identities"] = write_qmt_market_bridge_identities(binding_row)
                    deployment = configure_account_qmt_strategies(binding_row, identity, force=True)
                    if deployment.get("error"):
                        raise RuntimeError(deployment["error"])
                # Startup refresh may have rebuilt a managed package while the
                # old QMT was still running. The background deployer cannot
                # catch an immediate stop/start, so finish offline work here.
                preparation = QMT_STRATEGIES.prepare_for_start(paths["bin_dir"]) or {}
                if reason == "strategy-bootstrap-final" and preparation.get("waiting_account"):
                    raise RuntimeError("策略账户配置尚未完成，已停止第二次启动，请核对资金账号和账户类型")
                launch = _qmt_auto_login_start_xtitclient(paths, use_link=False)
                running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
            pid = _qmt_auto_login_first_pid(running, launch)
            started = bool(launch)
            result.update({
                "configured": True,
                "started": started and not restart,
                "restarted": bool(restart),
                "pid": pid,
                "launch_pid": pid if not restart else 0,
                "restart_pid": pid if restart else 0,
                "launcher_pid": int((launch or {}).get("launcher_pid") or 0),
                "bin_dir": paths["bin_dir"],
                "exe_path": paths["exe_path"],
                "processes": running,
                "launch": launch or {},
                "stop": stop,
                "proxy": (launch or {}).get("proxy") or proxy_status,
            })
            if restart:
                result["message"] = (
                    "已结束旧进程并重新启动 QMT，PID: %s" % pid
                    if pid else "已执行计划重启，但暂未获取到 QMT 进程 PID"
                )
            elif started:
                result["message"] = (
                    "已启动绑定目录 XtItClient.exe，PID: %s" % pid
                    if pid else "已发起启动绑定目录 XtItClient.exe，暂未获取到进程 PID"
                )
            else:
                result["message"] = (
                    "已检测到绑定目录 QMT 正在运行，PID: %s" % pid
                    if pid else "已检测绑定目录 QMT 进程，但暂未获取到 PID"
                )
            login_state = "logging_in" if settings["auto_fill_credentials"] else "client_login"
            if not settings["auto_fill_credentials"]:
                result["message"] += "；由 QMT 自行登录，未自动填写账号密码或点击登录；若仅记住密码，请手动登录"
            result["login_state"] = login_state
            result["strategy_deploy_deferred"] = bool(preparation.get("waiting_account"))
            # Runtime installation owns its own stop/switch/start sequence.
            result["python_runtime_pending"] = bool(python_preparation.get("pending"))
            result["python_runtime_switches"] = python_preparation.get("switched", [])
            bootstrap_pending = ((result["strategy_deploy_deferred"] or result["python_runtime_pending"])
                                 and settings["auto_fill_credentials"] and not manual_reason
                                 and not reason.startswith("python-runtime-bootstrap-")
                                 and reason != "strategy-bootstrap-final")
            paths["strategy_bootstrap_pending"] = bootstrap_pending
            result["strategy_bootstrap_phase"] = ("waiting_login" if bootstrap_pending else
                                                   "restarting" if reason == "strategy-bootstrap-final" else "")
            result["strategy_bootstrap_error"] = ""
            result["strategy_deploy_message"] = (
                "正在自动完成首次登录、正常退出、应用 Python 执行器和策略配置，再重新启动，请保持 cfquant 运行"
                if bootstrap_pending else
                "所选 Python 执行器等待首次登录生成配置；请完成登录并正常退出，再从绑定页面启动以自动应用"
                if result["python_runtime_pending"] else
                "策略部署等待 QMT 登录生成账号绑定键；首次登录后请正常退出 QMT，再重新启动以完成部署"
                if result["strategy_deploy_deferred"] else "")
            if manual_reason:
                result.update(_qmt_manual_login_status(manual_reason))
                login_state = "manual_login_required"
            if result["strategy_deploy_message"]:
                result["message"] += "；" + result["strategy_deploy_message"]
            session_update = {
                "enabled": True,
                "auto_fill_credentials": settings["auto_fill_credentials"],
                "auto_update": settings.get("auto_update", False),
                "state": login_state,
                "login_state": login_state,
                "login_phase": "",
                "login_succeeded": False,
                "login_attempts": [],
                "challenge_restarts": 0,
                "challenge_restart_failed": False,
                "last_captcha_restart": None,
                "dependency_error": False,
                "dependencies": None,
                "qmt_dir": qmt_dir,
                "bin_dir": paths["bin_dir"],
                "exe_path": paths["exe_path"],
                "pid": pid,
                "launch_pid": result["launch_pid"],
                "restart_pid": result["restart_pid"],
                "launcher_pid": result["launcher_pid"],
                "restart_times": list(settings["restart_times"]),
                "last_reason": reason,
                "last_stop": stop,
                "strategy_deploy_deferred": result["strategy_deploy_deferred"],
                "strategy_bootstrap_phase": result["strategy_bootstrap_phase"],
                "strategy_bootstrap_error": "",
                "strategy_deploy_message": result["strategy_deploy_message"],
                "message": result["message"],
                "error": "",
                "login_degraded": bool(manual_reason), "compatibility_warning": manual_reason,
                "effective_auto_fill_credentials": settings["auto_fill_credentials"] and not manual_reason,
            }
            _qmt_auto_login_update_session(row, session_update)
            login_row = dict(row, qmt_auto_login=settings)
            if pid and (settings["auto_fill_credentials"] or "auto_update" in settings):
                _qmt_queue_component_login(login_row, paths, pid)
    except Exception as error:
        result.update({
            "configured": False,
            "effective_auto_fill_credentials": False,
            "login_state": "component_timeout" if isinstance(error, QmtAutomationTimeout) else "component_unavailable",
            "login_succeeded": False,
            "login_degraded": False, "compatibility_warning": "",
            "error": str(error),
            "message": "QMT 自动启动配置失败: %s" % error,
            "strategy_bootstrap_phase": "error" if reason == "strategy-bootstrap-final" else "",
            "strategy_bootstrap_error": str(error) if reason == "strategy-bootstrap-final" else "",
        })
        from cfquant.qmt_dependencies import QmtDependencyError
        if isinstance(error, QmtDependencyError):
            result["dependency_error"] = True
            result["message"] = "自动登录组件不可用，请手动启动并登录 QMT；绑定保存状态请以配置结果为准。"
            result["dependencies"] = check_login_dependencies(refresh=True)
        _qmt_auto_login_update_session(row, {
            "enabled": True,
            "state": "error",
            "login_state": result["login_state"], "login_phase": "", "login_succeeded": False,
            "qmt_dir": qmt_dir,
            "restart_times": list(settings["restart_times"]),
            "error": str(error),
            "message": result["message"],
            "dependency_error": result.get("dependency_error", False),
            "dependencies": result.get("dependencies"),
            "strategy_bootstrap_phase": result["strategy_bootstrap_phase"],
            "strategy_bootstrap_error": result["strategy_bootstrap_error"],
            "login_degraded": False, "compatibility_warning": "",
            "effective_auto_fill_credentials": False,
        })
    return result


def qmt_auto_login_restart_for_account(row, request=None, reason="manual"):
    row = row or {}
    account_key = _qmt_auto_login_session_key(row)
    _record_monitor_notification("record_qmt_restart", account_key, "started",
                                 {"reason": reason})
    settings = normalize_qmt_auto_login_settings(request, existing=row.get("qmt_auto_login"))
    settings["enabled"] = True
    try:
        result = qmt_auto_login_apply_for_account(row, settings, restart=True, reason=reason)
    except Exception as error:
        _record_monitor_notification("record_qmt_restart", account_key, "failed",
                                     {"reason": reason, "error": str(error)})
        raise
    phase = "success" if result.get("configured") and not result.get("error") else "failed"
    _record_monitor_notification("record_qmt_restart", account_key, phase,
                                 {"reason": reason, "result": result})
    return result


QMT_RETRYABLE_LOGIN_STATES = ("network_error", "timeout", "startup_timeout", "login_not_ready",
                              "trading_account_pending")
# These failures do not authorize repeating credential entry or restarting a
# live terminal. A positively identified account response may clear them.
QMT_OBSERVE_ONLY_LOGIN_STATES = ("component_timeout", "component_unavailable", "component_error")


def _qmt_login_reply_matches_terminal(row, session, reply):
    """Require binding, live process and Pipe source identity for stale errors."""
    try:
        pid = session["pid"]
        if not row.get("account_key") or reply.get("account_key") != row["account_key"]:
            return False
        bridge = resolve_bridge_id(account_id=row["account_id"], bridge_id=row.get("bridge_id"),
                                   account_type=row.get("account_type"), account_key=row["account_key"])
        if reply.get("base_bridge_id") != bridge:
            return False
        paths = _qmt_auto_login_paths(row["qmt_dir"])
        running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
        if len(running) != 1 or running[0]["pid"] != pid:
            return False
        hub = PIPE_HUB.status().get("status") or {}
        if not 0 <= time.time() - hub.get("sampled_at", 0) < 15:
            return False
        channel = bridge_channels(reply["bridge_id"]).get(reply["channel"])
        state = (hub.get("qmt_channel_states") or {}).get(channel) or {}
        return bool(state.get("ready") and all(
            str((state.get(direction) or {}).get("process_id")) == str(pid)
            for direction in ("rx", "tx")))
    except Exception:
        return False


def _qmt_login_health(row, session):
    account_id = str(row.get("account_id") or "").strip()
    account_type = normalize_account_type(row.get("account_type"))
    failed = session.get("login_state") in QMT_RETRYABLE_LOGIN_STATES and not session.get("login_succeeded")
    if is_advanced_transport_mode(row.get("mode")) and row.get("qmt_role") != "trade":
        return "login_failed" if failed else "unknown"
    try:
        reply = account_request(account_id, row.get("bridge_id"), None, "xttrader.query_account_status",
                                {"account": {"account_id": account_id, "account_type": account_type}},
                                account_type=account_type, account_key=row.get("account_key"),
                                timeout=2.0, mark_offline_on_timeout=False)
        records = reply.get("result") or []
        if row.get("qmt_role") == "trade" and reply.get("channel") != "trade":
            return "unknown"
        if (session.get("login_state") in QMT_OBSERVE_ONLY_LOGIN_STATES
                and not _qmt_login_reply_matches_terminal(row, session, reply)):
            return "unknown"
        matches = [item for item in records if isinstance(item, dict)
                   and str(item.get("account_id") or "").strip() == account_id
                   and item.get("account_type") is not None
                   and normalize_account_type(item["account_type"]) == account_type]
    except Exception:
        return "login_failed" if failed else "unknown"
    if len(matches) != 1:
        return "login_failed" if failed and not records else "unknown"
    status = matches[0].get("status")
    if type(status) is int and status == 0:
        return "healthy"
    if type(status) is int and status in (1, 3, 7):
        return "account_unavailable"
    return "unknown"


class QmtAutoLoginRestartScheduler:
    def __init__(self, interval=20.0, clock=time.monotonic):
        self.interval = float(interval or 20.0)
        self.clock = clock
        self.health_checks = {}
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()

    def start(self):
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run_loop, name="qmt-auto-login-restart", daemon=True)
        self._thread.start()

    def close(self):
        self._stop.set()
        thread = self._thread
        if thread and thread.is_alive():
            thread.join(timeout=2.0)

    def _run_loop(self):
        while not self._stop.wait(self.interval):
            try:
                self.run_pending()
            except Exception as error:
                safe_print("QMT 自动重启调度失败: %s" % error)

    def _check_login(self, row, settings, directory):
        checks = self.health_checks
        session = _qmt_auto_login_saved_session(row)
        pid = session.get("pid")
        job = QMT_COMPONENT_JOBS.get(directory)
        observe_only = session.get("login_state") in QMT_OBSERVE_ONLY_LOGIN_STATES
        if (not settings["auto_fill_credentials"] or not pid or session.get("login_degraded")
                or (session.get("effective_auto_fill_credentials") is False and not observe_only)
                or session.get("login_state") not in (("logged_in", "already_logged_in")
                    + QMT_RETRYABLE_LOGIN_STATES + QMT_OBSERVE_ONLY_LOGIN_STATES)
                or session.get("strategy_bootstrap_phase") == "error" or (job and job.is_alive())
                or QMT_STRATEGY_RECOVERY.login_recovery_blocked(row["qmt_dir"], pid)):
            checks.pop(directory, None)
            return
        now = self.clock()
        state = checks.setdefault(directory, {})
        identity = (pid, _qmt_auto_login_session_key(row), session.get("updated_at"))
        if state.get("identity") != identity or now - state.get("checked", now) > 60:
            state.update(identity=identity, failures=0)
        if now < state.get("next_check", 0):
            return
        state.update(checked=now, next_check=now + 20)
        health = _qmt_login_health(row, session)
        if health in ("healthy", "unknown"):
            state["failures"] = 0
            if health == "healthy":
                state.pop("retry_at", None)
                if session.get("login_state") in QMT_RETRYABLE_LOGIN_STATES + QMT_OBSERVE_ONLY_LOGIN_STATES:
                    with QMT_AUTO_LOGIN_LOCK:
                        current_job = QMT_COMPONENT_JOBS.get(directory)
                        if (_qmt_auto_login_saved_session(row) == session
                                and not (current_job and current_job.is_alive())
                                and qmt_terminal_binding(WEB_CONFIG.account_configs(), row["qmt_dir"]) == row
                                and not _qmt_update_is_paused()):
                            _qmt_auto_login_update_session(row, dict(state="logged_in", login_state="logged_in",
                                login_succeeded=True, error="", effective_auto_fill_credentials=True,
                                message="交易账号巡检已确认登录正常"))
            return
        if observe_only:
            state["failures"] = 0
            return
        state["failures"] = state.get("failures", 0) + 1
        if state["failures"] < 3 or now < state.get("retry_at", 0):
            return
        recovery = QMT_STRATEGY_RECOVERY
        if not recovery.run_lock.acquire(blocking=False):
            state["failures"] = 0
            return
        try:
            state["failures"] = 0
            if recovery.login_recovery_blocked(row["qmt_dir"], pid):
                return
            with QMT_AUTO_LOGIN_LOCK:
                current = qmt_terminal_binding(WEB_CONFIG.account_configs(), row["qmt_dir"])
                job = QMT_COMPONENT_JOBS.get(directory)
                if (current != row or _qmt_update_is_paused() or management_qmt_start_policy() is False
                        or self._stop.is_set() or (job and job.is_alive())
                        or _qmt_auto_login_saved_session(row) != session):
                    return
                with QMT_PYTHON_RUNTIME_JOBS_LOCK:
                    if any(task.get("state") in ("queued", "running")
                           and _qmt_component_job_key(task.get("qmt_dir") or "") == directory
                           for task in QMT_PYTHON_RUNTIME_JOBS.values()):
                        return
                paths = _qmt_auto_login_paths(row["qmt_dir"])
                processes = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
                if len(processes) != 1 or _qmt_auto_login_first_pid(processes) != pid:
                    return
                state["retry_at"] = now + 120
                return qmt_auto_login_restart_for_account(row, settings, reason="login_health:" + health)
        finally:
            recovery.run_lock.release()

    def _run_slot(self, row, settings, slot, fired_key):
        recovery = QMT_STRATEGY_RECOVERY
        if not recovery.run_lock.acquire(blocking=False):
            return None
        try:
            session = _qmt_auto_login_saved_session(row)
            if recovery.login_recovery_blocked(row["qmt_dir"], session.get("pid")):
                return None
            with QMT_AUTO_LOGIN_LOCK:
                if _qmt_update_is_paused():
                    return None
                state = _qmt_auto_login_read_state_locked()
                fired = state.setdefault("scheduled_runs", {})
                if fired_key in fired:
                    return None
                fired[fired_key] = time.time()
                cutoff = time.time() - 86400 * 7
                state["scheduled_runs"] = {key: value for key, value in fired.items() if value >= cutoff}
                _qmt_auto_login_write_state_locked(state)
            try:
                return qmt_auto_login_restart_for_account(row, settings, reason="scheduled:%s" % slot)
            except Exception:
                return {"error": "计划重启失败，请检查终端状态", "account_key": _qmt_auto_login_session_key(row)}
        finally:
            recovery.run_lock.release()

    def run_pending(self, now=None):
        if _qmt_update_is_paused():
            return []
        if management_qmt_start_policy() is False:
            return []
        if WEB_CONFIG is None:
            return []
        if now is None:
            import datetime
            now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).timetuple()
        current_day = time.strftime("%Y-%m-%d", now)
        import datetime
        from cfquant.trading_calendar import is_trading_day
        day = datetime.date(now.tm_year, now.tm_mon, now.tm_mday)
        if not is_trading_day(day):
            self.health_checks.clear()
            return []
        configs = WEB_CONFIG.account_configs()
        results = []
        minute = now.tm_hour * 60 + now.tm_min
        monitor = 540 <= minute < 690 or 780 <= minute < 900
        with self._lock:
            monitored = set()
            for row in _qmt_auto_login_configured_targets(configs):
                if not isinstance(row, dict) or not account_config_is_enabled(row):
                    continue
                settings = normalize_qmt_auto_login_settings(row.get("qmt_auto_login"))
                if not settings["enabled"] or not row.get("qmt_dir"):
                    continue
                # Catch up a delayed poll or web restart for ten minutes, never midday.
                directory = _qmt_component_job_key(row["qmt_dir"])
                scheduled = False
                slots = [slot for slot in settings["restart_times"]
                         if 0 <= minute - (int(slot[:2]) * 60 + int(slot[3:])) <= 10]
                for slot in slots:
                    fired_key = "%s|%s|%s" % (directory, current_day, slot)
                    result = self._run_slot(row, settings, slot, fired_key)
                    if result is not None:
                        scheduled = True
                        results.append(result)
                if monitor and not scheduled:
                    monitored.add(directory)
                    try:
                        result = self._check_login(row, settings, directory)
                        if result:
                            results.append(result)
                    except Exception as error:
                        self.health_checks.pop(directory, None)
                        safe_print("QMT 登录巡检失败: %s" % error)
            self.health_checks = {key: value for key, value in self.health_checks.items() if key in monitored}
        return results


QMT_AUTO_LOGIN_RESTART_SCHEDULER = QmtAutoLoginRestartScheduler()


class QmtProcessWatchdog(QmtAutoLoginRestartScheduler):
    """Observe terminal identity without injecting; recover saved auto-start bindings."""

    def __init__(self, interval=10.0, clock=time.monotonic):
        super().__init__(interval)
        self.clock = clock
        self.observed = {}

    def run_pending(self):
        if _qmt_update_is_paused():
            return []
        policy = management_qmt_start_policy()
        if policy is False or WEB_CONFIG is None:
            self.observed.clear()
            return []
        results, seen = [], set()
        with self._lock:
            for row in _qmt_auto_login_configured_targets(WEB_CONFIG.account_configs()):
                if not isinstance(row, dict):
                    continue
                settings = normalize_qmt_auto_login_settings(row.get("qmt_auto_login"))
                if not account_config_is_enabled(row) or (policy is None and not settings["enabled"]):
                    continue
                directory = row.get("qmt_dir") or row.get("python_dir")
                if not directory:
                    continue
                key = _qmt_component_job_key(directory)
                if key in seen:
                    continue
                seen.add(key)
                try:
                    with QMT_AUTO_LOGIN_LOCK:
                        if _qmt_update_is_paused():
                            return results
                        paths = _qmt_auto_login_paths(directory)
                        now = self.clock()
                        state = self.observed.setdefault(key, {"attempts": 0})
                        session = _qmt_auto_login_saved_session(row)
                        running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
                        if running:
                            state.pop("missing_since", None)
                            state.setdefault("stable_since", now)
                            state["armed"] = True
                            if now - state["stable_since"] >= 300:
                                state["attempts"] = 0
                                state.pop("retry_at", None)
                            continue
                        state.pop("stable_since", None)
                        # A saved launch also arms recovery across a Web reload.
                        if not state.get("armed") and not session.get("pid"):
                            continue
                        job = QMT_COMPONENT_JOBS.get(key)
                        if job and job.is_alive():
                            state.pop("missing_since", None)
                            continue  # Login/update/bootstrap owns its process transitions.
                        with QMT_PYTHON_RUNTIME_JOBS_LOCK:
                            runtime_busy = any(
                                task.get("state") in ("queued", "running")
                                and _qmt_component_job_key(task.get("qmt_dir") or "") == key
                                for task in QMT_PYTHON_RUNTIME_JOBS.values())
                        if (runtime_busy or session.get("state") == "waiting_deploy"
                                or session.get("strategy_bootstrap_phase") == "error"):
                            # A failed first-time setup can intentionally leave
                            # QMT closed. Retrying it as a crash loops logins.
                            state.pop("missing_since", None)
                            continue
                        missing = state.setdefault("missing_since", now)
                        if now - missing < self.interval or now < state.get("retry_at", 0):
                            continue
                        state["attempts"] += 1
                        delay = min(300, 60 * 2 ** min(state["attempts"] - 1, 3))
                        state["retry_at"] = now + delay
                        _record_monitor_notification("record_qmt_restart", _qmt_auto_login_session_key(row),
                                                     "started", {"reason": "process_exit"})
                        result = qmt_auto_login_apply_for_account(row, settings, restart=False,
                                                                 reason="process_exit")
                        recovery = {"attempts": state["attempts"], "retry_after_seconds": delay,
                                    "last_attempt_at": time.time(), "result": result}
                        _qmt_auto_login_update_session(row, {"process_recovery": recovery})
                        phase = "success" if result.get("configured") and not result.get("error") else "failed"
                        _record_monitor_notification("record_qmt_restart", _qmt_auto_login_session_key(row),
                                                     phase, {"reason": "process_exit", "result": result})
                        safe_print("QMT 退出自动恢复 account=%s attempt=%s configured=%s error=%s" % (
                            _qmt_auto_login_session_key(row), state["attempts"],
                            bool(result.get("configured")), result.get("error") or ""))
                        results.append(result)
                except Exception as error:
                    # An inaccessible terminal is not evidence that it exited.
                    if key in self.observed:
                        self.observed[key].pop("missing_since", None)
                    safe_print("QMT 进程守护检查失败 account=%s error=%s" % (
                        _qmt_auto_login_session_key(row), error))
            self.observed = {key: value for key, value in self.observed.items() if key in seen}
        return results


QMT_PROCESS_WATCHDOG = QmtProcessWatchdog()


def start_configured_qmt_on_center_startup(should_stop=None):
    """Apply the center's QMT startup policy, including when pages are disabled."""
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    results = []
    seen_dirs = set()
    for row in _qmt_auto_login_configured_targets(configs):
        if should_stop and should_stop():
            break
        if not isinstance(row, dict) or not account_config_is_enabled(row):
            continue
        settings = normalize_qmt_auto_login_settings(row.get("qmt_auto_login"))
        policy = management_qmt_start_policy()
        if policy is False or (policy is None and not settings["enabled"]):
            continue
        qmt_dir = normalize_optional_path(row.get("qmt_dir") or row.get("python_dir"))
        key = _qmt_component_job_key(qmt_dir) if qmt_dir else ""
        if key and key in seen_dirs:
            continue
        if key:
            seen_dirs.add(key)
        try:
            result = qmt_auto_login_apply_for_account(
                row, settings, restart=False, reason="web_startup"
            )
        except Exception as error:
            result = {
                "enabled": True,
                "configured": False,
                "started": False,
                "account_id": str(row.get("account_id") or ""),
                "qmt_dir": qmt_dir,
                "error": str(error),
                "message": "中心服务自动启动 QMT 失败: %s" % error,
            }
        results.append(result)
        if result.get("error"):
            safe_print(
                "cfquant 中心服务启动 QMT 失败 account=%s qmt_dir=%s error=%s"
                % (result.get("account_id") or "-", qmt_dir or "-", result.get("error"))
            )
        else:
            safe_print(
                "cfquant 中心服务启动 QMT account=%s qmt_dir=%s started=%s"
                % (result.get("account_id") or "-", qmt_dir or "-", bool(result.get("started")))
            )
    return results


# Keep the original entry point for callers predating the center service.
start_configured_qmt_on_web_startup = start_configured_qmt_on_center_startup


def auto_deploy_qmt_core_for_all_accounts(source_dir=None, sync_entry_scripts=False):
    """Copy the current core into every distinct QMT directory in saved bindings.

    Full updates also replace raw entry files and rebuild managed import
    packages. Plain startup core sync leaves entries to the strategy manager.
    """
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    targets = []
    seen = {}

    def add_target(qmt_dir, qmt_role, row, bridge_id=None, market=""):
        qmt_dir = normalize_optional_path(qmt_dir)
        if not qmt_dir:
            return
        resolved_dir = qmt_dir
        try:
            if UPDATER is not None:
                resolved = UPDATER._target_paths(qmt_dir)
                resolved_dir = normalize_optional_path(resolved.get("python_dir") or qmt_dir)
        except Exception:
            resolved_dir = qmt_dir
        key = os.path.normcase(os.path.abspath(os.path.normpath(resolved_dir)))
        mode = normalize_transport_mode(row.get("mode") or "ctypes")
        entry_script = qmt_entry_script_name_for_target(mode, qmt_role, market)
        if sync_entry_scripts:
            key = (key, entry_script)
        account_key = str(row.get("account_key") or "").strip()
        if key in seen:
            if account_key and account_key not in seen[key]["account_keys"]:
                seen[key]["account_keys"].append(account_key)
            return
        target = {
            "key": key,
            "qmt_dir": qmt_dir,
            "qmt_role": str(qmt_role or "normal"),
            "bridge_id": normalize_bridge_id(bridge_id or row.get("bridge_id") or DEFAULT_BRIDGE_ID),
            "account_keys": [account_key] if account_key else [],
            "market": market,
            "mode": mode,
        }
        if sync_entry_scripts:
            target["entry_script"] = entry_script
        seen[key] = target
        targets.append(target)

    for row in configs.values():
        if not isinstance(row, dict):
            continue
        if not account_config_is_enabled(row):
            continue
        add_target(
            row.get("qmt_dir") or row.get("python_dir"),
            "normal",
            row,
        )
        if is_advanced_transport_mode(row.get("mode") or "ctypes"):
            add_target(
                row.get("qmt_trade_dir")
                or row.get("trade_qmt_dir")
                or row.get("advanced_qmt_dir")
                or row.get("qmt_trade_core_dir"),
                "trade",
                row,
            )
        if parse_config_bool(row.get("market_routing_enabled"), False):
            routes = normalize_market_bridge_config(
                row.get("market_bridges") or {},
                account_id=row.get("account_id"),
                account_type=row.get("account_type") or "STOCK",
                parent_bridge_id=row.get("bridge_id") or DEFAULT_BRIDGE_ID,
                enabled=True,
                default_qmt_dir=row.get("qmt_dir") or row.get("python_dir"),
            )
            for market, route in routes.items():
                if route.get("enabled", True) is False:
                    continue
                add_target(
                    route.get("qmt_dir"),
                    "market_%s" % market,
                    row,
                    bridge_id=route.get("bridge_id") or row.get("bridge_id"),
                    market=market,
                )

    results = []
    core_results = {}
    for target in targets:
        if UPDATER is None:
            results.append({
                "updated": False,
                "skipped": False,
                "qmt_role": target["qmt_role"],
                "bridge_id": target["bridge_id"],
                "qmt_dir": target["qmt_dir"],
                "error": "更新器未初始化，无法同步 cfquant 核心包",
                "message": "更新器未初始化，无法同步 cfquant 核心包",
            })
            continue
        core_key = target["key"][0] if sync_entry_scripts else target["key"]
        if core_key not in core_results:
            result = UPDATER.install_local_core_to_qmt_dir(
                target["qmt_dir"],
                bridge_id=target["bridge_id"],
                qmt_role=target["qmt_role"],
                account_keys=target["account_keys"],
                source_dir=source_dir or BASE_DIR,
            )
            core_results[core_key] = dict(result)
        else:
            result = dict(core_results[core_key], updated=False, skipped=True, core_reused=True,
                          qmt_dir=target["qmt_dir"], configured_dir=target["qmt_dir"],
                          bridge_id=target["bridge_id"], qmt_role=target["qmt_role"],
                          account_keys=target["account_keys"])
        if sync_entry_scripts and target.get("entry_script"):
            started = time.monotonic()
            _report_update_progress(phase="deploy", message="正在同步入口：%s" % target["entry_script"],
                                    completed_files=None, total_files=None)
            _deploy_qmt_entry_for_target(result, target, source_dir)
            result["entry_ms"] = round((time.monotonic() - started) * 1000, 1)
        if target.get("market"):
            result["market"] = target["market"]
        results.append(result)
        if sync_entry_scripts:
            _report_update_progress(phase="deploy", completed_files=len(results), total_files=len(targets),
                                    message="正在同步已绑定 QMT 目录")

    if sync_entry_scripts:
        _report_update_progress(phase="deploy", message="正在同步 QMT 身份配置与托管策略",
                                completed_files=None, total_files=None)
    started = time.monotonic()
    identity_results = sync_qmt_bridge_identities() if targets else []
    identity_ms = round((time.monotonic() - started) * 1000, 1)
    started = time.monotonic()
    strategy_results = refresh_bound_qmt_strategies(source_dir, force=False) if sync_entry_scripts else []
    if sync_entry_scripts:
        safe_print("QMT deploy directories=%d entries=%d entry_ms=%.1f identity_ms=%.1f strategy_ms=%.1f" % (
            len(core_results), len(targets), sum(item.get("entry_ms", 0) for item in results),
            identity_ms, (time.monotonic() - started) * 1000))
    strategy_errors = [item for item in strategy_results if item.get("error")]
    summary = _auto_deploy_qmt_core_result_summary(results)
    identity_errors = [
        item for item in identity_results
        if isinstance(item, dict) and item.get("error")
    ]
    summary.update({
        "target_count": len(targets),
        "identity_error_count": len(identity_errors),
        "strategy_error_count": len(strategy_errors),
        "ok": bool(summary.get("ok", True) and not identity_errors and not strategy_errors),
    })
    if not targets:
        summary["message"] = "未配置 QMT 绑定目录，Web 已更新；绑定 QMT 后会自动同步核心包"
    elif identity_errors:
        summary["message"] = "%s；%d 个 QMT 身份配置写入失败" % (
            summary.get("message") or "核心包同步完成",
            len(identity_errors),
        )
    if strategy_errors:
        summary["message"] += "；托管策略同步失败：" + "；".join(item["error"] for item in strategy_errors)
    return {
        "enabled": True,
        "source_dir": normalize_optional_path(source_dir or BASE_DIR),
        "target_count": len(targets),
        "results": results,
        "identity_results": identity_results,
        "strategy_results": strategy_results,
        "summary": summary,
    }


def refresh_bound_qmt_strategies(source_dir=None, force=False):
    """Rebuild actual import packages, including upgrades run by older Web code."""
    results = []
    configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
    for row in configs.values():
        if (not isinstance(row, dict) or not account_config_is_enabled(row)
                or not (row.get("qmt_strategy") or {}).get("enabled")):
            continue
        try:
            identity = write_qmt_bridge_identity(row)
            identity["market_identities"] = write_qmt_market_bridge_identities(row)
            result = configure_account_qmt_strategies(row, identity, source_dir=source_dir, force=force)
            errors = [target.get("error") for target in result.get("targets", []) if target.get("error")]
            if errors and not result.get("error"):
                result["error"] = "；".join(errors)
        except Exception as error:
            result = {"error": str(error)}
        result["account_key"] = row["account_key"]
        results.append(result)
    return results


def sync_qmt_bridge_identities():
    results = []
    try:
        configs = WEB_CONFIG.account_configs() if WEB_CONFIG is not None else {}
        for row in configs.values():
            if not isinstance(row, dict):
                continue
            has_main_qmt_dir = bool(normalize_optional_path(row.get("qmt_dir") or row.get("python_dir")))
            has_market_qmt_dir = any(
                normalize_optional_path((route or {}).get("qmt_dir"))
                for route in (row.get("market_bridges") or {}).values()
                if isinstance(route, dict)
            )
            if not has_main_qmt_dir and not has_market_qmt_dir:
                continue
            if has_main_qmt_dir:
                result = write_qmt_bridge_identity(row)
                results.append(result)
                if result.get("written"):
                    safe_print(
                        "cfquant QMT bridge identity synced bridge_id=%s path=%s"
                        % (result.get("bridge_id"), result.get("path"))
                    )
                elif result.get("error"):
                    safe_print(
                        "cfquant QMT bridge identity sync failed bridge_id=%s error=%s"
                        % (result.get("bridge_id"), result.get("error"))
                    )
            market_results = write_qmt_market_bridge_identities(row)
            results.extend(market_results)
            for market_result in market_results:
                if market_result.get("written"):
                    safe_print(
                        "cfquant QMT market bridge identity synced market=%s bridge_id=%s path=%s"
                        % (market_result.get("market"), market_result.get("bridge_id"), market_result.get("path"))
                    )
                elif market_result.get("error"):
                    safe_print(
                        "cfquant QMT market bridge identity sync failed market=%s bridge_id=%s error=%s"
                        % (market_result.get("market"), market_result.get("bridge_id"), market_result.get("error"))
                    )
        return results
    except Exception as e:
        safe_print("cfquant QMT bridge identity sync failed: %s" % e)
        return results


STARTUP_QMT_CORE_DEPLOY = None
CENTER_SERVICES = None



def tcp_port_open(host, port, timeout=0.35):
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(float(timeout))
    try:
        return sock.connect_ex((host, int(port))) == 0
    except Exception:
        return False
    finally:
        try:
            sock.close()
        except Exception:
            pass


def _web_probe_host(host):
    host = str(host or "").strip()
    if not host or host in ("0.0.0.0", "::"):
        return "127.0.0.1"
    return host


def wait_for_tcp_port_release(host, port, timeout=WEB_RELOAD_WAIT_DEFAULT_SECONDS):
    probe_host = _web_probe_host(host)
    deadline = time.time() + max(0.0, float(timeout or 0))
    while time.time() < deadline:
        if not tcp_port_open(probe_host, port):
            return True
        time.sleep(0.25)
    return not tcp_port_open(probe_host, port)


def cfquant_web_available(host, port, timeout=0.8):
    host = _web_probe_host(host)
    url_host = "[%s]" % host if ":" in host and not host.startswith("[") else host
    url = "http://%s:%s/api/health" % (url_host, int(port))
    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "cfquant-startup/%s" % current_core_version()},
            method="GET",
        )
        with urllib.request.urlopen(request, timeout=float(timeout)) as response:
            if response.getcode() != 200:
                return False
            payload = json.loads(response.read().decode("utf-8", errors="replace"))
        return bool(payload.get("ok") is True and (payload.get("data") or {}).get("status") == "ok")
    except Exception:
        return False


def _hidden_subprocess_kwargs():
    if os.name != "nt":
        return {}
    kwargs = {}
    create_no_window = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    if create_no_window:
        kwargs["creationflags"] = create_no_window
    try:
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 1)
        startupinfo.wShowWindow = getattr(subprocess, "SW_HIDE", 0)
        kwargs["startupinfo"] = startupinfo
    except Exception:
        pass
    return kwargs


def _noninteractive_git_env():
    """Disable terminal and GUI credential prompts for background Git calls."""
    env = os.environ.copy()
    env.update({
        "GIT_TERMINAL_PROMPT": "0",
        "GCM_INTERACTIVE": "Never",
        "GCM_GUI_PROMPT": "0",
        "GIT_ASKPASS": "",
        "SSH_ASKPASS": "",
    })
    return env


def run_powershell_json(script, timeout=3.0):
    if os.name != "nt":
        return []
    command = [
        "powershell",
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; " + script,
    ]
    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=float(timeout),
            **_hidden_subprocess_kwargs()
        )
    except subprocess.TimeoutExpired:
        safe_print("powershell query timed out after %.1fs" % float(timeout))
        return []
    except Exception as e:
        safe_print("powershell query failed: %s" % e)
        return []
    if completed.returncode != 0:
        safe_print("powershell query failed: %s" % completed.stderr.strip())
        return []
    raw = (completed.stdout or "").strip()
    if not raw:
        return []
    try:
        data = json.loads(raw)
    except Exception as e:
        safe_print("powershell json parse failed: %s raw=%s" % (e, raw[:300]))
        return []
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        return [data]
    return []


def netstat_port_processes(port):
    try:
        completed = subprocess.run(
            ["netstat", "-ano", "-p", "tcp"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=2.5,
            **_hidden_subprocess_kwargs()
        )
    except Exception as e:
        safe_print("netstat query failed: %s" % e)
        return []
    if completed.returncode != 0:
        safe_print("netstat query failed: %s" % (completed.stderr or "").strip())
        return []

    rows = []
    suffix = ":%d" % int(port)
    for line in (completed.stdout or "").splitlines():
        parts = line.split()
        if len(parts) < 5 or parts[0].upper() != "TCP":
            continue
        local_address = parts[1]
        state = parts[3]
        if state.upper() != "LISTENING" or not local_address.endswith(suffix):
            continue
        try:
            pid = int(parts[-1])
        except Exception:
            continue
        rows.append({
            "pid": pid,
            "name": "",
            "command_line": "",
            "executable_path": "",
            "local_address": local_address,
            "local_port": int(port),
            "state": "Listen",
        })
    return rows


def process_details_by_pid(pids):
    normalized_pids = []
    for pid in pids:
        try:
            pid_int = int(pid)
        except Exception:
            continue
        if pid_int > 0 and pid_int not in normalized_pids:
            normalized_pids.append(pid_int)
    if not normalized_pids:
        return {}

    details = {}
    if psutil is not None:
        for pid in normalized_pids:
            try:
                proc = psutil.Process(pid)
                with proc.oneshot():
                    try:
                        name = proc.name() or ""
                    except Exception:
                        name = ""
                    try:
                        command_line = " ".join(str(part) for part in (proc.cmdline() or []))
                    except Exception:
                        command_line = ""
                    try:
                        executable_path = proc.exe() or ""
                    except Exception:
                        executable_path = ""
                if name or command_line or executable_path:
                    details[pid] = {
                        "pid": pid,
                        "name": name,
                        "command_line": command_line,
                        "executable_path": executable_path,
                    }
            except (
                getattr(psutil, "NoSuchProcess", Exception),
                getattr(psutil, "AccessDenied", Exception),
                getattr(psutil, "ZombieProcess", Exception),
            ):
                continue
            except Exception as e:
                safe_print("psutil process detail query failed pid=%s: %s" % (pid, e))
        if len(details) == len(normalized_pids):
            return details

    fallback_pids = [pid for pid in normalized_pids if pid not in details]
    if not fallback_pids:
        return details
    ids = ",".join(str(pid) for pid in fallback_pids)
    script = r"""
$ids = @(%s)
$rows = foreach ($id in $ids) {
    $proc = Get-CimInstance Win32_Process -Filter ("ProcessId = {0}" -f $id) -ErrorAction SilentlyContinue
    if ($proc) {
        [pscustomobject]@{
            pid = $proc.ProcessId
            name = $proc.Name
            command_line = $proc.CommandLine
            executable_path = $proc.ExecutablePath
        }
    }
}
if ($null -eq $rows) { "[]" } else { @($rows) | ConvertTo-Json -Compress }
""" % ids
    rows = run_powershell_json(script, timeout=1.0)
    for row in rows:
        try:
            pid = int(row.get("pid") or 0)
        except Exception:
            pid = 0
        if pid:
            details[pid] = row
    return details






def tcp_status():
    # TCP belongs to A; there is no independent broker process.
    state = pipe_hub_info()
    center = state.get('center') or (state.get('status') or {}).get('center') or {}
    now = time.time()
    tcp = center.get('tcp') or {}
    return dict(host=TCP_HOST, port=tcp.get('port') or TCP_PORT, bind_host=tcp.get('bind_host'), transport='tcp',
                running=bool(center.get('connected')), managed=True, can_start=False, can_stop=False,
                managed_pids=[], processes=[], entry='',
                purpose='A 内置 TCP 请求与频道分发', stop_policy='随 A 启停，网页重启不影响 A',
                request_queue=center.get('requests') or {},
                callback_queues={}, whole_quote_queues=_whole_quote_queue_status(),
                application_queues=CENTER_SERVICES.rpc.status() if CENTER_SERVICES else {},
                tcp=center.get('tcp') or {}, checked_at=now,
                checked_at_text=time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(now)))


def tcp_listener_info():
    from cfquant.tcp_listener import load_settings
    configured = load_settings(default_port=TCP_PORT)
    status = tcp_status()
    current = dict(bind_host=status.get('bind_host'), port=status['port'],
                   connect_host=TCP_HOST, running=status['running'])
    return dict(configured=configured, current=current,
                requires_restart=not current['running'] or any(
                    current.get(key) != configured[key] for key in ('bind_host', 'port')))


def save_tcp_listener(body):
    from cfquant.tcp_listener import save_settings
    global WEB_RESTART_REQUEST
    if not os.environ.get('CFQUANT_CENTER_PARENT_PID'):
        raise RuntimeError('请通过中心 A 启动服务后配置 TCP 监听')
    with WEB_RESTART_LOCK:
        if WEB_RESTART_REQUEST is not None:
            raise RuntimeError('中心正在重启，请稍后重试')
        # Build the handoff before saving, so an unavailable restart cannot
        # silently leave a partially applied configuration.
        reload_info = web_reload_info(reason='tcp-listener')
        reload_info.update(host=WEB_BOUND_HOST or reload_info['host'],
                           port=WEB_BOUND_PORT or reload_info['port'], next_url='')
        settings = save_settings(body, current_port=tcp_status()['port'])
        reload_info['expected_tcp_listener'] = {key: settings[key] for key in ('bind_host', 'port')}
        WEB_RESTART_REQUEST = dict(reload_info)
        return dict(configured=settings, reload=reload_info)


def refresh_global_tx_client():
    return refresh_tx_client()


def refresh_tx_client(mode=None):
    mode = normalize_transport_mode(mode or default_runtime_client_mode())
    CLIENTS.close(mode)
    try:
        CLIENTS.start(mode)
        return {"ok": True, "mode": mode, "reply_channel": CLIENTS.client_id}
    except Exception as e:
        CLIENTS.close(mode)
        safe_print("cfquant web %s tx restart failed: %s" % (mode, e))
        return {"ok": False, "mode": mode, "error": str(e), "reply_channel": CLIENTS.client_id}




def tcp_readiness(reason=''):
    status = tcp_status()
    return dict(started=False, ok=bool(status['running']), status=status,
                reason='TCP 分发随独立中心 A 启动；无需启动独立消息服务')




def account_payload(account_id, account_type="STOCK"):
    account_id = str(account_id or "").strip()
    if not account_id:
        raise ValueError("account_id is required")
    return {"account": {"account_id": account_id, "account_type": normalize_account_type(account_type)}}


def normalize_stock_code(stock_code):
    value = str(stock_code or "").strip().upper()
    if not value:
        raise ValueError("stock_code is required")
    if "." in value:
        code, market = value.split(".", 1)
        market = market.strip().upper()
    else:
        code = value
        market = "SH" if value.startswith("6") else "SZ"
    code = code.strip()
    if market in ("HK", "HGT", "SGT"):
        return normalize_connect_code("%s.%s" % (code, market))
    if not code:
        raise ValueError("stock_code is required")
    if code.isdigit() and len(code) <= 6:
        number = int(code)
        if number < 0 or number > 999999:
            raise ValueError("stock_code numeric part is out of range: %s" % code)
        if market not in ("SH", "SZ", "BJ"):
            raise ValueError("market suffix must be SH, SZ or BJ")
        return "%06d.%s" % (number, market)
    allowed_markets = ("SH", "SZ", "SHO", "SZO", "SF", "DF", "ZF", "IF", "INE", "GF")
    if market not in allowed_markets:
        raise ValueError("market suffix must be SH, SZ, SHO, SZO, SF, DF, ZF, IF, INE or GF")
    if not re.match(r"^[A-Z0-9_-]+$", code):
        raise ValueError("stock_code contains unsupported characters before market suffix")
    return "%s.%s" % (code, market)


def normalize_channel(value, default="normal"):
    value = (value or default or "normal").strip().lower()
    if value not in ("normal", "trade"):
        raise ValueError("unknown channel: %s" % value)
    return value


def web_request_channel(value=None, default="normal"):
    default = normalize_channel(default, "normal")
    if is_ctypes_transport_mode(WEB_CONFIG.transport_mode()):
        return default
    return normalize_channel(value, default)


def parse_sections(value):
    if not value:
        return ["asset", "positions", "orders", "trades"]
    result = []
    for item in value.split(","):
        item = item.strip().lower()
        if item:
            result.append(item)
    return result


def parse_bool(value):
    return str(value or "").strip().lower() in ("1", "true", "yes", "y", "on")


def request_timeout_value(value, default=12.0, minimum=0.5, maximum=180.0):
    try:
        timeout = float(value)
    except Exception:
        timeout = float(default)
    return max(float(minimum), min(float(maximum), timeout))


def probe_bridge_status(bridge_id=DEFAULT_BRIDGE_ID, timeout=STATUS_PROBE_TIMEOUT_SECONDS, client=None, mode=None):
    result = {}
    channels = bridge_channels(bridge_id)
    for name in ("normal", "trade"):
        result[name] = probe_bridge_channel_status(
            bridge_id,
            name,
            channels[name],
            timeout=timeout,
            client=client,
            mode=mode,
        )
    return result


def probe_bridge_channel_status(
    bridge_id,
    channel_key,
    channel,
    timeout=STATUS_PROBE_TIMEOUT_SECONDS,
    client=None,
    mode=None,
):
    started = time.perf_counter()
    use_global_client = client is None
    client = client or CLIENTS

    def request(action):
        if use_global_client:
            return client.request(
                bridge_id,
                channel_key,
                action,
                {},
                timeout=timeout,
                mark_offline_on_timeout=mode != 'socket',
                ignore_cooldown=True,
                mode=mode,
            )
        return client.request(
            action,
            {},
            timeout=timeout,
            request_channel=channel,
        )

    try:
        status = request("cfquant.status")
        runtime_report = RUNTIME_VERSIONS.update_from_status(
            bridge_id,
            channel_key,
            status,
            mode=mode or default_runtime_client_mode(),
        )
        return {
            "online": True,
            "channel": channel,
            "status": status,
            "runtime_report": runtime_report or {},
            "probe_action": "cfquant.status",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
    except CfquantTimeout as e:
        return {
            'probe_timeout': True,
            "online": False,
            "channel": channel,
            "error": str(e),
            "probe_action": "cfquant.status",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }
    except CfquantError as status_error:
        status_elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        if not _status_probe_can_fallback(status_error):
            return {
                'probe_timeout': status_error.error_details.get('type') in ('CfquantTimeout', 'TimeoutError'),
                "online": False,
                "channel": channel,
                "error": str(status_error),
                "probe_action": "cfquant.status",
                "latency_ms": status_elapsed_ms,
        }
        try:
            ping_started = time.perf_counter()
            ping = request("cfquant.ping")
            return {
                "online": True,
                "channel": channel,
                "ping": ping,
                "status": {"status_error": str(status_error)},
                "probe_action": "cfquant.ping",
                "status_probe_ms": status_elapsed_ms,
                "latency_ms": round((time.perf_counter() - ping_started) * 1000, 2),
            }
        except Exception as ping_error:
            return {
                'probe_timeout': isinstance(ping_error, TimeoutError) or getattr(ping_error, 'error_details', {}).get('type') in ('CfquantTimeout', 'TimeoutError'),
                "online": False,
                "channel": channel,
                "error": str(ping_error),
                "status_error": str(status_error),
                "probe_action": "cfquant.status/cfquant.ping",
                "latency_ms": round((time.perf_counter() - started) * 1000, 2),
            }
    except Exception as e:
        return {
            "online": False,
            "channel": channel,
            "error": str(e),
            "probe_action": "cfquant.status",
            "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        }


def _status_probe_can_fallback(error):
    text = str(error or "").lower()
    unsupported_markers = (
        "unsupported",
        "not support",
        "not supported",
        "暂不支持",
        "unknown action",
        "unsupported action",
    )
    return any(marker in text for marker in unsupported_markers)


def notification_routes(configs):
    routes = set()
    for config in configs.values():
        if not account_config_is_enabled(config):
            continue
        mode = 'socket' if normalize_transport_mode(config.get('mode') or 'ctypes') == 'socket' else 'ctypes'
        bridge = normalize_bridge_id(config.get('bridge_id') or DEFAULT_BRIDGE_ID)
        markets = account_config_market_bridge_ids(config)
        routes.add((bridge, mode, 'normal'))
        for target in markets or [bridge]:
            routes.add((target, mode, 'trade'))
    return routes


class ChannelStatusMonitor(object):
    def __init__(self, interval=STATUS_CHECK_INTERVAL_SECONDS, timeout=STATUS_PROBE_TIMEOUT_SECONDS):
        self.interval = float(interval)
        self.timeout = float(timeout)
        self._lock = threading.RLock()
        self._snapshots = {}
        self._thread = None
        self._running = False
        self._stop_event = threading.Event()
        self._performance_sampler = PerformanceSampler(psutil)
        self._notification_online = {}
        self._offline_since = {}
        self._socket_timeouts = {}
        self._channel_identities = {}
        self._minute_events = {}

    def _observe_runtime(self, snapshot, hub_status=None):
        bridge = snapshot['bridge_id']
        mode = snapshot['monitor']['transport_mode']
        now = snapshot['checked_at']
        hub = hub_status or {}
        for channel in ('normal', 'trade'):
            key = (bridge, mode, channel)
            item = snapshot[channel]
            perf = item['performance']
            online = bool(item.get('online'))
            pid = str(item.get('process_id') or (perf.get('process') or {}).get('pid') or '')
            previous, old_pid, last_check = self._channel_identities.get(key, (None, '', now - self.interval))
            changed = bool(online and pid and old_pid and pid != old_pid)
            observed_at = float(hub.get('sampled_at') or now)
            self._channel_identities[key] = (online, pid if online and pid else old_pid, max(last_check, observed_at))
            minute = int(now // 60)
            if self._minute_events.get(key, (None,))[0] != minute:
                self._minute_events[key] = (minute, [])
            events = self._minute_events[key][1]
            if previous is not None and previous != online:
                events.append(dict(at=now, kind='connected' if online else 'disconnected', pid=pid or old_pid))
            if changed:
                events.append(dict(at=now, kind='pid_changed', previous_pid=old_pid, pid=pid))
            if online and (previous is False or changed):
                CLIENTS.channel_reconnected(bridge, mode, channel)
                ACCOUNT_CACHE.channel_reconnected(bridge, channel)
            for event in hub.get('query_incidents') or []:
                if event.get('channel') == item.get('channel') and last_check < event['at'] <= observed_at:
                    events.append(event)
            perf['online'] = online
            if events:
                del events[:-64]
                perf['incidents'] = list(events)

    def _confirm_socket_status(self, bridge, snapshot):
        for name in ('normal', 'trade'):
            row = snapshot.get(name) or {}
            key = (bridge, 'socket', name)
            if not row.get('probe_timeout') or not self._notification_online.get(key):
                self._socket_timeouts.pop(key, None)
                continue
            try:
                hub = PIPE_HUB.status()
                center = hub.get('center') or (hub.get('status') or {}).get('center') or {}
                progress = (center.get('socket_download_progress') or {}).get(row.get('channel')) or {}
                age = time.monotonic() - float(progress.get('at', -float('inf')))
                active = hub.get('running') and center.get('connected') and progress.get('bridge_id') == bridge and 0 <= age < 30
            except (AttributeError, TypeError, ValueError, OSError):
                active = False
            failures = 0 if active else self._socket_timeouts.get(key, 0) + 1
            self._socket_timeouts[key] = failures
            row.update(online=failures < 3, consecutive_probe_timeouts=failures,
                       probe_state='download_active' if active else 'retrying' if failures < 3 else 'offline')
            if active:
                row['download_progress_age_seconds'] = round(age, 2)

    def _observe_channel(self, key, online, expected=True):
        bridge, mode, channel = key
        previous = self._notification_online.get(key)
        now = time.monotonic()
        if online:
            since = self._offline_since.pop(key, None)
            if since is not None:
                _record_monitor_notification('record_status', bridge, channel, False, True, mode, now - since)
            self._notification_online[key] = True
        elif previous is not False:
            since = self._offline_since.setdefault(key, now)
            if previous is True:
                _record_monitor_notification('record_status', bridge, channel, True, False, mode)
                self._notification_online[key] = False
            elif expected and _record_monitor_notification('record_status', bridge, channel, False, False, mode,
                                              now - since, startup=True):
                self._notification_online[key] = False

    def start(self):
        if self._running:
            return
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop)
        self._thread.daemon = True
        self._thread.start()
        safe_print("cfquant channel status monitor started interval=%ss" % self.interval)

    def close(self):
        self._running = False
        self._stop_event.set()

    def wake(self):
        self._stop_event.set()

    def forget(self, bridge_id):
        bridge_id = normalize_bridge_id(bridge_id)
        with self._lock:
            self._snapshots.pop(bridge_id, None)

    def latest(self, bridge_id=DEFAULT_BRIDGE_ID, mode=None):
        bridge_id = normalize_bridge_id(bridge_id)
        requested_mode = normalize_transport_mode(
            mode or ("socket" if bridge_has_tcp_account(bridge_id) else "ctypes")
        )
        cache_key = "ctypes" if is_ctypes_transport_mode(requested_mode) else "socket"
        channels = bridge_channels(bridge_id)
        with self._lock:
            snapshots = self._snapshots.get(bridge_id) or {}
            cached = snapshots.get(cache_key)
            if cached:
                return dict(cached)
        now = time.time()
        return {
            "bridge_id": bridge_id,
            "bridge_name": bridge_config(bridge_id)["name"],
            "normal": {
                "online": False,
                "channel": channels["normal"],
                "error": "channel status monitor is starting",
            },
            "trade": {
                "online": False,
                "channel": channels["trade"],
                "error": "channel status monitor is starting",
            },
            "checked_at": now,
            "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
            "monitor": {
                "running": self._running,
                "interval_seconds": self.interval,
                "cached": True,
                "ready": False,
                "transport_mode": cache_key,
            },
        }

    def _loop(self):
        while self._running:
            started = time.time()
            try:
                if TRADING_MONITOR.enabled:
                    from .buffer_settings import system_performance
                    system = pipe_hub_info()
                    center = system.get('center') or (system.get('status') or {}).get('center') or {}
                    TRADING_MONITOR.record_system_snapshot(
                        system_performance(system, TRADING_MONITOR.health()),
                        online=bool(system.get('running') and center.get('connected')), interval=self.interval)
                routes = notification_routes(enabled_account_configs())
                observed_routes = set()
                for bridge_id in current_bridges():
                    snapshots = {}
                    for mode in ("ctypes", "socket"):
                        if mode == "socket" and not bridge_has_tcp_account(bridge_id):
                            continue
                        bridge_started = time.time()
                        hub_status = None
                        try:
                            if mode == "ctypes":
                                snapshot = ctypes_bridge_status(bridge_id)
                                hub_status = ((snapshot.get('monitor') or {}).get('pipe_hub') or {}).get('status')
                            else:
                                snapshot = probe_bridge_status(bridge_id=bridge_id, timeout=self.timeout, mode="socket")
                                self._confirm_socket_status(bridge_id, snapshot)
                            snapshot["bridge_id"] = bridge_id
                            snapshot["bridge_name"] = bridge_config(bridge_id)["name"]
                            snapshot["checked_at"] = time.time()
                            snapshot["checked_at_text"] = time.strftime(
                                "%Y-%m-%d %H:%M:%S",
                                time.localtime(snapshot["checked_at"]),
                            )
                            snapshot["monitor"] = {
                                "running": self._running,
                                "interval_seconds": self.interval,
                                "cached": True,
                                "ready": True,
                                "transport_mode": mode,
                                "probe_ms": round((time.time() - bridge_started) * 1000, 2),
                            }
                        except Exception as error:
                            channels = bridge_channels(bridge_id)
                            snapshot = {
                                "bridge_id": bridge_id,
                                "bridge_name": bridge_config(bridge_id)["name"],
                                "normal": {
                                    "online": False,
                                    "channel": channels["normal"],
                                    "error": str(error),
                                },
                                "trade": {
                                    "online": False,
                                    "channel": channels["trade"],
                                    "error": str(error),
                                },
                                "checked_at": time.time(),
                                "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S"),
                                "monitor": {
                                    "running": self._running,
                                    "interval_seconds": self.interval,
                                    "cached": True,
                                    "ready": True,
                                    "transport_mode": mode,
                                    "probe_ms": round((time.time() - bridge_started) * 1000, 2),
                                },
                            }
                        self._performance_sampler.decorate(snapshot)
                        self._observe_runtime(snapshot, hub_status)
                        snapshots[mode] = snapshot
                        try:
                            TRADING_MONITOR.record_snapshot(snapshot)
                        except Exception as error:
                            safe_print("trading monitor status capture failed: %s" % error)
                        for channel_key in ("normal", "trade"):
                            channel = snapshot.get(channel_key) if isinstance(snapshot, dict) else None
                            if not isinstance(channel, dict):
                                continue
                            state_key = (bridge_id, mode, channel_key)
                            observed_routes.add(state_key)
                            self._observe_channel(state_key, bool(channel.get('online')), state_key in routes)
                    with self._lock:
                        self._snapshots[bridge_id] = snapshots
                for mapping in (self._notification_online, self._offline_since, self._socket_timeouts,
                                self._channel_identities, self._minute_events):
                    for stale in mapping.keys() - observed_routes:
                        mapping.pop(stale, None)
            except Exception as e:
                safe_print("channel status monitor probe failed: %s" % e)
                _record_monitor_notification("record_system_error", "channel status monitor probe failed: %s" % e,
                                              {"component": "channel_status_monitor"})
            elapsed = time.time() - started
            delay = max(0.5, self.interval - elapsed)
            self._stop_event.wait(delay)
            self._stop_event.clear()


STATUS_MONITOR = ChannelStatusMonitor()


class LogCleanupManager(object):
    def __init__(self, interval=LOG_CLEANUP_INTERVAL_SECONDS):
        self.interval = float(interval)
        self._lock = threading.RLock()
        self._last_result = None
        self._thread = None
        self._running = False
        self._wake_event = threading.Event()

    def start(self):
        if self._running:
            return
        self._running = True
        self._wake_event.clear()
        self._thread = threading.Thread(target=self._loop)
        self._thread.daemon = True
        self._thread.start()
        safe_print("cfquant log cleanup started retention_days=%s interval=%ss" % (LOG_RETENTION_DAYS, self.interval))

    def close(self):
        self._running = False
        self._wake_event.set()

    def wake(self):
        self._wake_event.set()

    def status(self):
        with self._lock:
            last_result = json.loads(json.dumps(self._last_result, ensure_ascii=False)) if self._last_result else None
        info = WEB_CONFIG.log_cleanup_info()
        info.update({
            "running": self._running,
            "interval_seconds": self.interval,
            "last_result": last_result,
        })
        return info

    def run_once(self, reason="manual"):
        configured_days = WEB_CONFIG.log_cleanup_info()["retention_days"]
        result = {
            "reason": reason,
            "retention_days": configured_days,
            "started_at": time.time(),
            "started_at_text": time.strftime("%Y-%m-%d %H:%M:%S"),
            "local": None,
            "qmt": {
                "enabled": WEB_CONFIG.qmt_userdata_log_cleanup_enabled(),
                "bridges": [],
            },
        }
        try:
            from cfquant.qmt_native_files import (
                sweep_worker_directories, worker_temp_root, cleanup_legacy_frida_temp,
            )
            sweep_worker_directories(worker_temp_root())
            result["frida"] = cleanup_legacy_frida_temp()
        except Exception as e:
            result["frida"] = {"error": str(e)}
        try:
            result["local"] = cleanup_cfquant_local_logs(configured_days)
        except Exception as e:
            result["local"] = {"error": str(e)}
            safe_print("cfquant local log cleanup failed: %s" % e)

        if WEB_CONFIG.qmt_userdata_log_cleanup_enabled() and not os.environ.get("CFQUANT_DATA_ROOT"):
            result["qmt"] = self._cleanup_qmt_userdata_logs(configured_days)

        result["finished_at"] = time.time()
        result["finished_at_text"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(result["finished_at"]))
        result["elapsed_ms"] = round((result["finished_at"] - result["started_at"]) * 1000, 2)
        with self._lock:
            self._last_result = result
        return result

    def _loop(self):
        while self._running:
            started = time.time()
            try:
                self.run_once(reason="auto")
            except Exception as e:
                safe_print("cfquant log cleanup loop failed: %s" % e)
            elapsed = time.time() - started
            delay = max(10.0, self.interval - elapsed)
            self._wake_event.wait(delay)
            self._wake_event.clear()

    def _cleanup_qmt_userdata_logs(self, configured_days=None):
        configured_days = configured_days or WEB_CONFIG.log_cleanup_info()["retention_days"]
        result = {
            "enabled": True,
            "retention_days": configured_days,
            "bridges": [],
        }
        for bridge_id in current_bridges():
            bridge_result = {"bridge_id": bridge_id, "channels": {}}
            for channel in ("normal", "trade"):
                if channel_online(bridge_id, channel) is not True:
                    bridge_result["channels"][channel] = {"skipped": True, "reason": "channel is not online"}
                    continue
                try:
                    cleanup_result = CLIENTS.request(
                        bridge_id,
                        channel,
                        "cfquant.cleanup_qmt_logs",
                        {"retention_days": configured_days},
                        timeout=8.0,
                    )
                    bridge_result["channels"][channel] = cleanup_result
                except Exception as e:
                    bridge_result["channels"][channel] = {"error": str(e)}
            result["bridges"].append(bridge_result)
        return result


LOG_CLEANUP = LogCleanupManager()


def _account_pipe_channel_state(bridge_id, channel, account_id, account_type, account_key, action):
    """Return a fast readiness failure for configured Pipe QMT accounts.

    The normal RPC path already reports a structured error when a channel is
    absent, but it waits for PipeHub's startup grace period first. Account
    pages poll frequently, so use the hub's readiness snapshot to avoid
    spending that grace period on every request while QMT is offline.
    """
    try:
        effective_bridge_id = resolve_bridge_id(
            account_id=account_id,
            bridge_id=bridge_id,
            account_type=account_type,
            account_key=account_key,
        )
        mode = resolve_account_mode(
            account_id,
            account_type=account_type,
            bridge_id=effective_bridge_id,
            account_key=account_key,
        )
        if not is_ctypes_transport_mode(mode):
            return None
        config_getter = getattr(WEB_CONFIG, "account_config", None) if WEB_CONFIG is not None else None
        if not callable(config_getter):
            return None
        config = config_getter(
            account_id=account_id,
            account_type=account_type,
            bridge_id=effective_bridge_id,
            account_key=account_key,
        )
        # Do not gate ad-hoc SDK/test requests which are not bound to a Web
        # account. They still need the normal RPC error semantics.
        if not isinstance(config, dict) or not config:
            return None
        channels = bridge_channels(effective_bridge_id)
        if channel in channels.values():
            expected_channel = channel
            channel_key = next((key for key, value in channels.items() if value == channel), "normal")
        else:
            channel_key = route_channel_for_account(
                account_id,
                requested_channel=channel,
                default="normal",
                mode=mode,
                account_type=account_type,
                bridge_id=effective_bridge_id,
                account_key=account_key,
                action=action,
            )
            expected_channel = channels.get(channel_key)
        if not expected_channel:
            return None
        hub = PIPE_HUB.status()
        hub_status = hub.get("status") if isinstance(hub, dict) else None
        hub_status = hub_status if isinstance(hub_status, dict) else {}
        ready_channels = hub_status.get("qmt_ready_channels")
        # Older hubs do not publish directional readiness. Keep compatibility
        # with them and let the existing RPC path handle the request.
        if not isinstance(ready_channels, list):
            return None
        if expected_channel in ready_channels:
            return None
        channel_state = (hub_status.get("qmt_channel_states") or {}).get(expected_channel)
        return {
            "code": "QMT_BRIDGE_NOT_CONNECTED",
            "stage": "readiness",
            "dispatched": False,
            "safe_to_retry": True,
            "retry_when": "bridge_connected",
            "request_channel": expected_channel,
            "channel_key": channel_key,
            "channel_state": channel_state if isinstance(channel_state, dict) else None,
            "bridge_ready": False,
        }
    except Exception:
        # Readiness is an optimization. A malformed/stale status snapshot must
        # never prevent the established RPC path from making the request.
        return None


def query_account_live(bridge_id, channel, account_id, sections, timeout=ACCOUNT_QUERY_TIMEOUT_SECONDS, account_type="STOCK", account_key=None):
    account_type = normalize_account_type(account_type)
    payload = account_payload(account_id, account_type)
    result = {
        "bridge_id": bridge_id,
        "account_id": account_id,
        "account_type": account_type,
        "account_type_label": account_type_label(account_type),
        "account_key": account_key or account_key_for(account_id, account_type, bridge_id),
        "channel": channel,
    }
    for section in sections:
        action = ACCOUNT_ACTIONS.get(section)
        if not action:
            result[section] = {"error": "unknown section: %s" % section}
            continue
        started = time.perf_counter()
        timings = []
        timing_token = _account_timing_attempts.set(timings)
        try:
            readiness_error = _account_pipe_channel_state(
                bridge_id,
                channel,
                account_id,
                account_type,
                account_key,
                action,
            )
            if readiness_error:
                raise CfquantError(
                    "QMT pipe bridge not connected for channel=%s" % readiness_error["request_channel"],
                    details=readiness_error,
                )
            route = account_request(
                account_id,
                bridge_id,
                channel,
                action,
                payload,
                default_channel=channel,
                timeout=timeout,
                mark_offline_on_timeout=False,
                account_type=account_type,
                account_key=account_key,
            )
            data = route["result"]
            refresh_latency_ms = round((time.perf_counter() - started) * 1000, 2)
            result[section] = {
                "ok": True,
                "data": data,
                "mode": route["mode"],
                "channel": route["channel"],
                "fallback": route["fallback"],
                "fallback_reason": route["fallback_reason"],
                # latency_ms is retained for compatibility. It measures the
                # background QMT refresh, not a later cache-hit HTTP response.
                "latency_ms": refresh_latency_ms,
                "refresh_latency_ms": refresh_latency_ms,
                "transport_attempts": route.get("attempts") or [],
            }
        except Exception as e:
            refresh_latency_ms = round((time.perf_counter() - started) * 1000, 2)
            error_details = getattr(e, "error_details", {})
            result[section] = {
                "ok": False,
                "error": str(e),
                "latency_ms": refresh_latency_ms,
                "refresh_latency_ms": refresh_latency_ms,
            }
            if isinstance(error_details, dict):
                for name in ("code", "stage", "retry_when", "dispatched", "safe_to_retry", "bridge_ready", "request_channel"):
                    if name in error_details:
                        result[section]["error_" + name if name == "code" else name] = error_details[name]
                if error_details.get("code") == "QMT_BRIDGE_NOT_CONNECTED":
                    timings.append({
                        "request_id": None,
                        "qmt": {"available": False, "reason": "bridge_not_ready"},
                        "rpc": {"response_received": False, "response_wait_ms": 0.0},
                    })
        finally:
            _account_timing_attempts.reset(timing_token)
            row = result.get(section)
            if row is not None:
                row["checked_at"] = time.time()
                row["checked_at_text"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(row["checked_at"]))
                row["request_timings"] = timings
                safe_print("account_query_timing %s" % json.dumps({
                    "bridge_id": bridge_id, "account_key": result["account_key"],
                    "action": action, "ok": row.get("ok"),
                    "elapsed_ms": row.get("refresh_latency_ms"),
                    "error": row.get("error"), "attempts": timings,
                }, ensure_ascii=True))
    return result


def account_section_ok(section):
    return isinstance(section, dict) and bool(section.get("ok"))


def account_section_data(section):
    if not isinstance(section, dict):
        return None
    return section.get("data")


def account_data_has_value(value):
    if value is None:
        return False
    if isinstance(value, (list, tuple, set, dict, str)):
        return bool(value)
    return True


def market_row_with_source(row, market, bridge_id):
    if isinstance(row, dict):
        result = dict(row)
    else:
        result = {"value": row}
    result.setdefault("market", market)
    result.setdefault("source_market", market)
    result.setdefault("bridge_id", bridge_id)
    result.setdefault("source_bridge_id", bridge_id)
    return result


def market_section_rows(data, market, bridge_id, filter_market=False):
    if data is None:
        return []
    if isinstance(data, list):
        rows = data
    else:
        rows = [data]
    result = []
    for row in rows:
        if filter_market:
            row_market = market_account_row_market(row)
            if row_market and market and row_market != market:
                continue
        result.append(market_row_with_source(row, market, bridge_id))
    return result


def market_section_error(section):
    if not isinstance(section, dict):
        return "missing section"
    return str(section.get("error") or "query failed")


def merge_market_account_section(section, child_results, started_at):
    successes = []
    errors = []
    market_results = {}
    market_counts = {}
    max_latency = 0.0
    warming_up = False
    for child in child_results:
        market = child.get("market") or ""
        bridge_id = normalize_bridge_id(child.get("bridge_id") or "")
        row = child.get(section) if isinstance(child, dict) else None
        if row is None and isinstance(child, dict) and child.get("error"):
            row = {"ok": False, "error": child.get("error")}
        if isinstance(row, dict):
            row = dict(row)
            row.setdefault("market", market)
            row.setdefault("bridge_id", bridge_id)
            if row.get("warming_up"):
                warming_up = True
            try:
                max_latency = max(max_latency, float(row.get("latency_ms") or 0))
            except Exception:
                pass
        else:
            row = {"ok": False, "error": "missing section", "market": market, "bridge_id": bridge_id}
        market_results[market] = row
        if not account_section_ok(row):
            errors.append("%s/%s: %s" % (market or "-", bridge_id or "-", market_section_error(row)))
        if account_section_ok(row) or (row.get("stale") and row.get("has_data")):
            data = account_section_data(row)
            rows = None
            if section in MARKET_ACCOUNT_ROW_SECTIONS:
                rows = market_section_rows(data, market, bridge_id, filter_market=True)
                market_counts[market] = len(rows)
            else:
                market_counts[market] = len(data) if isinstance(data, list) else (1 if account_data_has_value(data) else 0)
            successes.append((market, bridge_id, row, rows))
        else:
            market_counts[market] = 0

    base = {
        "market_routing": True,
        "market_results": market_results,
        "market_counts": market_counts,
        "latency_ms": round(max(max_latency, (time.perf_counter() - started_at) * 1000), 2),
    }
    base["refresh_latency_ms"] = base["latency_ms"]
    if section == "asset":
        chosen = None
        for item in sorted(successes, key=lambda item: not account_section_ok(item[2])):
            if account_data_has_value(account_section_data(item[2])):
                chosen = item
                break
        if chosen is None and successes:
            chosen = successes[0]
        if chosen is None:
            base.update({
                "ok": False,
                "error": "; ".join(errors) or "market routed account asset is warming up",
                "cached": any(isinstance(row, dict) and row.get("cached") for row in market_results.values()),
                "warming_up": warming_up,
            })
            return base
        market, bridge_id, row, _rows = chosen
        result = dict(row)
        result.update(base)
        result["ok"] = bool(row.get("ok"))
        result["source_market"] = market
        result["source_bridge_id"] = bridge_id
        if errors:
            result["partial_errors"] = errors
        return result

    merged = []
    for market, bridge_id, row, rows in successes:
        if rows is None:
            rows = market_section_rows(account_section_data(row), market, bridge_id)
        merged.extend(rows)
    if not successes:
        base.update({
            "ok": False,
            "data": [],
            "error": "; ".join(errors) or "market routed account data is warming up",
            "cached": any(isinstance(row, dict) and row.get("cached") for row in market_results.values()),
            "warming_up": warming_up,
        })
        return base
    base.update({
        "ok": all(account_section_ok(row) for _market, _bridge, row, _rows in successes),
        "has_data": True,
        "stale": any(row.get("stale") for _market, _bridge, row, _rows in successes),
        "data": merged,
        "source_markets": [market for market, _bridge_id, _row, _rows in successes],
        "cached": all(isinstance(row, dict) and row.get("cached") for _market, _bridge_id, row, _rows in successes),
    })
    if errors:
        base["partial_errors"] = errors
        if base.get("stale"):
            base["error"] = "; ".join(errors)
            base["refresh_ok"] = False
            dates = [row.get("data_checked_at_text") or row.get("checked_at_text")
                     for _market, _bridge, row, _rows in successes]
            base["data_checked_at_text"] = min(date for date in dates if date) if any(dates) else ""
    return base


def merge_market_account_results(base_bridge_id, channel, account_id, sections, child_results, force=False, refresh_queued=False, account_type="STOCK", account_key=None):
    started_at = time.perf_counter()
    account_type = normalize_account_type(account_type)
    account_key = account_key or account_key_for(account_id, account_type, base_bridge_id)
    result = {
        "bridge_id": base_bridge_id,
        "bridge_name": bridge_config(base_bridge_id)["name"],
        "account_id": account_id,
        "account_type": account_type,
        "account_type_label": account_type_label(account_type),
        "account_key": account_key,
        "channel": channel,
        "market_routing": True,
        "market_account_query": True,
        "market_routes": {
            child.get("market"): {
                "market": child.get("market"),
                "bridge_id": child.get("bridge_id"),
                "channel": child.get("channel") or channel,
                "ok": not bool(child.get("error")),
                "error": child.get("error", ""),
            }
            for child in child_results
        },
        "cache": {
            "enabled": any(bool((child.get("cache") or {}).get("enabled")) for child in child_results if isinstance(child, dict)),
            "force": bool(force),
            "refresh_queued": bool(refresh_queued) or any(bool((child.get("cache") or {}).get("refresh_queued")) for child in child_results if isinstance(child, dict)),
        },
    }
    checked_times = []
    max_age = 0.0
    for child in child_results:
        cache = child.get("cache") if isinstance(child, dict) else {}
        if not isinstance(cache, dict):
            continue
        if cache.get("interval_seconds") is not None:
            result["cache"]["interval_seconds"] = cache.get("interval_seconds")
        if cache.get("checked_at_text"):
            checked_times.append(cache.get("checked_at_text"))
        try:
            max_age = max(max_age, float(cache.get("max_age_ms") or 0))
        except Exception:
            pass
    if checked_times:
        result["cache"]["checked_at_text"] = min(checked_times)
    if max_age:
        result["cache"]["max_age_ms"] = round(max_age, 2)
    for section in sections:
        result[section] = merge_market_account_section(section, child_results, started_at)
    return result


def market_child_section_count(child, section, market):
    if not isinstance(child, dict):
        return 0
    row = child.get(section)
    if not account_section_ok(row):
        return 0
    data = account_section_data(row)
    if section in MARKET_ACCOUNT_ROW_SECTIONS:
        return len(market_section_rows(data, market, child.get("bridge_id"), filter_market=True))
    return len(data) if isinstance(data, list) else (1 if account_data_has_value(data) else 0)


def market_child_needs_normal_probe(child, sections, market):
    if not isinstance(child, dict) or child.get("error"):
        return True
    for section in sections:
        row = child.get(section)
        if not account_section_ok(row):
            return True
        if section == "positions" and market_child_section_count(child, section, market) <= 0:
            return True
    return False


def merge_market_child_channel_results(primary, fallback, market, sections):
    if not isinstance(primary, dict):
        return fallback if isinstance(fallback, dict) else primary
    if not isinstance(fallback, dict):
        return primary
    result = dict(primary)
    primary_error = str(primary.get("error") or "")
    fallback_error = str(fallback.get("error") or "")
    primary_channel = primary.get("channel") or "trade"
    fallback_channel = fallback.get("channel") or "normal"
    result["channel_attempts"] = [
        {
            "channel": primary_channel,
            "ok": not bool(primary_error),
            "error": primary_error,
        },
        {
            "channel": fallback_channel,
            "ok": not bool(fallback_error),
            "error": fallback_error,
        },
    ]
    result["normal_probe"] = True
    used_fallback = False
    if primary_error and not fallback_error:
        result.update(fallback)
        used_fallback = True
    for section in sections:
        primary_row = primary.get(section)
        fallback_row = fallback.get(section)
        if not isinstance(fallback_row, dict):
            continue
        use_fallback = False
        if not account_section_ok(primary_row) and account_section_ok(fallback_row):
            use_fallback = True
        elif section == "positions" and account_section_ok(primary_row) and account_section_ok(fallback_row):
            primary_count = market_child_section_count(primary, section, market)
            fallback_count = market_child_section_count(fallback, section, market)
            use_fallback = fallback_count > primary_count
        if use_fallback:
            result[section] = fallback_row
            result.setdefault("section_channels", {})[section] = fallback_channel
            used_fallback = True
        elif not account_section_ok(fallback_row):
            result.setdefault("fallback_channel_errors", {})[section] = market_section_error(fallback_row)
    if used_fallback and primary_channel != fallback_channel:
        result["channel"] = "%s/%s" % (primary_channel, fallback_channel)
    return result


ACCOUNT_CALLBACK_FIELDS = {
    "asset": (
        ("available", "cash", "m_dAvailable", "m_dEnableBalance"),
        ("balance", "total_asset", "m_dBalance"),
        ("assure_asset", "m_dAssureAsset"),
        ("market_value", "m_dInstrumentValue", "m_dMarketValue"),
        ("total_debit", "m_dTotalDebit"),
        ("position_profit", "m_dPositionProfit"),
        ("frozen_cash", "m_dFrozenCash", "m_dFrozenBalance"),
    ),
    "positions": (
        ("volume", "m_nVolume", "m_nPosition"),
        ("can_use_volume", "m_nCanUseVolume", "m_nAvailableVolume"),
        ("open_price", "m_dOpenPrice"),
        ("market_value", "m_dInstrumentValue", "m_dMarketValue"),
        ("position_cost", "m_dPositionCost"),
        ("position_profit", "m_dPositionProfit"),
        ("frozen_volume", "m_nFrozenVolume"),
        ("on_road_volume", "m_nOnRoadVolume"),
        ("yesterday_volume", "m_nYesterdayVolume"),
        ("last_price", "m_dLastPrice"),
        ("profit_rate", "m_dProfitRate"),
    ),
}


class AccountDataCache(object):
    def __init__(self, interval=ACCOUNT_CACHE_REFRESH_SECONDS, background_timeout=ACCOUNT_CACHE_BACKGROUND_TIMEOUT_SECONDS, idle_seconds=ACCOUNT_CACHE_IDLE_SECONDS):
        self.interval = max(1.0, float(interval))
        self.background_timeout = float(background_timeout)
        self.idle_seconds = max(1.0, float(idle_seconds))
        self._lock = threading.RLock()
        self._entries = {}
        self._subscriptions = {}
        self._subscription_seen = {}
        self._prewarm_subscriptions = {}
        self._refreshing = {}
        self._versions = {}
        self._dirty = {}
        self._last_attempt = {}
        # Failures never replace the last successful snapshot. Retry deadlines
        # are monotonic and are independent of callbacks/page polling.
        self._refresh_failures = {}
        self._event_fingerprints = {}
        self._thread = None
        self._running = False
        self._stop_event = threading.Event()

    def start(self):
        if self._running:
            return
        self._running = True
        self._stop_event.clear()
        prewarm = self.prime_configured_accounts()
        self._thread = threading.Thread(target=self._loop)
        self._thread.daemon = True
        self._thread.start()
        safe_print(
            "cfquant account data cache started interval=%ss background_timeout=%ss prewarm_accounts=%s prewarm_subscriptions=%s"
            % (
                self.interval,
                self.background_timeout,
                prewarm["account_count"],
                prewarm["subscription_count"],
            )
        )

    def close(self):
        self._running = False
        self._stop_event.set()

    def get(self, bridge_id, channel, account_id, sections, force=False, subscribe=True, account_type="STOCK", account_key=None, timeout=ACCOUNT_QUERY_TIMEOUT_SECONDS):
        bridge_id = normalize_bridge_id(bridge_id)
        account_type = normalize_account_type(account_type)
        account_key = account_key or account_key_for(account_id, account_type, bridge_id)
        sections = [section for section in sections if section in ACCOUNT_ACTIONS]
        if not sections:
            return {"bridge_id": bridge_id, "account_id": account_id, "account_type": account_type, "account_key": account_key, "channel": channel}
        if not subscribe:
            live = query_account_live(bridge_id, channel, account_id, sections, timeout=timeout, account_type=account_type, account_key=account_key)
            live["cache"] = {
                "enabled": False,
                "force": bool(force),
                "subscribed": False,
            }
            return live
        self._subscribe(bridge_id, channel, account_id, sections, account_type=account_type, account_key=account_key)
        missing = self._missing_sections(bridge_id, channel, account_id, sections, account_type=account_type, account_key=account_key)
        if force or missing:
            self._refresh(bridge_id, channel, account_id, sections, account_type, account_key, timeout=timeout, force=force, wait=True)
        elif self._needs_refresh(bridge_id, channel, account_id, sections, account_type=account_type, account_key=account_key):
            self._wake()
        return self._build_result(bridge_id, channel, account_id, sections, force=force, account_type=account_type, account_key=account_key)

    def get_market_routed(self, bridge_id, channel, account_id, sections, force=False, subscribe=True, account_type="STOCK", account_key=None, timeout=ACCOUNT_QUERY_TIMEOUT_SECONDS):
        base_bridge_id = normalize_bridge_id(bridge_id)
        account_type = normalize_account_type(account_type)
        base_config, entries = account_market_route_entries(
            account_id=account_id,
            account_type=account_type,
            bridge_id=base_bridge_id,
            account_key=account_key,
        )
        if base_config and not account_config_is_enabled(base_config):
            raise ValueError("account disabled: %s" % (account_id or account_key or "--"))
        account_key = account_key or (base_config or {}).get("account_key") or account_key_for(account_id, account_type, base_bridge_id)
        sections = [section for section in sections if section in ACCOUNT_ACTIONS]
        channel = account_cache_channel_for_sections(
            account_id,
            requested_channel=channel,
            default=channel,
            account_type=account_type,
            bridge_id=base_bridge_id,
            account_key=account_key,
            sections=sections,
        )
        if not entries or not sections:
            return self.get(
                base_bridge_id,
                channel,
                account_id,
                sections,
                force=force,
                subscribe=subscribe,
                account_type=account_type,
                account_key=account_key,
                timeout=timeout,
            )
        child_results = []
        refresh_queued = False
        for entry in entries:
            child_bridge_id = normalize_bridge_id(entry.get("bridge_id") or "")
            market = entry.get("market") or ""
            child_channel = "trade"
            if not child_bridge_id:
                continue
            try:
                bridge_config(child_bridge_id)
                child = self.get(
                    child_bridge_id,
                    child_channel,
                    account_id,
                    sections,
                    force=force,
                    subscribe=subscribe,
                    account_type=account_type,
                    account_key=account_key,
                    timeout=timeout,
                )
                if child_channel != "normal" and market_child_needs_normal_probe(child, sections, market):
                    try:
                        normal_probe = self.get(
                            child_bridge_id,
                            "normal",
                            account_id,
                            sections,
                            force=force,
                            subscribe=subscribe,
                            account_type=account_type,
                            account_key=account_key,
                            timeout=timeout,
                        )
                        child = merge_market_child_channel_results(child, normal_probe, market, sections)
                    except Exception as normal_error:
                        if isinstance(child, dict):
                            child = dict(child)
                            child.setdefault("fallback_channel_errors", {})["normal"] = str(normal_error)
                if isinstance(child, dict):
                    child = dict(child)
                    child["market"] = market
                    child["base_bridge_id"] = base_bridge_id
                    child_results.append(child)
                    refresh_queued = refresh_queued or bool((child.get("cache") or {}).get("refresh_queued"))
            except Exception as e:
                child_results.append({
                    "market": market,
                    "bridge_id": child_bridge_id,
                    "base_bridge_id": base_bridge_id,
                    "channel": child_channel,
                    "error": str(e),
                    "cache": {"enabled": bool(subscribe), "force": bool(force)},
                })
        if not child_results:
            return self.get(
                base_bridge_id,
                channel,
                account_id,
                sections,
                force=force,
                subscribe=subscribe,
                account_type=account_type,
                account_key=account_key,
                timeout=timeout,
            )
        return merge_market_account_results(
            base_bridge_id,
            "trade",
            account_id,
            sections,
            child_results,
            force=force,
            refresh_queued=refresh_queued,
            account_type=account_type,
            account_key=account_key,
        )

    def update_from_event(self, event):
        sections = {
            "trader:on_stock_asset": ("asset",),
            "trader:on_stock_position": ("positions",),
            "trader:on_stock_order": ("asset", "positions", "orders"),
            "trader:on_stock_trade": ("asset", "positions", "orders", "trades"),
            "trader:on_account_status": ("asset", "positions", "orders", "trades"),
            "trader:on_order_error": ("asset", "orders"),
            "trader:on_cancel_error": ("orders",),
        }.get(event.get("event"))
        data = event.get("data")
        if not sections or not isinstance(data, dict):
            return
        bridge_id = CallbackEventStore.event_bridge_id_static(event)
        account_id = CallbackEventStore.event_account_id_static(event)
        account_type = CallbackEventStore.event_account_type_static(event)
        if not bridge_id or not account_id:
            return
        if any(str(data[name]).strip() != account_id for name in ("account_id", "m_strAccountID") if data.get(name)):
            return
        bridge_id = normalize_bridge_id(bridge_id)
        if not account_type and account_identity_is_ambiguous(bridge_id, account_id):
            return
        fingerprint = hashlib.sha256(json.dumps(to_jsonable(data), sort_keys=True, ensure_ascii=True).encode("utf-8")).hexdigest()
        identity = (bridge_id, account_id, account_type, event["event"], str(
            data.get("traded_id") or data.get("m_strTradeID") or data.get("order_id") or data.get("m_nRef")
            or data.get("stock_code") or data.get("m_strInstrumentID") or ""
        ), str(data.get("m_strExchangeID") or ""), str(data.get("m_nDirection") or ""),
            str(data.get("stock_holder") or data.get("m_strStockHolder") or ""))
        try:
            timestamp = float(event.get("ts") or 0)
            if not math.isfinite(timestamp):
                timestamp = 0
        except (ValueError, TypeError):
            timestamp = 0
        with self._lock:
            previous = self._event_fingerprints.get(identity)
            if previous:
                if timestamp and previous[0] > timestamp:
                    return
                if previous[1] == fingerprint:
                    self._event_fingerprints[identity] = (max(timestamp, previous[0]), fingerprint)
                    return
            self._event_fingerprints[identity] = (timestamp, fingerprint)
            while len(self._event_fingerprints) > 1000:
                self._event_fingerprints.pop(next(iter(self._event_fingerprints)))
            keys = set(key[:-1] for key in self._entries) | set(self._subscriptions) | set(self._prewarm_subscriptions)
            keys = [key for key in keys if key[0] == bridge_id and key[3] == account_id and (not account_type or key[4] == account_type)]
            if not account_type and len({key[4] for key in keys}) != 1:
                return
            wake = False
            for key in keys:
                for section in sections:
                    section_key = key + (section,)
                    merged = None
                    if event["event"] in ("trader:on_stock_asset", "trader:on_stock_position"):
                        merged = self._merge_callback(section_key, data)
                    if merged is False:
                        continue
                    self._versions[section_key] = self._versions.get(section_key, 0) + 1
                    if merged is None:
                        self._dirty.setdefault(section_key, max(
                            time.monotonic() + 0.2,
                            self._last_attempt.get(section_key, 0) + ACCOUNT_CACHE_EVENT_REFRESH_SECONDS,
                        ))
                        wake = True
            if wake:
                self._wake()

    def _merge_callback(self, section_key, data):
        entry = self._entries.get(section_key)
        if not entry or not entry.get("ok"):
            return None
        section = section_key[-1]
        patch = {}
        for names in ACCOUNT_CALLBACK_FIELDS[section]:
            value = next((data[name] for name in names if data.get(name) not in (None, "")), None)
            if value is None or isinstance(value, bool):
                continue
            try:
                if not math.isfinite(float(value)):
                    continue
            except (ValueError, TypeError):
                continue
            patch.update({name: value for name in names})
        if not patch:
            return None
        original = entry.get("data")
        rows = original if isinstance(original, list) else [original]
        if section == "asset":
            matches = [0] if len(rows) == 1 and isinstance(rows[0], dict) else []
        else:
            # A position event is a delta, not an entire account snapshot. Ambiguous
            # units and derivative positions must be reconciled by a full query.
            if section_key[4] not in ("STOCK", "CREDIT") or not isinstance(original, list):
                return None
            code = str(data.get("stock_code") or "").strip().upper()
            if not code:
                instrument = str(data.get("m_strInstrumentID") or "").strip()
                market = market_account_row_market(data)
                code = instrument + "." + market if instrument and market else ""
            if "." not in code:
                return None
            matches = [index for index, row in enumerate(rows) if isinstance(row, dict) and str(row.get("stock_code") or "").upper() == code]
        if len(matches) != 1:
            return None
        index = matches[0]
        row = rows[index]
        for names in (("stock_holder", "secu_account", "m_strStockHolder"), ("direction", "m_nDirection")):
            incoming = next((data[name] for name in names if data.get(name) not in (None, "")), None)
            existing = next((row[name] for name in names if row.get(name) not in (None, "")), None)
            if incoming is not None and (existing is None or str(incoming) != str(existing)):
                return None
        if all(row.get(name) == value for name, value in patch.items()):
            return False
        updated = dict(row, **patch)
        rows = list(rows)
        rows[index] = updated
        self._entries[section_key] = dict(entry, data=rows if isinstance(original, list) else updated,
                                        updated_at=time.time(), update_source="callback")
        return True

    def _cache_key(self, bridge_id, channel, account_id, section=None, account_type="STOCK", account_key=None):
        account_type = normalize_account_type(account_type)
        account_key = account_key or account_key_for(account_id, account_type, bridge_id)
        base = (bridge_id, channel, account_key, account_id, account_type)
        return base + ((section,) if section is not None else ())

    def _subscribe(self, bridge_id, channel, account_id, sections, account_type="STOCK", account_key=None):
        key = self._cache_key(bridge_id, channel, account_id, account_type=account_type, account_key=account_key)
        with self._lock:
            current = self._subscriptions.setdefault(key, set())
            current.update(sections)
            seen = self._subscription_seen.setdefault(key, {})
            for section in sections:
                seen[section] = time.monotonic()

    def prime_configured_accounts(self, sections=None):
        sections = sections if sections is not None else ACCOUNT_CACHE_PREWARM_SECTIONS
        if isinstance(sections, str):
            sections = sections.split(",")
        sections = sorted(set(
            str(section or "").strip().lower()
            for section in sections
            if str(section or "").strip().lower() in ACCOUNT_ACTIONS
        ))
        desired = {}
        account_count = 0
        configs = enabled_account_configs()
        for configured_key, config in (configs.items() if sections else []):
            config = config if isinstance(config, dict) else {}
            account_id = str(config.get("account_id") or "").strip()
            if not account_id:
                continue
            account_type = normalize_account_type(config.get("account_type") or "STOCK")
            bridge_id = normalize_bridge_id(config.get("bridge_id") or DEFAULT_BRIDGE_ID)
            account_key = str(config.get("account_key") or configured_key or "").strip()
            account_key = account_key or account_key_for(account_id, account_type, bridge_id)
            try:
                bridge_config(bridge_id)
            except Exception as error:
                safe_print(
                    "account data cache prewarm skipped invalid bridge=%s account=%s type=%s error=%s"
                    % (bridge_id, account_id, account_type, error)
                )
                continue

            _config, routes = account_market_route_entries(
                account_id=account_id,
                account_type=account_type,
                bridge_id=bridge_id,
                account_key=account_key,
            )
            targets = []
            if routes:
                for route in routes:
                    route_bridge_id = normalize_bridge_id(route.get("bridge_id") or "")
                    if not route_bridge_id:
                        continue
                    try:
                        bridge_config(route_bridge_id)
                    except Exception as error:
                        safe_print(
                            "account data cache prewarm skipped invalid route bridge=%s account=%s type=%s error=%s"
                            % (route_bridge_id, account_id, account_type, error)
                        )
                        continue
                    if route_bridge_id:
                        targets.append((route_bridge_id, "trade"))
            if not targets:
                targets.append((
                    bridge_id,
                    account_cache_channel_for_sections(
                        account_id,
                        requested_channel="normal",
                        default="normal",
                        mode=config.get("mode") or None,
                        account_type=account_type,
                        bridge_id=bridge_id,
                        account_key=account_key,
                        sections=sections,
                    ),
                ))

            account_count += 1
            for target_bridge_id, channel in targets:
                key = self._cache_key(
                    target_bridge_id,
                    channel,
                    account_id,
                    account_type=account_type,
                    account_key=account_key,
                )
                desired.setdefault(key, set()).update(sections)

        with self._lock:
            self._prewarm_subscriptions = desired
            for key in list(self._subscriptions):
                if key[2] not in configs:
                    self._subscriptions.pop(key, None)
                    self._subscription_seen.pop(key, None)
        self._wake()
        return {
            "account_count": account_count,
            "subscription_count": len(desired),
            "sections": list(sections),
        }

    def _missing_sections(self, bridge_id, channel, account_id, sections, account_type="STOCK", account_key=None):
        with self._lock:
            return [
                section
                for section in sections
                if self._cache_key(bridge_id, channel, account_id, section, account_type=account_type, account_key=account_key) not in self._entries
                and self._cache_key(bridge_id, channel, account_id, section, account_type=account_type, account_key=account_key) not in self._refresh_failures
            ]

    def channel_reconnected(self, bridge_id, channel):
        with self._lock:
            for key in self._entries.keys() | self._refresh_failures.keys() | self._last_attempt.keys():
                if key[:2] != (bridge_id, channel):
                    continue
                self._last_attempt.pop(key, None)
                self._dirty[key] = time.monotonic()
                if key in self._refresh_failures:
                    self._refresh_failures[key].update(retry_monotonic=0, next_retry_at=time.time())
        self._wake()

    def _needs_refresh(self, bridge_id, channel, account_id, sections, account_type="STOCK", account_key=None):
        with self._lock:
            key = self._cache_key(bridge_id, channel, account_id, account_type=account_type, account_key=account_key)
            return bool(self._due_sections(key, sections))

    def _due_sections(self, key, sections):
        now = time.monotonic()
        due = []
        for section in sections:
            section_key = key + (section,)
            entry = self._entries.get(section_key)
            if now - self._last_attempt.get(section_key, -float("inf")) < ACCOUNT_CACHE_EVENT_REFRESH_SECONDS:
                continue
            failure = self._refresh_failures.get(section_key)
            if failure:
                if now >= failure["retry_monotonic"]:
                    due.append(section)
                continue
            if (not entry or time.time() - entry.get("checked_at", 0) >= self.interval
                    or self._dirty.get(section_key, float("inf")) <= now):
                due.append(section)
        return due

    def _refresh(self, bridge_id, channel, account_id, sections, account_type, account_key, timeout, force=False, wait=False):
        key = self._cache_key(bridge_id, channel, account_id, account_type=account_type, account_key=account_key)
        deadline = time.monotonic() + timeout
        waited = False
        while True:
            with self._lock:
                pending = self._refreshing.get(key)
                if pending is None:
                    due = list(sections) if force and not waited else self._due_sections(key, sections)
                    if not due:
                        return
                    pending = threading.Event()
                    self._refreshing[key] = pending
                    versions = {section: self._versions.get(key + (section,), 0) for section in due}
                    for section in due:
                        self._last_attempt[key + (section,)] = time.monotonic()
                    break
            if not wait:
                return
            if not pending.wait(max(0, deadline - time.monotonic())):
                raise CfquantTimeout("account cache refresh already in progress")
            waited = True
        try:
            live = query_account_live(bridge_id, channel, account_id, due, timeout=timeout, account_type=account_type, account_key=account_key)
            self._store_result(bridge_id, channel, account_id, live, due, account_type=account_type, account_key=account_key, versions=versions)
        finally:
            with self._lock:
                self._refreshing.pop(key, None)
                pending.set()

    def _wake(self):
        self._stop_event.set()

    def _store_result(self, bridge_id, channel, account_id, result, sections, account_type="STOCK", account_key=None, versions=None):
        now = time.time()
        observed = time.monotonic()
        alerts = []
        checked_at_text = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now))
        account_type = normalize_account_type(account_type)
        account_key = account_key or account_key_for(account_id, account_type, bridge_id)
        with self._lock:
            for section in sections:
                row = result.get(section)
                if row is None:
                    continue
                cache_key = self._cache_key(bridge_id, channel, account_id, section, account_type=account_type, account_key=account_key)
                stored = dict(row)
                stored["checked_at"] = now
                stored["checked_at_text"] = checked_at_text
                stored["account_type"] = account_type
                stored["account_key"] = account_key
                if not stored.get("ok"):
                    stored.pop("data", None)
                    previous = self._refresh_failures.get(cache_key) or {}
                    failures = previous.get("consecutive_failures", 0) + 1
                    since = previous.get('failed_since', observed)
                    if not previous.get('alerted'):
                        alerts.append((cache_key, failures, observed - since, False))
                    # Two short retries, then low-frequency probes while the
                    # account remains subscribed. Never launch overlapping RPCs.
                    if stored.get("error_code") == "QMT_BRIDGE_NOT_CONNECTED":
                        # Startup commonly reports a half-connected bridge for
                        # one or two seconds. Retry quickly, then back off if
                        # the bridge remains unavailable.
                        retry_index = min(failures - 1, len(ACCOUNT_CACHE_QMT_RETRY_DELAYS) - 1)
                        delay = ACCOUNT_CACHE_QMT_RETRY_DELAYS[retry_index]
                    else:
                        delay = (5.0, 15.0)[failures - 1] if failures <= 2 else max(60.0, self.interval)
                    self._refresh_failures[cache_key] = dict(
                        stored, consecutive_failures=failures,
                        failed_since=since, alerted=previous.get('alerted', False),
                        retry_monotonic=time.monotonic() + delay,
                        next_retry_at=now + delay, retry_delay_seconds=delay,
                    )
                    continue
                previous = self._refresh_failures.pop(cache_key, None)
                if previous:
                    alerts.append((cache_key, previous['consecutive_failures'], observed - previous['failed_since'], True))
                # A callback received during the RPC must not be overwritten by its older snapshot.
                if versions is not None and versions[section] != self._versions.get(cache_key, 0):
                    # Order/trade callbacks only invalidate their full lists;
                    # they do not merge rows here. Keep the completed snapshot
                    # and its dirty flag so continuous trading cannot starve
                    # readers, then reconcile again under the normal throttle.
                    if section in ("orders", "trades"):
                        self._entries[cache_key] = stored
                    continue
                self._entries[cache_key] = stored
                self._dirty.pop(cache_key, None)
        for key, failures, duration, recovered in alerts:
            if _record_monitor_notification('record_query', key, failures, duration, recovered) and not recovered:
                with self._lock:
                    if key in self._refresh_failures:
                        self._refresh_failures[key]['alerted'] = True

    def _build_result(self, bridge_id, channel, account_id, sections, force=False, refresh_queued=False, account_type="STOCK", account_key=None):
        now = time.time()
        account_type = normalize_account_type(account_type)
        account_key = account_key or account_key_for(account_id, account_type, bridge_id)
        result = {
            "bridge_id": bridge_id,
            "bridge_name": bridge_config(bridge_id)["name"],
            "account_id": account_id,
            "account_type": account_type,
            "account_type_label": account_type_label(account_type),
            "account_key": account_key,
            "channel": channel,
            "cache": {
                "enabled": True,
                "force": bool(force),
                "interval_seconds": self.interval,
                "background_timeout_seconds": self.background_timeout,
                "idle_seconds": self.idle_seconds,
                "refresh_queued": bool(refresh_queued),
            },
        }
        ages = []
        with self._lock:
            for section in sections:
                key = self._cache_key(bridge_id, channel, account_id, section, account_type=account_type, account_key=account_key)
                entry = self._entries.get(key)
                failure = self._refresh_failures.get(key)
                if not entry and not failure:
                    result[section] = {
                        "ok": False,
                        "error": "account data cache is warming up",
                        "cached": True,
                        "warming_up": True,
                    }
                    continue
                age = max(0, now - (entry or failure).get("checked_at", now))
                ages.append(age)
                row = dict(entry or {})
                if failure:
                    row.update({name: value for name, value in failure.items()
                                if name not in ('retry_monotonic', 'failed_since', 'alerted')})
                    row["has_data"] = bool(entry and entry.get("ok"))
                    row["stale"] = row["has_data"]
                    row["refresh_ok"] = False
                    if row["has_data"]:
                        row["data"] = entry.get("data")
                        row["data_checked_at"] = entry.get("checked_at")
                        row["data_checked_at_text"] = entry.get("checked_at_text")
                else:
                    row["has_data"] = bool(row.get("ok"))
                    row["stale"] = False
                    row["refresh_ok"] = True
                row["cached"] = True
                row.setdefault("refresh_latency_ms", row.get("latency_ms"))
                row["cache_age_ms"] = round(age * 1000, 2)
                result[section] = row
        if ages:
            result["cache"]["max_age_ms"] = round(max(ages) * 1000, 2)
            checked_times = [
                result[section].get("checked_at_text", "")
                for section in sections
                if isinstance(result.get(section), dict) and result[section].get("checked_at_text")
            ]
            if checked_times:
                result["cache"]["checked_at_text"] = min(checked_times)
        return result

    def _loop(self):
        while self._running:
            self._stop_event.clear()
            self._refresh_subscriptions()
            self._stop_event.wait(min(self.interval, 1.0))

    def _refresh_subscriptions(self):
        with self._lock:
            now = time.monotonic()
            for key, sections in list(self._subscriptions.items()):
                seen = self._subscription_seen.get(key, {})
                active = {section for section in sections if now - seen.get(section, -float("inf")) < self.idle_seconds}
                if active:
                    self._subscriptions[key] = active
                    self._subscription_seen[key] = {section: seen[section] for section in active}
                else:
                    self._subscriptions.pop(key, None)
                    self._subscription_seen.pop(key, None)
            combined = {}
            for subscriptions_by_key in (self._prewarm_subscriptions, self._subscriptions):
                for key, sections in subscriptions_by_key.items():
                    combined.setdefault(key, set()).update(sections)
            # Reclaim inactive snapshots continuously, including before market open.
            # In-flight RPCs retain their version counters until completion.
            for mapping in (self._entries, self._versions, self._dirty, self._last_attempt, self._refresh_failures):
                for section_key in list(mapping):
                    key = section_key[:-1]
                    if key not in self._refreshing and section_key[-1] not in combined.get(key, set()):
                        mapping.pop(section_key, None)
            subscriptions = [
                (bridge_id, channel, account_key, account_id, account_type, sorted(sections))
                for (bridge_id, channel, account_key, account_id, account_type), sections in combined.items()
                if account_id and sections
            ]
        for bridge_id, channel, account_key, account_id, account_type, sections in subscriptions:
            if not self._running:
                break
            try:
                self._refresh(
                    bridge_id,
                    channel,
                    account_id,
                    sections,
                    timeout=self.background_timeout,
                    account_type=account_type,
                    account_key=account_key,
                )
            except Exception as e:
                safe_print(
                    "account data cache refresh failed bridge=%s channel=%s account=%s type=%s error=%s"
                    % (bridge_id, channel, account_id, account_type, e)
                )


ACCOUNT_CACHE = AccountDataCache()


CFTRADER_WEB_METHODS = frozenset((
    "order_stock",
    "order_stock_async",
    "order_stock_batch",
    "order_stock_batch_async",
    "cancel_order_stock_batch",
    "cancel_order_stock_batch_async",
))
_CFTRADER_WEB_SEQS = itertools.count(int(time.time() * 1000))


def submit_cftrader_order(body, method):
    """Authenticated web testing of the same QMT order actions used by the SDK."""
    if method not in CFTRADER_WEB_METHODS:
        raise ValueError("unsupported cftrader method")
    row = account_config_for_request(body)
    if row.get("enabled") is False:
        raise ValueError("account binding is disabled")
    account_id = row["account_id"]
    account_type = normalize_account_type(row["account_type"])
    bridge_id = row["bridge_id"]
    account_key = row.get("account_key") or account_key_for(account_id, account_type, bridge_id)
    if str(body.get("account_id") or "").strip() != account_id or normalize_account_type(body.get("account_type")) != account_type:
        raise ValueError("account does not match the selected binding")
    if body.get("bridge_id") and body["bridge_id"] != bridge_id:
        raise ValueError("bridge_id does not match the selected binding")
    if body.get("account_key") and body["account_key"] != account_key:
        raise ValueError("account_key does not match the selected binding")
    batch = "batch" in method
    cancel_batch = method.startswith("cancel_order_stock_batch")
    asynchronous = method.endswith("_async")
    batch_id = new_id("webcfbatch")
    stop_on_error = body.get("stop_on_error", False)
    if cancel_batch:
        raw_cancels = body.get("cancels", body.get("order_ids", body.get("orders")))
        cancels = prepare_batch_cancels(raw_cancels, batch_id, stop_on_error)
        for cancel in cancels:
            if cancel.get("stock_code"):
                cancel["stock_code"] = normalize_stock_code(cancel["stock_code"])
            validate_connect_market(account_type, cancel.get("stock_code"), cancel.get("market"))
        expected_count = len(cancels)
    else:
        fields = ("stock_code", "order_type", "order_volume", "price_type", "price", "strategy_name", "order_remark")
        raw_orders = body.get("orders") if batch else [{key: body[key] for key in fields if key in body}]
        orders = prepare_batch_orders(raw_orders, batch_id, body.get("strategy_name", ""),
                                      body.get("order_remark", ""), stop_on_error)
        for order in orders:
            order["stock_code"] = normalize_stock_code(order["stock_code"])
            validate_connect_order(order, account_type)
            if order["price_type"] == FIX_PRICE and order["price"] <= 0:
                raise ValueError("fixed-price orders require price > 0")
        expected_count = len(orders)
    expected = "CFTRADER %s %s" % (account_id, expected_count)
    if str(body.get("confirm_text") or "").strip() != expected:
        raise ValueError("confirmation mismatch, expected: %s" % expected)
    account = dict(account_id=account_id, account_type=account_type)
    timeout = request_timeout_value(body.get("timeout"), default=30.0, maximum=120.0)
    started = time.perf_counter()
    if cancel_batch:
        params = dict(account=account, batch_id=batch_id, cancels=cancels, stop_on_error=stop_on_error,
                      seqs=[next(_CFTRADER_WEB_SEQS) for _ in cancels] if asynchronous else [])
        route = account_cftrader_batch_request(account_id, bridge_id, None, "cftrader." + method, params,
                                             timeout=timeout, account_type=account_type, account_key=account_key)
    elif batch:
        params = dict(account=account, batch_id=batch_id, orders=orders, stop_on_error=stop_on_error,
                      seqs=[next(_CFTRADER_WEB_SEQS) for _ in orders] if asynchronous else [])
        route = account_cftrader_batch_request(account_id, bridge_id, None, "cftrader." + method, params,
                                             timeout=timeout, account_type=account_type, account_key=account_key)
    else:
        params = dict(orders[0], account=account)
        if asynchronous:
            params["seq"] = next(_CFTRADER_WEB_SEQS)
        route = account_request(account_id, bridge_id, None, "xttrader." + method, params,
                                default_channel="trade", timeout=timeout,
                                account_type=account_type, account_key=account_key)
    return dict(api_method="cftrader." + method, account_id=account_id, account_type=account_type,
                account_key=account_key, bridge_id=bridge_id, channel=route.get("channel"),
                mode=route.get("mode"), result=route["result"],
                latency_ms=round((time.perf_counter() - started) * 1000, 3))


def submit_order(body, credit_only=False, asynchronous=False):
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or ("CREDIT" if credit_only else "STOCK"))
    if credit_only and account_type != "CREDIT":
        raise ValueError("credit order requires account_type=CREDIT")
    account_key = str(body.get("account_key") or "").strip()
    bridge_id = resolve_bridge_id(account_id=account_id, account_type=account_type, account_key=account_key, bridge_id=body.get("bridge_id"))
    bridge_config(bridge_id)
    stock_code = normalize_stock_code(body.get("stock_code"))
    validate_connect_order({"stock_code": stock_code}, account_type)
    side = str(body.get("side") or "").strip().lower()
    credit_action = body.get("credit_action") or body.get("credit_business") or body.get("action")
    order_action = (
        body.get("order_action")
        or body.get("future_action")
        or body.get("future_business")
        or body.get("stock_option_action")
        or body.get("future_option_action")
        or body.get("option_action")
        or body.get("option_business")
        or body.get("derivative_action")
        or (body.get("business_type") if account_type in DERIVATIVE_ACCOUNT_TYPES else None)
        or (body.get("action") if account_type in DERIVATIVE_ACCOUNT_TYPES else None)
    )
    price = float(body.get("price"))
    volume = int(body.get("volume"))
    price_type = int(body.get("price_type") or FIX_PRICE)
    confirm_text = str(body.get("confirm_text") or "").strip()
    if account_type == "STOCK" and side not in ("buy", "sell"):
        raise ValueError("side must be buy or sell")
    if not stock_code:
        raise ValueError("stock_code is required")
    if volume <= 0:
        raise ValueError("volume must be positive")
    if price < 0:
        raise ValueError("price must be non-negative")
    if price_type == FIX_PRICE and price <= 0:
        raise ValueError("price must be positive")

    action_info = resolve_order_action(
        account_type,
        side,
        credit_action=credit_action,
        order_action=order_action,
        explicit_order_type=body.get("order_type", body.get("optype")),
    )
    side = action_info["side"] or side
    allow_legacy_credit_confirmation = (
        account_type == "CREDIT"
        and credit_action in (None, "")
        and action_info["credit_action"] in ("credit_buy", "credit_sell")
    )
    expected_values = order_confirmation_options(
        account_type,
        side,
        stock_code,
        volume,
        price,
        credit_action=action_info["credit_action"],
        order_action=action_info["order_action"],
        order_type=action_info["order_type"],
        allow_legacy_side=allow_legacy_credit_confirmation,
    )
    if confirm_text not in expected_values:
        raise ValueError("confirmation mismatch, expected: %s" % " or ".join(expected_values))

    remark = (
        body.get("order_remark")
        or body.get("remark")
        or body.get("strategy_name")
        or "cfquant_web_%s" % int(time.time() * 1000)
    )
    params = {
        "account": {"account_id": account_id, "account_type": account_type},
        "stock_code": stock_code,
        "order_type": action_info["order_type"],
        "order_volume": volume,
        "price_type": price_type,
        "price": price,
        "qmt_order_type": int(body.get("qmt_order_type") or 1101),
        "quick_trade": int(body.get("quick_trade") or 2),
        "strategy_name": body.get("strategy_name") or "cfquant_web",
        "order_remark": remark,
    }
    if action_info["credit_action"]:
        params["credit_action"] = action_info["credit_action"]
    if action_info["order_action"]:
        params["order_action"] = action_info["order_action"]
    validate_connect_order(params, account_type)
    started = time.perf_counter()
    timeout = request_timeout_value(body.get("timeout"), default=12.0, maximum=60.0)
    route = account_request(
        account_id,
        bridge_id,
        body.get("channel"),
        "xttrader.order_stock_async" if asynchronous else "xttrader.order_stock",
        params,
        default_channel="trade",
        timeout=timeout,
        account_type=account_type,
        account_key=account_key,
    )
    return {
        "bridge_id": route["bridge_id"],
        "account_id": account_id,
        "account_type": account_type,
        "account_key": account_key or account_key_for(account_id, account_type, bridge_id),
        "channel": route["channel"],
        "mode": route["mode"],
        "fallback": route["fallback"],
        "fallback_reason": route["fallback_reason"],
        "market_route": route.get("market_route") or {},
        "side": side,
        "order_type": action_info["order_type"],
        "credit_action": action_info["credit_action"],
        "credit_action_label": action_info["credit_action_label"],
        "order_action": action_info["order_action"],
        "order_action_label": action_info["order_action_label"],
        "confirm_text_options": expected_values,
        "result": route["result"],
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        "order_remark": remark,
        "asynchronous": bool(asynchronous),
    }


def submit_async_order(body, credit_only=False):
    """Submit one web order without waiting for a QMT order id.

    The returned ``result.seq`` is a request correlation number.  The actual
    order id is delivered later through the order callback stream.
    """
    return submit_order(body, credit_only=credit_only, asynchronous=True)


def submit_credit_order(body):
    body = dict(body or {})
    body.setdefault("account_type", "CREDIT")
    return submit_order(body, credit_only=True)


def submit_credit_async_order(body):
    body = dict(body or {})
    body.setdefault("account_type", "CREDIT")
    return submit_async_order(body, credit_only=True)


def submit_typed_order(body, account_type, asynchronous=False):
    body = dict(body or {})
    expected = normalize_account_type(account_type)
    if body.get("account_type") not in (None, "") and normalize_account_type(body.get("account_type")) != expected:
        raise ValueError("%s order requires account_type=%s" % (expected.lower(), expected))
    body["account_type"] = expected
    return submit_order(body, asynchronous=asynchronous)


def submit_future_order(body):
    return submit_typed_order(body, "FUTURE")


def submit_future_option_order(body):
    return submit_typed_order(body, "FUTURE_OPTION")


def submit_stock_option_order(body):
    return submit_typed_order(body, "STOCK_OPTION")


def submit_typed_async_order(body, account_type):
    return submit_typed_order(body, account_type, asynchronous=True)


def submit_batch_orders(body, credit_only=False):
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or ("CREDIT" if credit_only else "STOCK"))
    if credit_only and account_type != "CREDIT":
        raise ValueError("credit batch order requires account_type=CREDIT")
    account_key = str(body.get("account_key") or "").strip()
    bridge_id = resolve_bridge_id(account_id=account_id, account_type=account_type, account_key=account_key, bridge_id=body.get("bridge_id"))
    bridge_config(bridge_id)
    raw_orders = body.get("orders") or []
    if not isinstance(raw_orders, list) or not raw_orders:
        raise ValueError("orders must be a non-empty list")
    confirm_text = str(body.get("confirm_text") or "").strip()
    expected = "BATCH %s" % len(raw_orders)
    if confirm_text != expected:
        raise ValueError("confirmation mismatch, expected: %s" % expected)
    body_order_action = (
        body.get("order_action")
        or body.get("future_action")
        or body.get("future_business")
        or body.get("stock_option_action")
        or body.get("future_option_action")
        or body.get("option_action")
        or body.get("option_business")
        or body.get("derivative_action")
        or (body.get("business_type") if account_type in DERIVATIVE_ACCOUNT_TYPES else None)
        or (body.get("action") if account_type in DERIVATIVE_ACCOUNT_TYPES else None)
    )
    orders = []
    for index, row in enumerate(raw_orders):
        if not isinstance(row, dict):
            raise ValueError("orders[%s] must be an object" % index)
        row_credit_action = (
            row.get("credit_action")
            or row.get("credit_business")
            or row.get("action")
            or body.get("credit_action")
            or body.get("credit_business")
            or body.get("action")
        )
        row_order_action = (
            row.get("order_action")
            or row.get("future_action")
            or row.get("future_business")
            or row.get("stock_option_action")
            or row.get("future_option_action")
            or row.get("option_action")
            or row.get("option_business")
            or row.get("derivative_action")
            or (row.get("business_type") if account_type in DERIVATIVE_ACCOUNT_TYPES else None)
            or (row.get("action") if account_type in DERIVATIVE_ACCOUNT_TYPES else None)
            or body_order_action
        )
        side = str(row.get("side") or body.get("side") or ("buy" if account_type != "CREDIT" else "")).strip().lower()
        if account_type == "STOCK" and side not in ("buy", "sell"):
            raise ValueError("orders[%s].side must be buy or sell" % index)
        price = float(row.get("price"))
        price_type = int(row.get("price_type") or body.get("price_type") or FIX_PRICE)
        volume = int(row.get("volume") or row.get("order_volume"))
        if price < 0:
            raise ValueError("orders[%s].price must be non-negative" % index)
        if price_type == FIX_PRICE and price <= 0:
            raise ValueError("orders[%s].price must be positive" % index)
        if volume <= 0:
            raise ValueError("orders[%s].volume must be positive" % index)
        action_info = resolve_order_action(
            account_type,
            side,
            credit_action=row_credit_action,
            order_action=row_order_action,
            explicit_order_type=row.get("order_type", row.get("optype")),
        )
        orders.append({
            "stock_code": normalize_stock_code(row.get("stock_code") or row.get("code")),
            "side": action_info["side"] or side,
            "order_type": action_info["order_type"],
            "order_volume": volume,
            "price_type": price_type,
            "price": price,
            "qmt_order_type": int(row.get("qmt_order_type") or body.get("qmt_order_type") or 1101),
            "quick_trade": int(row.get("quick_trade") or body.get("quick_trade") or 2),
            "strategy_name": row.get("strategy_name") or body.get("strategy_name") or "cfquant_web_batch",
            "order_remark": row.get("order_remark") or "cfquant_batch_%s_%s" % (int(time.time() * 1000), index + 1),
            "credit_action": action_info["credit_action"],
            "credit_action_label": action_info["credit_action_label"],
            "order_action": action_info["order_action"],
            "order_action_label": action_info["order_action_label"],
        })
    for order in orders:
        validate_connect_order(order, account_type)
    params = {
        "account": {"account_id": account_id, "account_type": account_type},
        "orders": orders,
        "stop_on_error": parse_bool(body.get("stop_on_error")),
        "order_remark": body.get("order_remark") or "cfquant_batch_%s" % int(time.time() * 1000),
    }
    started = time.perf_counter()
    timeout = request_timeout_value(
        body.get("timeout"),
        default=max(12.0, len(orders) * 3.0),
        maximum=120.0,
    )
    route = account_batch_order_request(
        account_id,
        bridge_id,
        body.get("channel"),
        params,
        default_channel="trade",
        timeout=timeout,
        account_type=account_type,
        account_key=account_key,
    )
    return {
        "bridge_id": route["bridge_id"],
        "channel": route["channel"],
        "mode": route["mode"],
        "fallback": route["fallback"],
        "fallback_reason": route["fallback_reason"],
        "market_route": route.get("market_route") or {},
        "account_id": account_id,
        "account_type": account_type,
        "account_key": account_key or account_key_for(account_id, account_type, bridge_id),
        "result": route["result"],
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def submit_credit_batch_orders(body):
    body = dict(body or {})
    body.setdefault("account_type", "CREDIT")
    return submit_batch_orders(body, credit_only=True)


def submit_typed_batch_orders(body, account_type):
    body = dict(body or {})
    expected = normalize_account_type(account_type)
    if body.get("account_type") not in (None, "") and normalize_account_type(body.get("account_type")) != expected:
        raise ValueError("%s batch order requires account_type=%s" % (expected.lower(), expected))
    body["account_type"] = expected
    return submit_batch_orders(body)


def submit_future_batch_orders(body):
    return submit_typed_batch_orders(body, "FUTURE")


def submit_future_option_batch_orders(body):
    return submit_typed_batch_orders(body, "FUTURE_OPTION")


def submit_stock_option_batch_orders(body):
    return submit_typed_batch_orders(body, "STOCK_OPTION")


def cancel_order(body):
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or "STOCK")
    account_key = str(body.get("account_key") or "").strip()
    bridge_id = resolve_bridge_id(account_id=account_id, account_type=account_type, account_key=account_key, bridge_id=body.get("bridge_id"))
    bridge_config(bridge_id)
    order_id = str(body.get("order_id") or "").strip()
    confirm_text = str(body.get("confirm_text") or "").strip()
    if not order_id:
        raise ValueError("order_id is required")
    expected = "CANCEL %s" % order_id
    if confirm_text != expected:
        raise ValueError("confirmation mismatch, expected: %s" % expected)
    params = {
        "account": {"account_id": account_id, "account_type": account_type},
        "order_id": order_id,
    }
    started = time.perf_counter()
    timeout = request_timeout_value(body.get("timeout"), default=12.0, maximum=60.0)
    route = account_request(
        account_id,
        bridge_id,
        body.get("channel"),
        "xttrader.cancel_order_stock",
        params,
        default_channel="trade",
        timeout=timeout,
        account_type=account_type,
        account_key=account_key,
    )
    return {
        "bridge_id": route["bridge_id"],
        "account_id": account_id,
        "account_type": account_type,
        "account_key": account_key or account_key_for(account_id, account_type, bridge_id),
        "channel": route["channel"],
        "mode": route["mode"],
        "fallback": route["fallback"],
        "fallback_reason": route["fallback_reason"],
        "result": route["result"],
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def save_bridge_config(body):
    row = WEB_CONFIG.save_bridge(body or {})
    STATUS_MONITOR.wake()
    ACCOUNT_CACHE.prime_configured_accounts()
    CALLBACKS.refresh_channels(callback_channels())
    return {
        "bridge": row,
        "bridges": WEB_CONFIG.bridges(),
    }


def delete_bridge_config(body):
    bridge_id = (body or {}).get("bridge_id") or (body or {}).get("id")
    WEB_CONFIG.delete_bridge(bridge_id)
    STATUS_MONITOR.forget(bridge_id)
    STATUS_MONITOR.wake()
    ACCOUNT_CACHE.prime_configured_accounts()
    CALLBACKS.refresh_channels(callback_channels())
    return {
        "bridges": WEB_CONFIG.bridges(),
        "account_pairs": WEB_CONFIG.account_pairs(),
    }


def save_user_profile(body):
    body = body or {}
    profile = WEB_CONFIG.set_user_profile(
        display_name=body.get("display_name") if "display_name" in body else None,
        avatar_url=body.get("avatar_url") if "avatar_url" in body else None,
    )
    return user_profile_response(profile)


def save_account_pair(body):
    display_name = (body or {}).get("display_name") if "display_name" in (body or {}) else (body or {}).get("account_name")
    row = WEB_CONFIG.save_pair(
        (body or {}).get("account_id"),
        (body or {}).get("bridge_id"),
        account_type=(body or {}).get("account_type") or "STOCK",
        account_key=(body or {}).get("account_key"),
        display_name=display_name,
    )
    STATUS_MONITOR.wake()
    ACCOUNT_CACHE.prime_configured_accounts()
    return {
        "pair": row,
        "account_pairs": WEB_CONFIG.account_pairs(),
    }


def ensure_account_runtime(mode):
    mode = normalize_transport_mode(mode)
    results = {"mode": mode, "ctypes": None, "socket": None}
    results["socket"] = tcp_readiness("账号运行配置预启动")
    try:
        results["ctypes"] = start_pipe_hub()
    except Exception as error:
        results["ctypes"] = {"ok": False, "error": str(error)}
        safe_print("cfquant account config ctypes runtime start failed: %s" % error)
    try:
        CLIENTS.start(mode)
    except Exception as error:
        results["client"] = {"ok": False, "error": str(error)}
        safe_print("cfquant account config %s client start failed: %s" % (mode, error))
    else:
        results["client"] = {"ok": True, "mode": mode}
    return results


def _qmt_binding_python_choices(body):
    """Validate both terminal choices before any binding save or process stop."""
    choices = body.get("qmt_python_choices") or {}
    if not isinstance(choices, dict) or set(choices) - {"normal", "trade"}:
        raise ValueError("QMT Python 选择必须按 normal/trade 指定")
    account = str(body.get("account_id") or "").strip()
    plans = []
    for role, runtime in choices.items():
        directory = (body.get("qmt_dir") or body.get("python_dir")) if role == "normal" else body.get("qmt_trade_dir")
        if not account or not directory or runtime not in ("py36", "py312"):
            raise ValueError("QMT Python 选择需要有效的账号、对应目录和运行环境")
        if role == "trade" and not is_advanced_transport_mode(body.get("mode")):
            raise ValueError("交易端 Python 选择仅适用于高级模式")
        manager = QmtPythonRuntime(qmt_root(directory), account_id=account)
        binding = manager.validate_selection(runtime, allow_missing_account_config=True)
        if not binding["runtimes"][runtime]["installed"]:
            raise ValueError("所选 QMT Python 运行库尚未安装，请先下载")
        plans.append((manager, runtime))
    return plans


@serialized_account_configuration
@qmt_binding_transaction
def save_account_runtime_config(body):
    body = body or {}
    WEB_CONFIG.validate_account_auto_login(body)
    python_choices = _qmt_binding_python_choices(body)
    # Check every configured QMT instance before writing config files or injecting strategies.
    qmt_process_preflight(body=body)
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or "STOCK")
    bridge_id = body.get("bridge_id")
    display_name = body.get("display_name") if "display_name" in body else body.get("account_name")
    qmt_dir = body.get("qmt_dir") or body.get("python_dir")
    qmt_python_runtime = qmt_python_runtime_binding_status(qmt_dir, account_id)
    qmt_trade_dir = (
        body.get("qmt_trade_dir")
        or body.get("trade_qmt_dir")
        or body.get("advanced_qmt_dir")
        or body.get("qmt_trade_core_dir")
    )
    mode = body.get("mode") or body.get("transport_mode")
    market_bridges = body.get("market_bridges") if "market_bridges" in body else body.get("market_routes") if "market_routes" in body else None
    market_routing_enabled = body.get("market_routing_enabled") if "market_routing_enabled" in body else None
    account_enabled = parse_config_bool(body.get("enabled"), True) if "enabled" in body else None
    qmt_auto_login_request = body.get("qmt_auto_login") if "qmt_auto_login" in body else None
    row = WEB_CONFIG.save_account_config(
        account_id=account_id,
        account_type=account_type,
        bridge_id=bridge_id,
        display_name=display_name,
        qmt_dir=qmt_dir,
        qmt_trade_dir=qmt_trade_dir,
        mode=mode,
        data_provider=parse_bool(body.get("data_provider")) if "data_provider" in body else None,
        enabled=account_enabled,
        market_routing_enabled=market_routing_enabled,
        market_bridges=market_bridges,
        qmt_strategy=body.get("qmt_strategy") if "qmt_strategy" in body else None,
        qmt_auto_login=qmt_auto_login_request,
        qmt_runtime=body.get("qmt_runtime") if "qmt_runtime" in body else None,
        qmt_vm=body.get("qmt_vm") if "qmt_vm" in body else None,
        qmt_proxy=body.get("qmt_proxy") if "qmt_proxy" in body else None,
        notification_webhook=body.get("notification_webhook") if "notification_webhook" in body else None,
    )
    row_enabled = account_config_is_enabled(row)
    for manager, runtime in python_choices:
        manager.defer_account_switch(runtime)
    qmt_core_deploy = auto_deploy_qmt_core_for_account(
        row,
        enabled=row_enabled and parse_config_bool(body.get("auto_deploy_qmt_core"), True),
    )
    identity = write_qmt_bridge_identity(row)
    identity["market_identities"] = write_qmt_market_bridge_identities(row)
    qmt_strategy_deploy = configure_account_qmt_strategies(row, identity)
    qmt_auto_login = (
        qmt_auto_login_apply_for_account(
            row,
            qmt_auto_login_request,
            strategy_deploy=qmt_strategy_deploy,
        )
        if row_enabled else
        {"enabled": False, "message": "账号绑定已禁用，未配置 QMT 自动启动"}
    )
    runtime = ensure_account_runtime(row["mode"])
    ACCOUNT_CACHE.prime_configured_accounts()
    STATUS_MONITOR.wake()
    CALLBACKS.refresh_channels(callback_channels())
    return {
        "account": row,
        "qmt_core_deploy": qmt_core_deploy,
        "qmt_bridge_identity": identity,
        "qmt_strategy_deploy": qmt_strategy_deploy,
        "qmt_auto_login": qmt_auto_login,
        "qmt_python_runtime": qmt_python_runtime,
        "qmt_python_choices": dict(body.get("qmt_python_choices") or {}),
        "runtime": runtime,
        "setup": WEB_CONFIG.setup_info(),
        "account_pairs": WEB_CONFIG.account_pairs(),
        "account_configs": WEB_CONFIG.account_configs(),
        "bridges": WEB_CONFIG.bridges(),
    }


@serialized_account_configuration
def save_account_proxy_config(body):
    """Update a binding proxy without requiring the full binding form."""
    body = body or {}
    if not isinstance(body.get("qmt_proxy"), dict):
        raise ValueError("qmt_proxy must be an object")
    row = account_config_for_request(body)
    account_key = str(row.get("account_key") or body.get("account_key") or "").strip()
    account = WEB_CONFIG.save_account_proxy(account_key, body["qmt_proxy"])
    restart = parse_bool(body.get("restart")) if "restart" in body else False
    restart_result = None
    if restart:
        restart_result = qmt_auto_login_restart_for_account(account, account.get("qmt_auto_login"), reason="proxy")
    return {
        "account": account,
        "proxy": account.get("qmt_proxy") or {},
        "restart_requested": restart,
        "restart": restart_result,
        "restart_required": True,
        "account_configs": WEB_CONFIG.account_configs(),
    }


def account_config_for_request(body):
    body = body or {}
    if WEB_CONFIG is None:
        raise RuntimeError("web config is not initialized")
    account_key = str(body.get("account_key") or "").strip()
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or "STOCK")
    bridge_id = body.get("bridge_id")
    row = WEB_CONFIG.account_config_by_key(account_key) if account_key else None
    if not row:
        row = WEB_CONFIG.account_config(
            account_id=account_id,
            account_type=account_type,
            bridge_id=bridge_id,
            account_key=account_key,
        )
    if not row:
        identifier = account_key or ("%s/%s" % (account_id, account_type) if account_id else "")
        raise ValueError("unknown account config: %s" % (identifier or "--"))
    return row


def recover_account_qmt_strategy(body):
    if not isinstance(body, dict):
        raise ValueError("request body must be an object")
    selectors = {}
    for field in ("account_id", "account_type", "bridge_id", "account_key"):
        if field in body:
            if not isinstance(body[field], str) or not body[field].strip():
                raise ValueError(field + " must be a non-empty string")
            selectors[field] = body[field].strip()
    if not selectors.get("account_id") and not selectors.get("account_key"):
        raise ValueError("account_id or account_key is required")
    if "account_type" in selectors:
        selectors["account_type"] = normalize_account_type(selectors["account_type"])
    # Resolve all supplied selectors together. Never fall back to the default
    # account when a key is stale or the same account has multiple bindings.
    candidates = [dict(row, account_key=key) for key, row in WEB_CONFIG.account_configs().items()]
    matches = [row for row in candidates
               if all(str(row.get(field, "")) == value for field, value in selectors.items())]
    if not matches:
        raise ValueError("未找到与指定账号标识匹配的绑定")
    if len(matches) != 1:
        raise ValueError("账号存在多个绑定，请指定 account_key，或补充 account_type 和 bridge_id")
    if PROJECT_UPDATER.is_busy():
        raise ProjectUpdateBusyError("项目更新正在进行，请完成后再恢复策略")
    row = matches[0]
    result = QMT_STRATEGY_RECOVERY.recover_now(row["account_key"])
    result.update(account_id=row["account_id"], account_type=row["account_type"], bridge_id=row["bridge_id"])
    return result


@serialized_account_configuration
def complete_qmt_auto_login(body):
    row = account_config_for_request(body)
    return qmt_auto_login_restart_for_account(row, row.get("qmt_auto_login"), reason="manual")


def reveal_account_qmt_password(body):
    """Explicit authenticated reveal for a saved binding, separate from public config."""
    from cfquant.qmt_credentials import QmtCredentialStore, directory_key
    row = account_config_for_request(body)
    settings = normalize_qmt_auto_login_settings(row.get("qmt_auto_login"))
    account = settings.get("login_account", "")
    directory = row.get("qmt_dir", "")
    if (not directory or not account or account != str(body.get("login_account") or "").strip()
            or not body.get("qmt_dir") or directory_key(directory) != directory_key(body["qmt_dir"])):
        raise ValueError("登录账号或 QMT 目录已改变，请先保存对应密码")
    password = QmtCredentialStore(WEB_CONFIG.path).password(directory, account)
    if not password:
        raise ValueError("该绑定尚未保存 QMT 登录密码，请重新填写并保存")
    return {"password": password}


@serialized_account_configuration
def update_account_qmt_core(body):
    row = account_config_for_request(body)
    qmt_process_preflight(body=body, row=row)
    qmt_core_deploy = auto_deploy_qmt_core_for_account(row, enabled=True)
    identity = write_qmt_bridge_identity(row)
    identity["market_identities"] = write_qmt_market_bridge_identities(row)
    qmt_strategy_deploy = configure_account_qmt_strategies(row, identity)
    ACCOUNT_CACHE.prime_configured_accounts()
    STATUS_MONITOR.wake()
    CALLBACKS.refresh_channels(callback_channels())
    return {
        "account": row,
        "qmt_core_deploy": qmt_core_deploy,
        "qmt_bridge_identity": identity,
        "qmt_strategy_deploy": qmt_strategy_deploy,
        "setup": WEB_CONFIG.setup_info(),
        "account_pairs": WEB_CONFIG.account_pairs(),
        "account_configs": WEB_CONFIG.account_configs(),
        "bridges": WEB_CONFIG.bridges(),
    }


@serialized_account_configuration
def delete_account_runtime_config(body):
    account_id = str((body or {}).get("account_id") or "").strip()
    account_type = normalize_account_type((body or {}).get("account_type") or "STOCK")
    account_key = str((body or {}).get("account_key") or "").strip()
    if not account_id and not account_key:
        raise ValueError("account_id or account_key is required")
    WEB_CONFIG.delete_pair(account_id=account_id, account_type=account_type, bridge_id=(body or {}).get("bridge_id"), account_key=account_key)
    with WEB_CONFIG._lock:
        configs = WEB_CONFIG._data.setdefault("account_configs", {})
        key = WEB_CONFIG._coerce_account_key_locked(
            account_key=account_key,
            account_id=account_id,
            account_type=account_type,
            bridge_id=(body or {}).get("bridge_id"),
        ) or account_key
        configs.pop(key, None)
        QmtProxyCredentialStore(WEB_CONFIG.path).clear(key)
        if WEB_CONFIG._data.get("data_provider_account_key") == key:
            WEB_CONFIG._data["data_provider_account_key"] = ""
            WEB_CONFIG._data["data_provider_account_id"] = ""
            WEB_CONFIG._data["data_provider_account_type"] = "STOCK"
        if not configs:
            WEB_CONFIG._data["initialized"] = False
            WEB_CONFIG._data["default_account_id"] = DEFAULT_ACCOUNT_ID
            WEB_CONFIG._data["default_account_type"] = "STOCK"
            WEB_CONFIG._data["default_account_key"] = ""
            WEB_CONFIG._data["transport_mode"] = "ctypes"
            WEB_CONFIG._save_settings_locked({"transport_mode": "ctypes"})
        elif WEB_CONFIG._data.get("default_account_key") == key:
            next_key = WEB_CONFIG._first_account_key_locked(enabled_only=True)
            WEB_CONFIG._data["default_account_key"] = next_key
            if next_key:
                next_row = configs[next_key]
                WEB_CONFIG._data["default_account_id"] = str(next_row.get("account_id") or DEFAULT_ACCOUNT_ID).strip() or DEFAULT_ACCOUNT_ID
                WEB_CONFIG._data["default_account_type"] = normalize_account_type(next_row.get("account_type") or "STOCK")
            else:
                WEB_CONFIG._data["default_account_id"] = ""
                WEB_CONFIG._data["default_account_type"] = "STOCK"
        WEB_CONFIG._save_locked()
    QMT_STRATEGIES.reconcile(WEB_CONFIG.account_configs())
    ACCOUNT_CACHE.prime_configured_accounts()
    STATUS_MONITOR.wake()
    CALLBACKS.refresh_channels(callback_channels())
    return {
        "setup": WEB_CONFIG.setup_info(),
        "account_pairs": WEB_CONFIG.account_pairs(),
        "account_configs": WEB_CONFIG.account_configs(),
    }


@serialized_account_configuration
@qmt_binding_transaction
def initialize_web_setup(body):
    body = body or {}
    WEB_CONFIG.validate_account_auto_login(body)
    qmt_process_preflight(body=body)
    python_environment = body.get("python_environment")
    if isinstance(python_environment, dict):
        python_mode = str(python_environment.get("mode") or "default").strip().lower()
        python_value = python_environment.get("python_executable") or python_environment.get("executable")
    else:
        python_mode = str(body.get("python_environment_mode") or "default").strip().lower()
        python_value = body.get("python_executable")
    if python_mode in ("default", "system", "built_in", "builtin"):
        python_value = ""
    elif python_mode not in ("custom", "specified"):
        raise ValueError("python_environment mode must be default or custom")
    elif not str(python_value or "").strip():
        raise ValueError("custom Python environment requires python_executable")
    WEB_CONFIG.set_python_environment(python_value)
    account_id = str(body.get("account_id") or DEFAULT_ACCOUNT_ID).strip()
    account_type = normalize_account_type(body.get("account_type") or "STOCK")
    display_name = body.get("display_name") if "display_name" in body else body.get("account_name")
    if not account_id:
        raise ValueError("account_id is required")
    auth_info = WEB_CONFIG.web_auth_info(include_username=True)
    admin_username = str(
        body.get("admin_username") or body.get("web_auth_username") or "admin"
    ).strip()
    admin_password = str(
        body.get("admin_password") or body.get("web_auth_password") or ""
    )
    admin_password_confirm = str(
        body.get("admin_password_confirm") or body.get("web_auth_password_confirm") or ""
    )
    requested_auth_enabled = parse_bool(body.get("web_auth_enabled")) if "web_auth_enabled" in body else False
    should_register_admin = (not auth_info.get("configured")) and requested_auth_enabled
    if should_register_admin:
        if not admin_username:
            raise ValueError("admin username is required")
        if not admin_password:
            raise ValueError("admin password is required")
        if len(admin_password) < 6:
            raise ValueError("admin password must be at least 6 characters")
        if not admin_password_confirm:
            raise ValueError("admin password confirmation is required")
        if admin_password != admin_password_confirm:
            raise ValueError("admin passwords do not match")
    row = WEB_CONFIG.save_account_config(
        account_id=account_id,
        account_type=account_type,
        bridge_id=body.get("bridge_id"),
        display_name=display_name,
        qmt_dir=body.get("qmt_dir") or body.get("python_dir"),
        qmt_trade_dir=(
            body.get("qmt_trade_dir")
            or body.get("trade_qmt_dir")
            or body.get("advanced_qmt_dir")
            or body.get("qmt_trade_core_dir")
        ),
        mode=body.get("mode") or body.get("transport_mode"),
        data_provider=True,
        enabled=True,
        market_routing_enabled=body.get("market_routing_enabled") if "market_routing_enabled" in body else None,
        market_bridges=body.get("market_bridges") if "market_bridges" in body else body.get("market_routes") if "market_routes" in body else None,
        qmt_strategy=body.get("qmt_strategy") if "qmt_strategy" in body else None,
        qmt_auto_login=body.get("qmt_auto_login") if "qmt_auto_login" in body else None,
        qmt_vm=body.get("qmt_vm") if "qmt_vm" in body else None,
        qmt_proxy=body.get("qmt_proxy") if "qmt_proxy" in body else None,
    )
    qmt_core_deploy = auto_deploy_qmt_core_for_account(
        row,
        enabled=body.get("auto_deploy_qmt_core", True),
    )
    identity = write_qmt_bridge_identity(row)
    identity["market_identities"] = write_qmt_market_bridge_identities(row)
    qmt_strategy_deploy = configure_account_qmt_strategies(row, identity)
    qmt_auto_login = qmt_auto_login_apply_for_account(
        row,
        body.get("qmt_auto_login") if "qmt_auto_login" in body else None,
        strategy_deploy=qmt_strategy_deploy,
    )
    runtime = ensure_account_runtime(row["mode"])
    web_auth = None
    server_access = None
    if should_register_admin:
        server_access = WEB_CONFIG.set_server_access_settings(
            web_auth_enabled=True,
            web_auth_username=admin_username,
            web_auth_password=admin_password,
        )
        token = issue_web_auth_token(admin_username, remember=True)
        web_auth = web_auth_status(token)
        web_auth["token"] = token
        web_auth["remember"] = True
    elif not auth_info.get("configured"):
        server_access = WEB_CONFIG.set_server_access_settings(web_auth_enabled=False)
    return {
        "initialized": True,
        "account": row,
        "qmt_core_deploy": qmt_core_deploy,
        "qmt_bridge_identity": identity,
        "qmt_strategy_deploy": qmt_strategy_deploy,
        "qmt_auto_login": qmt_auto_login,
        "runtime": runtime,
        "setup": WEB_CONFIG.setup_info(),
        "server_access": server_access or server_access_info(include_auth_details=True),
        "web_auth": web_auth or WEB_CONFIG.web_auth_info(include_username=True),
        "python_environment": WEB_CONFIG.python_environment_info(),
        "bridges": WEB_CONFIG.bridges(),
        "account_pairs": WEB_CONFIG.account_pairs(),
        "account_configs": WEB_CONFIG.account_configs(),
    }


@serialized_account_configuration
def reset_web_setup():
    result = WEB_CONFIG.reset_setup()
    QMT_STRATEGIES.reconcile(WEB_CONFIG.account_configs())
    return result


def set_data_provider(body):
    body = body or {}
    account_id = body.get("account_id")
    account_type = body.get("account_type") or "STOCK"
    bridge_id = body.get("bridge_id")
    account_key = body.get("account_key")
    requested = None
    if account_id or account_key:
        requested = WEB_CONFIG.account_config(
            account_id=account_id,
            account_type=account_type,
            bridge_id=bridge_id,
            account_key=account_key,
        )
        if requested and not account_config_is_enabled(requested):
            raise ValueError("disabled account cannot be used as data provider")
    setup = WEB_CONFIG.set_data_provider_account_id(
        account_id=account_id,
        account_type=account_type,
        bridge_id=bridge_id,
        account_key=account_key,
    )
    selected_key = setup.get("data_provider_account_key") if isinstance(setup, dict) else ""
    selected = WEB_CONFIG.account_config_by_key(selected_key) if selected_key else None
    ACCOUNT_CACHE.prime_configured_accounts()
    STATUS_MONITOR.wake()
    CALLBACKS.refresh_channels(callback_channels())
    return {
        "account": selected,
        "setup": setup,
        "account_pairs": WEB_CONFIG.account_pairs(),
        "account_configs": WEB_CONFIG.account_configs(),
        "bridges": WEB_CONFIG.bridges(),
    }


def save_python_environment(body):
    body = body or {}
    environment = body.get("python_environment") if isinstance(body.get("python_environment"), dict) else body
    mode = str(environment.get("mode") or environment.get("python_environment_mode") or "default").strip().lower()
    value = environment.get("python_executable") or environment.get("executable")
    if mode in ("default", "system", "built_in", "builtin"):
        value = ""
    elif mode not in ("custom", "specified"):
        raise ValueError("python_environment mode must be default or custom")
    elif not str(value or "").strip():
        raise ValueError("custom Python environment requires python_executable")
    return {
        "python_environment": WEB_CONFIG.set_python_environment(value),
        "setup": WEB_CONFIG.setup_info(),
    }


def delete_account_pair(body):
    WEB_CONFIG.delete_pair(
        account_id=(body or {}).get("account_id"),
        account_type=(body or {}).get("account_type") or "STOCK",
        bridge_id=(body or {}).get("bridge_id"),
        account_key=(body or {}).get("account_key"),
    )
    return {
        "account_pairs": WEB_CONFIG.account_pairs(),
    }


def verify_account_pair(body):
    account_id = str((body or {}).get("account_id") or "").strip()
    account_type = normalize_account_type((body or {}).get("account_type") or "STOCK")
    account_key = str((body or {}).get("account_key") or "").strip()
    bridge_id = resolve_bridge_id(
        account_id=account_id,
        account_type=account_type,
        account_key=account_key,
        bridge_id=(body or {}).get("bridge_id"),
    )
    channel = (body or {}).get("channel") or "normal"
    if not account_id:
        raise ValueError("account_id is required")
    bridge_config(bridge_id)
    status = account_route_status(account_id, bridge_id=bridge_id, account_type=account_type, account_key=account_key)
    account = ACCOUNT_CACHE.get_market_routed(
        bridge_id,
        channel,
        account_id,
        ["asset", "positions"],
        force=parse_bool((body or {}).get("force") or "1"),
        account_type=account_type,
        account_key=account_key,
    )
    return {
        "bridge_id": bridge_id,
        "account_id": account_id,
        "account_type": account_type,
        "account_type_label": account_type_label(account_type),
        "account_key": account_key or account_key_for(account_id, account_type, bridge_id),
        "channel": channel,
        "status": status,
        "account": account,
    }


def query_credit_account(body):
    body = body or {}
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or "CREDIT")
    account_key = str(body.get("account_key") or "").strip()
    if account_type != "CREDIT":
        raise ValueError("credit query requires account_type=CREDIT")
    if not account_id:
        raise ValueError("account_id is required")
    action_key = str(body.get("action") or body.get("query") or "detail").strip().lower()
    action = CREDIT_ACTIONS.get(action_key)
    if not action:
        raise ValueError("unknown credit query action: %s" % action_key)
    bridge_id = resolve_bridge_id(
        account_id=account_id,
        account_type=account_type,
        account_key=account_key,
        bridge_id=body.get("bridge_id"),
    )
    params = account_payload(account_id, account_type)
    started = time.perf_counter()
    route = account_request(
        account_id,
        bridge_id,
        body.get("channel"),
        action,
        params,
        default_channel="normal",
        timeout=float(body.get("timeout") or ACCOUNT_QUERY_TIMEOUT_SECONDS),
        mark_offline_on_timeout=False,
        account_type=account_type,
        account_key=account_key,
    )
    return {
        "bridge_id": route["bridge_id"],
        "bridge_name": bridge_config(route["bridge_id"])["name"],
        "account_id": account_id,
        "account_type": account_type,
        "account_type_label": account_type_label(account_type),
        "account_key": account_key or account_key_for(account_id, account_type, route["bridge_id"]),
        "action": action,
        "query": action_key,
        "channel": route["channel"],
        "mode": route["mode"],
        "fallback": route["fallback"],
        "fallback_reason": route["fallback_reason"],
        "result": route["result"],
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        "attempts": route.get("attempts") or [],
    }


def probe_credit_account(body):
    body = body or {}
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or "CREDIT")
    account_key = str(body.get("account_key") or "").strip()
    if account_type != "CREDIT":
        raise ValueError("credit probe requires account_type=CREDIT")
    if not account_id:
        raise ValueError("account_id is required")
    bridge_id = resolve_bridge_id(
        account_id=account_id,
        account_type=account_type,
        account_key=account_key,
        bridge_id=body.get("bridge_id"),
    )
    timeout = float(body.get("timeout") or min(ACCOUNT_QUERY_TIMEOUT_SECONDS, 5.0))
    params = account_payload(account_id, account_type)
    checks = []
    capabilities = {}
    started = time.perf_counter()
    for name, action in CREDIT_PROBE_ACTIONS:
        item_started = time.perf_counter()
        try:
            route = account_request(
                account_id,
                bridge_id,
                body.get("channel"),
                action,
                params,
                default_channel="normal",
                timeout=timeout,
                mark_offline_on_timeout=False,
                ignore_cooldown=True,
                account_type=account_type,
                account_key=account_key,
            )
            capabilities[name] = True
            checks.append({
                "name": name,
                "action": action,
                "ok": True,
                "mode": route.get("mode"),
                "channel": route.get("channel"),
                "latency_ms": round((time.perf_counter() - item_started) * 1000, 2),
            })
        except Exception as error:
            capabilities[name] = False
            checks.append({
                "name": name,
                "action": action,
                "ok": False,
                "error": str(error),
                "latency_ms": round((time.perf_counter() - item_started) * 1000, 2),
            })
    return {
        "bridge_id": bridge_id,
        "bridge_name": bridge_config(bridge_id)["name"],
        "account_id": account_id,
        "account_type": account_type,
        "account_type_label": account_type_label(account_type),
        "account_key": account_key or account_key_for(account_id, account_type, bridge_id),
        "capabilities": capabilities,
        "checks": checks,
        "supported_count": sum(1 for value in capabilities.values() if value),
        "total_count": len(capabilities),
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def parse_export_user_param(value):
    if value is None or value == "":
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        text = value.strip()
        if not text:
            return {}
        parsed = json.loads(text)
        if not isinstance(parsed, dict):
            raise ValueError("user_param must be a JSON object")
        return parsed
    raise ValueError("user_param must be an object")


def export_trade_data(body):
    body = body or {}
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or "STOCK")
    account_key = str(body.get("account_key") or "").strip()
    if not account_id:
        raise ValueError("account_id is required")
    result_path = str(body.get("result_path") or "").strip()
    data_type = str(body.get("data_type") or "").strip()
    start_time = str(body.get("start_time") or "").strip() or None
    end_time = str(body.get("end_time") or "").strip() or None
    user_param = parse_export_user_param(body.get("user_param"))
    job_id = str(body.get("job_id") or "").strip()
    if not result_path:
        raise ValueError("result_path is required")
    if not data_type:
        raise ValueError("data_type is required")
    bridge_id = resolve_bridge_id(
        account_id=account_id,
        account_type=account_type,
        account_key=account_key,
        bridge_id=body.get("bridge_id"),
    )
    params = {
        "account": {"account_id": account_id, "account_type": account_type},
        "args": [result_path, data_type, start_time, end_time, user_param],
    }
    started = time.perf_counter()
    route = account_request(
        account_id,
        bridge_id,
        body.get("channel"),
        "xttrader.export_data",
        params,
        default_channel="trade",
        timeout=float(body.get("timeout") or 120.0),
        mark_offline_on_timeout=False,
        account_type=account_type,
        account_key=account_key,
    )
    return {
        "job_id": job_id,
        "bridge_id": route["bridge_id"],
        "account_id": account_id,
        "account_type": account_type,
        "account_key": account_key or account_key_for(account_id, account_type, route["bridge_id"]),
        "channel": route["channel"],
        "mode": route["mode"],
        "fallback": route["fallback"],
        "fallback_reason": route["fallback_reason"],
        "result_path": result_path,
        "data_type": data_type,
        "result": route["result"],
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
        "attempts": route.get("attempts") or [],
    }


def api_key_info(include_secret=True):
    return WEB_CONFIG.api_key_info(include_secret=include_secret)


def save_api_key(body):
    body = body or {}
    if str(body.get("api_key") or "").strip().startswith("cfqm_"):
        raise ValueError("受限 MCP Key 不能设为管理员 Key，请使用独立的管理员密钥")
    if (not body.get("generate") and not str(body.get("api_key") or "").strip()
            and ACCESS_KEYS.has_keys() and not WEB_CONFIG.web_auth_enabled()):
        raise ValueError("存在受限 Key 时，请先启用网页登录，再移除管理员 Key")
    if parse_bool(body.get("generate")):
        return WEB_CONFIG.generate_api_key()
    return WEB_CONFIG.set_api_key(body.get("api_key"))


def server_access_info(include_auth_details=True):
    return WEB_CONFIG.server_access_info(
        bound_host=WEB_BOUND_HOST,
        bound_port=WEB_BOUND_PORT,
        include_auth_details=include_auth_details,
    )


def transport_info():
    mode = default_runtime_client_mode()
    return {
        "transport": WEB_CONFIG.transport_info(),
        "client": {
            "mode": mode,
            "request_channel": CHANNELS["normal"],
        },
    }


def save_transport(body):
    body = body or {}
    mode = body.get("mode") or body.get("transport") or body.get("transport_mode")
    bridge_id = body.get("bridge_id") or DEFAULT_BRIDGE_ID
    mode = normalize_transport_mode(mode)
    tcp = tcp_readiness("运行模式切换预启动")
    if mode == "socket":
        readiness = _advanced_mode_readiness(bridge_id)
        if not readiness["ready"]:
            missing = "、".join(readiness["missing"]) or "普通通道、交易通道"
            raise RuntimeError("高级模式需要%s都在线后才能启用，当前缺少：%s" % ("普通通道和交易通道", missing))
    info = WEB_CONFIG.set_transport_mode(mode)
    # 高级模式也保留 PipeHub，账号级 TCP 失败时需要无感回退到 ctypes。
    hub = start_pipe_hub()
    CLIENTS.close(mode)
    CLIENTS.start(mode)
    STATUS_MONITOR.wake()
    CALLBACKS.refresh_channels(callback_channels())
    return {
        "transport": info,
        "client": transport_info()["client"],
        "readiness": _advanced_mode_readiness(bridge_id) if mode == "socket" else {"ready": True, "mode": mode},
        "pipe_hub": hub,
        "socket": tcp,
    }


def pipe_hub_info():
    return PIPE_HUB.status()


def start_pipe_hub():
    return PIPE_HUB.start()


def stop_pipe_hub():
    return PIPE_HUB.stop()


def save_server_access(body):
    body = body or {}
    allow_remote = parse_bool(body.get("allow_remote")) if "allow_remote" in body else None
    web_auth_enabled = parse_bool(body.get("web_auth_enabled")) if "web_auth_enabled" in body else None
    web_auth_password = body.get("web_auth_password") if "web_auth_password" in body else None
    return WEB_CONFIG.set_server_access_settings(
        allow_remote=allow_remote,
        api_base_url=body.get("api_base_url") if "api_base_url" in body else None,
        web_port=body.get("web_port") if "web_port" in body else body.get("port"),
        allowed_domains=(
            body.get("allowed_domains")
            if "allowed_domains" in body
            else body.get("domain_whitelist") if "domain_whitelist" in body else None
        ),
        web_auth_enabled=web_auth_enabled,
        web_auth_username=body.get("web_auth_username") if "web_auth_username" in body else body.get("username"),
        web_auth_password=web_auth_password,
    )


def web_auth_status(token=None):
    enabled = WEB_CONFIG.web_auth_enabled()
    token_info = web_auth_token_info(token)
    authenticated = bool(token_info)
    return {
        "enabled": enabled,
        "authenticated": authenticated,
        "username": token_info.get("username") if token_info else "",
        "created_at": token_info.get("created_at") if token_info else 0,
        "expires_at": token_info.get("expires_at") if token_info else 0,
        "persistent": bool(token_info.get("persistent")) if token_info else False,
    }


def web_auth_login(body):
    body = body or {}
    if not WEB_CONFIG.web_auth_enabled():
        return web_auth_status()
    username = str(body.get("username") or body.get("web_auth_username") or "").strip()
    password = str(body.get("password") or body.get("web_auth_password") or "")
    if not WEB_CONFIG.verify_web_auth(username, password):
        raise PermissionError("invalid username or password")
    remember = True
    token = issue_web_auth_token(username, remember=remember)
    result = web_auth_status(token)
    result["token"] = token
    result["remember"] = remember
    return result


def web_auth_logout(token):
    revoke_web_auth_token(token)
    return web_auth_status()


def management_qmt_start_policy():
    value = os.environ.get("CFQUANT_QMT_AUTO_START", "saved").lower()
    if value in ("0", "false"):
        return False
    if value in ("1", "true"):
        return True
    return None


def remote_management_info(include_secret=False):
    return remote_agent_module.local_info(WEB_CONFIG.path)


def start_remote_management_agent():
    return remote_agent_module.ensure_agent(WEB_CONFIG.path)


def save_remote_management_config(body):
    from cfquant.remote_adapter import configure
    return configure(sys.modules[__name__], body)


def management_status():
    return {
        "api_version": 1,
        "role": "center_services",
        "center_pid": int(os.environ.get("CFQUANT_CENTER_PARENT_PID") or 0),
        "web_display_enabled": os.environ.get("CFQUANT_WEB_ENABLED", "1") != "0",
        "ready": MANAGEMENT_READY and (CENTER_SERVICES is None or CENTER_SERVICES.ready()),
        "boot_id": MANAGEMENT_BOOT_ID,
        "pid": os.getpid(),
        "state_dir": STATE_DIR,
        "project_dir": BASE_DIR,
        "running_from_source": bool(_RUNNING_FROM_SOURCE),
        "core_version": current_core_version(),
        "web_version": WEB_VERSION,
        "auto_start_qmt": management_qmt_start_policy(),
        "remote_management": remote_management_info(include_secret=False),
        "qmt_login_dependencies": check_login_dependencies(),
        "setup": WEB_CONFIG.setup_info(),
        "account_configs": WEB_CONFIG.account_configs(),
        "socket_host": TCP_HOST,
        "socket_port": TCP_PORT,
        **management_version_state(),
    }


def management_version_state():
    from cfquant.center_services import center_version_status
    installed = current_core_version()
    version_text = _read_text_file(CORE_VERSION_PATH)
    web_match = re.search(r"(?m)^WEB_VERSION\s*=\s*['\"]([^'\"]+)['\"]", version_text)
    unified_web = re.search(r"(?m)^WEB_VERSION\s*=\s*__version__\s*(?:#.*)?$", version_text)
    installed_web = installed if unified_web else (web_match.group(1) if web_match else WEB_VERSION)
    receipt = PROJECT_UPDATER._read_install_meta()
    pending = float(receipt.get("updated_at") or 0) > MANAGEMENT_STARTED_AT
    center = center_version_status(installed, receipt.get("updated_at"))
    return {"running_core_version": CORE_VERSION, "installed_core_version": installed,
            "installed_web_version": installed_web,
            **center,
            "restart_required": bool(pending or installed != CORE_VERSION or installed_web != WEB_VERSION
                                     or center.get("center_restart_required"))}


def public_service_health():
    versions = management_version_state()
    ready = CENTER_SERVICES is None or (MANAGEMENT_READY and CENTER_SERVICES.ready())
    restart = versions["restart_required"]
    # Health probes must stay cheap even when A was launched through main.py.
    # General hub status may enumerate Windows processes; the parent's own
    # status snapshot already carries the actual listener and process identity.
    parent_pid = int(os.environ.get("CFQUANT_CENTER_PARENT_PID") or 0)
    state = PIPE_HUB._read_status_file()
    if not parent_pid or state.get('pid') != parent_pid or state.get('running') is not True:
        state = {}
    center = state.get('center') or {}
    tcp = center.get('tcp') or {}
    return {"status": "restart_required" if restart else ("ok" if ready else "starting"),
            "tcp_listener": {key: tcp.get(key) for key in ('bind_host', 'port', 'connected')},
            "ready": bool(ready and not restart), "boot_id": MANAGEMENT_BOOT_ID,
            "center_pid": parent_pid,
            "running_core_version": versions["running_core_version"],
            "installed_core_version": versions["installed_core_version"],
            "running_center_version": versions.get("running_center_version"),
            "restart_required": restart, "desktop_local_auth": 1}


def reload_verification_info(reason):
    full_restart = reason in ("management", "tcp-listener", "project-update", "project-rollback", "project-update-upload", "ensure-latest")
    return {"restart_scope": "center" if full_restart else "listener",
            "previous_boot_id": MANAGEMENT_BOOT_ID,
            "previous_center_pid": int(os.environ.get("CFQUANT_CENTER_PARENT_PID") or 0),
            "expected_core_version": current_core_version() if full_restart else None}


def web_reload_info(reason="settings"):
    access = server_access_info()
    previous_host = WEB_BOUND_HOST or access.get("bound_host") or ""
    previous_port = WEB_BOUND_PORT or access.get("bound_port") or 0
    host = access.get("configured_host") or previous_host or ""
    port = access.get("configured_port") or access.get("web_port") or previous_port or 0
    return {
        "restarting": True,
        "reason": reason,
        "requested_at": time.time(),
        "next_url": access.get("next_url") or access.get("configured_local_url") or "",
        "host": host,
        "port": port,
        "previous_host": previous_host,
        "previous_port": previous_port,
        "server_access": access,
        **reload_verification_info(reason),
    }


def schedule_web_reload(server, reload_info):
    global WEB_RESTART_REQUEST
    if server is None:
        raise RuntimeError("web server instance is not available")
    request = dict(reload_info or {})
    request.setdefault("host", WEB_BOUND_HOST)
    request.setdefault("port", WEB_BOUND_PORT)
    with WEB_RESTART_LOCK:
        WEB_RESTART_REQUEST = request

    def shutdown_later():
        time.sleep(0.7)
        try:
            server.shutdown()
        except Exception as e:
            safe_print("cfquant web reload shutdown failed: %s" % e)

    thread = threading.Thread(target=shutdown_later)
    thread.daemon = True
    thread.start()


def log_cleanup_info():
    return LOG_CLEANUP.status()


def save_log_cleanup_settings(body):
    body = body or {}
    WEB_CONFIG.set_log_cleanup_settings(
        cleanup_qmt_userdata_logs=parse_bool(body["qmt_userdata_log_cleanup_enabled"]) if "qmt_userdata_log_cleanup_enabled" in body else None,
        retention_days=body.get("retention_days"),
    )
    LOG_CLEANUP.wake()
    return LOG_CLEANUP.status()


def run_log_cleanup(body):
    body = body or {}
    if "qmt_userdata_log_cleanup_enabled" in body:
        WEB_CONFIG.set_log_cleanup_settings(
            cleanup_qmt_userdata_logs=parse_bool(body.get("qmt_userdata_log_cleanup_enabled")),
        )
    return LOG_CLEANUP.run_once(reason="manual")


def qmt_log_language_info():
    return WEB_CONFIG.qmt_log_language_info()


def save_qmt_log_language(body):
    body = body or {}
    enabled = body.get("enabled") if "enabled" in body else body.get("show")
    info = WEB_CONFIG.set_qmt_log_language(body.get("language") or body.get("lang"), enabled=enabled)
    bridge_id = body.get("bridge_id")
    targets = [normalize_bridge_id(bridge_id)] if bridge_id else list(current_bridges().keys())
    results = []
    for target_bridge_id in targets:
        target_enabled = info["enabled"]
        for row in WEB_CONFIG.account_configs().values():
            routes = (row.get("market_bridges") or {}).values()
            row_bridges = {row.get("bridge_id")} | {route.get("bridge_id") for route in routes}
            if account_config_is_enabled(row) and target_bridge_id in row_bridges:
                target_enabled = qmt_runtime_identity(row, info["enabled"])["qmt_log_enabled"]
                break
        for channel in ("normal", "trade"):
            try:
                language_result = CLIENTS.request(
                    target_bridge_id,
                    channel,
                    "cfquant.set_log_language",
                    {"language": info["language"]},
                    timeout=3.0,
                    ignore_cooldown=True,
                )
                enabled_result = CLIENTS.request(
                    target_bridge_id,
                    channel,
                    "cfquant.set_log_enabled",
                    {"enabled": target_enabled},
                    timeout=3.0,
                    ignore_cooldown=True,
                )
                results.append({
                    "bridge_id": target_bridge_id,
                    "channel": channel,
                    "ok": True,
                    "result": {
                        "language": language_result,
                        "enabled": enabled_result,
                    },
                })
            except Exception as e:
                results.append({
                    "bridge_id": target_bridge_id,
                    "channel": channel,
                    "ok": False,
                    "error": str(e),
                })
    info["dispatch_results"] = results
    try:
        info["identity_results"] = sync_qmt_bridge_identities()
    except Exception as e:
        info["identity_error"] = str(e)
    return info


def bridge_update_status(bridge_id=None, repo_url=None, ref=None):
    return UPDATER.status(bridge_id or DEFAULT_BRIDGE_ID, repo_url=repo_url, ref=ref)


def tcp_server_reachable(timeout=0.35):
    try:
        sock = socket.create_connection((TCP_HOST, int(TCP_PORT)), timeout=float(timeout))
        sock.close()
        return True
    except Exception:
        return False


def read_tcp_runtime_report(bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    if not tcp_server_reachable():
        return None
    tx = None
    latest = None
    try:
        tx = SocketTransport(TCP_HOST, TCP_PORT, get_cfquant_config()["token"], show=False)
        tx.start_tx(mode="probe")
        base_key = "cfquant.qmt.runtime.%s" % bridge_id
        for key in ("%s.normal" % base_key, "%s.trade" % base_key, base_key):
            value = tx.get(key)
            if isinstance(value, str):
                try:
                    data = json.loads(value)
                except Exception:
                    data = {}
            elif isinstance(value, dict):
                data = value
            else:
                data = {}
            if not isinstance(data, dict) or not data.get("core_version"):
                continue
            report = RUNTIME_VERSIONS.update_from_event({
                "type": "event",
                "event": "cfquant.runtime",
                "bridge_id": bridge_id,
                "data": data,
                "meta": {"bridge_id": bridge_id, "source": "tcp_registry"},
            })
            latest = report or latest
        return latest
    except Exception:
        return None
    finally:
        if tx is not None:
            try:
                tx.close()
            except Exception:
                pass


def read_qmt_runtime_marker_reports(bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    latest = None
    try:
        for data in read_qmt_runtime_marker_files([QMT_RUNTIME_MARKER_DIR], max_files=256):
            item_bridge_id = normalize_bridge_id(data.get("bridge_id") or DEFAULT_BRIDGE_ID)
            if item_bridge_id != bridge_id:
                continue
            report = RUNTIME_VERSIONS.update_from_event({
                "type": "event",
                "event": "cfquant.runtime",
                "bridge_id": item_bridge_id,
                "data": data,
                "meta": {"bridge_id": item_bridge_id, "source": "qmt_runtime_marker"},
            })
            if not report:
                continue
            if latest is None or float(report.get("reported_at") or 0) > float(latest.get("reported_at") or 0):
                latest = report
    except Exception as e:
        safe_print("qmt runtime marker read failed: %s" % e)
    return latest


def runtime_probe_modes(bridge_id=None):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    modes = []
    for config in enabled_account_configs().values():
        if normalize_bridge_id(config.get("bridge_id") or DEFAULT_BRIDGE_ID) != bridge_id:
            continue
        if not config.get("enabled", True):
            continue
        try:
            mode = normalize_transport_mode(config.get("mode") or default_runtime_client_mode())
        except Exception:
            continue
        if mode not in modes:
            modes.append(mode)
    if bridge_has_tcp_account(bridge_id) and "socket" not in modes:
        modes.append("socket")
    if not modes:
        modes.append(default_runtime_client_mode())
    if not any(is_ctypes_transport_mode(item) for item in modes):
        modes.append("ctypes")
    return modes


def refresh_runtime_version_report(bridge_id=None, timeout=1.6):
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    errors = []
    read_qmt_runtime_marker_reports(bridge_id)
    read_tcp_runtime_report(bridge_id)
    for mode in runtime_probe_modes(bridge_id):
        if is_ctypes_transport_mode(mode):
            try:
                if not PIPE_HUB.status().get("running"):
                    errors.append("ctypes: PipeHub 未运行")
                    continue
            except Exception as e:
                errors.append("ctypes: %s" % e)
                continue
        for channel_key in ("normal", "trade"):
            try:
                status = CLIENTS.request(
                    bridge_id,
                    channel_key,
                    "cfquant.status",
                    {},
                    timeout=timeout,
                    mark_offline_on_timeout=False,
                    ignore_cooldown=True,
                    mode=mode,
                )
                report = RUNTIME_VERSIONS.update_from_status(
                    bridge_id,
                    channel_key,
                    status,
                    mode=mode,
                    source="cfquant.status.refresh",
                )
                if not report:
                    errors.append("%s/%s: QMT 已响应但未包含运行时版本字段" % (mode, channel_key))
            except Exception as e:
                errors.append("%s/%s: %s" % (mode, channel_key, e))
    report = RUNTIME_VERSIONS.latest(bridge_id)
    report["probe_attempted"] = True
    report["probe_errors"] = errors[-6:]
    if not report.get("reported") and any("未包含运行时版本字段" in item for item in errors):
        report["message"] = "QMT 已响应，但当前运行入口未上报版本；请重启已更新的 QMT 桥接脚本后再查看"
    return report


_PROJECT_VERSION_CACHE = {}
_PROJECT_VERSION_LOCK = threading.RLock()


def _read_text_file(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception:
        return ""


def _extract_latest_changelog(changelog_text):
    result = {
        "version": "",
        "body": "",
        "items": [],
    }
    if not changelog_text:
        return result
    match = re.search(r"(?m)^##\s+版本日志\s*$", changelog_text)
    if not match:
        return result
    section = changelog_text[match.end():]
    next_section = re.search(r"(?m)^##\s+", section)
    if next_section:
        section = section[:next_section.start()]
    heading = re.search(r"(?m)^###\s+(.+?)\s*$", section)
    if not heading:
        return result
    body = section[heading.end():]
    next_heading = re.search(r"(?m)^###\s+", body)
    if next_heading:
        body = body[:next_heading.start()]
    items = []
    for line in body.splitlines():
        text = line.strip()
        if not text:
            continue
        if text.startswith("- "):
            text = text[2:].strip()
        items.append(text)
    heading_text = heading.group(1).strip()
    version_match = re.search(r"\b(?:core|web)_\d{8}(?:[_-]\d+)?\b", heading_text)
    result["version"] = version_match.group(0) if version_match else heading_text
    result["body"] = body.strip()
    result["items"] = items[:12]
    return result


def _parse_github_repo_name(repo_url):
    value = str(repo_url or "").strip()
    value = re.sub(r"\.git$", "", value)
    patterns = [
        r"github\.com[:/]+([^/\s]+)/([^/\s#?]+)",
        r"^([^/\s]+)/([^/\s#?]+)$",
    ]
    for pattern in patterns:
        match = re.search(pattern, value)
        if match:
            return match.group(1), match.group(2)
    raise ValueError("无法识别 GitHub 仓库地址: %s" % repo_url)


def _github_raw_file_url(repo_url, ref, path):
    owner, repo = _parse_github_repo_name(repo_url)
    owner_q = urllib.parse.quote(owner, safe="")
    repo_q = urllib.parse.quote(repo, safe="")
    ref_q = urllib.parse.quote(str(ref or "main").strip() or "main", safe="/")
    path_q = "/".join(urllib.parse.quote(part, safe="") for part in str(path or "").replace("\\", "/").split("/") if part)
    return "https://raw.githubusercontent.com/%s/%s/%s/%s" % (owner_q, repo_q, ref_q, path_q)


def _github_raw_readme_url(repo_url, ref):
    return _github_raw_file_url(repo_url, ref, "README.md")


def _github_raw_changelog_url(repo_url, ref):
    return _github_raw_file_url(repo_url, ref, "docs/版本日志.md")


def _version_sort_key(version):
    match = re.search(r"(\d{8})(?:[_-](\d+))?", str(version or ""))
    if not match:
        return None
    return int(match.group(1)), int(match.group(2) or 0)


def _compare_project_versions(current_version, remote_version):
    current = str(current_version or "").strip()
    remote = str(remote_version or "").strip()
    if not remote:
        return "unknown"
    if current == remote:
        return "same"
    current_key = _version_sort_key(current)
    remote_key = _version_sort_key(remote)
    if current_key and remote_key:
        if remote_key > current_key:
            return "newer"
        if remote_key < current_key:
            return "older"
    semantic = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?$")
    current_match = semantic.match(current)
    remote_match = semantic.match(remote)
    if current_match and remote_match:
        current_key = tuple(int(item) for item in current_match.groups())
        remote_key = tuple(int(item) for item in remote_match.groups())
        if remote_key > current_key:
            return "newer"
        if remote_key < current_key:
            return "older"
        return "same"
    return "different"


def _local_project_version_info():
    changelog_path = os.path.join(BASE_DIR, "docs", "版本日志.md")
    changelog_text = _read_text_file(changelog_path)
    if not changelog_text:
        changelog_path = os.path.join(BASE_DIR, "README.md")
        changelog_text = _read_text_file(changelog_path)
    changelog = _extract_latest_changelog(changelog_text)
    core_info = current_core_version_info()
    version = core_info["version"]
    return {
        "version": version,
        "changelog_version": changelog.get("version") or "",
        "source": core_info["source"],
        "version_path": core_info["path"],
        "file_version": core_info["file_version"],
        "imported_version": core_info["imported_version"],
        "import_stale": core_info["import_stale"],
        "checked_at": core_info["checked_at"],
        "checked_at_text": core_info["checked_at_text"],
        "git_commit": core_info.get("git_commit", ""),
        "short_commit": core_info.get("short_commit", ""),
        "build_version": core_info.get("build_version", version),
        "changelog_path": changelog_path,
        "matches_changelog": (changelog.get("version") or "") == version if changelog.get("version") else None,
        "changelog": changelog,
    }


def project_system_info(version_info=None):
    version_info = version_info if isinstance(version_info, dict) else {}
    local = version_info.get("local") if isinstance(version_info.get("local"), dict) else {}
    changelog = local.get("changelog") if isinstance(local.get("changelog"), dict) else {}
    core_version = (
        version_info.get("core_version")
        or version_info.get("current_version")
        or local.get("version")
        or current_core_version()
    )
    web_version = version_info.get("web_version") or WEB_VERSION
    frontend_version = version_info.get("frontend_version") or WEB_VERSION
    changelog_version = changelog.get("version") or local.get("changelog_version") or ""
    version_updated_at = latest_version_date_text(core_version, web_version, changelog_version)
    python_sdk = installed_python_sdk_info(fallback_date=version_updated_at)
    start_script = project_script_path("start_cfquant.bat")
    restart_script = project_script_path("restart_cfquant.bat")
    stop_script = project_script_path("stop_cfquant.bat")
    project_dir = os.path.dirname(start_script) if os.path.isfile(start_script) else BASE_DIR
    checked_at = time.time()
    identity = build_identity(core_version, _SOURCE_ROOT)
    return {
        "project_dir": os.path.abspath(project_dir),
        "base_dir": BASE_DIR,
        "source_root": _SOURCE_ROOT,
        "package_dir": _PACKAGE_DIR,
        "static_dir": STATIC_DIR,
        "state_dir": STATE_DIR,
        "runtime_dir": RUNTIME_DIR,
        "log_dir": LOG_DIR,
        "log_directories": dict(LOG_COMPONENT_DIRS),
        "start_script": start_script,
        "start_script_exists": os.path.isfile(start_script),
        "restart_script": restart_script,
        "restart_script_exists": os.path.isfile(restart_script),
        "stop_script": stop_script,
        "stop_script_exists": os.path.isfile(stop_script),
        "python_executable": sys.executable,
        "python_sdk_version": python_sdk["version"],
        "python_sdk_version_source": python_sdk["source"],
        "python_sdk_version_error": python_sdk["error"],
        "python_sdk_release_date": python_sdk["release_date"],
        "python_sdk_release_date_source": python_sdk["release_date_source"],
        "running_from_source": bool(_RUNNING_FROM_SOURCE),
        "source_mode": "source" if _RUNNING_FROM_SOURCE else "installed",
        "core_version": core_version,
        "web_version": web_version,
        "frontend_version": frontend_version,
        "git_commit": local.get("git_commit", ""),
        "short_commit": local.get("short_commit", ""),
        "build_version": local.get("build_version", core_version),
        "changelog_version": changelog_version,
        "version_updated_at": version_updated_at,
        "core_version_date": version_date_text(core_version),
        "web_version_date": version_date_text(web_version),
        "changelog_path": local.get("changelog_path") or "",
        "checked_at": checked_at,
        "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(checked_at)),
        **identity,
    }


def _remote_project_version_info(repo_url=None, ref=None, force=False):
    repo_url = str(repo_url or DEFAULT_UPDATE_REPO_URL).strip()
    ref = str(ref or DEFAULT_UPDATE_REF).strip() or "main"
    site_url = normalize_official_site_url()
    cache_key = "%s#%s#%s" % (site_url, repo_url, ref)
    now = time.time()
    if not force:
        with _PROJECT_VERSION_LOCK:
            cached = _PROJECT_VERSION_CACHE.get(cache_key)
            cache_seconds = min(UPDATE_REMOTE_CACHE_SECONDS, 15) if cached and cached.get("error") else UPDATE_REMOTE_CACHE_SECONDS
            if cached and now - float(cached.get("checked_at") or 0) < cache_seconds:
                result = dict(cached)
                result["cached"] = True
                return result
    result = {
        "repo_url": repo_url,
        "official_site_url": DEFAULT_OFFICIAL_SITE_URL,
        "ref": ref,
        "site_url": site_url,
        "changelog_url": "",
        "version": "",
        "core_version": "",
        "web_version": "",
        "checked_at": now,
        "checked_at_text": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
        "cached": False,
        "error": "",
        "source": "",
        "download_url": "",
        "sha256": "",
        "fallback_error": "",
        "changelog": {
            "version": "",
            "body": "",
            "items": [],
        },
    }
    try:
        release = official_release_info(site_url)
        changelog = release.get("changelog") if isinstance(release.get("changelog"), dict) else {}
        core_version = str(release.get("core_version") or release.get("version") or "")
        web_version = str(release.get("web_version") or "")
        # A historical date-based Web label must not create a false update
        # after migrating the local console to the core release number.
        if WEB_VERSION == CORE_VERSION and re.fullmatch(r"\d+\.\d+\.\d+", core_version):
            if not web_version or web_version.startswith("web_"):
                web_version = core_version
        result.update({
            "version": core_version,
            "core_version": core_version,
            "web_version": web_version,
            "source": "cfquant.org",
            "download_url": str(release.get("download_url") or ""),
            "sha256": str(release.get("sha256") or ""),
            "changelog": {
                "version": changelog.get("version") or release.get("version") or "",
                "body": changelog.get("body") or release.get("notes") or "",
                "items": changelog.get("items") if isinstance(changelog.get("items"), list) else [],
            },
        })
        if not result["version"]:
            result["error"] = "官网未返回版本号"
    except Exception as e:
        result["fallback_error"] = str(e) or repr(e)
    if result.get("error") or not result.get("version"):
        if not repo_url:
            result["error"] = "官网不可用且未配置 GitHub 仓库: %s" % (result.get("fallback_error") or "")
            return result
        errors = []
        for path, url_factory in (
            ("docs/版本日志.md", _github_raw_changelog_url),
            ("README.md", _github_raw_readme_url),
        ):
            try:
                url = url_factory(repo_url, ref)
                request = urllib.request.Request(
                    url,
                    headers={"User-Agent": "cfquant-web/%s" % current_core_version()},
                )
                with urllib.request.urlopen(request, timeout=UPDATE_REMOTE_TIMEOUT_SECONDS) as response:
                    raw = response.read(512 * 1024)
                text = raw.decode("utf-8", errors="replace")
                changelog = _extract_latest_changelog(text)
                if not changelog.get("version"):
                    errors.append("%s 未解析到版本日志" % path)
                    continue
                result["changelog_url"] = url
                result["changelog"] = changelog
                result["version"] = changelog.get("version") or ""
                result["source"] = "github"
                break
            except Exception as e:
                errors.append("%s: %s" % (path, str(e) or repr(e)))
        if not result["version"]:
            result["error"] = "远端未解析到版本日志：%s" % "; ".join(errors)
    with _PROJECT_VERSION_LOCK:
        _PROJECT_VERSION_CACHE[cache_key] = dict(result)
    return result


def project_version_info(
    include_remote=False,
    force=False,
    repo_url=None,
    ref=None,
    bridge_id=None,
    force_remote=False,
    probe_qmt=None,
):
    repo_url = str(repo_url or DEFAULT_UPDATE_REPO_URL).strip()
    ref = str(ref or DEFAULT_UPDATE_REF).strip() or "main"
    bridge_id = normalize_bridge_id(bridge_id or DEFAULT_BRIDGE_ID)
    local = _local_project_version_info()
    core_version = local.get("version") or current_core_version()
    # Remote project checks and QMT runtime probes have very different latency
    # characteristics. Keep the historical ``force`` behaviour for callers
    # that do not pass ``probe_qmt``, while allowing the web UI to refresh the
    # project version without waiting for every QMT channel.
    if probe_qmt is None:
        probe_qmt = force
    if probe_qmt:
        qmt_runtime = refresh_runtime_version_report(bridge_id, timeout=1.2)
    else:
        read_qmt_runtime_marker_reports(bridge_id)
        qmt_runtime = RUNTIME_VERSIONS.latest(bridge_id)
    qmt_runtime_version = qmt_runtime.get("version") if qmt_runtime.get("reported") else ""
    latest_qmt_core_version = qmt_runtime.get("version") if qmt_runtime.get("has_report") else ""
    data = {
        "current_version": core_version,
        "core_version": core_version,
        "imported_core_version": CORE_VERSION,
        "core_version_source": local.get("source") or "",
        "core_version_path": local.get("version_path") or "",
        "core_version_import_stale": bool(local.get("import_stale")),
        "web_version": WEB_VERSION,
        "frontend_version": WEB_VERSION,
        "git_commit": local.get("git_commit", ""),
        "short_commit": local.get("short_commit", ""),
        "build_version": local.get("build_version", core_version),
        "qmt_runtime": qmt_runtime,
        "qmt_runtime_version": qmt_runtime_version,
        "qmt_runtime_reported": bool(qmt_runtime.get("reported")),
        "latest_qmt_core_version": latest_qmt_core_version,
        "qmt_builtin_version": latest_qmt_core_version,
        "qmt_saved_report": qmt_runtime if qmt_runtime.get("has_report") else {},
        "qmt_runtime_stale": bool(qmt_runtime.get("stale")),
        "bridge_id": bridge_id,
        "repo_url": repo_url,
        "ref": ref,
        "local": local,
        "remote": None,
        "comparison": "unchecked",
        "update_available": None,
        **management_version_state(),
    }
    if include_remote:
        remote = _remote_project_version_info(repo_url=repo_url, ref=ref, force=force or force_remote)
        core_comparison = _compare_project_versions(core_version, remote.get("core_version") or remote.get("version"))
        comparison = core_comparison
        web_comparison = _compare_project_versions(WEB_VERSION, remote.get("web_version")) if remote.get("web_version") else "unknown"
        if web_comparison in ("newer", "different") and comparison in ("same", "unknown"):
            comparison = web_comparison
        data["remote"] = remote
        data["core_comparison"] = core_comparison
        data["comparison"] = comparison
        data["web_comparison"] = web_comparison
        data["installed_web_comparison"] = _compare_project_versions(data["installed_web_version"], remote.get("web_version")) if remote.get("web_version") else "unknown"
        data["update_available"] = comparison in ("newer", "different") or web_comparison in ("newer", "different")
        qmt_runtime_comparison = _compare_project_versions(qmt_runtime_version, remote.get("core_version") or remote.get("version")) if qmt_runtime_version else "unknown"
        qmt_saved_comparison = _compare_project_versions(latest_qmt_core_version, remote.get("core_version") or remote.get("version")) if latest_qmt_core_version else "unknown"
        qmt_version_comparison = qmt_runtime_comparison if qmt_runtime_version else qmt_saved_comparison
        data["qmt_runtime_comparison"] = qmt_runtime_comparison
        data["qmt_saved_comparison"] = qmt_saved_comparison
        data["qmt_version_comparison"] = qmt_version_comparison
        data["qmt_update_available"] = qmt_version_comparison in ("newer", "different")
    return data


@qmt_update_maintenance()
def bridge_update_github(body):
    body = body or {}
    bridge_id = normalize_bridge_id(body.get("bridge_id") or DEFAULT_BRIDGE_ID)
    bridge = bridge_config(bridge_id)
    check = dict(body, qmt_dir=bridge.get("python_dir"), qmt_trade_dir=bridge.get("qmt_trade_dir"))
    qmt_process_preflight(body=check)
    repo_url = body.get("repo_url") or body.get("url") or DEFAULT_UPDATE_REPO_URL
    ref = body.get("ref") or body.get("branch") or body.get("tag") or DEFAULT_UPDATE_REF
    return UPDATER.update_from_github(
        bridge_id,
        repo_url,
        ref,
    )


@qmt_update_maintenance()
def bridge_update_official(body):
    body = body or {}
    bridge_id = normalize_bridge_id(body.get("bridge_id") or DEFAULT_BRIDGE_ID)
    bridge = bridge_config(bridge_id)
    check = dict(body, qmt_dir=bridge.get("python_dir"), qmt_trade_dir=bridge.get("qmt_trade_dir"))
    qmt_process_preflight(body=check)
    return UPDATER.update_from_official(
        bridge_id,
        site_url=body.get("site_url") or body.get("official_site_url") or DEFAULT_OFFICIAL_SITE_URL,
        fallback_repo_url=body.get("repo_url") or body.get("url") or DEFAULT_UPDATE_REPO_URL,
        fallback_ref=body.get("ref") or body.get("branch") or body.get("tag") or DEFAULT_UPDATE_REF,
    )


@qmt_update_maintenance()
def bridge_update_rollback(body):
    body = body or {}
    bridge_id = normalize_bridge_id(body.get("bridge_id") or DEFAULT_BRIDGE_ID)
    bridge = bridge_config(bridge_id)
    check = dict(body, qmt_dir=bridge.get("python_dir"), qmt_trade_dir=bridge.get("qmt_trade_dir"))
    qmt_process_preflight(body=check)
    return UPDATER.rollback(bridge_id, body.get("backup") or body.get("backup_name"))


def project_update_status(repo_url=None, ref=None, include_remote=True, force=False):
    return PROJECT_UPDATER.status(repo_url=repo_url, ref=ref, include_remote=include_remote, force=force)


@qmt_update_maintenance()
def project_update_github(body):
    body = body or {}
    qmt_update_preflight(body=dict(body, auto_close_qmt=True), rows=WEB_CONFIG.account_configs().values())
    repo_url = body.get("repo_url") or body.get("url") or DEFAULT_UPDATE_REPO_URL
    ref = body.get("ref") or body.get("branch") or body.get("tag") or DEFAULT_UPDATE_REF
    return PROJECT_UPDATER.update_from_github(repo_url, ref)


@qmt_update_maintenance()
def project_update_official(body):
    body = body or {}
    qmt_update_preflight(body=dict(body, auto_close_qmt=True), rows=WEB_CONFIG.account_configs().values())
    return PROJECT_UPDATER.update_from_official(
        site_url=body.get("site_url") or body.get("official_site_url") or DEFAULT_OFFICIAL_SITE_URL,
        fallback_repo_url=body.get("repo_url") or body.get("url") or DEFAULT_UPDATE_REPO_URL,
        fallback_ref=body.get("ref") or body.get("branch") or body.get("tag") or DEFAULT_UPDATE_REF,
    )


@qmt_update_maintenance()
def project_update_rollback(body):
    body = body or {}
    qmt_update_preflight(body=dict(body, auto_close_qmt=True), rows=WEB_CONFIG.account_configs().values())
    return PROJECT_UPDATER.rollback(body.get("backup") or body.get("backup_name"))


def quote_status():
    return QUOTES.status()


def subscribe_whole_quote(body):
    return QUOTES.subscribe_whole(body or {})


def unsubscribe_quote(body):
    return QUOTES.unsubscribe(body or {})


def parse_csv_list(value):
    if isinstance(value, str):
        return [item.strip() for item in value.replace("，", ",").split(",") if item.strip()]
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    return []


def channel_online(bridge_id, channel):
    try:
        snapshot = STATUS_MONITOR.latest(bridge_id=bridge_id)
        monitor = snapshot.get("monitor") if isinstance(snapshot, dict) else {}
        if monitor and not monitor.get("ready", False):
            return None
        info = snapshot.get(channel) if isinstance(snapshot, dict) else None
        if not isinstance(info, dict):
            return None
        return bool(info.get("online"))
    except Exception:
        return None


def with_market_timing(func):
    @wraps(func)
    def measured(body, action, *args, **kwargs):
        if action not in MARKET_TIMING_ACTIONS:
            return func(body, action, *args, **kwargs)
        attempts = []
        token = _market_timing_attempts.set(attempts)
        started = time.perf_counter()

        def snapshot():
            last = attempts[-1] if attempts else {}
            return {
                "request_id": last.get("request_id"),
                "qmt": last.get("qmt") or {"available": False, "reason": "no_rpc_timing"},
                "rpc": last.get("rpc") or {},
                "attempts": attempts,
                "web": {"route_ms": round((time.perf_counter() - started) * 1000, 3)},
            }

        try:
            result = func(body, action, *args, **kwargs)
            result["timing"] = snapshot()
            if result.get("mode") == "local":
                result["timing"]["qmt"] = {"available": False, "reason": "local_data_source"}
            return result
        except Exception as error:
            error.market_timing = snapshot()
            raise
        finally:
            _market_timing_attempts.reset(token)
    return measured


@with_market_timing
def data_channel_request(body, action, params, default_channel="normal", force_channel=None):
    body = body or {}
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or "STOCK")
    account_key = str(body.get("account_key") or "").strip()
    preferred_channel = force_channel or body.get("channel")
    timeout = request_timeout_value(body.get("timeout"), default=12.0)
    started = time.perf_counter()
    requested_default = force_channel or preferred_channel or default_channel
    if account_id:
        route = routed_xtdata_account_request(
            account_id,
            body.get("bridge_id"),
            preferred_channel,
            action,
            params,
            default_channel=requested_default,
            timeout=timeout,
            mark_offline_on_timeout=True,
            account_type=account_type,
            account_key=account_key,
        )
        provider_account_id = account_id
        provider_account_type = account_type
        provider_account_key = account_key or account_key_for(account_id, account_type, route["bridge_id"])
        provider_fallback = bool(route.get("fallback"))
        provider_attempts = route.get("attempts") or []
    else:
        route = data_provider_request(
            action,
            params,
            requested_channel=preferred_channel,
            default_channel=requested_default,
            timeout=timeout,
            bridge_id=body.get("bridge_id"),
        )
        provider_account_id = "" if route.get("mode") == "local" else route.get("data_provider") or configured_default_account_id()
        provider_account_type = "" if route.get("mode") == "local" else route.get("data_provider_account_type") or configured_default_account_type()
        provider_account_key = route.get("data_provider_account_key") or ""
        provider_fallback = bool(route.get("provider_fallback"))
        provider_attempts = route.get("provider_attempts") or []
    if route.get("mode") == "local":
        effective_preferred_channel = "local"
    else:
        effective_preferred_channel = (
            preferred_channel
            or force_channel
            or default_channel_for_action(
                action,
                mode=route.get("mode") or default_runtime_client_mode(),
                default=default_channel,
                params=params,
            )
        )
    return {
        "bridge_id": route["bridge_id"],
        "account_id": provider_account_id,
        "account_type": provider_account_type,
        "account_key": provider_account_key,
        "preferred_channel": effective_preferred_channel,
        "channel": route["channel"],
        "mode": route["mode"],
        "fallback": route["fallback"],
        "fallback_reason": route["fallback_reason"],
        "data_provider": not account_id,
        "provider_fallback": provider_fallback,
        "provider_attempts": provider_attempts,
        "action": action,
        "source": route.get("source", "qmt"),
        "result": route["result"],
        "attempts": route["attempts"],
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def financial_stock_list(body):
    stock_list = parse_csv_list(
        body.get("stock_list")
        or body.get("code_list")
        or body.get("stock_code")
    )
    if not stock_list:
        raise ValueError("stock_code or stock_list is required")
    return stock_list


def financial_field_list(body):
    fields = parse_csv_list(
        body.get("field_list")
        or body.get("fields")
        or body.get("financial_fields")
    )
    tables = financial_table_list(body)
    if len(tables) == 1:
        table = tables[0]
        fields = [
            field if "." in field or "。" in field else "%s.%s" % (table, field)
            for field in fields
        ]
    return fields


def financial_table_list(body):
    return parse_csv_list(
        body.get("table_list")
        or body.get("tables")
        or body.get("table")
        or body.get("financial_table")
    )


def default_financial_field(table):
    table = str(table or "").strip().upper()
    defaults = {
        "ASHAREBALANCESHEET": "fix_assets",
        "ASHAREINCOME": "net_profit_excl_min_int_inc",
        "ASHARECASHFLOW": "net_cash_flows_oper_act",
        "CAPITALSTRUCTURE": "capital",
        "PERSHAREINDEX": "eps",
    }
    return defaults.get(table, "fix_assets")


def financial_probe_field_list(body):
    fields = financial_field_list(body)
    if fields:
        return fields
    tables = financial_table_list(body) or ["ASHAREBALANCESHEET"]
    return ["%s.%s" % (tables[0], default_financial_field(tables[0]))]


def summarize_data_result(value):
    if value is None:
        return {"type": "None", "empty": True}
    type_name = value.__class__.__name__
    if type_name == "DataFrame":
        shape = list(getattr(value, "shape", []) or [])
        columns = [str(item) for item in list(getattr(value, "columns", []) or [])[:20]]
        return {
            "type": "DataFrame",
            "shape": shape,
            "columns": columns,
            "empty": bool(getattr(value, "empty", False)),
        }
    if type_name == "Series":
        size = int(getattr(value, "size", 0) or 0)
        return {"type": "Series", "count": size, "empty": size <= 0}
    if isinstance(value, dict):
        keys = [str(item) for item in list(value.keys())[:20]]
        return {
            "type": "dict",
            "count": len(value),
            "keys": keys,
            "empty": len(value) <= 0,
        }
    if isinstance(value, (list, tuple, set)):
        return {
            "type": type_name,
            "count": len(value),
            "empty": len(value) <= 0,
        }
    return {
        "type": type_name,
        "preview": str(value)[:200],
        "empty": False,
    }


def get_full_tick(body):
    body = body or {}
    return data_channel_request(body, "xtdata.get_full_tick", {
        "code_list": parse_csv_list(body.get("code_list") or body.get("stock_list")),
    })


def get_market_data(body, ex=False):
    body = body or {}
    params = {
        "field_list": parse_csv_list(body.get("field_list")),
        "stock_list": parse_csv_list(body.get("stock_list") or body.get("code_list")),
        "period": str(body.get("period") or "1d"),
        "start_time": str(body.get("start_time") or ""),
        "end_time": str(body.get("end_time") or ""),
        "count": int(body.get("count") if str(body.get("count") or "") else -1),
        "dividend_type": str(body.get("dividend_type") or "none"),
        "fill_data": parse_bool(body.get("fill_data") if body.get("fill_data") is not None else True),
    }
    return data_channel_request(body, "xtdata.get_market_data_ex" if ex else "xtdata.get_market_data", params)


def subscribe_single_quote(body):
    callback_event = "quote:" + new_id("web_single")
    QUOTES.start()
    with QUOTES._lock:
        QUOTES._pending_single[callback_event] = None
    try:
        result = _subscribe_single_quote(body, callback_event)
    finally:
        with QUOTES._lock:
            pending = QUOTES._pending_single.pop(callback_event)
    if pending:
        QUOTES._on_single_quote(pending)
    return result


def _subscribe_single_quote(body, callback_event):
    body = body or {}
    stock_code = str(body.get("stock_code") or "").strip()
    if not stock_code:
        raise ValueError("stock_code is required")
    account_id = str(body.get("account_id") or "").strip()
    account_type = normalize_account_type(body.get("account_type") or "STOCK")
    account_key = str(body.get("account_key") or "").strip()
    timeout = request_timeout_value(body.get("timeout"), default=12.0)
    started = time.perf_counter()
    params = {
        "callback_event": callback_event,
        "stock_code": stock_code,
        "period": str(body.get("period") or "1d"),
        "start_time": str(body.get("start_time") or ""),
        "end_time": str(body.get("end_time") or ""),
        "count": int(body.get("count") if str(body.get("count") or "") else 0),
        "dividend_type": str(body.get("dividend_type") or "none"),
    }
    if account_id:
        route = routed_xtdata_account_request(
            account_id,
            body.get("bridge_id"),
            body.get("channel"),
            "xtdata.subscribe_quote",
            params,
            default_channel="normal",
            timeout=timeout,
            mark_offline_on_timeout=True,
            ignore_cooldown=True,
            account_type=account_type,
            account_key=account_key,
        )
        provider_account_id = account_id
        provider_account_type = account_type
        provider_account_key = account_key or account_key_for(account_id, account_type, route["bridge_id"])
    else:
        route = data_provider_request(
            "xtdata.subscribe_quote",
            params,
            requested_channel=body.get("channel"),
            default_channel="normal",
            timeout=timeout,
            bridge_id=body.get("bridge_id"),
        )
        provider_account_id = route.get("data_provider") or configured_default_account_id()
        provider_account_type = route.get("data_provider_account_type") or configured_default_account_type()
        provider_account_key = route.get("data_provider_account_key") or ""
    result = route["result"]
    channel = route["channel"]
    bridge_id = route["bridge_id"]
    subscribe_id = str(result.get("subscribe_id") if isinstance(result, dict) else result)
    with QUOTES._lock:
        QUOTES._subscriptions[subscribe_id] = {
            "subscribe_id": subscribe_id,
            "bridge_id": bridge_id,
            "channel": channel,
            "mode": route["mode"],
            "account_id": provider_account_id,
            "account_type": provider_account_type,
            "account_key": provider_account_key,
            "kind": "quote",
            "callback_event": callback_event,
            "stock_code": stock_code,
            "period": str(body.get("period") or "1d"),
            "created_at": time.time(),
            "event_count": 0,
        }
    return {
        "subscribe_id": subscribe_id,
        "bridge_id": bridge_id,
        "channel": channel,
        "mode": route["mode"],
        "account_id": provider_account_id,
        "account_type": provider_account_type,
        "account_key": provider_account_key,
        "fallback": route["fallback"],
        "kind": "quote",
        "stock_code": stock_code,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def get_instrument_detail(body):
    body = body or {}
    stock_code = str(body.get("stock_code") or "").strip()
    if not stock_code:
        raise ValueError("stock_code is required")
    return data_channel_request(body, "xtdata.get_instrument_detail", {
        "stock_code": stock_code,
        "iscomplete": parse_bool(body.get("iscomplete")),
    })


def get_stock_list_in_sector(body):
    body = body or {}
    return data_channel_request(body, "xtdata.get_stock_list_in_sector", {
        "sector_name": str(body.get("sector_name") or ""),
    })


def get_divid_factors(body):
    body = body or {}
    stock_code = str(body.get("stock_code") or "").strip()
    if not stock_code:
        raise ValueError("stock_code is required")
    return data_channel_request(body, "xtdata.get_divid_factors", {
        "args": [stock_code],
        "stock_code": stock_code,
        "start_time": str(body.get("start_time") or ""),
        "end_time": str(body.get("end_time") or ""),
    })


def get_trading_dates(body):
    body = body or {}
    market = str(body.get("market") or "").strip()
    if not market:
        raise ValueError("market is required")
    return data_channel_request(body, "xtdata.get_trading_dates", {
        "market": market,
        "start_time": str(body.get("start_time") or ""),
        "end_time": str(body.get("end_time") or ""),
        "count": body.get("count", -1),
    })


def python_xtdata_request(body):
    """Execute a whitelisted cfquant.xtdata call from the web test bench."""
    body = body or {}
    method = str(body.get("python_method") or "").strip()
    allowed = {
        name for name in dir(__import__("cfquant.xtdata", fromlist=["xtdata"]))
        if name.startswith("get_") or name.startswith("is_") or name.startswith("subscribe_")
        or name.startswith("download_") or name.startswith("unsubscribe_")
    }
    if method not in allowed or method.startswith("get_client"):
        raise ValueError("unsupported cfquant.xtdata method")
    from cfquant import xtdata as sdk_xtdata
    from cfquant.channels import channels_for_bridge
    channel = str(body.get("channel") or "normal")
    bridge_id = body.get("bridge_id") or "default"
    configure_kwargs = {"bridge_id": bridge_id, "request_channel": channels_for_bridge(bridge_id).get(channel, channels_for_bridge(bridge_id)["normal"])}
    sdk_xtdata.configure(**configure_kwargs)
    func = getattr(sdk_xtdata, method)
    control = {"python_method", "channel", "bridge_id", "account_id", "account_type", "account_key", "timeout"}
    args = {key: value for key, value in body.items() if key not in control}
    if method == "get_divid_factors":
        args = {"stock_code": str(body.get("stock_code") or ""), "start_time": str(body.get("start_time") or ""), "end_time": str(body.get("end_time") or "")}
    elif method == "get_trading_dates":
        args = {"market": str(body.get("market") or ""), "start_time": str(body.get("start_time") or ""), "end_time": str(body.get("end_time") or ""), "count": trading_dates_count(body.get("count", -1))}
    return {"python_method": method, "result": func(**args)}


def download_job_id(body, prefix):
    value = str((body or {}).get("job_id") or (body or {}).get("download_job_id") or "").strip()
    return value or new_id(prefix)


def download_progress_path(job_id, bridge_id="", account_id=""):
    query = urllib.parse.urlencode({
        key: value
        for key, value in {
            "event_prefix": DOWNLOAD_EVENT_PREFIX,
            "job_id": job_id,
            "bridge_id": bridge_id,
            "account_id": account_id,
        }.items()
        if value
    })
    return "/ws/callbacks?%s" % query if query else "/ws/callbacks"


def with_download_response(route, job_id, download_type, fallback_note=""):
    route["job_id"] = job_id
    route["download_type"] = download_type
    route["callback_event"] = DOWNLOAD_CALLBACK_EVENT
    route["progress_event_prefix"] = DOWNLOAD_EVENT_PREFIX
    route["progress_ws_path"] = download_progress_path(
        job_id,
        bridge_id=route.get("bridge_id") or "",
    )
    route["progress_supported"] = True
    if fallback_note:
        route["progress_note"] = fallback_note
    return route


def emit_download_progress(job_id, download_type, stage, data=None, bridge_id="", account_id=""):
    meta = {
        "download": True,
        "download_kind": download_type,
        "stage": stage,
        "job_id": str(job_id or ""),
        "source": "web",
    }
    if bridge_id:
        meta["bridge_id"] = bridge_id
    event = {
        "type": "event",
        "event": DOWNLOAD_CALLBACK_EVENT,
        "bridge_id": bridge_id,
        "account_id": str(account_id or ""),
        "data": data if data is not None else {},
        "meta": meta,
    }
    CALLBACKS._append(event)
    return event


# QMT's Python package download is long-running, so it is exposed as a small
# job API.  The package itself is downloaded outside the live runtime and the
# activation thread stops/restarts only the selected QMT installation.
QMT_PYTHON_RUNTIME_JOBS = {}
QMT_PYTHON_RUNTIME_JOBS_LOCK = threading.RLock()


class _QmtPythonProgressNotifier:
    """A slow WebSocket subscriber must never block installation or HTTP state."""

    def __init__(self, job_id, account_id):
        self.job_id, self.account_id = job_id, account_id
        self.pending = queue.Queue(maxsize=1)
        self.closed = threading.Event()
        self.thread = threading.Thread(target=self._run, name="qmt-python-progress-%s" % job_id, daemon=True)
        self.thread.start()

    def notify(self, stage, data):
        # Only the latest snapshot matters. In particular, done/error replaces
        # any unsent extraction progress; HTTP always retains the full result.
        try:
            self.pending.put_nowait((stage, data))
        except queue.Full:
            try:
                self.pending.get_nowait()
            except queue.Empty:
                pass
            self.pending.put_nowait((stage, data))

    def close(self):
        self.closed.set()

    def _run(self):
        warned = False
        while not self.closed.is_set() or not self.pending.empty():
            try:
                stage, data = self.pending.get(timeout=0.1)
            except queue.Empty:
                continue
            try:
                emit_download_progress(self.job_id, "qmt_python", stage, data, account_id=self.account_id)
            except Exception as exc:
                if not warned:
                    safe_print("QMT Python job %s notification failed; HTTP polling remains available: %s" % (self.job_id, exc))
                    warned = True


def _qmt_python_runtime_row(body):
    body = body or {}
    qmt_dir = str(body.get("qmt_dir") or body.get("path") or "").strip()
    account_id = str(body.get("account_id") or "").strip()
    if not qmt_dir and account_id and WEB_CONFIG is not None:
        matches = [row for row in WEB_CONFIG.account_configs().values()
                   if str(row.get("account_id") or "") == account_id and row.get("qmt_dir")]
        if len(matches) == 1:
            qmt_dir = str(matches[0]["qmt_dir"])
    if not qmt_dir:
        raise ValueError("qmt_dir or an unambiguous account_id is required")
    runtime = str(body.get("runtime") or "py312").strip().lower()
    if runtime in ("36", "3.6", "python36"):
        runtime = "py36"
    elif runtime in ("312", "3.12", "python312"):
        runtime = "py312"
    if runtime not in ("py36", "py312"):
        raise ValueError("runtime must be py36 or py312")
    return QmtPythonRuntime(qmt_dir, account_id=account_id or None), runtime


def qmt_python_runtime_status(body):
    manager, runtime = _qmt_python_runtime_row(body)
    result = manager.inspect(runtime, refresh_remote=parse_bool((body or {}).get("refresh", True)))
    # Version capabilities also matter before an account has been entered.
    result["binding"] = manager.binding_status()
    return result


QMT_RUNTIME_BOOTSTRAP_LOGIN_TIMEOUT = 120.0


def _qmt_wait_for_runtime_bootstrap_login(row, paths, timeout=QMT_RUNTIME_BOOTSTRAP_LOGIN_TIMEOUT):
    """Wait until the first managed QMT launch has completed account login."""
    deadline = time.monotonic() + max(1.0, float(timeout or QMT_RUNTIME_BOOTSTRAP_LOGIN_TIMEOUT))
    started = time.monotonic()
    last_session = {}
    while time.monotonic() < deadline:
        last_session = _qmt_auto_login_saved_session(_qmt_terminal_login_target(row))
        if last_session.get("login_succeeded") or last_session.get("login_state") in (
                "logged_in", "already_logged_in"):
            return last_session
        if last_session.get("state") == "login_failed" and last_session.get("error"):
            raise RuntimeError("首次启动 QMT 后自动登录失败: %s" % last_session.get("error"))
        try:
            running = _qmt_auto_login_processes(paths["bin_dir"], strict=True)
        except Exception:
            running = None
        if running == [] and time.monotonic() - started > 3.0:
            raise RuntimeError("首次启动 QMT 后进程已退出，未完成登录")
        time.sleep(0.25)
    detail = last_session.get("message") or last_session.get("error") or "未收到登录完成状态"
    raise RuntimeError("首次启动 QMT 等待登录超时（%.0f 秒）: %s" % (float(timeout), detail))


def _qmt_python_runtime_bootstrap_restart(row, settings, manager, runtime, account_id,
                                          body=None, progress_callback=None):
    """Run the one-time first-login QMT cycle required by a fresh binding."""
    body = body if isinstance(body, dict) else {}
    settings = normalize_qmt_auto_login_settings(settings, existing=row.get("qmt_auto_login"))
    strategy_settings = normalize_strategy_settings(row.get("qmt_strategy"))
    account_key = _qmt_auto_login_session_key(row)

    def phase(name, message):
        safe_print("QMT Python bootstrap account=%s phase=%s: %s" % (account_key or account_id, name, message))
        if progress_callback:
            progress_callback({"phase": "qmt_bootstrap_%s" % name, "message": message})

    # Bindings without a managed cfquant strategy retain the regular restart.
    if not strategy_settings.get("enabled"):
        return qmt_auto_login_restart_for_account(
            row, settings, reason="python-runtime-switch")

    try:
        binding_before = manager.binding_status(account_id=account_id)
    except Exception:
        binding_before = {}
    needs_bootstrap = bool(parse_bool(body.get("allow_missing_account_config", False)))
    needs_bootstrap = needs_bootstrap or binding_before.get("state") == "account_config_missing"

    phase("start", "启动首次 QMT，等待账号配置和策略绑定键")
    first = qmt_auto_login_restart_for_account(
        row, settings, reason="python-runtime-bootstrap-first")
    if not first.get("configured") or first.get("error"):
        raise RuntimeError(first.get("error") or first.get("message") or "QMT 首次启动失败")
    needs_bootstrap = needs_bootstrap or bool(first.get("strategy_deploy_deferred"))
    if not needs_bootstrap:
        return first

    if not settings.get("auto_fill_credentials"):
        # Without credentials the user must complete QMT's own login window.
        first.update({
            "bootstrap_deferred": True,
            "bootstrap_message": "已启动首次 QMT；自动填写登录未启用，请完成登录后再重新启动以完成策略部署",
        })
        phase("deferred", first["bootstrap_message"])
        return first

    qmt_dir = normalize_optional_path(row.get("qmt_dir") or row.get("python_dir"))
    paths = _qmt_auto_login_paths(qmt_dir)
    phase("waiting_login", "等待首次 QMT 自动登录完成并生成账号配置")
    session = _qmt_wait_for_runtime_bootstrap_login(row, paths)

    phase("stop", "首次登录完成，正在关闭 QMT 以写入账号配置和策略")
    stop = _qmt_bootstrap_graceful_exit(
        dict(row, qmt_auto_login=settings), paths, session.get("pid") or first.get("pid"))
    try:
        switched = manager.switch_account(runtime, account_id=account_id)
    except Exception as error:
        raise RuntimeError("首次登录后应用 Python 执行器失败: %s" % error) from error

    phase("restart", "账号配置已生成，正在第二次启动 QMT 并部署策略")
    second = qmt_auto_login_restart_for_account(
        row, settings, reason="python-runtime-bootstrap-final")
    if not second.get("configured") or second.get("error"):
        raise RuntimeError(second.get("error") or second.get("message") or "QMT 第二次启动失败")
    if second.get("strategy_deploy_deferred"):
        try:
            _qmt_auto_login_stop_xtitclient(row, paths, session=_qmt_auto_login_saved_session(row))
        except Exception as stop_error:
            safe_print("QMT Python bootstrap account=%s cleanup failed: %s" % (account_key or account_id, stop_error))
        raise RuntimeError("首次登录后仍未找到模型账号 Key，已停止第二次 QMT 启动；请检查 QMT 账号配置")
    second.update({
        "bootstrap_completed": True,
        "bootstrap_first": {
            "pid": first.get("pid") or first.get("restart_pid") or 0,
            "login_state": session.get("login_state") or session.get("state") or "logged_in",
        },
        "bootstrap_stop": stop,
        "runtime_switch": switched,
    })
    phase("done", "首次启动、正常关闭和第二次启动均已完成")
    return second


def _qmt_python_job_snapshot(job_id):
    with QMT_PYTHON_RUNTIME_JOBS_LOCK:
        job = QMT_PYTHON_RUNTIME_JOBS.get(str(job_id))
        return dict(job) if job else None


def _qmt_python_runtime_binding_row(manager, account_id):
    """Scope a library restart to its terminal while preserving binding deployment roles."""
    if WEB_CONFIG is None or not account_id:
        return None
    for candidate in WEB_CONFIG.account_configs().values():
        if str(candidate.get("account_id") or "") != account_id:
            continue
        for target in _qmt_auto_login_targets(candidate):
            directory = target.get("qmt_dir")
            if not directory:
                continue
            if os.path.normcase(str(qmt_root(directory))) != os.path.normcase(str(manager.qmt_dir)):
                continue
            return target
    return None


def _run_qmt_python_runtime_job(job_id, body):
    account_id = str(body.get("account_id") or "")
    last_emit = [0.0]
    notifier = _QmtPythonProgressNotifier(job_id, account_id)
    notify = notifier.notify

    def progress(item):
        now = time.monotonic()
        with QMT_PYTHON_RUNTIME_JOBS_LOCK:
            job = QMT_PYTHON_RUNTIME_JOBS.get(str(job_id))
            if job is not None:
                job["progress"] = dict(item)
                job["updated_at"] = time.time()
        if item.get("phase") in ("download", "downloading") and now - last_emit[0] < 0.5:
            return
        last_emit[0] = now
        notify(item.get("phase", "progress"), item)

    with QMT_PYTHON_RUNTIME_JOBS_LOCK:
        job = QMT_PYTHON_RUNTIME_JOBS.get(str(job_id))
        if job is not None:
            job.update(state="running", updated_at=time.time())
    try:
        manager, runtime = _qmt_python_runtime_row(body)
        row = _qmt_python_runtime_binding_row(manager, account_id)

        def restart_qmt():
            # Existing bindings retain their managed login/recovery flow.
            if row is not None:
                result = _qmt_python_runtime_bootstrap_restart(
                    row, row.get("qmt_auto_login"), manager, runtime, account_id,
                    body=body, progress_callback=progress)
                if result.get("configured") and not result.get("error"):
                    return result
                raise RuntimeError(result.get("error") or result.get("message") or "QMT 自动启动失败")
            vm_settings = _qmt_vm_settings_for_qmt_dir(str(manager.bin_dir))
            if qmt_vm_settings_enabled(vm_settings):
                paths = dict(_qmt_auto_login_paths(str(manager.bin_dir)), qmt_vm=vm_settings)
                preflight_feature_process(paths["bin_dir"], vm_settings)
                _qmt_auto_login_stop_xtitclient(row or {}, paths)
                restart_result = dict(_qmt_auto_login_start_xtitclient(paths), started=True)
            else:
                restart_result = manager.restart_qmt()
            return restart_result

        missing_account = (parse_bool(body.get("allow_missing_account_config", False))
                           and manager.binding_status().get("state") == "account_config_missing")
        # A new, unsaved binding has no credentials/configuration to activate.
        # Finish its library installation without starting a fresh QMT login.
        manage_restart = bool(body.get("restart", True)) and (row is not None or not missing_account)
        result = manager.download_and_switch(
            runtime,
            restart=bool(body.get("restart", True)),
            account_id=account_id or None,
            progress_callback=progress,
            restart_callback=restart_qmt if manage_restart else None,
            reuse_installed=parse_bool(body.get("reuse_installed", False)),
            allow_missing_account_config=parse_bool(body.get("allow_missing_account_config", False)),
        )
        restarted = result.get("restarted") if isinstance(result, dict) else None
        if isinstance(restarted, dict) and restarted.get("bootstrap_completed"):
            # The initial validation necessarily reported a missing Config.xml;
            # the bootstrap callback has now created it, applied the selected
            # runtime, and completed the second managed launch.
            result["account_config_required"] = False
            result["account_config_bootstrapped"] = True
            if restarted.get("runtime_switch") is not None:
                result["switched"] = restarted.get("runtime_switch")
            result["message"] = "运行库已安装并完成 QMT 首次启动、正常退出及第二次启动"
        elif isinstance(restarted, dict) and restarted.get("bootstrap_deferred"):
            result["message"] = ((result.get("message") or "运行库已安装") + "；" +
                                  str(restarted.get("bootstrap_message") or "请完成首次 QMT 登录后重新启动"))
    except Exception as exc:
        with QMT_PYTHON_RUNTIME_JOBS_LOCK:
            job = QMT_PYTHON_RUNTIME_JOBS.get(str(job_id))
            if job is not None:
                job.update(state="error", error=str(exc), updated_at=time.time(),
                           progress=dict(job.get("progress") or {}, phase="error", error=str(exc)))
        safe_print("QMT Python job %s failed: %s" % (job_id, exc))
        notify("error", {"phase": "error", "error": str(exc)})
        notifier.close()
        return
    completed = {"phase": "done", "percent": 100, "result": result}
    with QMT_PYTHON_RUNTIME_JOBS_LOCK:
        job = QMT_PYTHON_RUNTIME_JOBS.get(str(job_id))
        if job is not None:
            job.update(state="done", result=result, progress=completed, updated_at=time.time())
    safe_print("QMT Python job %s completed; account_config_required=%s" %
               (job_id, bool(result.get("account_config_required"))))
    notify("done", completed)
    notifier.close()


def start_qmt_python_runtime_job(body):
    if not isinstance(body, dict):
        raise ValueError("request body must be an object")
    manager, runtime = _qmt_python_runtime_row(body)
    manager.validate_selection(
        runtime,
        allow_missing_account_config=parse_bool(body.get("allow_missing_account_config", False)),
    )
    job_id = str(body.get("job_id") or new_id("qmt_python"))
    with QMT_PYTHON_RUNTIME_JOBS_LOCK:
        if any(job.get("state") in ("queued", "running")
               and os.path.normcase(job.get("qmt_dir", "")) == os.path.normcase(str(manager.qmt_dir))
               for job in QMT_PYTHON_RUNTIME_JOBS.values()):
            raise ValueError("该 QMT 已有 Python 库任务正在执行，请等待完成")
        if job_id in QMT_PYTHON_RUNTIME_JOBS and QMT_PYTHON_RUNTIME_JOBS[job_id].get("state") in ("queued", "running"):
            raise ValueError("a QMT Python runtime job with this id is already running")
        QMT_PYTHON_RUNTIME_JOBS[job_id] = {
            "job_id": job_id, "state": "queued", "runtime": runtime,
            "qmt_dir": str(manager.qmt_dir), "account_id": manager.account_id or "",
            "restart": bool(body.get("restart", True)), "progress": {},
            "created_at": time.time(), "updated_at": time.time(),
        }
    threading.Thread(target=_run_qmt_python_runtime_job, args=(job_id, dict(body)),
                     name="qmt-python-runtime-%s" % job_id, daemon=True).start()
    return {"job_id": job_id, "state": "queued", "runtime": runtime,
            "qmt_dir": str(manager.qmt_dir), "account_id": manager.account_id or "",
            "callback_event": DOWNLOAD_CALLBACK_EVENT,
            "progress_event_prefix": DOWNLOAD_EVENT_PREFIX,
            "progress_ws_path": download_progress_path(job_id, account_id=manager.account_id or "")}


def download_cached_event_count(job_id, bridge_id="", account_id=""):
    return len(CALLBACKS.latest(
        since=0,
        limit=20,
        bridge_id=bridge_id,
        account_id=account_id,
        event_prefix=DOWNLOAD_EVENT_PREFIX,
        job_id=job_id,
    ))


def should_fallback_history_download(error):
    text = str(error or "").lower()
    if "download_history_data2" not in text and "down_history_data2" not in text:
        return False
    return (
        "not found" in text
        or "not implemented" in text
        or "notimplemented" in text
        or "未提供" in text
        or "不支持" in text
        or "argument" in text
        or "positional" in text
        or "takes" in text
        or "参数" in text
    )


def download_history_data(body):
    body = body or {}
    # A historical download is synchronous inside QMT. Keep the request open
    # long enough for the first serialized batches to finish; callers can still
    # provide an explicit shorter timeout when they only need submission ACK.
    if body.get("timeout") in (None, ""):
        body = dict(body)
        body["timeout"] = 180
    stock_code = str(body.get("stock_code") or "").strip()
    if not stock_code:
        raise ValueError("stock_code is required")
    job_id = download_job_id(body, "download_history")
    stock_list = parse_csv_list(body.get("stock_list") or body.get("code_list") or stock_code)
    common = {
        "period": str(body.get("period") or "1d"),
        "start_time": str(body.get("start_time") or ""),
        "end_time": str(body.get("end_time") or ""),
        "incrementally": body.get("incrementally"),
        # Large 1m downloads are serialized in the QMT bridge. Callers may
        # tune the positive batch size when a particular QMT build has a
        # smaller or larger native download buffer.
        "download_batch_size": body.get("download_batch_size", body.get("batch_size")),
        "callback_event": DOWNLOAD_CALLBACK_EVENT,
        "download_job_id": job_id,
        "download_emit_lifecycle": True,
    }
    params2 = dict(common)
    params2.update({
        "stock_code": stock_code,
        "stock_list": stock_list or [stock_code],
    })
    try:
        route = data_channel_request(body, "xtdata.download_history_data2", params2, force_channel="normal")
        if not download_cached_event_count(job_id, bridge_id=route.get("bridge_id") or ""):
            emit_download_progress(job_id, "history", "submitted", {
                "stage": "submitted",
                "message": "历史数据下载请求已提交。",
            }, bridge_id=route.get("bridge_id") or "", account_id=route.get("account_id") or "")
            emit_download_progress(job_id, "history", "request_done", {
                "stage": "request_done",
                "message": "历史数据下载请求已返回。",
                "result": route.get("result"),
            }, bridge_id=route.get("bridge_id") or "", account_id=route.get("account_id") or "")
        return with_download_response(route, job_id, "history")
    except Exception as error:
        if not should_fallback_history_download(error):
            raise
    params = dict(common)
    params.update({
        "stock_code": stock_code,
    })
    route = data_channel_request(body, "xtdata.download_history_data", params, force_channel="normal")
    if not download_cached_event_count(job_id, bridge_id=route.get("bridge_id") or ""):
        emit_download_progress(job_id, "history", "submitted", {
            "stage": "submitted",
            "message": "历史数据下载请求已提交。",
        }, bridge_id=route.get("bridge_id") or "", account_id=route.get("account_id") or "")
        emit_download_progress(job_id, "history", "request_done", {
            "stage": "request_done",
            "message": "历史数据下载请求已返回。当前 QMT 旧接口未提供百分比进度。",
            "result": route.get("result"),
        }, bridge_id=route.get("bridge_id") or "", account_id=route.get("account_id") or "")
    return with_download_response(
        route,
        job_id,
        "history",
        fallback_note="当前 QMT 未提供 download_history_data2，已回退到旧下载接口；只能显示请求生命周期，无法保证底层提供逐步进度。",
    )


def get_financial_data(body):
    body = body or {}
    mode = str(body.get("mode") or body.get("financial_mode") or "").strip().lower()
    raw = parse_bool(body.get("raw")) or mode in ("raw", "origin", "original")
    field_list = financial_field_list(body)
    table_list = financial_table_list(body)
    if not field_list:
        raise ValueError("financial fields or field_list is required for QMT financial query")
    params = {
        "field_list": field_list,
        "table_list": table_list,
        "stock_list": financial_stock_list(body),
        "start_time": str(body.get("start_time") or body.get("start_date") or ""),
        "end_time": str(body.get("end_time") or body.get("end_date") or ""),
        "report_type": str(body.get("report_type") or ("announce_time" if field_list else "report_time")),
    }
    action = "xtdata.get_raw_financial_data" if raw else "xtdata.get_financial_data"
    return data_channel_request(body, action, params)


def download_financial_data(body):
    body = body or {}
    job_id = download_job_id(body, "download_financial")
    mode = str(body.get("mode") or body.get("financial_mode") or "raw").strip().lower()
    raw = parse_bool(body.get("raw")) or mode in ("raw", "origin", "original", "ori")
    field_list = financial_probe_field_list(body)
    table_list = financial_table_list(body) or ["ASHAREBALANCESHEET"]
    params = {
        "stock_list": financial_stock_list(body),
        "field_list": field_list,
        "table_list": table_list,
        "start_time": str(body.get("start_time") or body.get("start_date") or ""),
        "end_time": str(body.get("end_time") or body.get("end_date") or ""),
        "report_type": str(body.get("report_type") or "report_time"),
    }
    bridge_id = resolve_bridge_id(
        account_id=str(body.get("account_id") or "").strip(),
        bridge_id=body.get("bridge_id"),
    )
    emit_download_progress(job_id, "financial_check", "submitted", {
        "stage": "submitted",
        "message": "开始校验本地财务数据。QMT 官方脚本接口不提供财务下载，请先在 QMT 客户端的数据管理中下载财务数据。",
        "stock_list": params["stock_list"],
        "table_list": table_list,
        "field_list": field_list,
    }, bridge_id=bridge_id)
    action = "xtdata.get_raw_financial_data" if raw else "xtdata.get_financial_data"
    try:
        route = data_channel_request(body, action, params, force_channel="normal")
    except Exception as error:
        emit_download_progress(job_id, "financial_check", "error", {
            "stage": "error",
            "error": str(error),
            "message": "本地财务数据校验失败，请先确认 QMT 客户端已下载财务数据。",
        }, bridge_id=bridge_id)
        raise
    summary = summarize_data_result(route.get("result"))
    route["query_summary"] = summary
    route["result"] = True
    route["replacement"] = True
    route["download_supported"] = False
    route["manual_download_required"] = True
    route["manual_download_hint"] = "QMT 官方脚本侧未提供财务数据下载函数；请在 QMT 客户端 数据管理 - 财务数据下载 中先下载，再用本接口校验本地数据。"
    route["query_action"] = action
    route["field_list"] = field_list
    route["table_list"] = table_list
    route["stock_list"] = params["stock_list"]
    emit_download_progress(job_id, "financial_check", "request_done", {
        "stage": "request_done",
        "message": "本地财务数据校验已返回。",
        "summary": summary,
        "available": not bool(summary.get("empty")),
    }, bridge_id=route.get("bridge_id") or bridge_id, account_id=route.get("account_id") or "")
    return with_download_response(
        route,
        job_id,
        "financial_check",
        fallback_note="QMT 官方脚本侧未提供财务数据下载函数；此入口已替换为本地财务数据校验/预加载读取。",
    )


class CfquantWebHandler(BaseHTTPRequestHandler):
    server_version = WEB_VERSION

    def handle_one_request(self):
        # BaseHTTPRequestHandler can reuse an instance for keep-alive requests.
        self._scoped_key = None
        self._scoped_body = None
        self._access_audit_id = None
        self._access_audit_done = False
        return super().handle_one_request()

    def _access_admin(self, parsed):
        if self._provided_api_key(parsed):
            return self._api_key_valid(parsed)  # Scoped keys can never manage keys.
        if self._web_token_valid(parsed):
            return True
        if WEB_CONFIG.web_auth_enabled():
            return False
        # Preserve local console setup when Web login has not been enabled.
        origin = self.headers.get("Origin") or ""
        return (is_loopback_host(self.client_address[0])
                and self.headers.get("Sec-Fetch-Site") != "cross-site"
                and (not origin or urllib.parse.urlparse(origin).netloc == self.headers.get("Host")))

    def _access_account_rows(self):
        return {account_key_for(row.get("account_id"), row.get("account_type"), row.get("bridge_id")): row
                for row in WEB_CONFIG.account_configs().values()
                if isinstance(row, dict) and row.get("account_id") and account_config_is_enabled(row)}

    def _scope_account_payload(self, key, path, payload):
        rows = self._access_account_rows()
        allowed = rows if key["all_accounts"] else {k: v for k, v in rows.items() if k in key["account_keys"]}
        if path in ACCOUNT_OPTIONAL:
            return payload, []
        # Require unambiguous selectors; never route an allowed account key with
        # a conflicting account_id/type/bridge or silently choose another binding.
        selectors = {field: str(payload.get(field) or "").strip()
                     for field in ("account_key", "account_id", "account_type", "bridge_id")}
        for prefix, forced_type in (("/api/credit/", "CREDIT"), ("/api/future/", "FUTURE"),
                                    ("/api/future-option/", "FUTURE_OPTION"), ("/api/stock-option/", "STOCK_OPTION")):
            if path.startswith(prefix):
                if selectors["account_type"] and selectors["account_type"] != forced_type:
                    raise AccessDenied("account_forbidden", "账户类型与目标接口不一致")
                selectors["account_type"] = forced_type
        candidates = []
        for account_key, row in allowed.items():
            values = {"account_key": account_key, "account_id": str(row.get("account_id")),
                      "account_type": normalize_account_type(row.get("account_type")),
                      "bridge_id": normalize_bridge_id(row.get("bridge_id"))}
            if all(not value or value == values[field] for field, value in selectors.items()):
                candidates.append(values)
        if len(candidates) != 1:
            raise AccessDenied("account_forbidden", "账号未授权、已停用或不唯一，请明确指定绑定的 account_key 或账号与 bridge_id")
        target = candidates[0]
        if payload.get("channel") not in (None, "", "normal", "trade"):
            raise AccessDenied("channel_forbidden", "受限 Key 不能指定自定义通信通道")
        # Children of a batch must not smuggle different account selectors.
        def check_children(value, depth=0):
            if depth > 12:
                raise AccessDenied("invalid_request", "参数嵌套过深", 400)
            if isinstance(value, dict):
                for field, item in value.items():
                    if field in target and str(item or "").strip() not in ("", target[field]):
                        raise AccessDenied("account_forbidden", "批次内账号与授权账号不一致")
                    check_children(item, depth+1)
            elif isinstance(value, list):
                for item in value:
                    check_children(item, depth+1)
        for field, value in payload.items():
            if isinstance(value, (dict, list)):
                check_children(value)
        return dict(payload, **target), [target["account_key"]]

    def _managed_access_gate(self, parsed):
        if not (parsed.path.startswith("/api/") or parsed.path.startswith("/ws/")):
            return True
        provided = self._provided_api_key(parsed)
        if not provided or self._api_key_valid(parsed):
            return True
        try:
            key = ACCESS_KEYS.authenticate(provided)
            action = permission_for(self.command, parsed.path)
            self._access_audit_id = ACCESS_KEYS.begin_audit(key or {}, self.command, parsed.path,
                                                         self.client_address[0], action or "denied")
            payload = {}
            if self.command == "POST" and action:
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 <= length <= 1024 * 1024:
                    raise AccessDenied("invalid_request", "请求体不能超过 1 MiB", 400)
                payload = self._read_json_body()
                if not isinstance(payload, dict):
                    raise AccessDenied("invalid_request", "参数必须为 JSON 对象", 400)
            elif self.command == "GET":
                values = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
                if any(len(items) != 1 for items in values.values()):
                    raise AccessDenied("invalid_request", "不能重复提供查询参数", 400)
                payload = {field: items[0] for field, items in values.items()}
            from cfquant.api_access import audit_parameters
            with ACCESS_KEYS._db(audit=True) as db:
                db.execute("UPDATE api_audit SET parameters=? WHERE id=?",
                           (json.dumps(audit_parameters(payload), ensure_ascii=False), self._access_audit_id))
            if key is None:
                raise AccessDenied("invalid_api_key", "API Key 无效或已删除", 401)
            if key.get("deleted"):
                raise AccessDenied("key_deleted", "API Key 已删除", 401)
            orders = payload.get("orders")
            if orders is not None and (not isinstance(orders, list) or not 1 <= len(orders) <= 100):
                raise AccessDenied("invalid_request", "每批委托数量必须为 1 到 100", 400)
            weight = len(orders) if isinstance(orders, list) else 1
            ACCESS_KEYS.consume(key, action, weight=weight)
            if not action or action not in key["permissions"]:
                raise AccessDenied("permission_denied", "此 Key 没有该操作权限；管理、配置与未开放接口禁止访问")
            payload, accounts = self._scope_account_payload(key, parsed.path, payload)
            with ACCESS_KEYS._db(audit=True) as db:
                db.execute("UPDATE api_audit SET accounts=? WHERE id=?", (json.dumps(accounts), self._access_audit_id))
            self._scoped_key, self._scoped_body = key, payload
            return True
        except AccessDenied as error:
            headers = [("Retry-After", str(error.retry_after))] if error.retry_after else []
            self._write_json({"ok": False, "code": error.code, "error": str(error)}, error.status, headers)
        except (ValueError, json.JSONDecodeError):
            self._write_json({"ok": False, "code": "invalid_request", "error": "请求参数格式无效"}, 400)
        except Exception:
            # Do not dispatch if the credential, limiter or audit store is unavailable.
            self._write_json({"ok": False, "code": "access_store_unavailable", "error": "鉴权或审计存储不可用，请联系管理员"}, 503)
        return False

    def _handle_access_keys(self, parsed):
        if not parsed.path.startswith("/api/access-keys"):
            return False
        if not self._access_admin(parsed):
            self._write_json(fail("需要管理员登录或管理 Key", 403), 403)
            return True
        try:
            query = urllib.parse.parse_qs(parsed.query)
            if self.command == "GET" and parsed.path == "/api/access-keys":
                rows = self._access_account_rows()
                accounts = [{"account_key": key, "account_id": row.get("account_id"),
                             "account_type": row.get("account_type"), "bridge_id": row.get("bridge_id"),
                             "name": row.get("display_name") or row.get("name") or row.get("account_name") or ""} for key, row in rows.items()]
                self._write_json(ok({"items": ACCESS_KEYS.list_keys(), "accounts": accounts, "defaults": DEFAULT_LIMITS}))
            elif self.command == "GET" and parsed.path == "/api/access-keys/audit":
                self._write_json(ok(ACCESS_KEYS.audit((query.get("key_id") or [""])[0],
                                                    (query.get("offset") or [0])[0], (query.get("limit") or [50])[0])))
            elif self.command == "POST" and parsed.path in (
                    "/api/access-keys", "/api/access-keys/reveal", "/api/access-keys/delete"):
                body = self._read_json_body()
                if not isinstance(body, dict):
                    raise ValueError("参数必须为对象")
                key_id = str(body.get("id") or "")
                operation = "update" if key_id else "create"
                if parsed.path.endswith("/reveal"):
                    operation = "reveal"
                elif parsed.path.endswith("/delete"):
                    operation = "delete"
                self._access_audit_id = ACCESS_KEYS.begin_audit(
                    {"id": key_id or "administrator", "name": "管理员"}, self.command, parsed.path,
                    self.client_address[0], "key."+operation, payload=body)
                if operation == "reveal":
                    data = {"id": key_id, "api_key": ACCESS_KEYS.reveal(key_id)}
                elif operation == "delete":
                    ACCESS_KEYS.delete(key_id)
                    data = {"id": key_id, "deleted": True}
                else:
                    if not WEB_CONFIG.web_auth_enabled() and not WEB_CONFIG.api_key():
                        raise ValueError("请先配置网页登录或管理员 API Key，再创建受限 Key")
                    data = ACCESS_KEYS.save(body, self._access_account_rows())
                    # Associate creation with the resulting key for future filtering.
                    with ACCESS_KEYS._db(audit=True) as db:
                        db.execute("UPDATE api_audit SET key_id=? WHERE id=?", (data["id"], self._access_audit_id))
                self._write_json(ok(data))
            else:
                self._write_json(fail("not found", 404), 404)
        except (ValueError, TypeError) as error:
            self._write_json(fail(error, 400), 400)
        except Exception:
            self._write_json(fail("Key 管理或审计存储不可用", 503), 503)
        return True

    def _handle_remote_agent(self, parsed):
        from cfquant.remote_adapter import LOCAL_PATHS, handle
        try:
            prefix = "/api/remote-agent/"
            operation = parsed.path[len(prefix):] if parsed.path.startswith(prefix) else parsed.path
            if operation not in LOCAL_PATHS:
                raise remote_agent_module.RemoteError("not_found", "接口不存在")
            config = remote_agent_module.Config(WEB_CONFIG.path).read()
            token = self.headers.get("X-CFQuant-Agent-Key") or ""
            if (not is_loopback_host(self.client_address[0]) or not token or not config.get("local_token")
                    or not secrets.compare_digest(token, config["local_token"])):
                self._write_json({"ok": False, "code": "authentication_failed", "error": "代理认证失败"}, status=401)
                return
            if self.headers.get("Origin") or int(self.headers.get("Content-Length") or 0) > 64000:
                raise remote_agent_module.RemoteError("invalid_request", "代理请求无效")
            if self.command != "POST" and operation != "snapshot":
                raise remote_agent_module.RemoteError("method_not_allowed", "此操作需要 POST")
            body = self._read_json_body() if self.command == "POST" else {}
            if not isinstance(body, dict):
                raise remote_agent_module.RemoteError("invalid_input", "参数格式无效")
            with ACCOUNT_CONFIGURATION_LOCK:
                result = handle(sys.modules[__name__], operation, body)
            self._write_json(ok(result))
            if operation == "service-stop":
                global WEB_RESTART_REQUEST
                with WEB_RESTART_LOCK:
                    WEB_RESTART_REQUEST = None
                threading.Thread(target=self.server.shutdown, daemon=True).start()
        except remote_agent_module.RemoteError as error:
            self._write_json({"ok": False, "code": error.code, "error": str(error)}, status=409)
        except Exception:
            self._write_json({"ok": False, "code": "local_operation_failed", "error": "本地操作失败，请检查服务状态"}, status=400)

    def _handle_boot_start(self, parsed):
        from cfquant.boot_start import boot_start
        host = self.headers.get('Host', '')
        origin = self.headers.get('Origin', '')
        if (not is_loopback_host(self.client_address[0]) or not is_loopback_host(extract_host_name(host))
                or self.headers.get('Sec-Fetch-Site', 'none') not in ('none', 'same-origin')
                or (origin and origin not in ('http://' + host, 'https://' + host))
                or getattr(self, '_scoped_key', None) or parsed.query):
            self._write_json(fail('仅允许从本机控制台管理开机任务。', 403), status=403)
            return
        try:
            enabled = None
            if self.command == 'POST':
                if not (self._web_token_valid(parsed) or self._api_key_valid(parsed)):
                    raise PermissionError('请先启用并登录 Web 账号，或使用主管理密钥。')
                if self.headers.get('Content-Type', '').split(';')[0].strip().lower() != 'application/json':
                    raise ValueError('请提交 JSON 数据。')
                body = self._read_json_body()
                if not isinstance(body, dict) or set(body) != {'enabled'} or not isinstance(body['enabled'], bool):
                    raise ValueError('仅接受布尔字段 enabled。')
                enabled = body['enabled']
            self._write_json(ok(boot_start(BASE_DIR, STATE_DIR, RUNTIME_DIR, enabled)))
        except PermissionError as error:
            self._write_json(fail(error, 403), status=403)
        except ValueError as error:
            self._write_json(fail(error, 400), status=400)
        except RuntimeError as error:
            self._write_json(fail(error, 503), status=503)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if not self._request_allowed():
            self._write_json(fail("request host is not allowed", 403), status=403)
            return
        if not self._managed_access_gate(parsed):
            return
        if self._handle_access_keys(parsed):
            return
        if parsed.path.startswith("/api/remote-agent/"):
            self._handle_remote_agent(parsed)
        elif parsed.path == "/ws/callbacks":
            self._handle_ws_callbacks(parsed)
        elif parsed.path in ("/ws/quotes", "/ws/diagnostics/quotes"):
            self._handle_ws_quotes(parsed)
        elif parsed.path.startswith("/media/"):
            self._serve_runtime_media(parsed.path)
        elif parsed.path.startswith("/api/"):
            self._handle_api_get(parsed)
        else:
            self._serve_static(parsed.path)

    def do_OPTIONS(self):
        parsed = urllib.parse.urlparse(self.path)
        if not self._request_allowed():
            self._write_json(fail("request host is not allowed", 403), status=403)
            return
        if not parsed.path.startswith("/api/"):
            self._write_json(fail("not found", 404), status=404)
            return
        self.send_response(204)
        self._send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if not self._request_allowed():
            self._write_json(fail("request host is not allowed", 403), status=403)
            return
        if not parsed.path.startswith("/api/"):
            self._write_json(fail("not found", 404), status=404)
            return
        if not self._managed_access_gate(parsed):
            return
        if self._handle_access_keys(parsed):
            return
        if parsed.path.startswith("/api/remote-agent/"):
            self._handle_remote_agent(parsed)
            return
        if parsed.path == "/api/web-auth/login":
            try:
                body = self._read_json_body()
                result = web_auth_login(body)
                self._write_json(ok(result), extra_headers=self._web_auth_cookie_headers(result.get("token") or ""))
            except PermissionError as e:
                self._write_json(fail(e, 401), status=401)
            except Exception as e:
                self._write_json(fail(e, 400), status=400)
            return
        if parsed.path == "/api/web-auth/reset-password" and not self._authorized(parsed):
            client_host = str((self.client_address or ("", 0))[0] or "")
            if not is_loopback_host(client_host):
                self._write_json(fail("password reset without login is only allowed from this machine", 403), status=403)
                return
            try:
                self._write_json(ok(WEB_CONFIG.reset_web_auth_password()))
            except Exception as e:
                self._write_json(fail(e, 400), status=400)
            return
        if not self._authorized(parsed):
            self._write_json(fail("invalid credentials", 401), status=401)
            return
        if parsed.path == '/api/boot-start':
            self._handle_boot_start(parsed)
            return
        if parsed.path == "/api/monitor/runtime/cleanup":
            try:
                body = self._read_json_body()
                if not isinstance(body, dict):
                    raise ValueError("参数格式无效")
                scope = body.get("scope", "all")
                self._write_json(ok(TRADING_MONITOR.clear_runtime_history(scope)))
            except Exception as error:
                self._write_json(fail(error, 400), status=400)
            return
        if parsed.path == "/api/monitor/notifications/test":
            try:
                body = self._read_json_body()
                if body is None:
                    body = {}
                if not isinstance(body, dict):
                    raise ValueError("notification test body must be an object")
                channel_id = str(body.get("channel_id") or "").strip()
                self._write_json(ok(MONITOR_NOTIFICATIONS.test_channel(channel_id)))
            except Exception as error:
                self._write_json(fail(error, 400), status=400)
            return
        if parsed.path == "/api/monitor/notifications":
            try:
                body = self._read_json_body()
                if not isinstance(body, dict):
                    raise ValueError("notification settings must be an object")
                self._write_json(ok(MONITOR_NOTIFICATIONS.configure(body)))
            except Exception as error:
                self._write_json(fail(error, 400), status=400)
            return
        if parsed.path == "/api/monitor/settings":
            try:
                body = self._read_json_body()
                if (not isinstance(body, dict) or 'enabled' not in body or
                        set(body) - {'enabled', 'account_keys', 'runtime_retention_days'}):
                    raise ValueError("请提供 enabled 开关，可选 account_keys 账号范围和 runtime_retention_days 保留天数")
                refresh_monitor_accounts()
                TRADING_MONITOR.configure(**body)
                self._write_json(ok(TRADING_MONITOR.settings()))
            except Exception as error:
                self._write_json(fail(error, 400), status=400)
            return
        if parsed.path == "/api/remote-management":
            try:
                origin = self.headers.get("Origin")
                if ((origin and urllib.parse.urlparse(origin).netloc != self.headers.get("Host"))
                        or self.headers.get("Sec-Fetch-Site") == "cross-site"
                        or int(self.headers.get("Content-Length") or 0) > 16000):
                    raise remote_agent_module.RemoteError("invalid_request", "接入配置请求无效")
                self._write_json(ok(save_remote_management_config(self._read_json_body())))
            except remote_agent_module.RemoteError as error:
                self._write_json({"ok": False, "code": error.code, "error": str(error)}, status=400)
            except Exception:
                self._write_json({"ok": False, "code": "configure_failed", "error": "接入配置失败，请检查官网连接与本地依赖"}, status=400)
            return
        if parsed.path == "/api/user-profile/avatar":
            self._handle_avatar_upload(parsed)
            return
        if parsed.path in ("/api/updates/upload", "/api/project-updates/upload"):
            try:
                with _web_update_request_guard(parsed.path):
                    if parsed.path == "/api/updates/upload":
                        self._handle_update_upload(parsed)
                    else:
                        self._handle_project_update_upload(parsed)
            except ProjectUpdateBusyError as error:
                self._write_json(dict(fail(error, 409), code="project_update_busy"), status=409)
            return
        trade_guard = _web_update_request_guard(parsed.path)
        try:
            trade_guard.__enter__()
        except ProjectUpdateBusyError as e:
            self._write_json(dict(fail(e, 409), code="project_update_busy"), status=409)
            return
        try:
            body = self._read_json_body()
        except Exception as e:
            trade_guard.__exit__(type(e), e, e.__traceback__)
            self._write_json(fail("invalid json: %s" % e, 400), status=400)
            return
        try:
            if parsed.path.startswith("/api/cftrader/"):
                self._write_json(ok(submit_cftrader_order(body, parsed.path.rsplit("/", 1)[-1])))
            elif parsed.path == "/api/order":
                self._write_json(ok(submit_order(body)))
            elif parsed.path == "/api/order_async":
                self._write_json(ok(submit_async_order(body)))
            elif parsed.path == "/api/credit/order":
                self._write_json(ok(submit_credit_order(body)))
            elif parsed.path == "/api/credit/order_async":
                self._write_json(ok(submit_credit_async_order(body)))
            elif parsed.path == "/api/future/order":
                self._write_json(ok(submit_future_order(body)))
            elif parsed.path == "/api/future/order_async":
                self._write_json(ok(submit_typed_async_order(body, "FUTURE")))
            elif parsed.path == "/api/future-option/order":
                self._write_json(ok(submit_future_option_order(body)))
            elif parsed.path == "/api/future-option/order_async":
                self._write_json(ok(submit_typed_async_order(body, "FUTURE_OPTION")))
            elif parsed.path == "/api/stock-option/order":
                self._write_json(ok(submit_stock_option_order(body)))
            elif parsed.path == "/api/stock-option/order_async":
                self._write_json(ok(submit_typed_async_order(body, "STOCK_OPTION")))
            elif parsed.path == "/api/orders/batch":
                self._write_json(ok(submit_batch_orders(body)))
            elif parsed.path == "/api/credit/orders/batch":
                self._write_json(ok(submit_credit_batch_orders(body)))
            elif parsed.path == "/api/future/orders/batch":
                self._write_json(ok(submit_future_batch_orders(body)))
            elif parsed.path == "/api/future-option/orders/batch":
                self._write_json(ok(submit_future_option_batch_orders(body)))
            elif parsed.path == "/api/stock-option/orders/batch":
                self._write_json(ok(submit_stock_option_batch_orders(body)))
            elif parsed.path == "/api/cancel":
                self._write_json(ok(cancel_order(body)))
            elif parsed.path == "/api/credit/query":
                self._write_json(ok(query_credit_account(body)))
            elif parsed.path == "/api/credit/probe":
                self._write_json(ok(probe_credit_account(body)))
            elif parsed.path == "/api/apikey":
                self._write_json(ok(save_api_key(body)))
            elif parsed.path == "/api/server-access":
                result = save_server_access(body)
                reload_requested = parse_bool(body.get("reload"))
                if reload_requested:
                    result["reload"] = web_reload_info(reason="settings")
                self._write_json(ok(result))
                if reload_requested:
                    schedule_web_reload(self.server, result["reload"])
            elif parsed.path == "/api/tcp-listener":
                result = save_tcp_listener(body)
                self._write_json(ok(result))
                schedule_web_reload(self.server, result['reload'])
            elif parsed.path == "/api/web-auth/reset-password":
                self._write_json(ok(WEB_CONFIG.reset_web_auth_password()))
            elif parsed.path == "/api/user-profile":
                self._write_json(ok(save_user_profile(body)))
            elif parsed.path == "/api/transport":
                self._write_json(ok(save_transport(body)))
            elif parsed.path == "/api/pipe-hub/start":
                self._write_json(ok(start_pipe_hub()))
            elif parsed.path == "/api/pipe-hub/stop":
                self._write_json(ok(stop_pipe_hub()))
            elif parsed.path == "/api/log-cleanup":
                self._write_json(ok(save_log_cleanup_settings(body)))
            elif parsed.path == "/api/qmt-log-language":
                self._write_json(ok(save_qmt_log_language(body)))
            elif parsed.path == "/api/python-environment":
                self._write_json(ok(save_python_environment(body)))
            elif parsed.path == "/api/qmt/python-runtime/download":
                self._write_json(ok(start_qmt_python_runtime_job(body)))
            elif parsed.path == "/api/notifications/send":
                self._write_json(ok(send_user_notification(body)))
            elif parsed.path == "/api/account-config/webhook":
                if not isinstance(body, dict) or not isinstance(body.get("notification_webhook"), dict):
                    raise ValueError("请提供 account_key 和 notification_webhook 对象")
                self._write_json(ok({"account": WEB_CONFIG.save_account_webhook(
                    body.get("account_key"), body["notification_webhook"])}))
            elif parsed.path == "/api/account-config/proxy":
                self._write_json(ok(save_account_proxy_config(body)))
            elif parsed.path == "/api/log-cleanup/run":
                self._write_json(ok(run_log_cleanup(body)))
            elif parsed.path == "/api/updates/github":
                self._write_json(ok(bridge_update_github(body)))
            elif parsed.path == "/api/updates/official":
                self._write_json(ok(bridge_update_official(body)))
            elif parsed.path == "/api/updates/rollback":
                self._write_json(ok(bridge_update_rollback(body)))
            elif parsed.path == "/api/project-updates/github":
                result = project_update_github(body)
                reload_requested = parse_bool(body.get("reload")) if "reload" in body else True
                if reload_requested:
                    result["reload"] = web_reload_info(reason="project-update")
                self._write_json(ok(result))
                if reload_requested:
                    schedule_web_reload(self.server, result["reload"])
            elif parsed.path == "/api/project-updates/official":
                result = project_update_official(body)
                reload_requested = parse_bool(body.get("reload")) if "reload" in body else True
                if reload_requested:
                    result["reload"] = web_reload_info(reason="project-update")
                self._write_json(ok(result))
                if reload_requested:
                    schedule_web_reload(self.server, result["reload"])
            elif parsed.path == "/api/project-updates/ensure-latest":
                reload_requested = body.get("reload", True)
                if not isinstance(reload_requested, bool):
                    raise ValueError("reload must be a bool")
                result = PROJECT_UPDATER.ensure_latest(auto_close_qmt=body.get("auto_close_qmt", False))
                reload_requested = reload_requested and result["restart_required"] and result["status"] != "check_failed"
                if reload_requested:
                    result["reload"] = {"host": WEB_BOUND_HOST, "port": WEB_BOUND_PORT, "reason": "ensure-latest",
                                        **reload_verification_info("ensure-latest")}
                self._write_json(ok(result))
                if reload_requested:
                    schedule_web_reload(self.server, result["reload"])
            elif parsed.path == "/api/project-updates/rollback":
                result = project_update_rollback(body)
                reload_requested = parse_bool(body.get("reload")) if "reload" in body else True
                if reload_requested:
                    result["reload"] = web_reload_info(reason="project-rollback")
                self._write_json(ok(result))
                if reload_requested:
                    schedule_web_reload(self.server, result["reload"])
            elif parsed.path == "/api/diagnostics/quotes/subscribe":
                self._write_json(ok(LATENCY_QUOTES.subscribe_whole(body)))
            elif parsed.path == "/api/diagnostics/quotes/unsubscribe":
                self._write_json(ok(LATENCY_QUOTES.unsubscribe(body)))
            elif parsed.path.startswith("/api/trade/algo/"):
                method = parsed.path.rsplit("/", 1)[-1]
                methods = {"submit": "order_algo", "query": "query_algo", "list": "list_algos",
                           "pause": "pause_algo", "resume": "resume_algo", "cancel": "cancel_algo"}
                if method not in methods:
                    raise ValueError("unknown algorithm operation")
                self._write_json(ok(algorithm_request("cftrader." + methods[method], body)))
            elif parsed.path == "/api/trade/position/calculate":
                self._write_json(ok(algorithm_request("cftrader.calculate_position", body)))
            elif parsed.path == "/api/trade/condition/submit":
                self._write_json(ok(algorithm_request("cftrader.order_condition", body)))
            elif parsed.path.startswith("/api/trade/plan/"):
                method = parsed.path.rsplit("/", 1)[-1]
                methods = {"preview": "preview_order_plan", "submit": "submit_order_plan", "query": "query_order_plan",
                           "list": "list_order_plans", "cancel": "cancel_order_plan"}
                if method not in methods:
                    raise ValueError("unknown order plan operation")
                self._write_json(ok(algorithm_request("cftrader." + methods[method], body)))
            elif parsed.path == "/api/quotes/whole/subscribe":
                self._write_json(ok(subscribe_whole_quote(body)))
            elif parsed.path == "/api/quotes/subscribe":
                self._write_json(ok(subscribe_single_quote(body)))
            elif parsed.path == "/api/quotes/unsubscribe":
                self._write_json(ok(unsubscribe_quote(body)))
            elif parsed.path == "/api/data/full-tick":
                self._write_json(ok(get_full_tick(body)))
            elif parsed.path == "/api/data/market":
                self._write_json(ok(get_market_data(body, ex=False)))
            elif parsed.path == "/api/data/market-ex":
                self._write_json(ok(get_market_data(body, ex=True)))
            elif parsed.path == "/api/data/instrument":
                self._write_json(ok(get_instrument_detail(body)))
            elif parsed.path == "/api/data/sector":
                self._write_json(ok(get_stock_list_in_sector(body)))
            elif parsed.path == "/api/data/divid-factors":
                self._write_json(ok(get_divid_factors(body)))
            elif parsed.path == "/api/data/trading-dates":
                self._write_json(ok(get_trading_dates(body)))
            elif parsed.path == "/api/python/xtdata":
                self._write_json(ok(python_xtdata_request(body)))
            elif parsed.path == "/api/data/history/download":
                self._write_json(ok(download_history_data(body)))
            elif parsed.path == "/api/data/financial":
                self._write_json(ok(get_financial_data(body)))
            elif parsed.path == "/api/data/financial/download":
                self._write_json(ok(download_financial_data(body)))
            elif parsed.path == "/api/trade/export-data":
                self._write_json(ok(export_trade_data(body)))
            elif parsed.path == "/api/bridges":
                self._write_json(ok(save_bridge_config(body)))
            elif parsed.path == "/api/bridges/delete":
                self._write_json(ok(delete_bridge_config(body)))
            elif parsed.path == "/api/account-pairs":
                self._write_json(ok(save_account_pair(body)))
            elif parsed.path == "/api/account-pairs/delete":
                self._write_json(ok(delete_account_pair(body)))
            elif parsed.path == "/api/account-pairs/verify":
                self._write_json(ok(verify_account_pair(body)))
            elif parsed.path in ("/api/management/restart", "/api/management/stop"):
                if PROJECT_UPDATER.is_busy():
                    raise ProjectUpdateBusyError("Project update in progress; wait before restarting or stopping")
                if parsed.path.endswith("/restart"):
                    if "auto_start_qmt" in body:
                        policy = body["auto_start_qmt"]
                        if policy is not None and not isinstance(policy, bool):
                            raise ValueError("auto_start_qmt must be true, false or null")
                        os.environ["CFQUANT_QMT_AUTO_START"] = "saved" if policy is None else str(int(policy))
                    reason = "project-update" if management_version_state()["restart_required"] else "management"
                    info = {"host": WEB_BOUND_HOST, "port": WEB_BOUND_PORT, "reason": reason,
                            "apply_qmt_start_policy": "auto_start_qmt" in body,
                            **reload_verification_info(reason)}
                    self._write_json(ok({"restarting": True, "boot_id": MANAGEMENT_BOOT_ID}))
                    schedule_web_reload(self.server, info)
                else:
                    self._write_json(ok({"stopping": True, "boot_id": MANAGEMENT_BOOT_ID}))
                    threading.Thread(target=self.server.shutdown, daemon=True).start()
            elif parsed.path == "/api/account-config/display":
                if not isinstance(body, dict) or set(body) != {'account_key', 'display_name'}:
                    raise ValueError("显示设置仅接受 account_key 和 display_name")
                with ACCOUNT_CONFIGURATION_LOCK:
                    row = WEB_CONFIG.save_account_display(body['account_key'], body['display_name'])
                    refresh_monitor_accounts()
                    self._write_json(ok(dict(account=row, account_pairs=WEB_CONFIG.account_pairs(),
                                             account_configs=WEB_CONFIG.account_configs())))
            elif parsed.path == "/api/monitor/buffers":
                from .buffer_settings import save_settings
                self._write_json(ok(dict(configured=save_settings(body), restart_required=True)))
            elif parsed.path == "/api/account-config":
                self._write_json(ok(save_account_runtime_config(body)))
            elif parsed.path == "/api/account-config/draft":
                from cfquant.binding_drafts import BindingDraftStore
                store = BindingDraftStore(WEB_CONFIG.path)
                action = body.get("action", "save")
                draft_id = body.get("draft_id", "")
                if action == "save":
                    result = store.save(draft_id, body.get("draft"))
                elif action == "load":
                    result = store.load(draft_id)
                elif action == "delete":
                    result = store.delete(draft_id)
                else:
                    raise ValueError("未知草稿操作")
                self._write_json(ok(result), extra_headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")])
            elif parsed.path == "/api/account-config/qmt-password":
                self._write_json(ok(reveal_account_qmt_password(body)),
                                 extra_headers=[("Cache-Control", "no-store"), ("Pragma", "no-cache")])
            elif parsed.path == "/api/qmt/processes/stop":
                self._write_json(ok(stop_qmt_processes_for_request(body)))
            elif parsed.path == "/api/qmt/processes/start":
                self._write_json(ok(start_qmt_processes_for_request(body)))
            elif parsed.path == "/api/qmt-auto-login/complete":
                self._write_json(ok(complete_qmt_auto_login(body)))
            elif parsed.path == "/api/qmt/strategies/recover":
                self._write_json(ok(recover_account_qmt_strategy(body)))
            elif parsed.path == "/api/account-config/update-core":
                self._write_json(ok(update_account_qmt_core(body)))
            elif parsed.path == "/api/account-config/delete":
                self._write_json(ok(delete_account_runtime_config(body)))
            elif parsed.path == "/api/setup/initialize":
                result = initialize_web_setup(body)
                token = ((result.get("web_auth") or {}).get("token") or "")
                self._write_json(ok(result), extra_headers=self._web_auth_cookie_headers(token))
            elif parsed.path == "/api/setup/reset":
                self._write_json(ok(reset_web_setup()))
            elif parsed.path == "/api/setup/data-provider":
                self._write_json(ok(set_data_provider(body)))
            elif parsed.path == "/api/web-auth/logout":
                self._write_json(
                    ok(web_auth_logout(self._provided_web_token(parsed))),
                    extra_headers=self._web_auth_clear_cookie_headers(),
                )
            else:
                self._write_json(fail("not found", 404), status=404)
        except StrategyRecoveryBusy as e:
            self._write_json(dict(fail(e, 409), code="strategy_recovery_busy"), status=409)
        except ProjectUpdateBusyError as e:
            self._write_json(dict(fail(e, 409), code="project_update_busy"), status=409)
        except QmtRunningError as e:
            self._write_json(dict(fail(e, 409), code="qmt_running"), status=409)
        except Exception as e:
            self._write_json(fail(e, 400), status=400)
        finally:
            trade_guard.__exit__(None, None, None)

    def _read_json_body(self):
        if getattr(self, "_scoped_body", None) is not None:
            return self._scoped_body
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8"))

    def _request_allowed(self):
        allow_remote = WEB_CONFIG.allow_remote()
        domains = WEB_CONFIG.allowed_domains()
        hosts = [
            extract_host_name(self.headers.get("Host") or ""),
            extract_host_name(self.headers.get("Origin") or ""),
        ]
        for host in [item for item in hosts if item]:
            if is_loopback_host(host):
                continue
            if not allow_remote:
                return False
            if domains and not host_matches_patterns(host, domains):
                return False
        return True

    def _provided_api_key(self, parsed):
        query = urllib.parse.parse_qs(parsed.query)
        headers = getattr(self, "headers", {})
        provided = (
            headers.get("X-API-Key")
            or headers.get("x-api-key")
            or (query.get("apikey") or query.get("api_key") or [""])[0]
        )
        auth = headers.get("Authorization") or ""
        if not provided and auth.lower().startswith("bearer "):
            provided = auth[7:].strip()
        return str(provided or "").strip()

    def _provided_internal_api_key(self):
        return str(
            self.headers.get(INTERNAL_API_KEY_HEADER)
            or self.headers.get(INTERNAL_API_KEY_HEADER.lower())
            or ""
        ).strip()

    def _provided_web_token(self, parsed):
        query = urllib.parse.parse_qs(parsed.query)
        provided = (
            self.headers.get("X-CFQUANT-WEB-TOKEN")
            or self.headers.get("x-cfquant-web-token")
            or (query.get("web_token") or query.get("web_auth_token") or [""])[0]
            or self._provided_web_cookie_token()
        )
        return str(provided or "").strip()

    def _provided_web_cookie_token(self):
        raw = self.headers.get("Cookie") or ""
        if not raw:
            return ""
        try:
            jar = cookies.SimpleCookie()
            jar.load(raw)
            item = jar.get(WEB_AUTH_COOKIE_NAME)
            return item.value if item else ""
        except Exception:
            return ""

    def _web_auth_cookie_headers(self, token):
        token = str(token or "").strip()
        if not token:
            return []
        max_age = max(1, int(WEB_AUTH_SESSION_TTL_SECONDS))
        return [(
            "Set-Cookie",
            "%s=%s; Path=/; Max-Age=%s; SameSite=Lax; HttpOnly"
            % (WEB_AUTH_COOKIE_NAME, token, max_age),
        )]

    def _web_auth_clear_cookie_headers(self):
        return [(
            "Set-Cookie",
            "%s=; Path=/; Max-Age=0; SameSite=Lax; HttpOnly" % WEB_AUTH_COOKIE_NAME,
        )]

    def _api_key_valid(self, parsed):
        api_key = WEB_CONFIG.api_key()
        provided = self._provided_api_key(parsed)
        return bool(api_key and provided) and secrets.compare_digest(provided.encode("utf-8"), api_key.encode("utf-8"))

    def _internal_api_key_valid(self, parsed):
        if parsed.path not in INTERNAL_API_PATHS:
            return False
        provided = self._provided_internal_api_key()
        expected = internal_api_key()
        return bool(expected and provided) and secrets.compare_digest(provided, expected)

    def _web_token_valid(self, parsed):
        return bool(web_auth_token_info(self._provided_web_token(parsed)))

    def _has_access_token(self, parsed):
        return (self._web_token_valid(parsed) or self._api_key_valid(parsed)
                or self._management_key_valid(parsed) or self._desktop_local_key_valid(parsed))

    def _desktop_local_key_valid(self, parsed):
        method = getattr(self, "command", "")
        paths = DESKTOP_GET_PATHS if method == "GET" else DESKTOP_POST_PATHS if method == "POST" else ()
        if (parsed.path not in paths or not is_loopback_host(self.client_address[0])
                or self.headers.get("Origin") or self.headers.get("Sec-Fetch-Site")):
            return False
        provided = self.headers.get(DESKTOP_HEADER) or ""
        return bool(provided) and secrets.compare_digest(provided.encode("utf-8"), desktop_proof(internal_api_key()).encode("ascii"))

    def _management_key_valid(self, parsed):
        if parsed.path not in MANAGEMENT_API_PATHS:
            return False
        path = os.environ.get("CFQUANT_MANAGEMENT_TOKEN_FILE")
        provided = self.headers.get("X-CFQuant-Management-Key") or ""
        if not path or not provided:
            return False
        try:
            with open(path, "r", encoding="ascii") as stream:
                expected = stream.read().strip()
            return bool(expected) and secrets.compare_digest(provided, expected)
        except (OSError, ValueError):
            return False

    def _authorized(self, parsed):
        if parsed.path == '/api/boot-start':
            return self._access_admin(parsed) and (not WEB_CONFIG.api_key() or self._has_access_token(parsed))
        if getattr(self, "_scoped_key", None):
            return True  # Gate already checked method, scope, account and rate.
        if parsed.path == "/api/remote-management" and not is_loopback_host(self.client_address[0]):
            return self._has_access_token(parsed)
        if parsed.path.startswith("/api/management/") or parsed.path in (
                "/api/project-updates/ensure-latest", "/api/qmt/strategies/recover"):
            return self._has_access_token(parsed)
        if os.environ.get("CFQUANT_MANAGEMENT_TOKEN_FILE") and parsed.path in MANAGEMENT_API_PATHS:
            return self._has_access_token(parsed)
        if parsed.path == "/api/config" or parsed.path in PUBLIC_API_PATHS:
            return True
        if parsed.path in INTERNAL_API_PATHS:
            return self._internal_api_key_valid(parsed) or self._has_access_token(parsed)
        if parsed.path == "/api/apikey":
            return self._access_admin(parsed)
        if WEB_CONFIG.web_auth_enabled():
            return self._has_access_token(parsed)
        api_key = WEB_CONFIG.api_key()
        if not api_key:
            return True
        return self._api_key_valid(parsed) or self._desktop_local_key_valid(parsed)

    def _handle_update_upload(self, parsed):
        try:
            content_type = self.headers.get("Content-Type") or ""
            if "multipart/form-data" not in content_type.lower():
                self._write_json(fail("multipart/form-data is required", 400), status=400)
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                self._write_json(fail("empty upload", 400), status=400)
                return
            if length > UPDATE_UPLOAD_MAX_BYTES:
                self._write_json(fail("upload too large: %s bytes" % length, 400), status=400)
                return
            raw = self.rfile.read(length)
            fields, files = self._parse_multipart(content_type, raw)
            bridge_id = normalize_bridge_id(fields.get("bridge_id") or DEFAULT_BRIDGE_ID)
            bridge = bridge_config(bridge_id)
            qmt_process_preflight(body={
                "qmt_dir": bridge.get("python_dir"),
                "qmt_trade_dir": bridge.get("qmt_trade_dir"),
                "auto_close_qmt": fields.get("auto_close_qmt"),
            })
            file_item = files.get("file") or files.get("zip")
            if not file_item:
                self._write_json(fail("file is required", 400), status=400)
                return
            qmt_update_preflight(
                body={"auto_close_qmt": fields.get("auto_close_qmt")},
                rows=WEB_CONFIG.account_configs().values(),
            )
            result = UPDATER.update_from_zip(bridge_id, file_item.get("filename") or "upload.zip", file_item.get("content") or b"")
            self._write_json(ok(result))
        except Exception as e:
            self._write_json(fail(e, 400), status=400)

    def _handle_project_update_upload(self, parsed):
        try:
            content_type = self.headers.get("Content-Type") or ""
            if "multipart/form-data" not in content_type.lower():
                self._write_json(fail("multipart/form-data is required", 400), status=400)
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                self._write_json(fail("empty upload", 400), status=400)
                return
            if length > UPDATE_UPLOAD_MAX_BYTES:
                self._write_json(fail("upload too large: %s bytes" % length, 400), status=400)
                return
            raw = self.rfile.read(length)
            fields, files = self._parse_multipart(content_type, raw)
            file_item = files.get("file") or files.get("zip")
            if not file_item:
                self._write_json(fail("file is required", 400), status=400)
                return
            qmt_update_preflight(
                body={"auto_close_qmt": True},
                rows=WEB_CONFIG.account_configs().values(),
            )
            result = PROJECT_UPDATER.update_from_zip(
                file_item.get("filename") or "upload.zip",
                file_item.get("content") or b"",
            )
            reload_requested = parse_bool(fields.get("reload")) if "reload" in fields else True
            if reload_requested:
                result["reload"] = web_reload_info(reason="project-update-upload")
            self._write_json(ok(result))
            if reload_requested:
                schedule_web_reload(self.server, result["reload"])
        except ProjectUpdateBusyError as e:
            self._write_json(fail(e, 409), status=409)
        except Exception as e:
            self._write_json(fail(e, 400), status=400)

    def _handle_avatar_upload(self, parsed):
        try:
            content_type = self.headers.get("Content-Type") or ""
            if "multipart/form-data" not in content_type.lower():
                self._write_json(fail("multipart/form-data is required", 400), status=400)
                return
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                self._write_json(fail("empty upload", 400), status=400)
                return
            if length > AVATAR_UPLOAD_MAX_BYTES:
                self._write_json(fail("avatar upload too large: %s bytes" % length, 400), status=400)
                return
            raw = self.rfile.read(length)
            fields, files = self._parse_multipart(content_type, raw)
            file_item = files.get("file") or files.get("avatar")
            if not file_item:
                self._write_json(fail("file is required", 400), status=400)
                return
            content = file_item.get("content") or b""
            if not content:
                self._write_json(fail("empty avatar file", 400), status=400)
                return
            ext = detect_avatar_extension(file_item.get("filename"), file_item.get("content_type"), content)
            os.makedirs(RUNTIME_AVATAR_DIR, exist_ok=True)
            filename = "avatar-%s-%s%s" % (int(time.time()), secrets.token_hex(6), ext)
            full_path = os.path.abspath(os.path.join(RUNTIME_AVATAR_DIR, filename))
            avatar_root = os.path.abspath(RUNTIME_AVATAR_DIR)
            if os.path.commonpath([avatar_root, full_path]) != avatar_root:
                raise ValueError("invalid avatar path")
            with open(full_path, "wb") as f:
                f.write(content)
            profile = WEB_CONFIG.set_user_profile(
                display_name=fields.get("display_name") if "display_name" in fields else None,
                avatar_url=AVATAR_UPLOAD_URL_PREFIX + filename,
            )
            self._write_json(ok(user_profile_response(profile)))
        except Exception as e:
            self._write_json(fail(e, 400), status=400)

    def _parse_multipart(self, content_type, raw):
        header = "Content-Type: %s\r\nMIME-Version: 1.0\r\n\r\n" % content_type
        message = email.parser.BytesParser(policy=email.policy.default).parsebytes(header.encode("utf-8") + raw)
        fields = {}
        files = {}
        if not message.is_multipart():
            raise ValueError("invalid multipart body")
        for part in message.iter_parts():
            disposition = part.get("Content-Disposition") or ""
            if not disposition.lower().startswith("form-data"):
                continue
            name = part.get_param("name", header="content-disposition")
            if not name:
                continue
            filename = part.get_filename()
            payload = part.get_payload(decode=True) or b""
            if filename:
                files[name] = {"filename": filename, "content": payload, "content_type": part.get_content_type()}
            else:
                charset = part.get_content_charset() or "utf-8"
                fields[name] = payload.decode(charset, errors="replace")
        return fields, files

    def _handle_api_get(self, parsed):
        if not self._authorized(parsed):
            self._write_json(fail("invalid credentials", 401), status=401)
            return
        if parsed.path == '/api/boot-start':
            self._handle_boot_start(parsed)
            return
        query = urllib.parse.parse_qs(parsed.query)
        scoped = getattr(self, "_scoped_key", None)
        if scoped:
            query = {field: [str(value)] for field, value in self._scoped_body.items()}
            if parsed.path == "/api/config":
                rows = self._access_account_rows()
                permitted = {key: {field: row.get(field) for field in
                                   ("account_id", "account_type", "bridge_id", "enabled", "name")}
                             for key, row in rows.items() if scoped["all_accounts"] or key in scoped["account_keys"]}
                for key, row in permitted.items():
                    row["account_key"] = key
                self._write_json(ok({"account_configs": permitted, "scoped_access": True,
                                     "permissions": scoped["permissions"], "limits": scoped["limits"]}))
                return
        try:
            if parsed.path == "/api/health":
                self._write_json(ok(public_service_health()))
            elif parsed.path == "/api/qmt-auto-login/dependencies":
                self._write_json(ok(check_login_dependencies(refresh=parse_bool(query.get("refresh", ["0"])[0]))))
            elif parsed.path == "/api/management/status":
                self._write_json(ok(management_status()))
            elif parsed.path == "/api/remote-management":
                self._write_json(ok(remote_management_info(include_secret=False)))
            elif parsed.path == "/api/internal/runtime-route":
                self._write_json(ok(internal_runtime_route_info()))
            elif parsed.path == "/api/config":
                has_access = self._has_access_token(parsed) or self._access_admin(parsed)
                auth_required = bool(WEB_CONFIG.web_auth_enabled() or WEB_CONFIG.api_key()) and not has_access
                if auth_required:
                    access = server_access_info(include_auth_details=False)
                    self._write_json(ok({
                        "auth_required": True,
                        "server_access": access,
                        "web_auth": access.get("web_auth") or {},
                        "api_key": api_key_info(include_secret=False),
                        "transport": WEB_CONFIG.transport_info(),
                        "pipe_hub": PIPE_HUB.status(),
                        "qmt_log_language": WEB_CONFIG.qmt_log_language_info(),
                        "version": project_version_info(include_remote=False),
                    }))
                    return
                self._write_json(ok({
                    "default_account_id": configured_default_account_id(),
                    "default_account_type": configured_default_account_type(),
                    "default_account_key": configured_default_account_key(),
                    "default_bridge_id": DEFAULT_BRIDGE_ID,
                    "data_provider_account_id": WEB_CONFIG.data_provider_account_id(),
                    "data_provider_account_type": WEB_CONFIG.setup_info().get("data_provider_account_type") or "STOCK",
                    "data_provider_account_key": WEB_CONFIG.data_provider_account_key(),
                    "active_data_provider": active_data_provider_info(),
                    "bridges": WEB_CONFIG.bridges(),
                    "env_bridges": ENV_BRIDGES,
                    "account_pairs": WEB_CONFIG.account_pairs(),
                    "account_configs": WEB_CONFIG.account_configs(),
                    "setup": WEB_CONFIG.setup_info(),
                    "channels": bridge_channels(DEFAULT_BRIDGE_ID),
                    "reply_channel": CLIENTS.client_id,
                    "api_key": WEB_CONFIG.api_key_info(include_secret=True),
                    "server_access": server_access_info(include_auth_details=True),
                    "web_auth": WEB_CONFIG.web_auth_info(include_username=True),
                    "user_profile": user_profile_response(),
                    "transport": WEB_CONFIG.transport_info(),
                    "python_environment": WEB_CONFIG.python_environment_info(),
                    "qmt_login_dependencies": check_login_dependencies(),
                    "pipe_hub": PIPE_HUB.status(),
                    "log_cleanup": log_cleanup_info(),
                    "qmt_log_language": qmt_log_language_info(),
                    "version": project_version_info(include_remote=False),
                    "system_info": project_system_info(),
                }))
            elif parsed.path == "/api/apikey":
                self._write_json(ok(api_key_info()))
            elif parsed.path == "/api/server-access":
                self._write_json(ok(server_access_info()))
            elif parsed.path == "/api/tcp-listener":
                self._write_json(ok(tcp_listener_info()))
            elif parsed.path == "/api/user-profile":
                self._write_json(ok(user_profile_response()))
            elif parsed.path == "/api/transport":
                self._write_json(ok(transport_info()))
            elif parsed.path == "/api/pipe-hub":
                self._write_json(ok(pipe_hub_info()))
            elif parsed.path == "/api/credit/actions":
                self._write_json(ok(credit_actions_info()))
            elif parsed.path == "/api/order/actions":
                self._write_json(ok(order_actions_info()))
            elif parsed.path == "/api/web-auth/status":
                self._write_json(ok(web_auth_status(self._provided_web_token(parsed))))
            elif parsed.path == "/api/log-cleanup":
                self._write_json(ok(log_cleanup_info()))
            elif parsed.path == "/api/log-files":
                self._write_json(ok({"files": list_log_files(LOG_DIR, (query.get("date") or [time.strftime("%Y-%m-%d")])[0])}))
            elif parsed.path == "/api/log-file":
                self._write_json(ok(read_managed_log(LOG_DIR, (query.get("name") or [""])[0])))
            elif parsed.path == "/api/qmt-log-language":
                self._write_json(ok(qmt_log_language_info()))
            elif parsed.path == "/api/qmt-scripts/source":
                raw_names = []
                for key in ("name", "names", "script"):
                    for value in query.get(key) or []:
                        raw_names.extend(part.strip() for part in str(value).split(",") if part.strip())
                if not raw_names:
                    raise ValueError("QMT script name is required")
                self._write_json(ok({"scripts": qmt_entry_script_sources(raw_names)}))
            elif parsed.path == "/api/tests/source":
                raw_names = []
                for key in ("name", "names", "script", "test"):
                    for value in query.get(key) or []:
                        raw_names.extend(part.strip() for part in str(value).split(",") if part.strip())
                include_source = parse_bool((query.get("source") or ["1"])[0])
                self._write_json(ok({
                    "root": "cfquant/tests",
                    "tests": test_source_catalog(raw_names or None, include_source=include_source),
                }))
            elif parsed.path == "/api/updates/status":
                bridge_id = normalize_bridge_id((query.get("bridge_id") or [DEFAULT_BRIDGE_ID])[0])
                repo_url = (query.get("repo_url") or query.get("url") or [""])[0]
                ref = (query.get("ref") or query.get("branch") or query.get("tag") or [""])[0]
                self._write_json(ok(bridge_update_status(bridge_id, repo_url=repo_url, ref=ref)))
            elif parsed.path == "/api/project-updates/progress":
                self._write_json(ok(PROJECT_UPDATER.operation_status()))
            elif parsed.path == "/api/project-updates/status":
                repo_url = (query.get("repo_url") or query.get("url") or [""])[0]
                ref = (query.get("ref") or query.get("branch") or query.get("tag") or [""])[0]
                include_remote = parse_bool((query.get("remote") or ["1"])[0])
                self._write_json(ok(project_update_status(
                    repo_url=repo_url,
                    ref=ref,
                    include_remote=include_remote,
                    force=parse_bool((query.get("force") or ["0"])[0]),
                )))
            elif parsed.path == "/api/version":
                include_remote = parse_bool((query.get("remote") or ["1"])[0])
                force = parse_bool((query.get("force") or ["0"])[0])
                repo_url = (query.get("repo_url") or query.get("url") or [""])[0]
                ref = (query.get("ref") or query.get("branch") or query.get("tag") or [""])[0]
                bridge_id = (query.get("bridge_id") or [""])[0]
                probe_qmt_values = query.get("probe_qmt")
                if probe_qmt_values is None:
                    probe_qmt_values = query.get("qmt")
                probe_qmt = parse_bool(probe_qmt_values[0]) if probe_qmt_values else None
                version_info = project_version_info(
                    include_remote=include_remote,
                    force=force,
                    repo_url=repo_url,
                    ref=ref,
                    bridge_id=bridge_id,
                    force_remote=parse_bool((query.get("force_remote") or ["0"])[0]),
                    probe_qmt=probe_qmt,
                )
                version_info["system_info"] = project_system_info(version_info)
                self._write_json(ok(version_info))
            elif parsed.path == "/api/diagnostics/quotes/status":
                self._write_json(ok(LATENCY_QUOTES.status()))
            elif parsed.path == "/api/diagnostics/quotes/latest":
                self._write_json(ok({"events": LATENCY_QUOTES.latest(
                    since=int((query.get("since") or ["0"])[0]),
                    limit=max(1, min(120, int((query.get("limit") or ["20"])[0]))),
                    subscribe_id=(query.get("subscribe_id") or [""])[0])}))
            elif parsed.path == "/api/quotes/status":
                self._write_json(ok(quote_status()))
            elif parsed.path == "/api/quotes/latest":
                since = int((query.get("since") or ["0"])[0] or 0)
                limit = int((query.get("limit") or ["200"])[0] or 200)
                subscribe_id = (query.get("subscribe_id") or [""])[0]
                self._write_json(ok({
                    "events": QUOTES.latest(since=since, limit=limit, subscribe_id=subscribe_id),
                    "status": QUOTES.status(),
                }))
            elif parsed.path == "/api/tcp":
                self._write_json(ok(tcp_status()))
            elif parsed.path == "/api/status":
                account_id = str((query.get("account_id") or [""])[0] or "").strip()
                account_type = normalize_account_type((query.get("account_type") or [configured_default_account_type()])[0])
                account_key = str((query.get("account_key") or [""])[0] or "").strip()
                bridge_id = resolve_bridge_id(
                    account_id=account_id,
                    account_type=account_type,
                    account_key=account_key,
                    bridge_id=(query.get("bridge_id") or [""])[0],
                )
                bridge_config(bridge_id)
                self._write_json(ok(
                    account_route_status(account_id, bridge_id=bridge_id, account_type=account_type, account_key=account_key)
                    if account_id else STATUS_MONITOR.latest(bridge_id=bridge_id)
                ))
            elif parsed.path == "/api/monitor":
                self._write_json(ok(TRADING_MONITOR.query(
                    start=(query.get("start") or [None])[0],
                    end=(query.get("end") or [None])[0],
                    bridge_id=(query.get("bridge_id") or [""])[0],
                    account_id=(query.get("account_id") or [""])[0],
                    account_type=(query.get("account_type") or [""])[0],
                    kind=(query.get("kind") or [""])[0],
                    page=(query.get("page") or [1])[0],
                )))
            elif parsed.path == "/api/monitor/buffers":
                from .buffer_settings import load_settings, system_performance
                self._write_json(ok(dict(configured=load_settings(),
                    current=system_performance(pipe_hub_info(), TRADING_MONITOR.health()))))
            elif parsed.path == "/api/monitor/channel-load":
                from .channel_load import load_report
                parent = int(os.environ.get("CFQUANT_CENTER_PARENT_PID") or 0)
                self._write_json(ok(load_report(PIPE_HUB._read_status_file(), parent)))
            elif parsed.path == "/api/monitor/runtime":
                self._write_json(ok(TRADING_MONITOR.query_runtime(
                    start=(query.get("start") or [None])[0],
                    end=(query.get("end") or [None])[0],
                    bridge_id=(query.get("bridge_id") or [""])[0],
                    mode=(query.get("mode") or [""])[0],
                    limit=(query.get("limit") or [5000])[0],
                    minutes=(query.get("minutes") or [None])[0],
                )))
            elif parsed.path == "/api/monitor/settings":
                refresh_monitor_accounts()
                self._write_json(ok(TRADING_MONITOR.settings()))
            elif parsed.path == "/api/monitor/notifications":
                self._write_json(ok(MONITOR_NOTIFICATIONS.settings()))
            elif parsed.path == "/api/qmt/processes":
                qmt_dir = (query.get("qmt_dir") or query.get("path") or [""])[0]
                self._write_json(ok(qmt_process_snapshot(qmt_dir)))
            elif parsed.path == "/api/qmt/python-runtime":
                self._write_json(ok(qmt_python_runtime_status({
                    "qmt_dir": (query.get("qmt_dir") or query.get("path") or [""])[0],
                    "account_id": (query.get("account_id") or [""])[0],
                    "runtime": (query.get("runtime") or ["py312"])[0],
                    "refresh": parse_bool((query.get("refresh") or ["1"])[0]),
                })))
            elif parsed.path == "/api/qmt/python-runtime/jobs":
                job_id = str((query.get("job_id") or [""])[0] or "").strip()
                if not job_id:
                    raise ValueError("job_id is required")
                snapshot = _qmt_python_job_snapshot(job_id)
                if snapshot is None:
                    self._write_json(fail("job not found", 404), status=404)
                else:
                    self._write_json(ok(snapshot))
            elif parsed.path == "/api/bindings/status":
                self._write_json(ok(binding_status_snapshot()))
            elif parsed.path == "/api/account-config/proxy":
                selector = {
                    key: (query.get(key) or [""])[0]
                    for key in ("account_id", "account_type", "bridge_id", "account_key")
                }
                row = account_config_for_request(selector)
                self._write_json(ok({"account": row, "proxy": row.get("qmt_proxy") or {}}))
            elif parsed.path == "/api/callbacks":
                account_id = (query.get("account_id") or [""])[0]
                account_type = normalize_account_type((query.get("account_type") or ["STOCK"])[0]) if query.get("account_type") else ""
                account_key = str((query.get("account_key") or [""])[0] or "").strip()
                bridge_id = resolve_bridge_id(
                    account_id=account_id,
                    account_type=account_type or None,
                    account_key=account_key,
                    bridge_id=(query.get("bridge_id") or [""])[0],
                )
                bridge = bridge_config(bridge_id)
                since = int((query.get("since") or ["0"])[0] or 0)
                limit = int((query.get("limit") or ["200"])[0] or 200)
                event_name = (query.get("event") or [""])[0]
                event_prefix = (query.get("event_prefix") or [""])[0]
                job_id = (query.get("job_id") or [""])[0]
                self._write_json(ok({
                    "bridge_id": bridge_id,
                    "account_id": account_id,
                    "account_type": account_type,
                    "account_key": account_key,
                    "channel": bridge["channels"]["callback"],
                    "event": event_name,
                    "event_prefix": event_prefix,
                    "job_id": job_id,
                    "events": CALLBACKS.latest(
                        since=since,
                        limit=limit,
                        bridge_id=bridge_id,
                        account_id=account_id,
                        account_type=account_type,
                        account_key=account_key,
                        event_name=event_name,
                        event_prefix=event_prefix,
                        job_id=job_id,
                    ),
                }))
            elif parsed.path == "/api/account":
                account_request_started = time.perf_counter()
                account_id = (query.get("account_id") or [configured_default_account_id()])[0]
                account_type = normalize_account_type((query.get("account_type") or [configured_default_account_type()])[0])
                account_key = str((query.get("account_key") or [""])[0] or "").strip()
                bridge_id = resolve_bridge_id(
                    account_id=account_id,
                    account_type=account_type,
                    account_key=account_key,
                    bridge_id=(query.get("bridge_id") or [""])[0],
                )
                bridge_config(bridge_id)
                channel = (query.get("channel") or ["normal"])[0]
                sections = parse_sections((query.get("sections") or [""])[0])
                force = parse_bool((query.get("force") or ["0"])[0])
                subscribe = parse_bool((query.get("subscribe") or ["1"])[0])
                timeout = request_timeout_value(
                    (query.get("timeout") or [""])[0],
                    default=ACCOUNT_QUERY_TIMEOUT_SECONDS,
                    maximum=max(ACCOUNT_QUERY_TIMEOUT_SECONDS, 180.0),
                )
                account_result = ACCOUNT_CACHE.get_market_routed(
                    bridge_id,
                    channel,
                    account_id,
                    sections,
                    force=force,
                    subscribe=subscribe,
                    account_type=account_type,
                    account_key=account_key,
                    timeout=timeout,
                )
                cache_meta = account_result.setdefault("cache", {})
                cache_meta["response_latency_ms"] = round(
                    (time.perf_counter() - account_request_started) * 1000,
                    2,
                )
                self._write_json(ok(account_result))
            else:
                self._write_json(fail("not found", 404), status=404)
        except Exception as e:
            self._write_json(fail(e, 400), status=400)

    def _handle_ws_callbacks(self, parsed):
        if not self._authorized(parsed):
            self.send_response(401)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(fail("invalid credentials", 401), ensure_ascii=False).encode("utf-8"))
            return
        key = self.headers.get("Sec-WebSocket-Key")
        upgrade = (self.headers.get("Upgrade") or "").lower()
        if upgrade != "websocket" or not key:
            self.send_response(400)
            self.end_headers()
            return
        accept = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
        ).decode("ascii")
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()

        query = urllib.parse.parse_qs(parsed.query)
        account_id = (query.get("account_id") or [""])[0]
        account_type = normalize_account_type((query.get("account_type") or ["STOCK"])[0]) if query.get("account_type") else ""
        account_key = str((query.get("account_key") or [""])[0] or "").strip()
        event_name = (query.get("event") or [""])[0]
        event_prefix = (query.get("event_prefix") or [""])[0]
        job_id = (query.get("job_id") or [""])[0]
        bridge_id = resolve_bridge_id(
            account_id=account_id,
            account_type=account_type or None,
            account_key=account_key,
            bridge_id=(query.get("bridge_id") or [""])[0],
        ) if account_id or account_key or query.get("bridge_id") else ""
        client = WebSocketCallbackClient(
            self.request,
            bridge_id=bridge_id,
            account_id=account_id,
            account_type=account_type,
            account_key=account_key,
            event_name=event_name,
            event_prefix=event_prefix,
            job_id=job_id,
        )
        WS_CALLBACKS.add(client)
        safe_print(
            "websocket callbacks connected bridge=%s account=%s event=%s prefix=%s job=%s clients=%s"
            % (bridge_id or "*", account_id or "*", event_name or "*", event_prefix or "*", job_id or "*", WS_CALLBACKS.count())
        )
        try:
            client.send_json({
                "type": "hello",
                "channel": "callbacks",
                "bridge_id": bridge_id,
                "account_id": account_id,
                "account_type": account_type,
                "account_key": account_key,
                "event": event_name,
                "event_prefix": event_prefix,
                "job_id": job_id,
                "clients": WS_CALLBACKS.count(),
            })
            cached_events = CALLBACKS.latest(
                since=0,
                limit=100,
                bridge_id=bridge_id,
                account_id=account_id,
                account_type=account_type,
                account_key=account_key,
                event_name=event_name,
                event_prefix=event_prefix,
                job_id=job_id,
            )
            for event in cached_events:
                client.send_json({
                    "type": "callback",
                    "channel": "callbacks",
                    "cached": True,
                    "event": event,
                })
            self.request.settimeout(30)
            while client.alive:
                frame = self._read_ws_frame()
                if frame is None:
                    continue
                opcode, payload = frame
                if opcode == 0x8:
                    break
                if opcode == 0x9:
                    self._send_ws_control(0xA, payload, client=client)
        except Exception as e:
            safe_print("websocket callbacks closed: %s" % e)
        finally:
            WS_CALLBACKS.remove(client)
            self.close_connection = True

    def _handle_ws_quotes(self, parsed):
        diagnostic = parsed.path == "/ws/diagnostics/quotes"
        manager = WS_LATENCY_QUOTES if diagnostic else WS_QUOTES
        store = LATENCY_QUOTES if diagnostic else QUOTES
        if not self._authorized(parsed):
            self.send_response(401)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps(fail("invalid credentials", 401), ensure_ascii=False).encode("utf-8"))
            return
        key = self.headers.get("Sec-WebSocket-Key")
        upgrade = (self.headers.get("Upgrade") or "").lower()
        if upgrade != "websocket" or not key:
            self.send_response(400)
            self.end_headers()
            return
        accept = base64.b64encode(
            hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
        ).decode("ascii")
        self.send_response(101)
        self.send_header("Upgrade", "websocket")
        self.send_header("Connection", "Upgrade")
        self.send_header("Sec-WebSocket-Accept", accept)
        self.end_headers()

        query = urllib.parse.parse_qs(parsed.query)
        subscribe_id = (query.get("subscribe_id") or [""])[0]
        client = WebSocketQuoteClient(self.request, subscribe_id=subscribe_id)
        manager.add(client)
        safe_print(
            "websocket quotes connected subscribe_id=%s clients=%s"
            % (subscribe_id or "*", manager.count())
        )
        try:
            client.send_json({
                "type": "hello",
                "channel": "quotes",
                "subscribe_id": subscribe_id,
                "clients": manager.count(),
                "status": store.status(),
            })
            with store._lock:
                single = (store._subscriptions.get(subscribe_id) or {}).get("kind") == "quote"
            if diagnostic or single:
                for event in store.latest(limit=1, subscribe_id=subscribe_id):
                    client.send_json({"type": "quote", "event": event})
            self.request.settimeout(30)
            while client.alive:
                frame = self._read_ws_frame()
                if frame is None:
                    continue
                opcode, payload = frame
                if opcode == 0x8:
                    break
                if opcode == 0x9:
                    self._send_ws_control(0xA, payload, client=client)
        except Exception as e:
            safe_print("websocket quotes closed: %s" % e)
        finally:
            manager.remove(client)
            self.close_connection = True

    def _read_ws_frame(self):
        try:
            header = self._recv_ws_bytes(2, allow_idle=True)
            if header is None:
                return None
            if not header:
                return 0x8, b""
            b1, b2 = header[0], header[1]
            opcode = b1 & 0x0F
            masked = b2 & 0x80
            length = b2 & 0x7F
            if length == 126:
                raw_length = self._recv_ws_bytes(2)
                if not raw_length:
                    return 0x8, b""
                length = int.from_bytes(raw_length, "big")
            elif length == 127:
                raw_length = self._recv_ws_bytes(8)
                if not raw_length:
                    return 0x8, b""
                length = int.from_bytes(raw_length, "big")
            mask = self._recv_ws_bytes(4) if masked else b""
            if masked and not mask:
                return 0x8, b""
            payload = self._recv_ws_bytes(length) if length else b""
            if length and not payload:
                return 0x8, b""
            if masked:
                payload = bytes(byte ^ mask[index % 4] for index, byte in enumerate(payload))
            return opcode, payload
        except socket.timeout:
            return None

    def _recv_ws_bytes(self, length, allow_idle=False):
        remaining = int(length or 0)
        chunks = []
        while remaining > 0:
            try:
                chunk = self.request.recv(remaining)
            except socket.timeout:
                if allow_idle and not chunks:
                    return None
                raise
            if not chunk:
                return b""
            chunks.append(chunk)
            remaining -= len(chunk)
        return b"".join(chunks)

    def _send_ws_control(self, opcode, payload=b"", client=None):
        payload = payload or b""
        length = len(payload)
        if length > 125:
            payload = payload[:125]
            length = 125
        frame = bytes([0x80 | opcode, length]) + payload
        if client is not None:
            client.send_frame(frame)
        else:
            self.request.sendall(frame)

    def _serve_static(self, path):
        from cfquant.web_view import serve_static
        serve_static(self, path, read_static_asset, PUBLIC_AI_DOCUMENT_PATHS,
                     enabled=os.environ.get("CFQUANT_WEB_ENABLED", "1") != "0")

    def _serve_runtime_media(self, path):
        path = posixpath.normpath(urllib.parse.unquote(path or ""))
        if not path.startswith(AVATAR_UPLOAD_URL_PREFIX):
            self._write_json(fail("not found", 404), status=404)
            return
        filename = posixpath.basename(path)
        if not filename or filename != path[len(AVATAR_UPLOAD_URL_PREFIX):] or not re.match(r"^[A-Za-z0-9_.-]+$", filename):
            self._write_json(fail("forbidden", 403), status=403)
            return
        if os.path.splitext(filename)[1].lower() not in AVATAR_UPLOAD_EXTENSIONS:
            self._write_json(fail("forbidden", 403), status=403)
            return
        full_path = os.path.abspath(os.path.join(RUNTIME_AVATAR_DIR, filename))
        avatar_root = os.path.abspath(RUNTIME_AVATAR_DIR)
        if os.path.commonpath([avatar_root, full_path]) != avatar_root:
            self._write_json(fail("forbidden", 403), status=403)
            return
        if not os.path.isfile(full_path):
            self._write_json(fail("not found", 404), status=404)
            return
        content_type = mimetypes.guess_type(full_path)[0] or "application/octet-stream"
        with open(full_path, "rb") as f:
            data = f.read()
        try:
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError, OSError) as e:
            safe_print("client disconnected while writing media response: %s" % e)

    def _write_json(self, payload, status=200, extra_headers=None):
        audit_id = getattr(self, "_access_audit_id", None)
        if audit_id and not getattr(self, "_access_audit_done", False):
            self._access_audit_done = True
            try:
                # Record request completion, not fills. Keep only bounded order
                # identifiers; never serialize full responses containing secrets.
                data = payload.get("data") if isinstance(payload, dict) else None
                from cfquant.api_access import audit_result
                result_summary = audit_result(data) if isinstance(data, dict) else {}
                ACCESS_KEYS.finish_audit(audit_id, status, payload.get("code", ""), result_summary,
                                         business_ok=payload.get("ok", False))
            except Exception:
                payload = {"ok": False, "code": "audit_write_failed",
                           "error": "操作结果的审计写入失败，操作可能已执行，请核对委托，勿重复提交"}
                status = 503
        if getattr(self, "_scoped_key", None) or getattr(self, "path", "").split("?", 1)[0].startswith("/api/access-keys"):
            extra_headers = list(extra_headers or []) + [("Cache-Control", "no-store")]
        started = time.perf_counter()
        raw = web_json_bytes(payload)
        encoded_ms = (time.perf_counter() - started) * 1000
        try:
            self.send_response(status)
            self._send_cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Server-Timing", "web_json;dur=%.3f" % encoded_ms)
            for key, value in extra_headers or []:
                self.send_header(str(key), str(value))
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        except (BrokenPipeError, ConnectionAbortedError, ConnectionResetError, OSError) as e:
            safe_print("client disconnected while writing json response: %s" % e)

    def log_message(self, fmt, *args):
        message = fmt % args
        message = re.sub(r"([?&](?:apikey|api_key|web_token|web_auth_token)=)[^&\s\"]+", r"\1[REDACTED]", message, flags=re.I)
        message = re.sub(r"cfqm_[A-Za-z0-9_-]+", "[REDACTED]", message)
        safe_print("%s %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), message))

    def _send_cors_headers(self):
        origin = self.headers.get("Origin") or ""
        if origin and self._request_allowed():
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        elif not origin:
            self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header(
            "Access-Control-Allow-Headers",
            "Content-Type, X-API-Key, X-CFQUANT-WEB-TOKEN, X-CFQuant-Internal-Key, Authorization",
        )
        self.send_header("Access-Control-Max-Age", "600")


def spawn_reloaded_web_server(reload_request):
    reload_request = reload_request or {}
    host = str(
        reload_request.get("host")
        or WEB_BOUND_HOST
        or os.environ.get("CFQUANT_WEB_HOST")
        or ("0.0.0.0" if WEB_CONFIG.allow_remote() else "127.0.0.1")
    ).strip()
    fallback_port = WEB_BOUND_PORT or WEB_CONFIG.web_port()
    try:
        port = normalize_web_port(reload_request.get("port") or fallback_port, default=fallback_port, strict=True)
    except Exception:
        port = fallback_port
    restart_script = os.path.join(BASE_DIR, "restart_cfquant.bat")
    hidden_batch_runner = os.path.join(BASE_DIR, "cfquant", "launcher", "run_hidden_batch.vbs")
    use_restart_script = (os.name == "nt" and os.path.isfile(restart_script)
                          and not os.environ.get("CFQUANT_MANAGEMENT_TOKEN_FILE"))
    if use_restart_script:
        # WScript starts the batch through a hidden cmd host. This prevents
        # every nested PowerShell/cmd helper in restart_cfquant.bat from
        # flashing a console window during a Web update.
        if os.path.isfile(hidden_batch_runner):
            command = ["wscript.exe", hidden_batch_runner, restart_script]
        else:
            command = ["cmd.exe", "/d", "/c", "call", restart_script, "--no-pause"]
    else:
        command = [runtime_python_executable(), os.path.join(BASE_DIR, "cfquant_web_server.py")]
    if host and not use_restart_script:
        command.extend(["--host", host])
    if port and not use_restart_script:
        command.extend(["--port", str(port)])
    env = os.environ.copy()
    env.pop("CFQUANT_CENTER_PARENT_PID", None)
    if host:
        env["CFQUANT_WEB_HOST"] = host
        env[WEB_RELOAD_WAIT_HOST_ENV] = host
    if port:
        env["CFQUANT_WEB_PORT"] = str(port)
        env[WEB_RELOAD_WAIT_PORT_ENV] = str(port)
    env.setdefault(WEB_RELOAD_WAIT_SECONDS_ENV, str(WEB_RELOAD_WAIT_DEFAULT_SECONDS))
    if use_restart_script:
        env["CFQUANT_RESTART_NO_PAUSE"] = "1"
        env["CFQUANT_START_NO_PAUSE"] = "1"
    creationflags = 0
    if os.name == "nt":
        creationflags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        creationflags |= getattr(subprocess, "DETACHED_PROCESS", 0)
        creationflags |= getattr(subprocess, "CREATE_NO_WINDOW", 0)
    popen_kwargs = {"close_fds": False if os.name == "nt" else True, "env": env}
    if os.name == "nt":
        popen_kwargs["creationflags"] = creationflags
        hidden_kwargs = _hidden_subprocess_kwargs()
        popen_kwargs.update(hidden_kwargs)
        popen_kwargs["creationflags"] = creationflags | int(hidden_kwargs.get("creationflags") or 0)
    safe_print(
        "cfquant web reload spawning next process url=%s host=%s port=%s"
        % (reload_request.get("next_url") or "", host, port)
    )
    reload_log = None
    try:
        try:
            reload_log = open(os.path.join(LOG_COMPONENT_DIRS["startup"], "cfquant_web_reload.log"), "ab")
        except Exception:
            reload_log = None
        process = subprocess.Popen(
            command,
            cwd=BASE_DIR if use_restart_script else (STATE_DIR if os.path.isdir(STATE_DIR) else BASE_DIR),
            stdin=subprocess.DEVNULL,
            stdout=reload_log or subprocess.DEVNULL,
            stderr=reload_log or subprocess.DEVNULL,
            **popen_kwargs
        )
        safe_print("cfquant web reload spawned pid=%s" % process.pid)
        return {"pid": process.pid, "command": command}
    except Exception as e:
        safe_print("cfquant web reload spawn failed: %s" % e)
        return {"error": str(e), "command": command}
    finally:
        if reload_log:
            try:
                reload_log.close()
            except Exception:
                pass


def main(argv=None):
    from cfquant.center_runtime import worker_main
    return worker_main(sys.modules[__name__], argv)


if __name__ == "__main__":
    raise SystemExit(main())
