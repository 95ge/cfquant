"""管理员启动回归：仅操作临时脚本及测试监听端口，不触发 UAC 或真实服务。"""

import base64
import ctypes
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest


ROOT = Path(__file__).resolve().parents[2]
HELPER = ROOT / 'cfquant/launcher/cfquant_admin.ps1'
pytestmark = pytest.mark.skipif(os.name != 'nt', reason='Windows administrator launch')


def clean_env(**updates):
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith('CFQUANT_')}
    env.update(CFQUANT_TEST_HELPER=str(HELPER), **updates)
    return env


def run_ps(source, env=None, timeout=25):
    source = ("[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false); "
              "$ErrorActionPreference = 'Stop'; . $env:CFQUANT_TEST_HELPER; " + source)
    encoded = base64.b64encode(source.encode('utf-16-le')).decode('ascii')
    return subprocess.run(
        ['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
         '-EncodedCommand', encoded], env=env or clean_env(),
        capture_output=True, encoding='utf-8', errors='replace', timeout=timeout,
    )


def test_permission_checks_use_real_current_and_process_tokens():
    result = run_ps("@{current=Test-CfquantAdministrator; process=Test-CfquantProcessElevation $PID} | ConvertTo-Json -Compress")
    assert result.returncode == 0, result.stderr
    expected = bool(ctypes.windll.shell32.IsUserAnAdmin())
    assert json.loads(result.stdout) == {'current': expected, 'process': expected}


def test_already_elevated_does_not_request_uac():
    result = run_ps("function Test-CfquantAdministrator { $true }; "
                    "function Start-Process { Write-Host 'UNEXPECTED_UAC'; throw 'Unexpected UAC' }; "
                    "exit (Invoke-CfquantElevation 'unused.bat' 'background')")
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'UNEXPECTED_UAC' not in result.stdout


@pytest.mark.parametrize('flag', ['CFQUANT_ADMIN_NO_PROMPT', 'CFQUANT_ADMIN_RELAUNCHED'])
def test_unprivileged_unattended_or_relaunched_call_fails_without_uac(flag):
    result = run_ps("function Test-CfquantAdministrator { $false }; "
                    "function Start-Process { Write-Host 'UNEXPECTED_UAC'; throw 'Unexpected UAC' }; "
                    "exit (Invoke-CfquantElevation 'unused.bat' 'background')", clean_env(**{flag: '1'}))
    assert result.returncode == 1
    assert '为完善 QMT 登录功能' in result.stdout
    assert '以管理员身份运行' in result.stdout
    assert 'UNEXPECTED_UAC' not in result.stdout


def test_cancelled_uac_exits_with_qmt_login_explanation():
    result = run_ps("function Test-CfquantAdministrator { $false }; "
                    "function Start-Process { throw [ComponentModel.Win32Exception]::new(1223) }; "
                    "exit (Invoke-CfquantElevation $env:CFQUANT_TEST_HELPER 'background')")
    assert result.returncode == 1
    assert '本次操作已取消' in result.stdout
    assert '为完善 QMT 登录功能' in result.stdout


@pytest.mark.parametrize('child_exit,expected', [(0, 200), (7, 201)])
def test_elevation_waits_for_wrapper_and_reports_child_result(child_exit, expected):
    source = """
function Test-CfquantAdministrator { $false }
function Start-Process {
    param($FilePath, $Verb, $ArgumentList, $WorkingDirectory, $WindowStyle, [switch]$PassThru, $ErrorAction)
    if ($Verb -ne 'RunAs' -or $WindowStyle -ne 'Hidden' -or -not $PassThru) { throw 'Invalid launch' }
    $process = [pscustomobject]@{ExitCode=CHILD_EXIT}
    $process | Add-Member ScriptMethod WaitForExit { Write-Host 'WRAPPER_WAITED' }
    return $process
}
exit (Invoke-CfquantElevation $env:CFQUANT_TEST_HELPER 'debug')
""".replace('CHILD_EXIT', str(child_exit))
    result = run_ps(source, clean_env(CFQUANT_START_NO_PAUSE='1'))
    assert result.returncode == expected, result.stdout + result.stderr
    assert 'WRAPPER_WAITED' in result.stdout


@pytest.mark.parametrize('mode,expected_arg', [('background', ''), ('foreground', '--foreground'), ('debug', '--debug')])
def test_encoded_relaunch_preserves_unicode_paths_arguments_environment_and_exit_code(tmp_path, mode, expected_arg):
    folder = tmp_path / "启动 测试 & (QMT) O'Brien %CFQUANT_FAKE% !"
    folder.mkdir()
    script = folder / 'probe.bat'
    script.write_text(
        '@echo off\nset "CFQUANT_TEST_SEEN_ARG=%~1"\n'
        'powershell -NoProfile -NonInteractive -Command "'
        '$data=@{cwd=(Get-Location).Path; mode=[string]$env:CFQUANT_TEST_SEEN_ARG; '
        'port=$env:CFQUANT_WEB_PORT; log=$env:CFQUANT_LOG_DIR; '
        'python=$env:CFQUANT_PYTHON_EXE; pause=$env:CFQUANT_START_NO_PAUSE}; '
        '[IO.File]::WriteAllText((Join-Path (Get-Location) \'result.json\'), '
        '($data | ConvertTo-Json -Compress), (New-Object Text.UTF8Encoding($false)))"\n'
        'exit /b 7\n', encoding='ascii')
    log_path = str(folder / "日志 ' $(throw 'injection') ` & !")
    python_path = str(folder / 'Python 测试' / 'python.exe')
    env = clean_env(CFQUANT_TEST_SCRIPT=str(script), CFQUANT_WEB_PORT='19876',
                    CFQUANT_LOG_DIR=log_path, CFQUANT_PYTHON_EXE=python_path,
                    CFQUANT_START_NO_PAUSE='1', CFQUANT_FAKE='must-not-expand',
                    CFQUANT_API_KEY='must-not-relay-secret')
    encoded = run_ps("New-CfquantElevatedCommand $env:CFQUANT_TEST_SCRIPT '" + mode + "'", env)
    assert encoded.returncode == 0, encoded.stderr
    command = encoded.stdout.strip()
    source = base64.b64decode(command).decode('utf-16-le')
    assert 'must-not-relay-secret' not in source
    # Execute the exact encoded command with no UAC and no inherited config.
    result = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-EncodedCommand', command],
                            env=clean_env(CFQUANT_FAKE='must-not-expand'), capture_output=True, timeout=20)
    assert result.returncode == 7, result.stdout + result.stderr
    assert json.loads((folder / 'result.json').read_text(encoding='utf-8')) == {
        'cwd': str(folder), 'mode': expected_arg, 'port': '19876', 'log': log_path,
        'python': python_path, 'pause': '1',
    }


@pytest.mark.parametrize('permission,expected', [('$true', 0), ('$false', 1), ("throw 'Access denied'", 1)])
def test_existing_listener_must_be_verified_elevated(permission, expected):
    result = run_ps("function Get-NetTCPConnection { [pscustomobject]@{OwningProcess=1234} }; "
                    "function Test-CfquantProcessElevation { " + permission + " }; "
                    "exit (Test-CfquantServiceElevation 12345)")
    assert result.returncode == expected, result.stdout + result.stderr
    if expected:
        assert 'restart_cfquant.bat' in result.stdout
        assert '为完善 QMT 登录功能' in result.stdout


def test_missing_listener_fails_closed():
    result = run_ps("function Get-NetTCPConnection { }; exit (Test-CfquantServiceElevation 12345)")
    assert result.returncode == 1
    assert '无法确认' in result.stdout


def test_real_temporary_listener_permission_is_checked():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        listener.listen()
        result = run_ps('exit (Test-CfquantServiceElevation %s)' % listener.getsockname()[1])
    assert result.returncode == (0 if ctypes.windll.shell32.IsUserAnAdmin() else 1), result.stdout + result.stderr


@pytest.mark.parametrize('name', ['start', 'stop', 'restart'])
@pytest.mark.parametrize('helper_exit,expected', [(1, 1), (200, 0), (201, 1)])
def test_batch_exits_before_side_effects_after_denied_or_delegated_elevation(tmp_path, name, helper_exit, expected):
    script = tmp_path / (name + '_cfquant.bat')
    shutil.copyfile(ROOT / script.name, script)
    # Simulate the helper result only in this isolated copy. Production scripts
    # always check the process token; there is no environment-based bypass.
    (tmp_path / 'cfquant/launcher').mkdir(parents=True)
    (tmp_path / 'cfquant/launcher/cfquant_admin.ps1').write_text('exit %s\n' % helper_exit, encoding='ascii')
    if name == 'restart':
        (tmp_path / 'stop_cfquant.bat').write_text('@echo off\necho bad > stopped.txt\n', encoding='ascii')
    result = subprocess.run(['cmd.exe', '/d', '/c', str(script), '--no-pause'],
                            env=clean_env(), capture_output=True, timeout=15)
    assert result.returncode == expected, result.stdout + result.stderr
    assert not (tmp_path / 'stopped.txt').exists()
    assert not (tmp_path / 'log').exists()
    assert b'[STEP]' not in result.stdout


def test_missing_helper_fails_before_stopping_services(tmp_path):
    script = tmp_path / 'restart_cfquant.bat'
    shutil.copyfile(ROOT / script.name, script)
    (tmp_path / 'stop_cfquant.bat').write_text('@echo off\necho bad > stopped.txt\n', encoding='ascii')
    result = subprocess.run(['cmd.exe', '/d', '/c', str(script), '--no-pause'],
                            env=clean_env(), capture_output=True, timeout=15)
    assert result.returncode == 1
    assert not (tmp_path / 'stopped.txt').exists()


@pytest.mark.parametrize('startup_args', [[], ['--foreground'], ['--debug']])
def test_start_refuses_healthy_but_unprivileged_existing_service(tmp_path, startup_args):
    class HealthyHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            data = b'{"ok":true,"data":{"status":"ok"}}'
            self.send_response(200)
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *_args):
            pass

    script = tmp_path / 'start_cfquant.bat'
    shutil.copyfile(ROOT / script.name, script)
    # Bypass installation and simulate a listener whose token cannot be used.
    (tmp_path / 'cfquant/launcher').mkdir(parents=True)
    (tmp_path / 'cfquant/launcher/cfquant_admin.ps1').write_text(
        "param($Mode, $ScriptPath, $LaunchMode, $Port)\n"
        "if ($Mode -eq 'VerifyService') { Write-Host 'UNPRIVILEGED_SERVICE'; exit 1 }; exit 0\n",
        encoding='ascii')
    shutil.copyfile(ROOT / 'cfquant/_startup_progress.py', tmp_path / 'cfquant/_startup_progress.py')
    (tmp_path / 'cfquant' / '_editable_install.py').write_text('raise SystemExit(0)\n', encoding='ascii')
    (tmp_path / 'cfquant_web_server.py').write_text("raise RuntimeError('Must not launch a second service')\n", encoding='ascii')
    server = ThreadingHTTPServer(('127.0.0.1', 0), HealthyHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        result = subprocess.run(
            ['cmd.exe', '/d', '/c', str(script)] + startup_args + ['--no-pause'],
            env=clean_env(CFQUANT_PYTHON_EXE=sys.executable, CFQUANT_START_NO_BROWSER='1',
                          CFQUANT_WEB_PORT=str(server.server_port)), capture_output=True, timeout=30,
        )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    assert result.returncode == 1, result.stdout + result.stderr
    assert b'UNPRIVILEGED_SERVICE' in result.stdout
    assert b'reuse it' not in result.stdout
    assert b'Must not launch a second service' not in result.stdout + result.stderr


def test_hidden_batch_sets_no_prompt_without_changing_exit_status(tmp_path):
    script = tmp_path / 'hidden.bat'
    script.write_text('@echo off\nif "%CFQUANT_ADMIN_NO_PROMPT%"=="1" exit /b 7\nexit /b 9\n', encoding='ascii')
    result = subprocess.run(['cscript.exe', '//nologo', str(ROOT / 'cfquant/launcher/run_hidden_batch.vbs'), str(script)],
                            env=clean_env(), capture_output=True, timeout=10)
    assert result.returncode == 7, result.stdout + result.stderr
