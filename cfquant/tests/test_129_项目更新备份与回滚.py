"""项目更新备份与回滚的自动化回归测试。"""

import pytest
import hashlib
import io
import json
import os
import subprocess
import threading
import zipfile
from types import SimpleNamespace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


@pytest.mark.parametrize("scenario", ["rename", "fallback", "switch_failure", "metadata_failure"])
def test_qmt_core_staged_swap(tmp_path, monkeypatch, scenario):
    from cfquant import runtime_services as web

    updater = web.CfquantUpdater(None)
    source = tmp_path / "source" / "cfquant"
    current = tmp_path / "qmt" / "bin.x64" / "cfquant"
    for directory, content in ((source, "new"), (current, "old")):
        directory.mkdir(parents=True)
        for name in ("__init__.py", "client.py", "protocol.py"):
            (directory / name).write_text(content)
    progress = []
    monkeypatch.setattr(web._UPDATE_PROGRESS, "callback", progress.append, raising=False)
    replace = os.replace

    def simulate_replace(src, dst):
        if scenario == "fallback" and Path(src) == current:
            raise PermissionError("locked")
        if scenario == "switch_failure" and Path(src).name.startswith("new_core_"):
            raise OSError("switch failed")
        return replace(src, dst)

    def fail_metadata(*args):
        raise OSError("metadata failed")

    monkeypatch.setattr(os, "replace", simulate_replace)
    if scenario == "metadata_failure":
        monkeypatch.setattr(updater, "_write_install_meta", fail_metadata)
    result = updater.install_local_core_to_qmt_dir(str(current.parent), source_dir=str(source.parent))
    assert any(item.get("completed_files") == 3 for item in progress), result
    assert not list((current.parent / ".cfquant_updates").glob("new_core_*"))
    if scenario.endswith("failure"):
        assert result["error"] and not result["updated"]
        assert (current / "client.py").read_text() == "old"
        return
    assert result["updated"], result
    assert ("backup_copy" in result["timings_ms"]) == (scenario == "fallback")
    assert (Path(result["backup"]["path"]) / "client.py").read_text() == "old"
    assert (current / "client.py").read_text() == "new"
    assert updater.install_local_core_to_qmt_dir(str(current.parent), source_dir=str(source.parent))["skipped"]


def test_qmt_shared_core_deploys_distinct_entries_once(tmp_path, monkeypatch):
    from cfquant import runtime_services as web

    rows = {mode: dict(account_key=mode, mode=mode, qmt_dir=str(tmp_path), enabled=True)
            for mode in ("lite", "ctypes")}
    cores, entries = [], []

    def install(directory, **kwargs):
        cores.append(directory)
        return {"updated": True}

    monkeypatch.setattr(web, "WEB_CONFIG", SimpleNamespace(account_configs=lambda: rows))
    monkeypatch.setattr(web, "UPDATER", SimpleNamespace(install_local_core_to_qmt_dir=install,
                        _target_paths=lambda directory: {"python_dir": directory}))
    monkeypatch.setattr(web, "_deploy_qmt_entry_for_target",
                        lambda result, target, source: entries.append(target["entry_script"]))
    monkeypatch.setattr(web, "sync_qmt_bridge_identities", lambda: [])
    monkeypatch.setattr(web, "refresh_bound_qmt_strategies", lambda source, force: [] if not force else pytest.fail())
    result = web.auto_deploy_qmt_core_for_all_accounts(sync_entry_scripts=True)
    assert result["summary"]["ok"]
    assert len(cores) == 1 and len(set(entries)) == 2


@pytest.fixture
def project_updater(tmp_path, monkeypatch):
    from cfquant import runtime_services as web

    project_root = tmp_path / "project"
    (project_root / "cfquant").mkdir(parents=True)
    (project_root / "web_dashboard").mkdir()
    (project_root / "cfquant_web_server.py").write_text("server", encoding="utf-8")
    (project_root / "cfquant" / "__init__.py").write_text(
        "__version__ = '1.0.0'\n",
        encoding="utf-8",
    )
    (project_root / "web_dashboard" / "index.html").write_text(
        "<html></html>",
        encoding="utf-8",
    )
    (project_root / "legacy.txt").write_text("legacy", encoding="utf-8")
    (project_root / "cfquant" / "old_module.py").write_text(
        "OLD = True\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(web, "BASE_DIR", str(project_root))
    monkeypatch.setattr(web, "PROJECT_UPDATE_DIR", str(tmp_path / "updates"))
    monkeypatch.setattr(
        web,
        "auto_deploy_qmt_core_for_all_accounts",
        lambda source_dir, **kwargs: {"summary": {"ok": True, "target_count": 0}},
    )
    updater = web.CfquantProjectUpdater()
    monkeypatch.setattr(
        updater,
        "_run_editable_install",
        lambda reason: pytest.fail("Web updates must not run pip"),
    )
    monkeypatch.setattr(updater, "_require_editable_install", lambda result: None)
    return web, updater, project_root


def test_complete_backup_restores_old_files_and_removes_new_files(project_updater):
    _, updater, project_root = project_updater

    backup = updater._backup_project(
        ["legacy.txt", "new_file.txt"],
        label="backup",
        managed_rel_files=["legacy.txt", "new_file.txt"],
    )
    (project_root / "legacy.txt").write_text("new version", encoding="utf-8")
    (project_root / "new_file.txt").write_text("new file", encoding="utf-8")

    updater._restore_backup(backup)

    assert backup["complete"] is True
    assert (project_root / "legacy.txt").read_text(encoding="utf-8") == "legacy"
    assert not (project_root / "new_file.txt").exists()


def test_project_update_backup_covers_current_files_and_new_source_files(project_updater, tmp_path):
    _, updater, project_root = project_updater
    source_root = tmp_path / "source"
    (source_root / "cfquant").mkdir(parents=True)
    (source_root / "web_dashboard").mkdir()
    (source_root / "cfquant_web_server.py").write_text("updated server", encoding="utf-8")
    (source_root / "cfquant" / "__init__.py").write_text(
        "__version__ = '2.0.0'\n",
        encoding="utf-8",
    )
    (source_root / "cfquant" / "new_module.py").write_text(
        "NEW = True\n",
        encoding="utf-8",
    )
    (source_root / "web_dashboard" / "index.html").write_text(
        "<html>updated</html>",
        encoding="utf-8",
    )

    result = updater._install_source(str(source_root), {"source": "test"})
    backup = result["backup"]
    (project_root / "legacy.txt").unlink()
    assert (project_root / "cfquant" / "new_module.py").exists()

    updater._restore_backup(backup)

    assert (project_root / "legacy.txt").read_text(encoding="utf-8") == "legacy"
    assert (project_root / "cfquant" / "old_module.py").read_text(encoding="utf-8") == "OLD = True\n"
    assert not (project_root / "cfquant" / "new_module.py").exists()
    assert (project_root / "cfquant_web_server.py").read_text(encoding="utf-8") == "server"


def test_project_update_backup_names_are_unique(project_updater):
    _, updater, _ = project_updater

    first = updater._backup_project(["legacy.txt"], label="backup")
    second = updater._backup_project(["legacy.txt"], label="backup")

    assert first["name"] != second["name"]
    assert len(updater._list_backups()) == 2


def test_public_rollback_restores_selected_version_and_keeps_recovery_point(project_updater, tmp_path):
    _, updater, project_root = project_updater
    source_root = tmp_path / "rollback-source"
    (source_root / "cfquant").mkdir(parents=True)
    (source_root / "web_dashboard").mkdir()
    (source_root / "cfquant_web_server.py").write_text("updated server", encoding="utf-8")
    (source_root / "cfquant" / "__init__.py").write_text(
        "__version__ = '2.0.0'\n",
        encoding="utf-8",
    )
    (source_root / "web_dashboard" / "index.html").write_text(
        "<html>updated</html>",
        encoding="utf-8",
    )
    (source_root / "new_module.py").write_text("NEW = True\n", encoding="utf-8")

    update_result = updater._install_source(str(source_root), {"source": "test"})
    rollback_result = updater.rollback(update_result["backup"]["name"])

    assert rollback_result["restored_backup"]["name"] == update_result["backup"]["name"]
    assert rollback_result["rollback_backup"]["complete"] is True
    assert (project_root / "cfquant_web_server.py").read_text(encoding="utf-8") == "server"
    assert not (project_root / "new_module.py").exists()
    assert updater.operation_status()["busy"] is False


def test_project_update_operation_blocks_new_trade_requests(project_updater):
    web, updater, _ = project_updater

    assert web.is_project_update_trade_write_path("/api/order")
    assert web.is_project_update_trade_write_path("/api/cftrader/order_stock")
    assert not web.is_project_update_trade_write_path("/api/data/market")

    with updater._operation("update"):
        assert updater.is_busy()
        with updater.trade_request("/api/order"):
            pass
        updater._set_operation_phase(
            "backup",
            "正在创建当前项目的完整回退点",
            trade_locked=True,
        )
        with pytest.raises(web.ProjectUpdateBusyError):
            with updater.trade_request("/api/order"):
                pass
        with pytest.raises(web.ProjectUpdateBusyError):
            with updater._operation("rollback"):
                pass

    assert updater.operation_status()["busy"] is False


def test_project_system_info_reports_start_script_and_version_date(tmp_path, monkeypatch):
    from cfquant import runtime_services as web

    project_root = tmp_path / "project"
    project_root.mkdir()
    (project_root / "start_cfquant.bat").write_text("@echo off\n", encoding="utf-8")

    monkeypatch.setattr(web, "BASE_DIR", str(project_root))
    monkeypatch.setattr(web, "_SOURCE_ROOT", str(project_root))
    monkeypatch.setattr(web, "STATIC_DIR", str(project_root / "web_dashboard"))
    monkeypatch.setattr(web, "STATE_DIR", str(project_root))
    monkeypatch.setattr(web, "RUNTIME_DIR", str(project_root / "runtime"))
    monkeypatch.setattr(web, "LOG_DIR", str(project_root / "log"))

    info = web.project_system_info({
        "core_version": "core_20260911_02",
        "web_version": "web_20260916_01",
        "frontend_version": "web_20260916_01",
        "local": {
            "changelog": {"version": "core_20260911_02 / web_20260916_01"},
            "changelog_path": str(project_root / "docs" / "version.md"),
        },
    })

    assert info["project_dir"] == str(project_root)
    assert info["start_script"] == str(project_root / "start_cfquant.bat")
    assert info["start_script_exists"] is True
    assert info["version_updated_at"] == "2026-09-16"
    assert info["core_version_date"] == "2026-09-11"
    assert info["web_version_date"] == "2026-09-16"


def test_project_system_info_reports_installed_python_sdk_version(monkeypatch):
    from cfquant import runtime_services as web

    monkeypatch.setattr(
        web,
        "installed_python_sdk_info",
        lambda fallback_date="": {
            "version": "0.2.21",
            "source": "importlib.metadata",
            "error": "",
            "release_date": "2026-09-16",
            "release_date_source": "project_version",
        },
    )

    info = web.project_system_info()

    assert info["python_sdk_version"] == "0.2.21"
    assert info["python_sdk_version_source"] == "importlib.metadata"
    assert info["python_sdk_version_error"] == ""
    assert info["python_sdk_release_date"] == "2026-09-16"
    assert info["python_sdk_release_date_source"] == "project_version"


@pytest.fixture
def release_server():
    """Exercise the real HTTP, digest and extraction path without live updates."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("cfquant/__init__.py", "__version__ = '2.0.0'\n")
        archive.writestr("cfquant/client.py", "# client\n")
        archive.writestr("cfquant/protocol.py", "# protocol\n")
        archive.writestr("cfquant_web_server.py", "updated server")
        archive.writestr("web_dashboard/index.html", "<html>updated</html>")
        # These names used to conflict with the download's staging files.
        archive.writestr("source.zip", "release asset")
        archive.writestr("extract/readme.txt", "release asset")
    state = {"archive": buffer.getvalue(), "requests": [], "metadata_status": 200, "archive_status": 200}
    state["release"] = {
        "version": "2.0.0", "title": "测试版本", "download_url": "/release.zip",
        "sha256": hashlib.sha256(state["archive"]).hexdigest(),
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            state["requests"].append(self.path)
            if self.path == "/api/releases/latest":
                status = state["metadata_status"]
                data = json.dumps({"release": state["release"]}, ensure_ascii=False).encode("utf-8")
            elif self.path == "/release.zip":
                status, data = state["archive_status"], state["archive"]
            else:
                status, data = 404, b"not found"
            self.send_response(status)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    state["url"] = "http://127.0.0.1:%d" % server.server_port
    try:
        yield state
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=3)


@pytest.mark.parametrize("source", ["official", "github"])
def test_download_extracts_without_directory_rename(
    project_updater, release_server, tmp_path, monkeypatch, source,
):
    web, updater, _ = project_updater
    destination = tmp_path / "download"

    def denied_replace(src, dst):
        raise PermissionError(5, "simulated Windows directory rename denial", str(src))

    monkeypatch.setattr(web.os, "replace", denied_replace)
    if source == "official":
        result = web.UPDATER._fetch_official_package(release_server["url"], str(destination))
        assert result["sha256"] == release_server["release"]["sha256"]
        assert result["release"]["title"] == "测试版本"
    else:
        # GitHub archives have one enclosing project directory.
        buffer = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(release_server["archive"])) as original:
            with zipfile.ZipFile(buffer, "w") as archive:
                for name in original.namelist():
                    archive.writestr("cfquant-main/" + name, original.read(name))
        release_server["archive"] = buffer.getvalue()
        result = web.UPDATER._download_github_archive(
            release_server["url"] + "/release.zip", str(destination), "zip-codeload-heads",
        )
        destination /= "cfquant-main"
    assert result["bytes"] == len(release_server["archive"])
    assert updater._find_source_project(str(destination)) == str(destination)
    assert (destination / "source.zip").read_text() == "release asset"
    assert (destination / "extract/readme.txt").read_text() == "release asset"


def test_official_http_update_installs_without_contacting_github(
    project_updater, release_server, monkeypatch,
):
    web, updater, project_root = project_updater
    monkeypatch.setattr(web.UPDATER, "_fetch_github", lambda *args: pytest.fail("Unexpected fallback"))
    result = updater.update_from_official(release_server["url"])
    assert release_server["requests"] == ["/api/releases/latest", "/release.zip"]
    assert result["source"]["source"] == "official_site"
    assert result["current_version"] == "2.0.0"
    assert result["backup"]["complete"]
    assert (project_root / "cfquant_web_server.py").read_text() == "updated server"


@pytest.mark.parametrize("target", ["project", "qmt"])
@pytest.mark.parametrize("remote_phase", ["metadata", "archive"])
def test_official_remote_failure_falls_back_with_original_error(
    project_updater, release_server, monkeypatch, target, remote_phase,
):
    web, project, _ = project_updater
    updater = project if target == "project" else web.UPDATER
    release_server[remote_phase + "_status"] = 503
    calls = []

    def github(repo, ref, destination):
        calls.append((repo, ref))
        expected = ["/api/releases/latest"]
        if remote_phase == "archive":
            expected.append("/release.zip")
        assert release_server["requests"] == expected
        assert os.path.basename(destination) == "github_source"
        return {"method": "zip-codeload-heads"}

    monkeypatch.setattr(web.UPDATER, "_fetch_github", github)
    monkeypatch.setattr(updater, "_install_source", lambda *args: args[-1])
    args = [release_server["url"], "https://github.com/example/project.git", "main"]
    if target == "qmt":
        args.insert(0, "test-bridge")
    result = updater.update_from_official(*args)
    assert calls == [("https://github.com/example/project.git", "main")]
    assert result["source"] == "github_fallback"
    assert "503" in result["official_site_error"]


@pytest.mark.parametrize("target", ["project", "qmt"])
@pytest.mark.parametrize("failure", ["extract", "install", "sha256"])
def test_local_or_integrity_error_never_switches_release_source(
    project_updater, release_server, monkeypatch, target, failure,
):
    web, project, _ = project_updater
    updater = project if target == "project" else web.UPDATER
    monkeypatch.setattr(web.UPDATER, "_fetch_github", lambda *args: pytest.fail("Unexpected fallback"))

    def denied(*args):
        raise PermissionError(5, "local file is locked")

    if failure == "sha256":
        release_server["release"]["sha256"] = "0" * 64
        expected, message = RuntimeError, "SHA256"
    else:
        owner = web.UPDATER if failure == "extract" else updater
        monkeypatch.setattr(owner, "_safe_extract_zip" if failure == "extract" else "_install_source", denied)
        expected, message = PermissionError, "local file is locked"
    args = [release_server["url"]]
    if target == "qmt":
        args.insert(0, "test-bridge")
    with pytest.raises(expected, match=message):
        updater.update_from_official(*args)
    assert release_server["requests"] == ["/api/releases/latest", "/release.zip"]
    assert not project.is_busy()


def test_both_remote_errors_are_reported(project_updater, release_server, monkeypatch):
    web, updater, _ = project_updater
    release_server["metadata_status"] = 503

    def github(*args):
        raise web.UpdateDownloadError("GitHub connection reset")

    monkeypatch.setattr(web.UPDATER, "_fetch_github", github)
    with pytest.raises(RuntimeError) as error:
        updater.update_from_official(release_server["url"])
    assert "503" in str(error.value)
    assert "GitHub connection reset" in str(error.value)
    assert not updater.is_busy()


def test_official_install_failure_rolls_back_without_downloading_another_release(
    project_updater, release_server, monkeypatch,
):
    web, updater, project_root = project_updater
    original_copy = web.shutil.copy2
    failed = []

    def copy_with_locked_target(src, dst, *args, **kwargs):
        if str(src).endswith(os.path.join("source", "web_dashboard", "index.html")):
            failed.append(str(src))
            raise PermissionError(5, "project target is locked")
        return original_copy(src, dst, *args, **kwargs)

    monkeypatch.setattr(web.shutil, "copy2", copy_with_locked_target)
    monkeypatch.setattr(web.UPDATER, "_fetch_github", lambda *args: pytest.fail("Unexpected fallback"))
    with pytest.raises(PermissionError, match="project target is locked"):
        updater.update_from_official(release_server["url"])
    assert len(failed) == 1
    assert (project_root / "cfquant_web_server.py").read_text() == "server"
    assert (project_root / "cfquant/__init__.py").read_text() == "__version__ = '1.0.0'\n"
    assert not (project_root / "cfquant/protocol.py").exists()
    assert not updater.is_busy()


@pytest.mark.parametrize("local_failure", [False, True])
def test_github_archive_retries_only_remote_errors(project_updater, tmp_path, monkeypatch, local_failure):
    web, _, _ = project_updater
    destination = tmp_path / "github_source"
    destination.mkdir()
    (destination / "partial-clone.txt").write_text("old clone")
    monkeypatch.setattr(web.subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(a, 1, "", "reset"))
    calls = []

    def download(url, output_dir, method):
        calls.append(method)
        assert not (Path(output_dir) / "partial-clone.txt").exists()
        if local_failure:
            raise PermissionError(5, "local extraction denied")
        if len(calls) == 1:
            raise web.UpdateDownloadError("HTTP 503")
        return {"method": method}

    monkeypatch.setattr(web.UPDATER, "_download_github_archive", download)
    if local_failure:
        with pytest.raises(PermissionError, match="local extraction denied"):
            web.UPDATER._fetch_github("https://github.com/example/project.git", "main", str(destination))
        assert len(calls) == 1
    else:
        result = web.UPDATER._fetch_github("https://github.com/example/project.git", "main", str(destination))
        assert len(calls) == 2
        assert result["method"] == calls[-1]


@pytest.mark.parametrize("path", ["../outside.txt", "/outside.txt", "C:/outside.txt", "..\\outside.txt"])
def test_download_still_rejects_zip_path_escape(project_updater, release_server, tmp_path, path):
    web, _, _ = project_updater
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(path, "invalid")
    release_server["archive"] = buffer.getvalue()
    with pytest.raises(RuntimeError, match="zip (contains absolute path|path escapes target)"):
        web.UPDATER._download_github_archive(
            release_server["url"] + "/release.zip", str(tmp_path / "download"), "zip",
        )
    assert not (tmp_path / "outside.txt").exists()
