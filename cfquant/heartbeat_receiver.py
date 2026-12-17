"""Run on a separate host with python -m cfquant.heartbeat_receiver."""

import hmac
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .webhook import send_webhook


class HeartbeatWatch:
    def __init__(self, timeout, send):
        self.timeout = timeout
        self.send = send
        self.last = time.monotonic()
        self.down_since = None
        self.lock = threading.Lock()

    def beat(self):
        with self.lock:
            self.last = time.monotonic()

    def check(self):
        with self.lock:
            now = time.monotonic()
            lost = now - self.last >= self.timeout
            if lost == (self.down_since is not None):
                return
            since = self.last if lost else self.down_since
            elapsed = int((now if lost else self.last) - since)
        self.send('CFQuant 心跳中断，已等待 %d 秒' % elapsed if lost else
                  'CFQuant 心跳恢复，间隔 %d 秒' % elapsed)
        self.down_since = since if lost else None


class Receiver(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def do_POST(self):
        if not hmac.compare_digest(self.path.encode(), self.server.endpoint):
            return self.send_error(404)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 1024:
                raise ValueError
            event = json.loads(self.rfile.read(size))
            if not isinstance(event, dict) or event.get('event_type') not in ('heartbeat', 'test'):
                raise ValueError
            stamp = event.get('occurred_at')
            if type(stamp) not in (float, int) or not abs(time.time() - stamp) <= 60:
                raise ValueError
        except (ValueError, OverflowError):
            return self.send_error(400)
        if event['event_type'] == 'heartbeat':
            self.server.watch.beat()
        self.send_response(204)
        self.end_headers()


def main():
    token = os.environ['CFQ_WATCH_TOKEN']
    timeout = int(os.environ.get('CFQ_WATCH_TIMEOUT', '900'))
    if not token.isascii() or not token.isalnum() or len(token) < 32 or timeout < 10:
        raise SystemExit('Invalid CFQ_WATCH_TOKEN or CFQ_WATCH_TIMEOUT')
    target = dict(url=os.environ['CFQ_WATCH_URL'], type=os.environ.get('CFQ_WATCH_TYPE', 'generic'),
                  secret=os.environ.get('CFQ_WATCH_SECRET', ''))
    watch = HeartbeatWatch(timeout, lambda message: send_webhook(target, message))
    with ThreadingHTTPServer(('127.0.0.1', 8765), Receiver) as server:
        server.endpoint = ('/heartbeat/' + token).encode()
        server.watch = watch
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            while True:
                time.sleep(1)
                try:
                    watch.check()
                except Exception as error:
                    print('Heartbeat alert failed:', type(error).__name__, flush=True)
                    time.sleep(30)
        finally:
            server.shutdown()


if __name__ == '__main__':
    main()
