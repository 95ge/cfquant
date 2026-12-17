"""Startup progress uses isolated child processes and local test HTTP servers."""
import io
import json
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from cfquant import _startup_progress as startup


ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / 'cfquant/_startup_progress.py'


def clean_env(**values):
    env = {key: value for key, value in os.environ.items() if not key.startswith('CFQUANT_')}
    env.update(PYTHONIOENCODING='utf-8', **values)
    return env


def test_install_shows_phase_before_worker_finishes_and_keeps_output(tmp_path):
    folder = tmp_path / '首次安装 & progress'
    folder.mkdir()
    installer = folder / 'installer.py'
    installer.write_text('''import json,sys,time
from pathlib import Path
assert sys.argv[1] == '.'
print('[CFQUANT_STARTUP] ' + json.dumps({'message': '准备测试依赖'}), flush=True)
print('DETAIL_FROM_INSTALLER', flush=True)
deadline=time.monotonic()+8
while not Path('continue').exists() and time.monotonic()<deadline:
    time.sleep(.05)
assert Path('continue').exists()
''', encoding='utf-8')
    log = folder / 'startup.log'
    process = subprocess.Popen([sys.executable, '-I', str(HELPER), 'install', str(folder), str(installer), str(log)],
        env=clean_env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8',
        **startup.hidden_process_options())
    lines = queue.Queue()
    reader = threading.Thread(target=lambda: [lines.put(line) for line in process.stdout], daemon=True)
    reader.start()
    seen = []
    try:
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            line = lines.get(timeout=3)
            seen.append(line)
            if '准备测试依赖' in line:
                break
        assert any('准备测试依赖' in line for line in seen)
        assert process.poll() is None
        assert not any('准备完成' in line for line in seen)
        (folder / 'continue').touch()
        assert process.wait(timeout=5) == 0
        reader.join(timeout=2)
        while not lines.empty():
            seen.append(lines.get_nowait())
        assert any('运行环境准备完成' in line for line in seen)
        assert 'DETAIL_FROM_INSTALLER' in log.read_text(encoding='utf-8')
        assert 'elapsed=' in log.read_text(encoding='utf-8')
    finally:
        (folder / 'continue').touch()
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=5)
        reader.join(timeout=2)
        process.stdout.close()


def test_install_failure_preserves_exit_code_and_redacts_source_credentials(tmp_path):
    installer = tmp_path / 'failed.py'
    installer.write_text("print('[ERROR] https://user:secret@packages.example/simple?token=private')\n"
                         "raise SystemExit(7)\n", encoding='ascii')
    log = tmp_path / 'startup.log'
    result = subprocess.run([sys.executable, str(HELPER), 'install', str(tmp_path), str(installer), str(log)],
        env=clean_env(), capture_output=True, encoding='utf-8', timeout=8, **startup.hidden_process_options())
    assert result.returncode == 7
    assert '环境准备失败' in result.stdout and '运行环境准备完成' not in result.stdout
    output = result.stdout + log.read_text(encoding='utf-8')
    assert 'packages.example' in output and 'secret' not in output and 'token=private' not in output


def test_progress_ticks_during_silent_work_and_never_invents_percentage(monkeypatch):
    now = [0.0]
    monkeypatch.setattr(startup.time, 'monotonic', lambda: now[0])
    output, log = io.StringIO(), io.StringIO()
    progress = startup.Progress('准备环境', log, output, heartbeat=5)
    progress.update('等待下载安装')
    now[0] = 3
    progress.update()
    assert len(output.getvalue().splitlines()) == 1
    now[0] = 6
    progress.update()
    assert '已用时 6s' in output.getvalue() and '完成' not in output.getvalue()
    progress.update('准备完成', done=True)
    assert '[============]' in output.getvalue()
    assert '%' not in output.getvalue()


def test_console_progress_redraws_and_completes_on_one_line(monkeypatch):
    class Console(io.StringIO):
        def isatty(self):
            return True
    now = [0.0]
    monkeypatch.setattr(startup.time, 'monotonic', lambda: now[0])
    output = Console()
    progress = startup.Progress('准备环境', stream=output)
    progress.update('等待下载')
    now[0] = 1
    progress.update()
    assert output.getvalue().count('\r') == 2 and '\n' not in output.getvalue()
    progress.update('完成', done=True)
    assert output.getvalue().endswith('\n')


def test_installer_reports_source_switch_without_private_credentials(tmp_path, monkeypatch, capsys):
    from cfquant import _editable_install as installer
    monkeypatch.setenv('CFQUANT_START_PROGRESS', '1')
    sources = ['https://user:secret@first.example/simple?token=private', 'https://second.example/simple']
    monkeypatch.setenv('CFQUANT_PIP_INDEX_URLS', ';'.join(sources))
    results = iter([
        {'ok': False, 'returncode': 1, 'timed_out': False, 'output': 'connection refused'},
        {'ok': True, 'returncode': 0, 'timed_out': False, 'output': 'installed'},
    ])
    monkeypatch.setattr(installer, '_run_pip_attempt', lambda *args, **kwargs: next(results))
    result = installer._run_pip_with_sources(
        [sys.executable, '-m', 'pip', 'install', '.', '--index-url', sources[0]], tmp_path)
    assert result['ok'] and len(result['attempts']) == 2
    output = capsys.readouterr().out
    messages = [json.loads(line[len(startup.NOTICE):])['message']
                for line in output.splitlines() if line.startswith(startup.NOTICE)]
    assert len(messages) == 2
    assert 'first.example（1/2）' in messages[0]
    assert 'second.example（2/2）' in messages[1]
    assert 'secret' not in output and 'token=private' not in output


@pytest.fixture
def health_server():
    state = {'calls': 0, 'ready_after': 2, 'payload': None}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            state['calls'] += 1
            payload = state['payload'] if state['payload'] is not None else {
                'ok': True, 'data': {'status': 'ok' if state['calls'] > state['ready_after'] else 'starting'}}
            body = json.dumps(payload).encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port, state
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def test_readiness_waits_for_cfquant_health_and_ignores_proxy(health_server, monkeypatch, capsys):
    port, state = health_server
    monkeypatch.setenv('HTTP_PROXY', 'http://127.0.0.1:1')
    monkeypatch.setenv('NO_PROXY', '')
    assert startup.wait_for_web(port, 4, io.StringIO()) == 0
    assert state['calls'] >= 3
    output = capsys.readouterr().out
    assert '等待网页就绪' in output and '本地服务已就绪' in output


@pytest.mark.parametrize('payload', [{}, {'ok': True, 'data': {'status': 'starting'}}, ['not', 'cfquant']])
def test_http_200_without_ready_payload_does_not_report_success(health_server, payload, capsys):
    port, state = health_server
    state['payload'] = payload
    assert startup.wait_for_web(port, .2, io.StringIO()) == 1
    output = capsys.readouterr().out
    assert '等待超时' in output and '本地服务已就绪' not in output


def test_wait_reports_child_exit_immediately(tmp_path, monkeypatch, capsys):
    pid = tmp_path / 'child.pid'
    pid.write_text('12345')
    monkeypatch.setattr(startup, 'process_alive', lambda value: False)
    assert startup.wait_for_web(1, 90, io.StringIO(), str(pid)) == 1
    assert '后台进程已退出' in capsys.readouterr().out


def test_wait_retries_incomplete_http_response(health_server, monkeypatch):
    port, state = health_server
    state['ready_after'] = 0
    opener = startup.urllib.request.build_opener(startup.urllib.request.ProxyHandler({}))
    real_open = opener.open
    calls = []
    def flaky_open(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            from http.client import IncompleteRead
            raise IncompleteRead(b'{')
        return real_open(*args, **kwargs)
    opener.open = flaky_open
    monkeypatch.setattr(startup.urllib.request, 'build_opener', lambda *args: opener)
    assert startup.wait_for_web(port, 3, io.StringIO()) == 0
    assert len(calls) == 2


@pytest.mark.skipif(os.name != 'nt', reason='Windows launcher')
def test_real_process_exit_is_detected():
    process = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(.3)'], **startup.hidden_process_options())
    assert startup.process_alive(process.pid) is True
    process.wait(timeout=5)
    assert startup.process_alive(process.pid) is False


@pytest.mark.skipif(os.name != 'nt', reason='Windows launcher')
def test_batch_first_launch_has_visible_progress_without_real_install_or_qmt(tmp_path):
    folder = tmp_path / '首次启动 & test'
    folder.mkdir()
    shutil.copyfile(ROOT / 'start_cfquant.bat', folder / 'start_cfquant.bat')
    (folder / 'cfquant/launcher').mkdir(parents=True)
    (folder / 'cfquant/launcher/cfquant_admin.ps1').write_text('exit 0\n', encoding='ascii')
    shutil.copyfile(HELPER, folder / 'cfquant/_startup_progress.py')
    (folder / 'cfquant/_editable_install.py').write_text(
        "print('[CFQUANT_STARTUP] {\"message\":\"INSTALL_FIXTURE\"}')\n", encoding='ascii')
    (folder / 'cfquant_web_server.py').write_text('''import sys,time
from http.server import BaseHTTPRequestHandler,HTTPServer
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body=b'{"ok":true,"data":{"status":"ok"}}'
        self.send_response(200)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
    def log_message(self,*args): pass
server=HTTPServer(('127.0.0.1',int(sys.argv[-1])),Handler)
server.timeout=8
server.handle_request()
server.server_close()
''', encoding='ascii')
    import socket
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    result = subprocess.run(['cmd.exe', '/d', '/c', 'start_cfquant.bat', '--no-pause'], cwd=folder,
        env=clean_env(CFQUANT_PYTHON_EXE=sys.executable, CFQUANT_WEB_PORT=str(port),
                      CFQUANT_START_NO_BROWSER='1', CFQUANT_START_WAIT_SECONDS='6'),
        capture_output=True, timeout=25)
    output = result.stdout.decode('utf-8', errors='replace')
    assert result.returncode == 0, output + result.stderr.decode('utf-8', errors='replace')
    assert b'not recognized' not in result.stderr
    assert '[1/4]' in output and '[2/4]' in output and '[3/4]' in output and '[4/4]' in output
    assert 'INSTALL_FIXTURE' in output and '本地服务已就绪' in output
    assert 'Installing collected packages' not in output


@pytest.mark.skipif(os.name != 'nt', reason='Windows launcher')
def test_native_batch_logger_preserves_shell_metacharacters(tmp_path):
    routine = (ROOT / 'start_cfquant.bat').read_text(encoding='ascii').split('\n:log\n', 1)[1]
    script = tmp_path / 'logger.bat'
    script.write_text('@echo off\nsetlocal DisableDelayedExpansion\n'
                      'call :log "path=with !bang! & other (folder)"\nexit /b 0\n:log\n' + routine,
                      encoding='ascii')
    log = tmp_path / 'log & !test!.log'
    result = subprocess.run(['cmd.exe', '/d', '/c', str(script)],
        env=dict(os.environ, START_LOG=str(log)), capture_output=True, timeout=5)
    assert result.returncode == 0 and not result.stderr
    # Windows date prefixes follow the user's locale; verify the message bytes.
    assert b'path=with !bang! & other (folder)' in log.read_bytes()
