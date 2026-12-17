"""pip安装源故障切换的自动化回归测试。"""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
import threading
import zipfile

import pytest
from cfquant import _editable_install as install


@pytest.fixture(autouse=True)
def clean_indexes(monkeypatch):
    for name in ("CFQUANT_PIP_INDEX_URL", "CFQUANT_PIP_INDEX_URLS", "PIP_INDEX_URL",
                 "PIP_EXTRA_INDEX_URL", "PIP_NO_INDEX"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def compatible_pip_for_source_tests(monkeypatch, request):
    if not request.node.name.startswith('test_real_'):
        monkeypatch.setattr(install, '_probe_pip_version', lambda *a, **kw:
                            {'ok': True, 'compatible': True, 'version': '25.0.1'})


def test_domestic_mirrors_before_pypi():
    assert install.pip_index_urls() == [
        'https://pypi.tuna.tsinghua.edu.cn/simple',
        'https://mirrors.aliyun.com/pypi/simple',
        'https://cfquant.org/wheels/simple/',
        'https://pypi.org/simple',
    ]


def test_wheelhouse_precedes_network_but_not_explicit_indexes(monkeypatch, tmp_path):
    cache = tmp_path / 'wheelhouse'
    cache.mkdir()
    (cache / 'sample.whl').touch()
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, 'installed')
    monkeypatch.setattr(install.subprocess, 'run', run)
    install._run_pip_command(install.tomli_install_args(), tmp_path)
    assert len(calls) == 1 and '--no-index' in calls[0] and str(cache) in calls[0]
    monkeypatch.setenv('CFQUANT_PIP_INDEX_URLS', 'https://one.example/simple;https://two.example/simple')
    install._run_pip_command(install.tomli_install_args(), tmp_path)
    assert '--no-index' not in calls[1] and 'https://one.example/simple' in calls[1]


def test_network_failure_switches_once_and_stops_on_success(monkeypatch, tmp_path):
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1 if len(calls) == 1 else 0,
            'Could not fetch URL: 503 Server Error' if len(calls) == 1 else 'Successfully installed')
    monkeypatch.setattr(install.subprocess, 'run', run)
    result = install._run_pip_command(install.tomli_install_args(), tmp_path)
    assert result['ok'] and len(calls) == 2
    assert [command[command.index('--index-url') + 1] for command in calls] == list(install.DEFAULT_PIP_INDEX_URLS[:2])
    assert all(command[command.index('--retries') + 1] == '0' for command in calls)
    assert not any('--extra-index-url' in command for command in calls)


def test_timeout_switches_source_and_retains_diagnostics(monkeypatch, tmp_path):
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        if len(calls) == 1:
            raise subprocess.TimeoutExpired(command, kwargs['timeout'], output=b'connection stalled')
        return subprocess.CompletedProcess(command, 0, 'installed')
    monkeypatch.setattr(install.subprocess, 'run', run)
    result = install._run_pip_command(install.tomli_install_args(), tmp_path, timeout=3)
    assert result['ok'] and result['attempts'][0]['timed_out']
    assert 'connection stalled' in result['output']


@pytest.mark.parametrize('message', ['ERROR: Failed building wheel for broken', 'PermissionError: access denied',
                                   "UnicodeDecodeError: 'gbk' codec can't decode byte 0x95"])
def test_local_errors_do_not_retry_other_indexes(monkeypatch, tmp_path, message):
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1, message)
    monkeypatch.setattr(install.subprocess, 'run', run)
    assert not install._run_pip_command(install.tomli_install_args(), tmp_path)['ok']
    assert len(calls) == 1


@pytest.mark.parametrize('variable', ['CFQUANT_PIP_INDEX_URL', 'PIP_INDEX_URL'])
def test_explicit_private_index_stays_private(monkeypatch, tmp_path, variable):
    monkeypatch.setenv(variable, 'https://user:secret@private.example/simple')
    calls = []
    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(command, 1, 'Could not fetch URL')
    monkeypatch.setattr(install.subprocess, 'run', run)
    result = install._run_pip_command(install.tomli_install_args(), tmp_path)
    assert not result['ok'] and len(calls) == 1
    assert result['attempts'][0]['source'] == 'private.example'


def test_all_sources_failing_returns_failure(monkeypatch, tmp_path):
    monkeypatch.setenv('CFQUANT_PIP_INDEX_URLS', 'https://one.example/simple;https://two.example/simple;https://one.example/simple')
    monkeypatch.setattr(install.subprocess, 'run', lambda command, **kw:
                        subprocess.CompletedProcess(command, 9, 'No matching distribution found'))
    result = install._run_pip_command(install.tomli_install_args(), tmp_path)
    assert not result['ok'] and result['returncode'] == 9
    assert [a['source'] for a in result['attempts']] == ['one.example', 'two.example']


def test_pip_configuration_and_offline_commands_are_not_overridden(monkeypatch):
    monkeypatch.setenv('CFQUANT_PIP_INDEX_URL', '')
    command = install.tomli_install_args()
    assert '--index-url' not in command
    assert len(install._pip_install_commands(command)) == 1
    offline = [sys.executable, '-m', 'pip', 'install', '--no-index', '--find-links', 'wheels', 'tomli']
    assert install._pip_install_commands(offline) == [offline]


def test_real_pip_recovers_from_unavailable_index(monkeypatch, tmp_path):
    monkeypatch.setenv('PIP_CONFIG_FILE', __import__('os').devnull)
    root = tmp_path / 'index'
    package = root / 'simple/cfquant-fallback-probe'
    package.mkdir(parents=True)
    wheel = package / 'cfquant_fallback_probe-0.0.0-py3-none-any.whl'
    with zipfile.ZipFile(wheel, 'w') as archive:
        archive.writestr('cfquant_fallback_probe.py', 'READY = True\n')
        archive.writestr('cfquant_fallback_probe-0.0.0.dist-info/METADATA',
                         'Metadata-Version: 2.1\nName: cfquant-fallback-probe\nVersion: 0.0.0\n')
        archive.writestr('cfquant_fallback_probe-0.0.0.dist-info/WHEEL',
                         'Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
        archive.writestr('cfquant_fallback_probe-0.0.0.dist-info/RECORD', '')
    (package / 'index.html').write_text('<a href="%s">probe</a>' % wheel.name, encoding='utf-8')
    class Quiet(SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass
    class Unavailable(Quiet):
        def do_GET(self):
            self.send_error(503)
    first = ThreadingHTTPServer(('127.0.0.1', 0), Unavailable)
    second = ThreadingHTTPServer(('127.0.0.1', 0), partial(Quiet, directory=str(root)))
    servers = (first, second)
    threads = [threading.Thread(target=server.serve_forever, daemon=True) for server in servers]
    for thread in threads:
        thread.start()
    try:
        monkeypatch.setenv('CFQUANT_PIP_INDEX_URLS', ';'.join('http://127.0.0.1:%s/simple' % s.server_port for s in servers))
        command = [sys.executable, '-m', 'pip', 'install', '--disable-pip-version-check', '--no-input',
                   '--no-deps', '--no-cache-dir', '--target', str(tmp_path / 'installed')]
        command += install.pip_index_args() + ['cfquant-fallback-probe==0.0.0']
        result = install._run_pip_command(command, tmp_path, timeout=30)
        assert result['ok'], result['output']
        assert len(result['attempts']) == 2
        assert (tmp_path / 'installed/cfquant_fallback_probe.py').read_text(encoding='utf-8') == 'READY = True\n'
    finally:
        for server, thread in zip(servers, threads):
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)
