"""Installer compatibility, including the Windows/old-pip Chinese RECORD failure."""
import csv
import io
import os
from pathlib import Path
import shutil
import subprocess
import zipfile

import pytest

from cfquant import _editable_install as install


def outcome(code=0, output="", timed_out=False):
    return dict(ok=code == 0 and not timed_out, returncode=code, timed_out=timed_out,
                output=output, error="")


@pytest.fixture(autouse=True)
def clean_indexes(monkeypatch):
    for name in ("CFQUANT_PIP_INDEX_URL", "CFQUANT_PIP_INDEX_URLS", "PIP_INDEX_URL",
                 "PIP_EXTRA_INDEX_URL", "PIP_NO_INDEX"):
        monkeypatch.delenv(name, raising=False)


def test_old_pip_upgrades_with_mirror_fallback_before_any_project_install(monkeypatch, tmp_path):
    events, versions = [], iter(["20.1.1", "25.0.1"])
    def attempt(command, *args, **kwargs):
        events.append(command)
        if command[1] == "-c":
            return outcome(output=next(versions))
        if install.PIP_BOOTSTRAP_REQUIREMENT in command and "https://pypi.org/simple" in command:
            return outcome(1, "Could not fetch URL: connection reset")
        return outcome(output="installed")
    monkeypatch.setattr(install, "_run_pip_attempt", attempt)
    command = install.editable_install_args(tmp_path, "C:/Python38/python.exe")
    result = install._run_pip_command(command, tmp_path)
    assert result["ok"]
    assert len(events) == 5
    assert events[0][1] == events[3][1] == "-c"
    assert all(install.PIP_BOOTSTRAP_REQUIREMENT in row for row in events[1:3])
    assert "mirrors.aliyun.com" in events[2][events[2].index("--index-url") + 1]
    assert "--editable" in events[-1] and events[-1][-1] == "."
    assert all(row[0] == "C:/Python38/python.exe" for row in events)


@pytest.mark.parametrize("version", ["21.3", "21.3.1", "25.0.1", "26.3"])
def test_compatible_pip_never_upgrades(monkeypatch, tmp_path, version):
    calls = []
    def attempt(command, *args, **kwargs):
        calls.append(command)
        return outcome(output=version if command[1] == "-c" else "installed")
    monkeypatch.setattr(install, "_run_pip_attempt", attempt)
    result = install._run_pip_command(install.source_install_args(tmp_path), tmp_path)
    assert result["ok"] and len(calls) == 2
    assert not any(install.PIP_BOOTSTRAP_REQUIREMENT in row for row in calls)


@pytest.mark.parametrize("mode", ["denied", "stale", "missing", "timeout"])
def test_bootstrap_failure_never_installs_or_uninstalls_project(monkeypatch, tmp_path, mode):
    (tmp_path / "pyproject.toml").write_text('[project]\nversion="0.2.90"', encoding="utf-8")
    monkeypatch.setattr(install, "installed_package_version", lambda exe: "0.2.81")
    calls = []
    def attempt(command, *args, **kwargs):
        calls.append(command)
        if command[1] == "-c":
            return outcome(1, "No module named pip") if mode == "missing" else outcome(output="20.1.1")
        assert install.PIP_BOOTSTRAP_REQUIREMENT in command, "Project installation must not start"
        if mode == "stale":
            return outcome(output="installed but wrong pip remains visible")
        return outcome(1, "PermissionError" if mode == "denied" else "timeout", timed_out=mode == "timeout")
    monkeypatch.setattr(install, "_run_pip_attempt", attempt)
    assert install.ensure_cfquant_installed(tmp_path, "python") != 0
    assert not any("--editable" in row or row[-1] == "." for row in calls)


def test_updater_stops_on_toolchain_failure_before_requirements_or_source(monkeypatch, tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project]\nversion="0.2.90"', encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("packaging\n", encoding="utf-8")
    monkeypatch.setattr(install, "_probe_pip_version", lambda *a, **kw:
                        dict(outcome(1, "No module named pip"), version="", compatible=False))
    monkeypatch.setattr(install, "_run_pip_with_sources", lambda *a, **kw: pytest.fail("must stop"))
    result = install.run_editable_install(tmp_path)
    assert not result["ok"] and result["pip_bootstrap_failed"]
    assert not result["editable_attempted"] and not result["source_install_attempted"]
    assert "Repair this Python environment" in result["output"]
    assert '"pip>=21.3,<25.1"' in result["output"]


def test_private_index_failure_does_not_add_public_bootstrap_sources(monkeypatch, tmp_path):
    monkeypatch.setenv("CFQUANT_PIP_INDEX_URL", "https://private.example/simple")
    monkeypatch.setattr(install, "_probe_pip_version", lambda *a, **kw:
                        dict(outcome(output="20.1.1"), version="20.1.1", compatible=False))
    calls = []
    def attempt(command, *args, **kwargs):
        calls.append(command)
        return outcome(1, "Could not fetch URL: connection reset")
    monkeypatch.setattr(install, "_run_pip_attempt", attempt)
    result = install._run_pip_command(install.source_install_args(tmp_path), tmp_path)
    assert not result["ok"] and result["pip_bootstrap_failed"]
    assert len(calls) == 1 and "https://private.example/simple" in calls[0]


def test_bootstrap_keeps_offline_policy_without_inheriting_install_target():
    command = ["python", "-m", "pip", "install", "--no-index", "--find-links", "local wheels",
               "--target", "app", "--no-deps", "--editable", "."]
    upgraded = install._pip_bootstrap_args(command)
    assert "--no-index" in upgraded
    assert upgraded[upgraded.index("--find-links") + 1] == "local wheels"
    assert not any(arg in upgraded for arg in ("--target", "app", "--editable", "."))


@pytest.mark.skipif(os.name != "nt", reason="Windows system encoding regression")
def test_real_python38_old_pip_repairs_and_installs_chinese_wheel(tmp_path):
    runtime = os.environ.get("CFQUANT_TEST_PYTHON38")
    fixtures = os.environ.get("CFQUANT_TEST_PIP_FIXTURES")
    if not runtime or not fixtures:
        pytest.skip("Set Python 3.8 runtime and extracted pip 20.1.1/25.0.1 fixtures")
    fixtures = Path(fixtures)
    environment = tmp_path / "python38"
    environment.mkdir()
    for source in Path(runtime).parent.iterdir():
        if source.is_file() and source.name != "python38._pth":
            shutil.copy2(source, environment / source.name)
    libraries = environment / "Lib/site-packages"
    shutil.copytree(fixtures / "pip-20.1.1", libraries)
    python = str(environment / "python.exe")
    legacy_target = tmp_path / "历史安装路径"
    legacy_target.mkdir()
    link_bytes = (str(legacy_target) + "\n").encode("mbcs")
    (libraries / "legacy.egg-link").write_bytes(link_bytes)
    wheels = tmp_path / "wheels"
    wheels.mkdir()
    with zipfile.ZipFile(wheels / "pip-25.0.1-py3-none-any.whl", "w", zipfile.ZIP_DEFLATED) as archive:
        source = fixtures / "pip-25.0.1"
        for path in source.rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, path.relative_to(source).as_posix())
    package = "cfquant_encoding_probe"
    info = package + "-1.0.dist-info/"
    members = {
        package + "/中文文件.py": b"VALUE = 42\n",
        info + "METADATA": b"Metadata-Version: 2.1\nName: cfquant-encoding-probe\nVersion: 1.0\n",
        info + "WHEEL": b"Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
    }
    record = io.StringIO(newline="")
    csv.writer(record).writerows((name, "", "") for name in list(members) + [info + "RECORD"])
    members[info + "RECORD"] = record.getvalue().encode("utf-8")
    wheel = wheels / (package + "-1.0-py3-none-any.whl")
    with zipfile.ZipFile(wheel, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    env = install.pip_environment()
    env.update(PIP_CONFIG_FILE=os.devnull, PYTHONNOUSERSITE="1")
    target = tmp_path / "installed"
    command = [python, "-m", "pip", "install", "--no-index", "--find-links", str(wheels),
               "--no-deps", "--no-compile", "--disable-pip-version-check", "--target", str(target), str(wheel)]
    # Confirm the fixture exercises the original failure before testing repair.
    control = list(command)
    control[control.index("--target") + 1] = str(tmp_path / "old_failure")
    failed = subprocess.run(control, cwd=str(tmp_path), env=env, capture_output=True,
                            encoding="utf-8", errors="replace", timeout=30)
    assert failed.returncode != 0 and "UnicodeDecodeError" in failed.stderr, failed.stderr
    result = install._run_pip_command(command, tmp_path, timeout=60, subprocess_kwargs={"env": env})
    assert result["ok"], result["output"]
    assert "after upgrade=25.0.1" in result["output"]
    assert (target / package / "中文文件.py").read_bytes() == b"VALUE = 42\n"
    assert (libraries / "legacy.egg-link").read_bytes() == link_bytes
    metadata = libraries / "pip-25.0.1.dist-info/METADATA"
    assert metadata.is_file()
