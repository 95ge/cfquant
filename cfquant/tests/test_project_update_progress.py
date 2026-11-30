"""Real local HTTP downloads and isolated update/terminal lifecycle tests."""
import hashlib
import io
import threading
import time
import urllib.request
import zipfile

import pytest

from cfquant.tests.test_project_updater import project_updater, release_server
from cfquant.tests.test_qmt_advanced_login import advanced
from cfquant.tests.test_qmt_strategy_web import web_config


@pytest.mark.parametrize("fallback", [False, True])
def test_live_operation_reports_streamed_bytes_and_actual_file_counts(project_updater, release_server, monkeypatch, fallback):
    web, updater, _ = project_updater
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        with zipfile.ZipFile(io.BytesIO(release_server["archive"])) as original:
            for name in original.namelist():
                archive.writestr(name, original.read(name))
        archive.writestr("large_fixture.bin", b"x" * 900000)
    release_server["archive"] = buffer.getvalue()
    release_server["release"]["sha256"] = hashlib.sha256(buffer.getvalue()).hexdigest()
    release_server["metadata_status"] = 503 if fallback else 200
    urlopen = urllib.request.urlopen
    def local_only(request, **kwargs):
        url = request.full_url if hasattr(request, "full_url") else str(request)
        if "github.com" in url:
            request = release_server["url"] + "/release.zip"
        else:
            assert url.startswith(release_server["url"])
        return urlopen(request, **kwargs)
    monkeypatch.setattr(web.urllib.request, "urlopen", local_only)
    run = web.subprocess.run
    def no_clone(command, **kwargs):
        assert "clone" not in command, "interactive update must stream the archive"
        return run(command, **kwargs)
    monkeypatch.setattr(web.subprocess, "run", no_clone)
    snapshots = []
    report = updater._report_progress
    def capture(progress):
        report(progress)
        snapshots.append(updater.operation_status())
    monkeypatch.setattr(updater, "_report_progress", capture)
    result = updater.update_from_official(release_server["url"], "https://github.com/example/project.git", "main")
    assert result["updated"] and result["update_completed"]
    downloaded = [s for s in snapshots if s.get("phase") == "download" and s.get("completed_bytes", 0) > 0]
    assert any(0 < s["completed_bytes"] < s["total_bytes"] for s in downloaded)
    assert downloaded[-1]["completed_bytes"] == len(release_server["archive"])
    assert downloaded[-1]["source"] == ("GitHub" if fallback else "官网")
    assert bool(downloaded[-1].get("fallback_reason")) == fallback
    for phase in ("extract", "backup", "install"):
        counts = [s for s in snapshots if s.get("phase") == phase and s.get("total_files")]
        assert counts and counts[-1]["completed_files"] == counts[-1]["total_files"]
    revisions = [s["revision"] for s in snapshots]
    assert revisions == sorted(set(revisions))
    assert not updater.operation_status()["busy"]
    assert not web._qmt_update_is_paused()


def test_unknown_download_size_is_not_fabricated(project_updater, monkeypatch):
    web, updater, _ = project_updater
    class Response(io.BytesIO):
        headers = {}
    monkeypatch.setattr(web.urllib.request, "urlopen", lambda *a, **k: Response(b"fixture"))
    with updater._operation("update"):
        archive, count, digest = web._download_update_archive("fixture", 1, "GitHub")
        archive.close()
        status = updater.operation_status()
        assert count == 7 and digest == hashlib.sha256(b"fixture").hexdigest()
        assert status["completed_bytes"] == 7 and status["total_bytes"] is None


def test_update_maintenance_blocks_every_automatic_launch_until_reload(advanced, monkeypatch):
    a = advanced
    monkeypatch.setattr(a.web, "WEB_RESTART_REQUEST", None)
    now = time.strptime("2026-11-30 09:00", "%Y-%m-%d %H:%M")
    watchdog = a.web.QmtProcessWatchdog(clock=lambda: 1000)
    watchdog.run_pending()
    with a.web.qmt_update_maintenance():
        a.live.clear()
        assert a.web.QmtAutoLoginRestartScheduler().run_pending(now) == []
        assert watchdog.run_pending() == []
        result = a.web.qmt_auto_login_restart_for_account(a.row)
        assert result["deferred"] and not result["configured"]
        assert a.events == [] and a.queued == []
        # The request holds maintenance until reload is scheduled. Old workers
        # stay blocked after the context exits; a new service starts afresh.
        a.web.WEB_RESTART_REQUEST = {"reason": "project-update"}
    assert a.web._qmt_update_is_paused()
    assert watchdog.run_pending() == []
    a.web.WEB_RESTART_REQUEST = None
    assert len(a.web.QmtAutoLoginRestartScheduler().run_pending(now)) == 2


def test_maintenance_is_reentrant_rejects_other_updaters_and_releases_on_error(project_updater):
    web, updater, _ = project_updater
    outcomes = []
    def concurrent_update():
        try:
            with web.qmt_update_maintenance():
                outcomes.append("entered")
        except web.ProjectUpdateBusyError:
            outcomes.append("blocked")
    with pytest.raises(RuntimeError, match="fixture"):
        with web.qmt_update_maintenance():
            with updater._operation("update"):
                worker = threading.Thread(target=concurrent_update)
                worker.start()
                worker.join(timeout=2)
                assert outcomes == ["blocked"]
                raise RuntimeError("fixture failure")
    assert not web._qmt_update_is_paused()
    assert not updater.operation_status()["busy"]


def test_project_preflight_runs_under_maintenance_before_download(project_updater, monkeypatch):
    from types import SimpleNamespace
    web, updater, _ = project_updater
    monkeypatch.setattr(web, "PROJECT_UPDATER", updater)
    monkeypatch.setattr(web, "WEB_CONFIG", SimpleNamespace(account_configs=lambda: {}))
    seen = []
    def preflight(**kwargs):
        assert web._qmt_update_is_paused()
        seen.append("stop")
    def update(*args, **kwargs):
        assert web._qmt_update_is_paused()
        seen.append("download")
        raise RuntimeError("fixture download failed")
    monkeypatch.setattr(web, "qmt_update_preflight", preflight)
    monkeypatch.setattr(updater, "update_from_official", update)
    with pytest.raises(RuntimeError, match="fixture"):
        web.project_update_official({})
    assert seen == ["stop", "download"]
    assert not web._qmt_update_is_paused()


def test_low_level_launcher_rejects_start_during_maintenance(project_updater, monkeypatch):
    web, _, _ = project_updater
    monkeypatch.setattr(web.subprocess, "Popen", lambda *a, **k: pytest.fail("must not spawn QMT"))
    with web.qmt_update_maintenance():
        with pytest.raises(web.ProjectUpdateBusyError):
            web._qmt_auto_login_start_xtitclient({"bin_dir": "fixture", "exe_path": "fixture.exe"})


def test_update_check_preserves_login_but_stopping_qmt_cancels_its_worker(advanced, monkeypatch):
    a = advanced
    key = a.web._qmt_component_job_key(a.main)
    worker = object()
    a.web.QMT_COMPONENT_JOBS[key] = worker
    monkeypatch.setattr(a.web, "qmt_process_snapshot", lambda directory: {"running": directory in a.live})
    with a.web.qmt_update_maintenance():
        assert a.web.QMT_COMPONENT_JOBS[key] is worker
        a.web.stop_qmt_processes_for_request({"targets": [a.main]})
        assert key not in a.web.QMT_COMPONENT_JOBS
