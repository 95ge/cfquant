"""TCP listener persistence, actual binding and center restart handoff."""
import json
import os
import socket
import threading
from types import SimpleNamespace
from urllib.request import Request, urlopen

import pytest

from cfquant import tcp_listener
from cfquant.tests.test_127_项目管理SDK与HTTP接口 import service


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv('CFQUANT_RUNTIME_DIR', str(tmp_path / 'runtime'))
    for key in ('CFQUANT_SOCKET_HOST', 'CFQUANT_SOCKET_BIND_HOST', 'CFQUANT_SOCKET_PORT'):
        monkeypatch.setenv(key, '')
    return tmp_path


def test_default_all_interfaces_keeps_sdk_destination_local(isolated, monkeypatch):
    from cfquant import config
    from cfquant.center_services import configure_center_transport
    for key, value in config.get_config().items():
        monkeypatch.setitem(config._config, key, value)
    assert tcp_listener.load_settings() == dict(bind_host='0.0.0.0', port=2049, connect_host='127.0.0.1')
    configure_center_transport()
    assert config.get_config()['host'] == '127.0.0.1'


@pytest.mark.parametrize('host, connect', [('0.0.0.0', '127.0.0.1'), ('127.0.0.1', '127.0.0.1'),
                                         ('::', '::1'), ('192.168.1.100', '192.168.1.100')])
def test_listener_and_destination_addresses_are_separate(host, connect):
    assert tcp_listener.normalize_settings(host, 2049)['connect_host'] == connect


@pytest.mark.parametrize('host, port', [('example.com', 2049), ('0.0.0.0', 0), ('127.0.0.1', 65536),
                                      ('127.0.0.1', 3.5), ('224.0.0.1', 2049), ('', 2049)])
def test_invalid_settings_are_not_written(isolated, host, port):
    with pytest.raises(ValueError):
        tcp_listener.save_settings(dict(bind_host=host, port=port))
    assert not tcp_listener.settings_path().exists()


def test_saved_choice_wins_over_old_environment_and_survives_reload(isolated, monkeypatch):
    from cfquant import config
    from cfquant.center_services import configure_center_transport
    for key, value in config.get_config().items():
        monkeypatch.setitem(config._config, key, value)
    monkeypatch.setenv('CFQUANT_SOCKET_BIND_HOST', '0.0.0.0')
    monkeypatch.setenv('CFQUANT_SOCKET_PORT', '2049')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    saved = tcp_listener.save_settings(dict(bind_host='127.0.0.1', port=port))
    assert tcp_listener.load_settings() == saved
    configure_center_transport()
    assert config.get_config()['port'] == port
    assert os.environ['CFQUANT_SOCKET_PORT'] == str(port)
    assert not list(tcp_listener.settings_path().parent.glob('*.tmp'))


def test_occupied_port_rejected_before_saving(isolated):
    with socket.socket() as occupied:
        occupied.bind(('127.0.0.1', 0))
        occupied.listen()
        with pytest.raises(ValueError, match='端口已被占用'):
            tcp_listener.save_settings(dict(bind_host='127.0.0.1', port=occupied.getsockname()[1]))
    assert not tcp_listener.settings_path().exists()


def test_save_over_http_schedules_full_center_restart(service, isolated, monkeypatch):
    web = service.web
    monkeypatch.setenv('CFQUANT_CENTER_PARENT_PID', '12345')
    monkeypatch.setattr(web, 'WEB_RESTART_REQUEST', None)
    monkeypatch.setattr(web, 'tcp_status', lambda: dict(host='127.0.0.1', bind_host='127.0.0.1',
                                                      port=2049, running=True))
    scheduled = []
    monkeypatch.setattr(web, 'schedule_web_reload', lambda server, info: scheduled.append(info))
    url = 'http://127.0.0.1:%s/api/tcp-listener' % service.server.server_port
    request = Request(url, data=json.dumps(dict(bind_host='0.0.0.0', port=2049)).encode(),
                      headers={'Content-Type': 'application/json', 'X-CFQuant-Management-Key': 'test-management-key'})
    with urlopen(request, timeout=3) as response:
        data = json.load(response)['data']
    assert data['reload']['restart_scope'] == 'center'
    assert data['reload']['previous_center_pid'] == 12345
    assert data['reload']['expected_tcp_listener'] == dict(bind_host='0.0.0.0', port=2049)
    assert scheduled == [data['reload']]
    assert tcp_listener.load_settings()['bind_host'] == '0.0.0.0'
    with pytest.raises(RuntimeError, match='正在重启'):
        web.save_tcp_listener(dict(bind_host='127.0.0.1', port=2049))


def test_tcp_change_handoff_restarts_parent_and_preserves_qmt(isolated, monkeypatch):
    from cfquant import center_runtime
    from cfquant.center_services import runtime_root
    monkeypatch.setenv('CFQUANT_CENTER_PARENT_PID', str(os.getpid()))
    monkeypatch.delenv('CFQUANT_CENTER_PARENT_CREATED', raising=False)
    calls = []
    runtime = SimpleNamespace(WEB_CONFIG=SimpleNamespace(allow_remote=lambda: False, web_port=lambda: 8765),
        normalize_web_port=lambda value, default: default, CfquantWebHandler=None,
        WEB_RESTART_LOCK=threading.Lock(), WEB_RESTART_REQUEST=None, safe_print=lambda text: None)
    class Server:
        def __init__(self, *args):
            calls.append('listener')
        def serve_forever(self, **kwargs):
            runtime.WEB_RESTART_REQUEST = dict(reason='tcp-listener')
        def server_close(self):
            pass
        def shutdown(self):
            pass
    monkeypatch.setattr(center_runtime, 'BoundedHTTPServer', Server)
    monkeypatch.setattr(center_runtime, 'RuntimeServices', lambda r:
                        SimpleNamespace(start=lambda: None, close=lambda: calls.append('closed')))
    assert center_runtime.worker_main(runtime) == 0
    handoff = json.loads((runtime_root() / 'status/center-services-restart.json').read_text())
    assert handoff['restart_center'] and handoff['preserve_qmt']
    assert calls == ['listener', 'closed']


@pytest.mark.parametrize('snapshot_pid, running', [(12345, True), (54321, True), (12345, False)])
def test_health_uses_only_current_parent_snapshot_without_process_discovery(service, monkeypatch, snapshot_pid, running):
    web = service.web
    monkeypatch.setenv('CFQUANT_CENTER_PARENT_PID', '12345')
    monkeypatch.setattr(web, 'CENTER_SERVICES', None)
    monkeypatch.setattr(web, 'management_version_state', lambda: dict(restart_required=False,
        running_core_version='test', installed_core_version='test', running_center_version='test'))
    listener = dict(bind_host='0.0.0.0', port=2049, connected=True)
    monkeypatch.setattr(web.PIPE_HUB, '_read_status_file', lambda: dict(
        pid=snapshot_pid, running=running, center=dict(tcp=listener)))
    monkeypatch.setattr(web.PIPE_HUB, 'status', lambda *a, **k: pytest.fail('health must not discover processes'))
    result = web.public_service_health()
    assert result['tcp_listener'] == (listener if snapshot_pid == 12345 and running else
                                       dict(bind_host=None, port=None, connected=None))


@pytest.mark.parametrize('actual_parent', [12345, 54321])
def test_hub_status_recognizes_owned_source_entry_without_scanning_other_processes(service, monkeypatch, actual_parent):
    web = service.web
    monkeypatch.setenv('CFQUANT_CENTER_PARENT_PID', '12345')
    monkeypatch.setattr(web.os, 'getppid', lambda: actual_parent)
    monkeypatch.setattr(web, 'process_details_by_pid', lambda pids: {
        12345: dict(command_line='python.exe C:/source/main.py --no-web')})
    scans = []
    monkeypatch.setattr(web, 'run_powershell_json', lambda *a, **k: scans.append(True) or [])
    manager = web.PipeHubManager()
    monkeypatch.setattr(manager, '_read_status_file', lambda: dict(pid=12345, running=True))
    result = manager.status()
    assert result['running'] is (actual_parent == 12345)
    assert bool(scans) is (actual_parent != 12345)


@pytest.mark.skipif(os.name != 'nt', reason='Windows named-pipe center')
def test_real_center_restarts_on_new_listener_and_port(tmp_path):
    import subprocess
    import sys
    import time
    import uuid
    from pathlib import Path
    import psutil
    from cfquant.client import SocketRpcClient

    root = Path(__file__).resolve().parents[2]
    state = tmp_path / 'isolated-center'
    state.mkdir()
    config = state / 'web.json'
    config.write_text('{"account_configs": {}}', encoding='utf-8')
    key = state / 'management.key'
    key.write_text('listener-test-key', encoding='ascii')
    def free_port():
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            return sock.getsockname()[1]
    api_port, tcp_port, next_port = free_port(), free_port(), free_port()
    while len({api_port, tcp_port, next_port}) != 3:
        next_port = free_port()
        if api_port == tcp_port:
            tcp_port = free_port()
    env = {k: v for k, v in os.environ.items() if not k.startswith('CFQUANT_')}
    env.update(CFQUANT_HOME=str(state), CFQUANT_RUNTIME_DIR=str(state / 'runtime'),
        CFQUANT_WEB_CONFIG_FILE=str(config), CFQUANT_WEB_SETTINGS_DB_FILE=str(state / 'web.db'),
        CFQUANT_SOCKET_PORT=str(tcp_port), CFQUANT_QMT_AUTO_START='0',
        CFQUANT_LOG_DIR=str(state / 'log'), CFQUANT_MANAGEMENT_TOKEN_FILE=str(key),
        PYTHONPATH=str(root), PYTHONIOENCODING='utf-8')
    command = [sys.executable, '-u', '-m', 'cfquant.center_runtime', '--no-web', '--host', '127.0.0.1',
               '--port', str(api_port), '--pipe-name', r'\\.\pipe\cfquant-listener-' + uuid.uuid4().hex]
    log_path = state / 'parent.log'
    with log_path.open('wb') as log:
        process = subprocess.Popen(command, cwd=root, env=env, stdout=log, stderr=log,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    def api(path, body=None):
        request = Request('http://127.0.0.1:%s%s' % (api_port, path),
            data=None if body is None else json.dumps(body).encode(),
            headers={'Content-Type': 'application/json', 'X-CFQuant-Management-Key': 'listener-test-key'})
        with urlopen(request, timeout=2) as response:
            return json.load(response)['data']
    def ready(previous=None):
        deadline, last = time.monotonic() + 40, None
        while time.monotonic() < deadline:
            try:
                health = api('/api/health')
                if health['status'] == 'ok' and health['center_pid'] != previous:
                    return health
            except Exception as error:
                last = error
            time.sleep(.15)
        pytest.fail('center did not recover: %s; %s' % (last, log_path.read_text(encoding='utf-8', errors='replace')[-3000:]))
    try:
        first = ready()
        assert first['tcp_listener'] == dict(bind_host='0.0.0.0', port=tcp_port, connected=True)
        result = api('/api/tcp-listener', dict(bind_host='127.0.0.1', port=next_port))
        assert result['reload']['restart_scope'] == 'center'
        second = ready(first['center_pid'])
        assert second['boot_id'] != first['boot_id']
        assert second['tcp_listener'] == dict(bind_host='127.0.0.1', port=next_port, connected=True)
        assert api('/api/tcp-listener')['requires_restart'] is False
        # A new SDK connection uses the changed port and reaches real services.
        rpc = SocketRpcClient(host='127.0.0.1', port=next_port, token='cfquant',
                              request_channel='cfquant.center.request', timeout=5)
        try:
            assert rpc.request('cftrader.list_algos', dict(account_id='TEST')) == []
        finally:
            rpc.close()
        with pytest.raises(OSError):
            socket.create_connection(('127.0.0.1', tcp_port), timeout=.5)
        api('/api/management/stop', {})
    finally:
        # Only processes carrying this test's unique state directory are ours.
        owned = []
        for candidate in psutil.process_iter(['cmdline']):
            try:
                command_line = ' '.join(candidate.info['cmdline'] or [])
                if any(name in command_line for name in ('cfquant.center_runtime', 'center_restart.py', 'cfquant.runtime_services')):
                    if candidate.environ().get('CFQUANT_HOME') == str(state):
                        owned.append(candidate)
            except psutil.Error:
                pass
        for candidate in owned:
            try:
                candidate.terminate()
            except psutil.NoSuchProcess:
                pass
        _, alive = psutil.wait_procs(owned, timeout=5)
        for candidate in alive:
            candidate.kill()
        if process.poll() is None:
            process.terminate()
        process.wait(timeout=5)
