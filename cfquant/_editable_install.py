# -*- coding: utf-8 -*-
"""Bootstrap editable source installs for the local startup scripts."""

from __future__ import print_function

import os
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .qmt_dependencies import report_startup_dependencies
else:
    # The Windows launcher executes this file by path (``python
    # cfquant\\_editable_install.py``), so Python puts the package directory on
    # sys.path and leaves ``__package__`` empty.  Import through the package in
    # that mode as well; qmt_dependencies uses relative imports and cannot be
    # loaded as a top-level module.
    _PROJECT_ROOT = Path(__file__).resolve().parent.parent
    if str(_PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(_PROJECT_ROOT))
    from cfquant.qmt_dependencies import report_startup_dependencies


PACKAGE_NAME = "cfquant"
TOMLI_REQUIREMENT = "tomli>=1.1.0"
MIN_PIP_VERSION = (21, 3)
# pip 25.1 dropped Python 3.8. Only repair old installers; leave newer ones alone.
PIP_BOOTSTRAP_REQUIREMENT = "pip>=21.3,<25.1"


def startup_progress(message):
    if os.environ.get("CFQUANT_START_PROGRESS") == "1":
        print("[CFQUANT_STARTUP] " + json.dumps({"message": message}, ensure_ascii=True), flush=True)


def _hidden_subprocess_kwargs():
    """Prevent pip/version helper processes from flashing console windows on Windows."""
    if os.name != "nt":
        return {}
    kwargs = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}
    try:
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= getattr(subprocess, "STARTF_USESHOWWINDOW", 1)
        startupinfo.wShowWindow = getattr(subprocess, "SW_HIDE", 0)
        kwargs["startupinfo"] = startupinfo
    except Exception:
        pass
    return kwargs
DEFAULT_PIP_INDEX_URL = "https://pypi.tuna.tsinghua.edu.cn/simple"
DEFAULT_PIP_INDEX_URLS = (
    DEFAULT_PIP_INDEX_URL,
    "https://mirrors.aliyun.com/pypi/simple",
    "https://cfquant.org/wheels/simple/",
    "https://pypi.org/simple",
)
PIP_INDEX_URL_ENV = "CFQUANT_PIP_INDEX_URL"
INSTALLED_CHECK_CODE = (
    "import importlib.metadata as metadata\n"
    "metadata.distribution(%r)\n"
    "try:\n"
    "    from Crypto.Cipher import AES\n"
    "except ImportError:\n"
    "    from Cryptodome.Cipher import AES"
) % PACKAGE_NAME


def configure_stdio():
    os.environ.setdefault("PYTHONUTF8", "1")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def installed_check_args(python_exe=None):
    return [python_exe or sys.executable, "-c", INSTALLED_CHECK_CODE]


def pip_index_urls():
    """Use one index at a time; explicit private indexes never gain public fallbacks."""
    configured = os.environ.get("CFQUANT_PIP_INDEX_URLS")
    if configured is not None:
        values = re.split(r"[;,\s]+", configured.strip())
    else:
        primary = os.environ.get(PIP_INDEX_URL_ENV, os.environ.get("PIP_INDEX_URL"))
        if primary is not None:
            values = [primary.strip()]
        else:
            values = list(DEFAULT_PIP_INDEX_URLS)
    # An empty explicit setting delegates index selection to pip's own config.
    return list(dict.fromkeys(value for value in values if value)) or [None]


def pip_index_args():
    """Select the first configured source; failures are handled by the runner."""
    index_url = pip_index_urls()[0]
    return ["--index-url", index_url] if index_url else []


def _pip_install_commands(command):
    command = list(command)
    if command[1:4] != ["-m", "pip", "install"] or "--no-index" in command:
        return [command]
    # Limit connection waits; retain caller-provided pip timeout/retry options.
    for option, value in (("--timeout", "10"), ("--retries", "0")):
        if option not in command and not any(arg.startswith(option + "=") for arg in command):
            command[4:4] = [option, value]
    sources = pip_index_urls()
    if "--index-url" not in command:
        return [command]
    position = command.index("--index-url") + 1
    # Never replace an independently supplied source with automatic defaults.
    if command[position] != sources[0]:
        return [command]
    commands = []
    for source in sources:
        if source:
            attempt = list(command)
            attempt[position] = source
            commands.append(attempt)
    return commands or [command]


def _pip_source_label(command):
    if "--no-index" in command and "--find-links" in command:
        return "local wheelhouse"
    if "--index-url" not in command:
        return "pip configuration"
    value = urlsplit(command[command.index("--index-url") + 1])
    # Do not put authentication/query parameters from a custom URL in our log.
    return value.hostname or "configured index"


def _pip_source_failure(result):
    if result.get("timed_out"):
        return True
    output = (result.get("output") or "").lower()
    return any(marker in output for marker in (
        "could not fetch url", "connectionerror", "connection refused", "connection reset",
        "connection aborted", "newconnectionerror", "connecttimeout", "readtimeout",
        "timed out", "temporary failure in name resolution", "name or service not known",
        "getaddrinfo failed", "network is unreachable", "proxyerror", "sslerror",
        "certificate verify failed", "401 client error", "403 client error", "404 client error",
        "429 client error", "500 server error", "502 server error", "503 server error",
        "504 server error", "no matching distribution found", "could not find a version that satisfies",
    ))


def editable_install_args(project_root, python_exe=None, no_deps=False):
    # The caller runs pip with cwd=project_root; "." stays a separate argv item
    # and avoids cmd/path quoting problems in Windows Chinese directories.
    command = [
        python_exe or sys.executable,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-input",
    ]
    command.extend(pip_index_args())
    if no_deps:
        command.append("--no-deps")
    command.append("--editable")
    command.append(".")
    return command


def source_install_args(project_root, python_exe=None, no_deps=False):
    # Regular source installs are the compatibility fallback for old pip builds
    # that cannot do editable installs from pyproject-only projects.
    command = [
        python_exe or sys.executable,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-input",
    ]
    command.extend(pip_index_args())
    if no_deps:
        command.append("--no-deps")
    command.append(".")
    return command


def requirements_install_args(project_root, python_exe=None, packages=None):
    """Build the pip command used to install the project's runtime dependencies."""
    command = [
        python_exe or sys.executable,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-input",
    ]
    command.extend(pip_index_args())
    command.extend(packages if packages is not None else ["-r", "requirements.txt"])
    return command


def tomli_install_args(project_root=None, python_exe=None):
    """Build the bootstrap command needed before parsing TOML on old Python."""
    command = [
        python_exe or sys.executable,
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        "--no-input",
    ]
    command.extend(pip_index_args())
    command.append(TOMLI_REQUIREMENT)
    return command


def _output_tail(value, limit=6000):
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    text = str(value or "")
    if len(text) <= int(limit):
        return text
    return "...(output truncated)...\n" + text[-int(limit):]


def _run_pip_attempt(
    command,
    project_root,
    timeout=180.0,
    output_limit=6000,
    subprocess_kwargs=None,
):
    kwargs = {
        "cwd": str(project_root),
        "env": pip_environment(),
        "stdout": subprocess.PIPE,
        "stderr": subprocess.STDOUT,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": float(timeout),
    }
    kwargs.update(_hidden_subprocess_kwargs())
    if subprocess_kwargs:
        kwargs.update(dict(subprocess_kwargs))
    try:
        completed = subprocess.run(command, **kwargs)
        return {
            "ok": completed.returncode == 0,
            "returncode": completed.returncode,
            "timed_out": False,
            "output": _output_tail(getattr(completed, "stdout", ""), output_limit),
            "error": "",
        }
    except subprocess.TimeoutExpired as error:
        output = error.output if error.output is not None else error.stdout
        return {
            "ok": False,
            "returncode": None,
            "timed_out": True,
            "output": _output_tail(output, output_limit),
            "error": "pip command timed out",
        }
    except Exception as error:
        return {
            "ok": False,
            "returncode": None,
            "timed_out": False,
            "output": _output_tail(error, output_limit),
            "error": str(error),
        }


def _run_pip_with_sources(command, project_root, timeout=180.0, output_limit=6000, subprocess_kwargs=None):
    """Retry index/network failures sequentially, preserving build errors and exit status."""
    commands = _pip_install_commands(command)
    cache = os.path.join(project_root, 'wheelhouse')
    if (len(commands) > 1 and not any(name in os.environ for name in (
            'CFQUANT_PIP_INDEX_URLS', PIP_INDEX_URL_ENV, 'PIP_INDEX_URL', 'PIP_NO_INDEX'))
            and os.path.isdir(cache) and any(name.endswith('.whl') for name in os.listdir(cache))):
        offline = list(commands[0])
        position = offline.index('--index-url')
        offline[position:position + 2] = ['--no-index', '--find-links', os.path.abspath(cache)]
        commands.insert(0, offline)
    attempts, outputs = [], []
    for candidate in commands:
        label = _pip_source_label(candidate)
        startup_progress("正在安装或更新依赖 · 来源：%s（%s/%s）" % (label, len(attempts) + 1, len(commands)))
        if attempts:
            print("[INFO] pip source unavailable; trying %s" % label, flush=True)
        result = _run_pip_attempt(candidate, project_root, timeout=timeout,
                                  output_limit=output_limit, subprocess_kwargs=subprocess_kwargs)
        attempts.append({"source": label, "returncode": result["returncode"],
                         "timed_out": result["timed_out"], "ok": result["ok"]})
        outputs.append(result["output"])
        if result["ok"] or not _pip_source_failure(result):
            break
    result["attempts"] = attempts
    result["output"] = _output_tail("\n\n".join(outputs), output_limit)
    return result


def _probe_pip_version(python_exe, timeout=30.0, subprocess_kwargs=None):
    result = _run_pip_attempt(
        [python_exe, "-c", "import pip; print(pip.__version__)"],
        neutral_check_cwd(), timeout=min(float(timeout), 30.0),
        subprocess_kwargs=subprocess_kwargs,
    )
    value = (result.get("output") or "").strip()
    match = re.fullmatch(r"(\d+)\.(\d+)(?:\.[0-9A-Za-z.+-]+)?", value)
    result["version"] = value if result["ok"] and match else ""
    result["compatible"] = bool(result["version"] and
                                tuple(map(int, match.groups())) >= MIN_PIP_VERSION)
    return result


def _pip_bootstrap_args(command):
    upgrade = [command[0], "-m", "pip", "install", "--disable-pip-version-check",
               "--no-input", "--upgrade", PIP_BOOTSTRAP_REQUIREMENT]
    # Keep the caller's source/offline policy, but never inherit --target, -r,
    # --editable or a package destination when repairing the active installer.
    valued = {"--index-url", "-i", "--extra-index-url", "--find-links", "-f",
              "--trusted-host", "--proxy", "--cert", "--client-cert", "--timeout", "--retries"}
    flags = {"--no-index", "--no-cache-dir", "--isolated"}
    position = 4
    while position < len(command):
        argument = command[position]
        if argument in valued and position + 1 < len(command):
            upgrade.extend(command[position:position + 2])
            position += 2
            continue
        if argument in flags or argument.split("=", 1)[0] in valued:
            upgrade.append(argument)
        position += 1
    return upgrade


def _ensure_compatible_pip(command, project_root, timeout=180.0, output_limit=6000,
                           subprocess_kwargs=None):
    startup_progress("正在检查 Python 安装工具")
    probe = _probe_pip_version(command[0], timeout, subprocess_kwargs)
    message = "pip version=%s python=%s" % (probe["version"] or "unavailable", command[0])
    if probe["compatible"]:
        return dict(probe, output=message, attempts=[])

    outputs, attempts = [message], []
    if probe["version"]:
        startup_progress("正在升级 Python 安装工具")
        print("[INFO] %s; upgrading pip before installing project packages." % message, flush=True)
        upgrade = _run_pip_with_sources(
            _pip_bootstrap_args(command), project_root, timeout, output_limit, subprocess_kwargs)
        outputs.append(upgrade["output"])
        attempts = upgrade["attempts"]
        if upgrade["ok"]:
            probe = _probe_pip_version(command[0], timeout, subprocess_kwargs)
            outputs.append("pip version after upgrade=%s" % (probe["version"] or "unavailable"))
            if probe["compatible"]:
                return dict(probe, output=_output_tail("\n".join(outputs), output_limit),
                            attempts=attempts)
        else:
            probe = upgrade
    else:
        outputs.append(probe["output"])
    # list2cmdline only quotes spaces; the version range contains CMD redirects.
    repair = subprocess.list2cmdline([command[0], "-m", "pip", "install", "--upgrade"])
    repair += ' "%s"' % PIP_BOOTSTRAP_REQUIREMENT
    error = ("Compatible pip is required before installing packages. "
             "Repair this Python environment, then retry: %s" % repair)
    outputs.append("[ERROR] " + error)
    return {"ok": False, "returncode": probe.get("returncode") or 1,
            "timed_out": bool(probe.get("timed_out")), "error": error,
            "output": _output_tail("\n".join(outputs), output_limit),
            "attempts": attempts, "pip_bootstrap_failed": True}


def _run_pip_command(command, project_root, timeout=180.0, output_limit=6000, subprocess_kwargs=None):
    command = list(command)
    bootstrap = None
    if command[1:4] == ["-m", "pip", "install"]:
        bootstrap = _ensure_compatible_pip(command, project_root, timeout, output_limit, subprocess_kwargs)
        if not bootstrap["ok"]:
            return bootstrap
    result = _run_pip_with_sources(command, project_root, timeout, output_limit, subprocess_kwargs)
    if bootstrap:
        result["pip_bootstrap"] = bootstrap
        result["output"] = _output_tail(bootstrap["output"] + "\n" + result["output"], output_limit)
    return result


def _read_installed_version():
    try:
        try:
            from importlib import metadata as importlib_metadata
        except ImportError:
            import importlib_metadata
        return str(importlib_metadata.version(PACKAGE_NAME))
    except Exception:
        return ""


def _combine_install_output(*parts):
    output = "\n\n".join(str(part or "").strip() for part in parts if str(part or "").strip())
    return output.strip()


def _requirements_warning_message(requirements):
    if not requirements or requirements.get("ok"):
        return ""
    return (
        requirements.get("message")
        or "project requirements install failed; dependency update skipped"
    )


def _requirements_warning_output(requirements):
    message = _requirements_warning_message(requirements)
    if not message:
        return ""
    return _combine_install_output(
        "Project requirements install warning: %s" % message,
        requirements.get("output") or "",
    )


CALENDAR_PACKAGE = "pandas-market-calendars"


def _dependency_inventory(requirements_file, python_exe):
    probe = '''
import json, sys
from importlib import metadata
from pathlib import Path
try:
    from packaging.requirements import Requirement
except ImportError:
    from pip._vendor.packaging.requirements import Requirement
inventory = []
for line in Path(sys.argv[1]).read_text(encoding="utf-8-sig").splitlines():
    line = line.partition("#")[0].strip()
    if not line:
        continue
    requirement = Requirement(line)
    if requirement.marker and not requirement.marker.evaluate():
        continue
    try:
        installed = metadata.version(requirement.name)
    except metadata.PackageNotFoundError:
        installed = None
    requirement.marker = None
    inventory.append((requirement.name, str(requirement), installed))
print(json.dumps(inventory))
'''
    completed = subprocess.run(
        [python_exe, "-c", probe, str(requirements_file)], cwd=str(neutral_check_cwd()),
        env=python_environment(clear_pythonpath=True), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", timeout=10, check=True, **_hidden_subprocess_kwargs())
    return json.loads(completed.stdout.strip().splitlines()[-1])


def _calendar_upgrade(requirement, installed, python_exe, project_root):
    try:
        from packaging.requirements import Requirement
        from packaging.version import Version
    except ImportError:
        from pip._vendor.packaging.requirements import Requirement
        from pip._vendor.packaging.version import Version
    specifier = Requirement(requirement).specifier
    current = Version(installed)
    if any(item.operator == "==" and "*" not in item.version and current >= Version(item.version)
           for item in specifier):
        return None
    startup_progress("正在检查交易日历库版本")
    command = [python_exe, "-m", "pip", "index", "versions", CALENDAR_PACKAGE,
               "--disable-pip-version-check", "--no-input", "--timeout", "2", "--retries", "0"]
    check = _run_pip_attempt(command + pip_index_args(), project_root, timeout=4, output_limit=32000)
    match = re.search(r"^Available versions:\s*([^\r\n]+)", check["output"], re.MULTILINE)
    if not check["ok"] or not match:
        print("[WARN] Calendar version check unavailable; keeping %s." % installed)
        return None
    versions = (Version(value.strip()) for value in match.group(1).split(","))
    latest = max((version for version in versions if not version.is_prerelease and version in specifier),
                 default=current)
    if latest > current:
        return "%s==%s" % (CALENDAR_PACKAGE, latest)
    return None


def run_requirements_install(
    project_root,
    python_exe=None,
    timeout=180.0,
    output_limit=6000,
    subprocess_kwargs=None,
):
    """Install missing requirements and only check the calendar for upgrades."""
    project_root = Path(project_root).resolve()
    requirements_file = project_root / "requirements.txt"
    result = {
        "attempted": False,
        "ok": True,
        "skipped": False,
        "project_dir": str(project_root),
        "requirements_file": str(requirements_file),
        "python_executable": str(python_exe or sys.executable),
        "command": [],
        "command_text": "",
        "returncode": None,
        "timed_out": False,
        "output": "",
        "message": "",
    }
    if not requirements_file.is_file():
        result.update({
            "skipped": True,
            "message": "requirements.txt not found; skipped project requirements install",
        })
        return result

    python_exe = result["python_executable"]
    try:
        inventory = _dependency_inventory(requirements_file, python_exe)
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as error:
        result.update(ok=False, message="Cannot inspect Python dependencies: %s" % type(error).__name__)
        return result
    packages = []
    for name, requirement, installed in inventory:
        if not installed:
            packages.append(requirement)
        elif name.lower().replace("_", "-") == CALENDAR_PACKAGE:
            try:
                upgrade = _calendar_upgrade(requirement, installed, python_exe, project_root)
            except (ImportError, ValueError):
                print("[WARN] Cannot compare calendar versions; keeping %s." % installed)
                continue
            if upgrade:
                packages.append(upgrade)
    if not packages:
        result.update(skipped=True, message="No dependency installation needed")
        return result
    command = requirements_install_args(project_root, python_exe, packages)
    result.update({
        "attempted": True,
        "command": command,
        "command_text": subprocess.list2cmdline(command),
    })
    execution = _run_pip_command(
        command,
        project_root,
        timeout=timeout,
        output_limit=output_limit,
        subprocess_kwargs=subprocess_kwargs,
    )
    result.update(execution)
    if result["ok"]:
        result["message"] = "project requirements install completed"
    elif result["timed_out"]:
        result["message"] = "project requirements install timed out"
    elif result["returncode"] is not None:
        result["message"] = (
            "project requirements install failed with exit code %s"
            % result["returncode"]
        )
    else:
        result["message"] = "project requirements install failed: %s" % (
            result.get("error") or "unknown error"
        )
    return result


def run_editable_install(
    project_root,
    python_exe=None,
    timeout=180.0,
    output_limit=6000,
    subprocess_kwargs=None,
):
    """Run pip editable installation and return a serializable result."""
    project_root = Path(project_root).resolve()
    result = {
        "attempted": False,
        "ok": True,
        "skipped": False,
        "project_dir": str(project_root),
        "python_executable": str(python_exe or sys.executable),
        "command": [],
        "command_text": "",
        "returncode": None,
        "timed_out": False,
        "output": "",
        "installed_version": "",
        "message": "",
        "requirements_install": None,
        "requirements_attempted": False,
        "requirements_failed": False,
        "requirements_warning": "",
        "dependency_install_skipped": False,
        "editable_attempted": False,
        "source_install_attempted": False,
        "source_install_command": [],
        "source_install_command_text": "",
        "source_install_returncode": None,
        "source_install_output": "",
    }
    if not (project_root / "pyproject.toml").is_file():
        result.update({
            "skipped": True,
            "message": "pyproject.toml not found; skipped editable source install",
        })
        return result

    requirements = run_requirements_install(
        project_root,
        python_exe=python_exe,
        timeout=timeout,
        output_limit=output_limit,
        subprocess_kwargs=subprocess_kwargs,
    )
    result["requirements_install"] = requirements
    result["requirements_attempted"] = bool(requirements.get("attempted"))
    if requirements.get("pip_bootstrap_failed"):
        result.update({"ok": False, "returncode": requirements["returncode"],
                       "timed_out": requirements["timed_out"], "output": requirements["output"],
                       "message": requirements["error"], "pip_bootstrap_failed": True})
        return result
    requirements_warning = _requirements_warning_message(requirements)
    if requirements_warning:
        result.update({
            "requirements_failed": True,
            "requirements_warning": requirements_warning,
            "dependency_install_skipped": True,
        })

    command = editable_install_args(project_root, python_exe=python_exe, no_deps=True)
    result.update({
        "attempted": True,
        "editable_attempted": True,
        "command": [str(item) for item in command],
        "command_text": subprocess.list2cmdline([str(item) for item in command]),
    })
    try:
        execution = _run_pip_command(command, project_root, timeout=timeout,
                                     output_limit=output_limit, subprocess_kwargs=subprocess_kwargs)
        result["pip_attempts"] = execution["attempts"]
        if execution.get("pip_bootstrap_failed"):
            result.update({"ok": False, "returncode": execution["returncode"],
                           "timed_out": execution["timed_out"], "output": execution["output"],
                           "message": execution["error"], "pip_bootstrap_failed": True})
            return result
        if execution["timed_out"]:
            raise subprocess.TimeoutExpired(command, timeout, output=execution["output"])
        if execution["returncode"] is None:
            raise RuntimeError(execution["error"])
        completed = subprocess.CompletedProcess(command, execution["returncode"], execution["output"])
        output = _output_tail(completed.stdout, output_limit)
        result["returncode"] = completed.returncode
        result["output"] = _combine_install_output(
            _requirements_warning_output(requirements),
            output,
        )
        result["ok"] = completed.returncode == 0
        if result["ok"]:
            result["installed_version"] = _read_installed_version()
            result["message"] = "cfquant 源码可编辑安装已完成"
            if requirements_warning:
                result["message"] += "；依赖安装失败，已跳过依赖更新"
        else:
            source_command = source_install_args(project_root, python_exe=python_exe, no_deps=True)
            source_command_text = subprocess.list2cmdline([str(item) for item in source_command])
            source_result = _run_pip_command(
                [str(item) for item in source_command],
                project_root,
                timeout=timeout,
                output_limit=output_limit,
                subprocess_kwargs=subprocess_kwargs,
            )
            result.update({
                "source_install_attempted": True,
                "source_install_command": [str(item) for item in source_command],
                "source_install_command_text": source_command_text,
                "source_install_returncode": source_result.get("returncode"),
                "source_install_output": source_result.get("output") or "",
                "returncode": source_result.get("returncode"),
                "timed_out": bool(source_result.get("timed_out")),
                "output": _combine_install_output(
                    _requirements_warning_output(requirements),
                    output,
                    "Fallback source install output:\n%s" % (source_result.get("output") or ""),
                ),
                "ok": bool(source_result.get("ok")),
            })
            if result["ok"]:
                result["installed_version"] = _read_installed_version()
                result["message"] = (
                    "cfquant 源码普通安装已完成；当前 pip 不支持可编辑安装时会自动使用该方式"
                )
                if requirements_warning:
                    result["message"] += "；依赖安装失败，已跳过依赖更新"
            elif result["timed_out"]:
                result["message"] = "cfquant 源码普通安装超时"
            else:
                result["message"] = (
                    "cfquant 源码安装失败；可编辑安装退出码 %s，普通安装退出码 %s"
                    % (completed.returncode, source_result.get("returncode"))
                )
    except subprocess.TimeoutExpired as error:
        output = error.output if error.output is not None else error.stdout
        result.update({
            "ok": False,
            "timed_out": True,
            "output": _combine_install_output(
                _requirements_warning_output(requirements),
                _output_tail(output, output_limit),
            ),
            "message": "cfquant 源码可编辑安装超时",
        })
    except Exception as error:
        result.update({
            "ok": False,
            "output": _combine_install_output(
                _requirements_warning_output(requirements),
                _output_tail(error, output_limit),
            ),
            "message": "cfquant 源码可编辑安装异常：%s" % error,
        })
    return result


def python_environment(clear_pythonpath=False):
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    if clear_pythonpath:
        env.pop("PYTHONPATH", None)
    return env


def pip_environment():
    env = python_environment(clear_pythonpath=True)
    # Legacy Windows egg-link files use the system encoding, not UTF-8.
    # _run_pip_command first upgrades old pip; supported pip reads wheel RECORD
    # as UTF-8 explicitly, independent of this legacy path setting.
    if sys.platform == "win32":
        env["PYTHONUTF8"] = "0"
    env["PYTHONIOENCODING"] = "utf-8"
    return env


def neutral_check_cwd():
    return Path(tempfile.gettempdir()).resolve()


def run(args, cwd, quiet=False, clear_pythonpath=False):
    if list(args)[1:4] == ["-m", "pip", "install"]:
        result = _run_pip_command(args, cwd)
        if not quiet and result["output"]:
            print(result["output"], flush=True)
        completed = subprocess.CompletedProcess(
            args, result["returncode"] if result["returncode"] is not None else 1, result["output"])
        completed.pip_bootstrap_failed = result.get("pip_bootstrap_failed", False)
        return completed
    stdout = subprocess.DEVNULL if quiet else None
    stderr = subprocess.DEVNULL if quiet else None
    return subprocess.run(
        list(args),
        cwd=str(cwd),
        env=(pip_environment() if list(args)[1:3] == ["-m", "pip"]
             else python_environment(clear_pythonpath=clear_pythonpath)),
        stdout=stdout,
        stderr=stderr,
        **_hidden_subprocess_kwargs(),
    )


def is_cfquant_installed(python_exe=None):
    # Run outside the source tree so a leftover local cfquant.egg-info cannot
    # masquerade as an installed package in the active Python environment.
    completed = run(
        installed_check_args(python_exe),
        neutral_check_cwd(),
        quiet=True,
        clear_pythonpath=True,
    )
    return completed.returncode == 0


def project_package_version(project_root):
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            # Keep compatibility with pip versions that vendor tomli while
            # preferring the project's explicit conditional dependency.
            from pip._vendor import tomli as tomllib
    with (Path(project_root) / "pyproject.toml").open("rb") as stream:
        config = tomllib.load(stream)
    project = config["project"]
    if "version" in project:  # Older source packages used a literal version.
        return str(project["version"])
    version_attr = config.get("tool", {}).get("setuptools", {}).get("dynamic", {}).get("version", {}).get("attr")
    if "version" in project.get("dynamic", []) and version_attr == "cfquant.version.__version__":
        source = (Path(project_root) / "cfquant" / "version.py").read_text(encoding="utf-8")
        match = re.search(r'''(?m)^__version__\s*=\s*['"]([^'"]+)['"]''', source)
        if match:
            return match.group(1)
    raise ValueError("Cannot resolve cfquant package version from cfquant/version.py")


def installed_package_version(python_exe=None):
    completed = subprocess.run(
        [python_exe or sys.executable, "-c",
         "from importlib.metadata import version; print(version('cfquant'))"],
        cwd=str(neutral_check_cwd()),
        env=python_environment(clear_pythonpath=True),
        stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", timeout=30,
        **_hidden_subprocess_kwargs(),
    )
    return completed.stdout.strip() if completed.returncode == 0 else ""


def ensure_cfquant_installed(project_root, python_exe=None):
    startup_progress("正在核对项目版本和 Python 环境")
    project_root = Path(project_root).resolve()
    if not (project_root / "pyproject.toml").is_file():
        print("[ERROR] pyproject.toml not found: %s" % project_root, file=sys.stderr)
        return 2

    python_exe = python_exe or sys.executable
    try:
        expected = project_package_version(project_root)
    except ImportError:
        # project_package_version runs before the project itself is installed.
        # Bootstrap tomli here so a clean Python 3.8-3.10 environment can still
        # complete its first startup without requiring a manual pip command.
        print("TOML parser unavailable; installing %s before startup check." % TOMLI_REQUIREMENT)
        bootstrap = run(tomli_install_args(project_root, python_exe), project_root)
        if bootstrap.returncode != 0:
            print("[ERROR] Could not install %s; cannot read pyproject.toml." % TOMLI_REQUIREMENT,
                  file=sys.stderr)
            return bootstrap.returncode
        try:
            expected = project_package_version(project_root)
        except ImportError:
            print("[ERROR] %s is still unavailable after bootstrap installation." % TOMLI_REQUIREMENT,
                  file=sys.stderr)
            return 1
    installed = installed_package_version(python_exe)
    print("cfquant installed=%s project=%s" % (installed or "missing", expected))
    requirements = run_requirements_install(project_root, python_exe)
    if not requirements["ok"]:
        print("[WARN] %s" % requirements["message"], file=sys.stderr)
        if not installed or requirements.get("pip_bootstrap_failed"):
            return requirements["returncode"] or 1
    no_deps = (project_root / "requirements.txt").is_file()
    if installed == expected:
        startup_progress("项目版本一致，跳过安装")
        print("Package versions match; skip installation.")
        report_startup_dependencies(python_exe)
        return 0

    command = editable_install_args(project_root, python_exe, no_deps=no_deps)
    startup_progress("准备安装项目 %s；首次运行或升级需要下载依赖" % expected)
    print("Installed %s version differs from the project; installing the current project source." % PACKAGE_NAME)
    print("Running: %s" % subprocess.list2cmdline(command))
    completed = run(command, project_root)
    if getattr(completed, "pip_bootstrap_failed", False):
        return completed.returncode
    if completed.returncode != 0:
        print(
            "[WARN] editable source install failed with exit code %s; trying regular source install."
            % completed.returncode,
            file=sys.stderr,
        )
        source_command = source_install_args(project_root, python_exe, no_deps=no_deps)
        print("Running fallback: %s" % subprocess.list2cmdline(source_command))
        completed = run(source_command, project_root)
        if completed.returncode != 0:
            print("[ERROR] source install failed with exit code %s." % completed.returncode, file=sys.stderr)
            return completed.returncode

    if installed_package_version(python_exe) != expected:
        print("[ERROR] Installed cfquant version does not match the project after installation.", file=sys.stderr)
        return 1
    print("%s package is installed." % PACKAGE_NAME)
    report_startup_dependencies(python_exe)
    return 0


def main(argv=None):
    configure_stdio()
    argv = list(sys.argv[1:] if argv is None else argv)
    project_root = argv[0] if argv else Path(__file__).resolve().parents[1]
    return ensure_cfquant_installed(project_root)


if __name__ == "__main__":
    raise SystemExit(main())
