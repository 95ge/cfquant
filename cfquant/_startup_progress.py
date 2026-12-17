# -*- coding: utf-8 -*-
"""Standalone, standard-library-only progress for the Windows source launcher."""
import argparse
import ctypes
from datetime import datetime
from http.client import HTTPException
import json
import os
from pathlib import Path
import queue
import re
import shutil
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.request
from urllib.parse import urlsplit, urlunsplit


NOTICE = "[CFQUANT_STARTUP] "


def redact_urls(text):
    def replace(match):
        try:
            value = urlsplit(match.group())
            return urlunsplit((value.scheme, value.netloc.rsplit('@', 1)[-1], value.path,
                               '...' if value.query else '', ''))
        except ValueError:
            return '[configured URL]'
    return re.sub(r'https?://[^\s<>"\']+', replace, text)


def display_width(text):
    return sum(2 if unicodedata.east_asian_width(char) in ('W', 'F') else 1 for char in text)


class Progress:
    def __init__(self, stage, log=None, stream=None, heartbeat=5.0):
        self.stage, self.log = stage, log
        self.stream = stream or sys.stdout
        self.heartbeat = heartbeat
        self.started = time.monotonic()
        self.last_draw = self.last_log = -float('inf')
        self.message, self.width = '', 0
        self.interactive = self.stream.isatty()

    def write_log(self, text):
        if self.log:
            self.log.write(text.rstrip('\r\n') + '\n')
            self.log.flush()

    def update(self, message=None, done=False, failed=False):
        now = time.monotonic()
        changed = message is not None and message != self.message
        if message is not None:
            self.message = redact_urls(str(message))
        elapsed = now - self.started
        if changed or done or failed or now - self.last_log >= self.heartbeat:
            self.write_log('[%s] %s %s (elapsed=%.1fs)' %
                           (datetime.now().isoformat(timespec='seconds'), self.stage, self.message, elapsed))
            self.last_log = now
        interval = .2 if self.interactive else self.heartbeat
        if not (changed or done or failed) and now - self.last_draw < interval:
            return
        self.last_draw = now
        if done:
            bar = '=' * 12
        elif failed:
            bar = '!' * 12
        else:
            position = int(elapsed * 4) % 10
            bar = ' ' * position + '>>>' + ' ' * (9 - position)
        line = '%s [%s] 已用时 %ds · %s' % (self.stage, bar, int(elapsed), self.message)
        if self.interactive:
            limit = max(40, shutil.get_terminal_size((100, 24)).columns - 1)
            while display_width(line) > limit - 1:
                line = line[:-1]
            width = display_width(line)
            self.stream.write('\r' + line + ' ' * max(0, self.width - width))
            self.width = width
            if done or failed:
                self.stream.write('\n')
                self.width = 0
        else:
            self.stream.write(line + '\n')
        self.stream.flush()

    def detail(self, text):
        text = redact_urls(text.rstrip('\r\n'))
        self.write_log(text)
        if text.startswith(NOTICE):
            try:
                message = json.loads(text[len(NOTICE):])['message']
            except (ValueError, KeyError, TypeError):
                return
            self.update(message)
        elif text.startswith(('[WARN]', '[ERROR]', '[REPAIR]')):
            if self.interactive and self.width:
                self.stream.write('\r' + ' ' * self.width + '\r')
                self.width = 0
            self.stream.write(text + '\n')
            self.stream.flush()


def hidden_process_options():
    return {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}


def install(project_root, installer, log):
    progress = Progress('[2/4] 准备运行环境', log)
    progress.update('检查项目与依赖；首次启动或升级时可能需要下载安装')
    env = dict(os.environ, PYTHONUNBUFFERED='1', PYTHONIOENCODING='utf-8', CFQUANT_START_PROGRESS='1')
    process = subprocess.Popen([sys.executable, '-u', str(Path(installer).resolve()), '.'],
        cwd=str(Path(project_root).resolve()), env=env, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding='utf-8', errors='replace',
        **hidden_process_options())
    lines = queue.Queue()

    def read_output():
        try:
            for line in process.stdout:
                lines.put(line)
        finally:
            lines.put(None)

    reader = threading.Thread(target=read_output, name='cfquant-startup-output', daemon=True)
    reader.start()
    try:
        ended = False
        while not ended or process.poll() is None:
            if not ended:
                try:
                    line = lines.get(timeout=.2)
                    if line is None:
                        ended = True
                    else:
                        progress.detail(line)
                except queue.Empty:
                    pass
            else:
                time.sleep(.2)
            progress.update()
        result = process.wait()
        progress.update('运行环境准备完成' if result == 0 else '环境准备失败，请查看下方安装日志',
                        done=result == 0, failed=result != 0)
        return result
    except BaseException:
        if process.poll() is None:
            if os.name == 'nt':
                subprocess.run(['taskkill.exe', '/PID', str(process.pid), '/T', '/F'],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=10,
                    **hidden_process_options())
            else:
                process.terminate()
            process.wait(timeout=10)
        raise
    finally:
        process.stdout.close()
        reader.join(timeout=1)


def process_alive(pid):
    if os.name != 'nt':
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return None
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        return False if ctypes.get_last_error() == 87 else None
    try:
        code = ctypes.c_ulong()
        return code.value == 259 if kernel.GetExitCodeProcess(handle, ctypes.byref(code)) else None
    finally:
        kernel.CloseHandle(handle)


def wait_for_web(port, timeout, log, pid_file=''):
    progress = Progress('[4/4] 等待网页就绪', log)
    progress.update('正在初始化后台服务，首次启动可能需要更长时间')
    deadline = time.monotonic() + timeout
    # Local readiness must not be routed through a user or system HTTP proxy.
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    request = urllib.request.Request('http://127.0.0.1:%s/api/health' % port,
                                     headers={'User-Agent': 'cfquant-start'})
    while time.monotonic() < deadline:
        if pid_file and Path(pid_file).exists():
            try:
                pid = int(Path(pid_file).read_text(encoding='utf-8-sig').strip())
                if pid <= 0:
                    raise ValueError('invalid PID')
                alive = process_alive(pid)
            except (OSError, ValueError):
                progress.update('无法核对启动进程，请查看启动日志', failed=True)
                return 1
            if alive is False:
                progress.update('后台进程已退出，请查看下方错误日志', failed=True)
                return 1
        try:
            with opener.open(request, timeout=max(.05, min(1.0, deadline - time.monotonic()))) as response:
                payload = json.loads(response.read(65536).decode('utf-8'))
                if response.status == 200 and payload.get('ok') is True and isinstance(payload.get('data'), dict):
                    if payload['data'].get('status') == 'ok':
                        progress.update('本地服务已就绪，即将打开管理页面', done=True)
                        return 0
        except (OSError, ValueError, AttributeError, HTTPException):
            pass
        progress.update()
        time.sleep(max(0, min(.5, deadline - time.monotonic())))
    progress.update('等待超时（%ds），请查看下方启动日志' % timeout, failed=True)
    return 1


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser(description='CFQuant startup progress')
    commands = parser.add_subparsers(dest='command', required=True)
    installing = commands.add_parser('install')
    installing.add_argument('project_root')
    installing.add_argument('installer')
    installing.add_argument('log')
    waiting = commands.add_parser('wait')
    waiting.add_argument('port', type=int)
    waiting.add_argument('timeout', type=float)
    waiting.add_argument('log')
    args = parser.parse_args(argv)
    try:
        with open(args.log, 'a', encoding='utf-8') as log:
            if args.command == 'install':
                return install(args.project_root, args.installer, log)
            if not 0 < args.port < 65536 or args.timeout <= 0:
                raise ValueError('invalid port or timeout')
            return wait_for_web(args.port, args.timeout, log, os.environ.get('CFQUANT_START_PID_FILE', ''))
    except KeyboardInterrupt:
        print('[ERROR] 已取消启动。', flush=True)
        return 1
    except Exception as error:
        print('[ERROR] 启动失败：%s' % redact_urls(str(error)), flush=True)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
