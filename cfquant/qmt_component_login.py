"""Explicit QMT component login (Windows, Qt 5.6.2 / 5.15.2 x64).

Run with --binding NAME. Password is requested only if needed, using --prompt
or stdin. This tool never starts/stops QMT; it replaces the login form contents.
The web auto-start service also uses login_running_qmt after starting a process.
"""

from .diagnostic_context import VersionedErrorMixin
import argparse
import getpass
import inspect
import json
from pathlib import Path
import sys
import time

from .qmt_native_worker import (
    IsolatedLoginBackend, QmtAutomationCancelled, QmtAutomationError,
    QmtLoginUnsupported, verify_environment_isolated,
)


LOGIN_QT_VERSIONS = frozenset(((5, 6, 2, 0), (5, 15, 2, 0)))


def _qt_version_tuple(info):
    return (info["FileVersionMS"] >> 16, info["FileVersionMS"] & 0xffff,
            info["FileVersionLS"] >> 16, info["FileVersionLS"] & 0xffff)


def _validate_login_modules(directory, modules):
    """Reject mixed installation paths before interpreting native Qt objects."""
    for name in ("Qt5Core.dll", "Qt5Widgets.dll", "LoginDialog.dll"):
        loaded = modules.get(name)
        if not loaded:
            raise QmtNotReady("QMT login modules are still loading")
        if Path(loaded).resolve() != (Path(directory) / name).resolve():
            raise QmtAutomationError("QMT 已加载的 %s 不属于当前绑定目录，请正常退出并重启此绑定 QMT" % name)


def _validate_loaded_qt(expected, actual):
    if actual != expected:
        raise QmtAutomationError(
            "QMT 已加载 Qt %s，磁盘组件为 Qt %s，版本不一致；请正常退出并重启此绑定 QMT"
            % (actual, expected))


class QmtNotReady(VersionedErrorMixin, RuntimeError):
    pass


class QmtProcessExited(VersionedErrorMixin, RuntimeError):
    pass


def verify_environment(directory, executable_path=None):
    """Validate dependencies and native ABI before stopping a running terminal."""
    verify_environment_isolated(directory, executable_path=executable_path)


def _verify_environment_native(directory, *, strategy=False, executable_path=None):
    """Only invoked inside the native worker or the standalone login CLI."""
    try:
        from .qmt_dependencies import LOGIN_MODULES, import_login_module
    except ImportError:
        from qmt_dependencies import LOGIN_MODULES, import_login_module
    modules = {name: import_login_module(name) for name in LOGIN_MODULES}
    win32api = modules["win32api"]
    directory = Path(directory)
    versions = {}
    for module in ("Qt5Core.dll", "Qt5Widgets.dll"):
        version = _qt_version_tuple(win32api.GetFileVersionInfo(str(directory / module), "\\"))
        versions[module] = version
        if strategy:
            if version[0] != 5:
                raise RuntimeError("QMT 策略检测需要兼容的 Qt 5 接口，当前组件 ABI 不受支持")
    if not strategy and len(set(versions.values())) != 1:
        raise QmtAutomationError("QMT 的 Qt5Core.dll 与 Qt5Widgets.dll 版本不一致，请先完成客户端更新后重试")
    executable = Path(executable_path) if executable_path else directory / "XtItClient.exe"
    with executable.open("rb") as stream:
        stream.seek(0x3C)
        offset = int.from_bytes(stream.read(4), "little")
        stream.seek(offset + 4)
        if int.from_bytes(stream.read(2), "little") != 0x8664:
            raise RuntimeError("QMT 原生组件操作需要 64 位客户端")
    if not strategy and versions["Qt5Core.dll"] not in LOGIN_QT_VERSIONS:
        raise QmtLoginUnsupported(
            "QMT 自动登录暂不支持 Qt5Core.dll 的 Qt %s；已适配 Qt 5.6.2、5.15.2 x64。"
            "请在 QMT 中手动登录。" % ".".join(map(str, versions["Qt5Core.dll"])))
    return {"qt_version": ".".join(map(str, versions["Qt5Core.dll"][:3]))}


def auto_login(backend, password_provider, *, retry_not_ready=False, login_account=None,
               should_cancel=lambda: False, on_wait=lambda phase: None):
    """Wait through startup/update when managed, and submit the credential once.

    Readiness retries never force a disabled button. After submission, a timeout
    only renews observation: it is not evidence that another submission is safe.
    """
    attempts = []
    password_requested = False
    captcha_attempted = False
    captcha_solved = False

    def solve_captcha_once():
        """Best-effort native captcha extraction; never guesses a code."""
        nonlocal captcha_attempted, captcha_solved
        if captcha_attempted:
            return False
        captcha_attempted = True
        solver = getattr(backend, "solve_captcha", None)
        if not callable(solver):
            return False
        try:
            solved = solver()
        except Exception:
            return False
        if isinstance(solved, dict):
            captcha_solved = bool(solved.get("solved"))
        else:
            captcha_solved = bool(solved)
        return captcha_solved

    def result(outcome):
        if outcome in ("logged_in", "already_logged_in"):
            complete = getattr(backend, "complete_login", None)
            if callable(complete):
                details = complete()
                if details and not details.get("ready", False):
                    return {"outcome": details.get("outcome", "trading_account_not_ready"),
                            "login_succeeded": False, "platform_logged_in": True,
                            "account_login": details, "attempts": attempts,
                            "password_requested": password_requested}
        return {"outcome": outcome, "login_succeeded": outcome in ("logged_in", "already_logged_in"),
                "attempts": attempts, "password_requested": password_requested}

    while True:
        if should_cancel():
            return result("cancelled")
        if backend.already_logged_in():
            if login_account is not None:
                backend.select_account(login_account)
            return result("already_logged_in")
        state = backend.state()
        if state.get("notice") == "challenge":
            if captcha_solved:
                state["notice"] = None
            elif solve_captcha_once():
                on_wait("captcha_solved")
                continue
            else:
                return result("challenge")
        if state.get("notice") == "network_error":
            return result("network_error")
        if not state.get("busy"):
            if not password_requested or not state.get("has_password"):
                if not password_requested:
                    if state.get("notice") == "credential_error":
                        backend.acknowledge_failure()
                    if login_account is not None:
                        backend.select_account(login_account, replace=True)
                if should_cancel():
                    return result("cancelled")
                password_requested = True
                password = password_provider()
                if not password:
                    return result("password_required")
                try:
                    backend.fill(password)
                finally:
                    password = None
                state = backend.state()
            if state.get("login_enabled") and not state.get("busy"):
                if should_cancel():
                    return result("cancelled")
                try:
                    backend.submit()
                except QmtNotReady:
                    # The button can become disabled between status and submit.
                    pass
                else:
                    attempts.append("provided")
                    break
        if not retry_not_ready:
            return result("login_not_ready")
        on_wait("waiting_ready")
        time.sleep(0.5)

    on_wait("logging_in")
    while True:
        if should_cancel():
            return result("cancelled")
        outcome = backend.wait_outcome()
        if outcome == "challenge":
            if not captcha_solved:
                solve_captcha_once()
            if captcha_solved:
                try:
                    backend.submit()
                except QmtNotReady:
                    pass
                else:
                    attempts.append("captcha")
                    on_wait("logging_in")
                    continue
        if outcome != "timeout" or not retry_not_ready:
            return result(outcome)
        on_wait("logging_in")
        time.sleep(0.5)


def select_binding(config_path, name):
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    rows = config.get("account_configs") or {}
    rows = rows.values() if isinstance(rows, dict) else rows
    matches = [row for row in rows if row.get("display_name") == name]
    if len(matches) != 1:
        raise ValueError("Expected exactly one binding with that display name")
    root = Path(matches[0]["qmt_dir"]).resolve()
    for directory in (root, root / "bin.x64"):
        if (directory / "XtItClient.exe").is_file():
            return matches[0], directory
    raise ValueError("Binding directory does not contain XtItClient.exe")


class QtLoginBackend:
    def __init__(self, directory, timeout=40, expected_pid=None, *, agent_extension="", strategy=False,
                 executable_path=None):
        try:
            from .qmt_dependencies import import_login_module
        except ImportError:
            from qmt_dependencies import import_login_module
        import psutil
        frida = import_login_module("frida")
        win32api = import_login_module("win32api")
        win32event = import_login_module("win32event")
        win32gui = import_login_module("win32gui")
        win32process = import_login_module("win32process")
        self.gui, self.process = win32gui, win32process
        self.timeout = timeout
        self.hwnd = None
        self.identity = None
        self.failure_hwnd = None
        self.session = None
        self.mutex = None
        self.messages = []
        self.login_environment = "live"
        self.trading_account = ""
        self.trading_account_type = "STOCK"
        self.should_cancel = lambda: False
        self.foreground_before = win32gui.GetForegroundWindow()
        expected = Path(executable_path or (directory / "XtItClient.exe")).resolve()
        matches = []
        for process in psutil.process_iter(["name"]):
            try:
                if (process.info["name"] or "").lower() == "xtitclient.exe" and Path(process.exe()).resolve() == expected:
                    matches.append(process)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        if not matches:
            if expected_pid is not None and not psutil.pid_exists(expected_pid):
                raise QmtProcessExited("QMT process exited")
            raise QmtNotReady("QMT process is not ready")
        if len(matches) != 1:
            raise RuntimeError("Expected exactly one running QMT for this binding directory")
        self.pid = matches[0].pid
        if expected_pid is not None and self.pid != expected_pid:
            raise RuntimeError("QMT process changed; stopping this login attempt")
        compatibility = _verify_environment_native(directory, strategy=strategy, executable_path=executable_path)
        self.mutex = win32event.CreateMutex(None, False, "Local\\CFQuantQmtComponentLogin_" + str(self.pid))
        acquired = win32event.WaitForSingleObject(self.mutex, 0)
        if acquired not in (0, 0x80):
            win32api.CloseHandle(self.mutex)
            self.mutex = None
            raise RuntimeError("Another component login is already running for this QMT")
        try:
            self.session = frida.attach(self.pid)
            modules = ["Qt5Core.dll", "Qt5Widgets.dll"]
            if not strategy:
                modules.append("LoginDialog.dll")
            readiness = self.session.create_script(
                "rpc.exports.ready = () => Object.fromEntries(%s.map(n => "
                "[n, Process.findModuleByName(n)?.path || null]));" % json.dumps(modules))
            readiness.load()
            ready = readiness.exports_sync.ready()
            readiness.unload()
            if not all(ready.values()):
                raise QmtNotReady("QMT login modules are still loading")
            if not strategy:
                _validate_login_modules(directory, ready)
            source = "" if strategy else Path(__file__).with_name("qmt_component_agent.js").read_text(encoding="utf-8")
            script = self.session.create_script(source + "\n" + agent_extension)
            script.on("message", lambda message, data: self.messages.append("agent_error") if message.get("type") == "error" else None)
            script.load()
            self.script, self.api = script, script.exports_sync
            if not strategy:
                _validate_loaded_qt(compatibility["qt_version"], self.api.compatibility()["qt_version"])
            self.existing_main = False
            self.main_hwnd = None
            for hwnd in self.windows():
                state = self.api.status(str(hwnd))["result"]
                if state.get("is_login"):
                    if self.hwnd is not None:
                        raise RuntimeError("Multiple login dialogs found")
                    self.hwnd = hwnd
                    self.identity = state["login_identity"]
                elif state.get("is_main"):
                    self.existing_main = True
                    self.main_hwnd = hwnd
            if self.hwnd is None and not self.existing_main:
                raise QmtNotReady("No supported login or main window found yet")
            self.minimized_before = bool(self.hwnd and self.gui.IsIconic(self.hwnd))
        except Exception:
            self.close()
            raise

    def windows(self):
        result = []
        def visit(hwnd, _):
            if self.process.GetWindowThreadProcessId(hwnd)[1] == self.pid and self.gui.IsWindowVisible(hwnd) and self.gui.GetClassName(hwnd).startswith("Qt"):
                result.append(hwnd)
        self.gui.EnumWindows(visit, None)
        return result

    def already_logged_in(self):
        if self.session.is_detached:
            raise QmtProcessExited("QMT automation session detached")
        if not self.existing_main or self.hwnd is not None:
            for hwnd in self.windows():
                if self.api.status(str(hwnd))["result"].get("is_main"):
                    self.existing_main, self.main_hwnd, self.hwnd = True, hwnd, None
                    break
        return self.existing_main and self.hwnd is None

    def state(self):
        state = self.api.status(str(self.hwnd))["result"]
        if not state.get("is_login") or state.get("login_identity") != self.identity:
            raise RuntimeError("Login window or selected account changed; stopping")
        state.pop("login_identity", None)
        for hwnd in self.windows():
            if hwnd != self.hwnd and hwnd != self.main_hwnd:
                kind = self.api.notice(str(hwnd))["result"].get("kind")
                if kind:
                    state["notice"] = kind
                    self.failure_hwnd = hwnd
                    break
        return state

    def select_account(self, account, replace=False):
        if self.already_logged_in():
            if account and not self.gui.GetWindowText(self.main_hwnd).startswith(account + " - "):
                raise RuntimeError("QMT 已登录的用户与配置的登录账号不一致，请重启该绑定 QMT")
            return
        if account and (replace or account != self.identity):
            self.api.selectaccount(str(self.hwnd), account, replace)
            self.identity = account
            # Managed login clears remembered contents even for the same user.
            self.api.fill(str(self.hwnd), "", False)

    def submit(self):
        state = self.state()
        if not state["has_password"] or not state["login_enabled"]:
            raise QmtNotReady("Login is not ready")
        if not self.api.submit(str(self.hwnd))["result"]["submitted"]:
            raise QmtNotReady("Login is not ready")

    def configure_login(self, environment="live", trading_account="", account_type="STOCK"):
        if environment not in ("simulation", "live"):
            raise ValueError("QMT 登录环境必须为 simulation 或 live")
        self.api.configurelogin(environment)
        self.login_environment = environment
        self.trading_account = str(trading_account or "")
        self.trading_account_type = str(account_type or "STOCK")
        self.trading_accounts = []

    def complete_login(self):
        if self.api.broker() != "guosen":
            return {"ready": True}
        expected = 1 if self.login_environment == "simulation" else 2
        if self.api.environment(str(self.main_hwnd), False) != expected:
            return {"ready": False, "outcome": "login_environment_unverified"}
        deadline = time.monotonic() + self.timeout
        accounts = getattr(self, "trading_accounts", None) or [
            {"account_id": self.trading_account, "account_type": self.trading_account_type}]
        for account in accounts:
            while True:
                if self.should_cancel():
                    return {"ready": False, "outcome": "cancelled"}
                result = self.api.completeaccount(str(self.main_hwnd), account["account_id"],
                                                 account["account_type"])["result"]
                if result.get("ready"):
                    break
                if result.get("outcome") != "trading_account_pending" or time.monotonic() >= deadline:
                    return dict(result, account_id=account["account_id"], account_type=account["account_type"])
                time.sleep(0.5)
        return result

    def solve_captcha(self):
        """Fill a captcha only when the native agent can read it exactly."""
        if self.session.is_detached or not self.hwnd:
            raise QmtProcessExited("QMT automation session detached")
        reader = getattr(self.api, "captchacode", None)
        if not callable(reader):
            return False
        response = reader(str(self.hwnd)) or {}
        if not isinstance(response, dict):
            return False
        result = response.get("result") or {}
        if not isinstance(result, dict):
            return False
        return bool(result.get("solved"))

    def fill(self, password):
        self.state()
        self.api.fill(str(self.hwnd), password, False)

    def wait_outcome(self):
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            if self.should_cancel():
                return "cancelled"
            if self.session.is_detached:
                raise QmtProcessExited("QMT automation session detached")
            windows = self.windows()
            for hwnd in windows:
                caption = self.gui.GetWindowText(hwnd)
                if self.identity and caption.startswith(self.identity + " - "):
                    if self.api.status(str(hwnd))["result"].get("is_main"):
                        self.main_hwnd = hwnd
                        if self.api.broker() == "guosen":
                            self.api.environment(str(hwnd), True)
                        return "logged_in"
            for hwnd in windows:
                if hwnd == self.hwnd:
                    try:
                        state = self.state()
                    except Exception:
                        if not self.gui.IsWindow(hwnd) or not self.gui.IsWindowVisible(hwnd):
                            continue
                        raise
                    kind = state.get("notice")
                    if not state["login_enabled"] and kind != "challenge":
                        continue
                else:
                    kind = self.api.notice(str(hwnd))["result"].get("kind")
                if kind:
                    self.failure_hwnd = hwnd
                    return kind
            time.sleep(0.5)
        # A slow connection is not evidence of a wrong password. Never resubmit.
        return "timeout"

    def acknowledge_failure(self):
        if self.failure_hwnd and self.failure_hwnd != self.hwnd:
            self.api.acknowledge(str(self.failure_hwnd))
        self.failure_hwnd = None

    def diagnostics(self):
        return dict(minimized_before=self.minimized_before,
                    foreground_before=self.foreground_before,
                    foreground_after=self.gui.GetForegroundWindow(),
                    script_errors=list(self.messages))

    def request_exit(self, account):
        """Ask the verified main window to save and exit, without terminating it."""
        if not account or not self.already_logged_in():
            raise QmtNotReady("QMT 尚未确认登录，无法自动完成首次初始化")
        self.select_account(account)
        self.gui.PostMessage(self.main_hwnd, 0x0010, 0, 0)  # WM_CLOSE
        return {"requested": True}

    def confirm_exit(self):
        for hwnd in self.windows():
            if hwnd != self.main_hwnd:
                try:
                    result = self.api.confirmexit(str(hwnd))["result"]
                except Exception:
                    # Native windows can disappear between enumeration and the
                    # GUI-thread call while the client is saving and exiting.
                    if not self.gui.IsWindow(hwnd):
                        continue
                    raise
                if result.get("confirmed"):
                    return result
        return {"confirmed": False}

    def close(self):
        try:
            from .qmt_dependencies import import_login_module
        except ImportError:
            from qmt_dependencies import import_login_module
        win32api = import_login_module("win32api")
        win32event = import_login_module("win32event")
        try:
            if self.session:
                self.session.detach()
                self.session = None
        finally:
            if self.mutex:
                win32event.ReleaseMutex(self.mutex)
                win32api.CloseHandle(self.mutex)
                self.mutex = None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binding", required=True)
    parser.add_argument("--config", type=Path, default=Path(__file__).resolve().parents[1] / "runtime/config/cfquant_web_config.json")
    parser.add_argument("--prompt", action="store_true", help="Read a needed password without echo; otherwise read one line of stdin")
    parser.add_argument("--timeout", type=float, default=40)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 120:
        parser.error("timeout must be between 1 and 120 seconds")
    row, directory = select_binding(args.config, args.binding)
    backend = IsolatedLoginBackend(directory, args.timeout)
    try:
        backend.configure_login((row.get("qmt_auto_login") or {}).get("login_environment", "live"),
                                row.get("account_id", ""), row.get("account_type", "STOCK"))
        backend.select_account((row.get("qmt_auto_login") or {}).get("login_account", ""), replace=True)
        def read_password():
            return getpass.getpass("QMT password (hidden): ") if args.prompt else sys.stdin.readline().rstrip("\r\n")
        result = auto_login(backend, read_password)
        result.update(binding=args.binding, process_id=backend.pid, **backend.diagnostics(),
                      input_method="Qt native methods; no keyboard/mouse input")
        output = json.dumps(result, ensure_ascii=False, indent=2)
        if args.report:
            args.report.write_text(output, encoding="utf-8")
        print(output)
        return 0 if result["outcome"] in ("logged_in", "already_logged_in") else 1
    finally:
        backend.close()


def login_running_qmt(directory, login_account="", password_provider=lambda: "", expected_pid=None,
                      startup_timeout=60, timeout=40, *, should_cancel=lambda: False,
                      on_wait=lambda phase: None, before_poll=lambda: None, executable_path=None,
                      on_challenge=None, challenge_retries=1, login_environment=None,
                      trading_account="", account_type="STOCK", trading_accounts=None):
    """Wait for QMT startup/updates and observe login until success or rejection.

    The web worker uses startup_timeout=None to wait while its process is alive.
    Cancellation stops waiting when that worker is disabled or superseded.
    """
    cancelled = should_cancel
    def should_cancel():
        if cancelled():
            return True
        before_poll()
        return cancelled()

    deadline = None if startup_timeout is None else time.monotonic() + startup_timeout
    current_pid = expected_pid
    challenge_count = 0
    all_attempts = []
    while True:
        backend = None
        while True:
            if should_cancel():
                return {"outcome": "cancelled", "login_succeeded": False, "attempts": all_attempts,
                        "challenge_restarts": challenge_count}
            try:
                backend_kwargs = dict(expected_pid=current_pid, should_cancel=should_cancel)
                if executable_path:
                    backend_kwargs["executable_path"] = executable_path
                backend = IsolatedLoginBackend(Path(directory), timeout, **backend_kwargs)
                current_pid = getattr(backend, "pid", None) or current_pid
                break
            except QmtAutomationCancelled:
                return {"outcome": "cancelled", "login_succeeded": False, "attempts": all_attempts,
                        "challenge_restarts": challenge_count}
            except QmtProcessExited:
                return {"outcome": "process_exited", "login_succeeded": False, "attempts": all_attempts,
                        "challenge_restarts": challenge_count}
            except QmtNotReady:
                if deadline is not None and time.monotonic() >= deadline:
                    return {"outcome": "startup_timeout", "login_succeeded": False, "attempts": all_attempts,
                            "challenge_restarts": challenge_count}
                on_wait("waiting_ready")
                time.sleep(0.5)
        try:
            backend.should_cancel = should_cancel
            if login_environment is not None or trading_account:
                backend.configure_login("live" if login_environment is None else login_environment, trading_account, account_type)
            if trading_accounts:
                backend.trading_accounts = trading_accounts
            result = auto_login(backend, password_provider, retry_not_ready=True, login_account=login_account,
                                should_cancel=should_cancel, on_wait=on_wait)
        except QmtAutomationCancelled:
            result = {"outcome": "cancelled", "login_succeeded": False, "attempts": []}
        except QmtProcessExited:
            result = {"outcome": "process_exited", "login_succeeded": False, "attempts": []}
        finally:
            backend.close()
        all_attempts.extend(result.get("attempts") or [])
        result["attempts"] = all_attempts
        result["challenge_restarts"] = challenge_count
        if result.get("outcome") != "challenge" or not callable(on_challenge):
            return result
        if challenge_count >= max(0, int(challenge_retries or 0)) or should_cancel():
            return result
        challenge_count += 1
        result["challenge_restarts"] = challenge_count
        on_wait("captcha_restart")
        try:
            args = (current_pid, challenge_count)
            try:
                signature = inspect.signature(on_challenge)
            except (TypeError, ValueError):
                signature = None
            if signature is not None:
                try:
                    signature.bind(*args)
                except TypeError:
                    # Check compatibility before calling: a TypeError inside a
                    # restart callback must never cause a second invocation.
                    signature.bind()
                    args = ()
            restart = on_challenge(*args)
        except Exception as error:
            result["challenge_restart_error"] = str(error)
            return result
        if not restart:
            return result
        if isinstance(restart, dict):
            current_pid = restart.get("pid") or restart.get("qmt_pid") or restart.get("process_id")
        else:
            current_pid = restart


if __name__ == "__main__":
    sys.exit(main())
