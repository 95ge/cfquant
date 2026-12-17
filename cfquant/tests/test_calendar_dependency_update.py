import sys

import pytest

from cfquant import _editable_install as installer


@pytest.mark.parametrize('installed,available,expected', [
    ('5.9', '6.0rc1, 5.10, 5.9', '5.10'),
    ('5.10', '5.10, 5.9', None),
    ('5.11', '5.10, 5.9', None),
    ('5.9', '', None),
])
def test_same_project_version_checks_only_calendar(monkeypatch, tmp_path, installed, available, expected):
    calendar = installer.CALENDAR_PACKAGE
    (tmp_path / 'requirements.txt').touch()
    (tmp_path / 'pyproject.toml').write_text('[project]\nversion="1.0"', encoding='utf-8')
    monkeypatch.setattr(installer, 'installed_package_version', lambda executable: '1.0')
    monkeypatch.setattr(installer, 'report_startup_dependencies', lambda executable: None)
    monkeypatch.setattr(installer, '_dependency_inventory', lambda *args: [
        ('frida', 'frida==17.16.4', '17.25.0'), ('pandas', 'pandas', '2.0'),
        (calendar, calendar + '>=5.2.2', installed)])
    checks = []
    installs = []

    def check(command, root, **kwargs):
        checks.append(command[3:6])
        assert kwargs['timeout'] <= 4
        return {'ok': bool(available), 'output': 'Available versions: ' + available}

    def install(command, root, **kwargs):
        installs.append(command)
        return {'ok': True, 'returncode': 0}

    monkeypatch.setattr(installer, '_run_pip_attempt', check)
    monkeypatch.setattr(installer, '_run_pip_command', install)
    assert installer.ensure_cfquant_installed(tmp_path) == 0
    assert checks == [['index', 'versions', calendar]]
    assert installs == ([installer.requirements_install_args(tmp_path, sys.executable, [calendar + '==' + expected])]
                        if expected else [])


def test_inventory_uses_target_markers_and_skips_pinned_calendar(tmp_path, monkeypatch):
    requirements = tmp_path / 'requirements.txt'
    requirements.write_text('missing-cfquant-test-package>=1\nignored; python_version < "3"\n', encoding='utf-8')
    assert installer._dependency_inventory(requirements, sys.executable) == [
        ['missing-cfquant-test-package', 'missing-cfquant-test-package>=1', None]]
    monkeypatch.setattr(installer, '_run_pip_attempt', lambda *args, **kwargs: pytest.fail('unexpected query'))
    assert installer._calendar_upgrade('pandas-market-calendars==5.2.2', '5.2.2', sys.executable, tmp_path) is None
