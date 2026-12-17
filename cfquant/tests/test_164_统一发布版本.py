"""One core version drives packaging, startup and the served Web assets."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from cfquant import cli, _editable_install
from cfquant.version import __version__, WEB_VERSION
from cfquant.web_view import stamp_release_version


def test_cli_uses_loaded_core_even_with_stale_distribution(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, '__file__', str(tmp_path / 'cfquant/cli.py'))
    (tmp_path / 'pyproject.toml').write_text('[project]\nversion="0.0.1"', encoding='utf-8')
    assert cli._package_version() == __version__ == WEB_VERSION
    assert cli._version_text().splitlines() == [
        'cfquant package ' + __version__, 'core ' + __version__, 'web ' + __version__]
    monkeypatch.setattr(cli, '_resolve_web_address', lambda _: ('127.0.0.1', 8765))
    monkeypatch.setattr(cli, '_qmt_scripts_source_dir', lambda: 'QMT scripts')
    cli._print_startup_banner(SimpleNamespace())
    assert '包版本: {0} | 核心版本: {0} | Web版本: {0}'.format(__version__) in capsys.readouterr().out


def test_bootstrap_follows_dynamic_version_without_importing_target(tmp_path):
    root = Path(__file__).resolve().parents[2]
    (tmp_path / 'pyproject.toml').write_bytes((root / 'pyproject.toml').read_bytes())
    (tmp_path / 'cfquant').mkdir()
    (tmp_path / 'cfquant/__init__.py').write_text('raise AssertionError("must not import")')
    version = tmp_path / 'cfquant/version.py'
    version.write_text('__version__ = "9.8.7"\nWEB_VERSION = __version__\n')
    assert _editable_install.project_package_version(tmp_path) == '9.8.7'
    version.write_text('__version__ = "9.8.8"\nWEB_VERSION = __version__\n')
    assert _editable_install.project_package_version(tmp_path) == '9.8.8'


def test_served_assets_follow_core_and_leave_other_content_alone():
    app = b"const FRONTEND_VERSION = 'web_20261206_01';\nconst value = 1;"
    assert stamp_release_version('app.js', app, '9.8.7').startswith(b'const FRONTEND_VERSION = "9.8.7";')
    html = b'<script src="/app.js?v=old"></script><link href="/styles.css?v=old"><a href="https://example.org/?v=old">link</a>'
    rendered = stamp_release_version('index.html', html, '9.8.7')
    assert b'/app.js?v=9.8.7' in rendered and b'/styles.css?v=9.8.7' in rendered
    assert b'https://example.org/?v=old' in rendered
    assert stamp_release_version('image.png', b'\xff\x00', '9.8.7') == b'\xff\x00'


def test_updated_core_still_requires_restart_and_stamps_resource_fallback(monkeypatch, tmp_path):
    from cfquant import runtime_services as web
    version = tmp_path / 'version.py'
    version.write_text('__version__ = "9.8.7"\nWEB_VERSION = __version__\n')
    monkeypatch.setattr(web, 'CORE_VERSION_PATH', str(version))
    monkeypatch.setattr(web, 'CORE_VERSION', '9.8.6')
    monkeypatch.setattr(web, 'WEB_VERSION', '9.8.6')
    monkeypatch.setattr(web.PROJECT_UPDATER, '_read_install_meta', lambda: {})
    result = web.management_version_state()
    assert result['installed_web_version'] == result['installed_core_version'] == '9.8.7'
    assert result['running_core_version'] == '9.8.6' and result['restart_required']
    monkeypatch.setattr(web, 'STATIC_DIR', str(tmp_path / 'missing-static'))
    monkeypatch.setattr(web, '_package_static_file', lambda _: SimpleNamespace(read_bytes=lambda: b"const FRONTEND_VERSION = '0.0.1';"))
    assert web.read_static_asset('/app.js')[1] == b'const FRONTEND_VERSION = "9.8.7";'


@pytest.mark.parametrize('remote_core,expected', [('0.2.92', 'same'), ('0.2.93', 'newer'), ('0.2.91', 'older')])
def test_legacy_web_dates_do_not_create_false_update(monkeypatch, remote_core, expected):
    from cfquant import runtime_services as web
    monkeypatch.setattr(web, 'CORE_VERSION', '0.2.92')
    monkeypatch.setattr(web, 'WEB_VERSION', '0.2.92')
    monkeypatch.setattr(web, '_PROJECT_VERSION_CACHE', {})
    monkeypatch.setattr(web, 'official_release_info', lambda _: {'version': remote_core, 'web_version': 'web_20261206_01'})
    monkeypatch.setattr(web, '_local_project_version_info', lambda: {'version': '0.2.92'})
    monkeypatch.setattr(web, 'read_qmt_runtime_marker_reports', lambda *a: None)
    monkeypatch.setattr(web, 'RUNTIME_VERSIONS', SimpleNamespace(latest=lambda *a: {}))
    monkeypatch.setattr(web, 'management_version_state', lambda: {'installed_web_version': '0.2.92'})
    result = web.project_version_info(include_remote=True, probe_qmt=False)
    assert result['remote']['web_version'] == remote_core
    assert result['comparison'] == result['web_comparison'] == expected
    assert result['update_available'] is (expected == 'newer')
