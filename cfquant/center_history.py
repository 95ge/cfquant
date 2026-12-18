"""Admission and adaptive history reads in center A."""
import json
import threading
import time
from collections import Counter

from .channels import channels_for_bridge
from .flow_control import KeyedExecutor
from .protocol import batch_memory_headroom


def next_size(count, elapsed, size):
    budget = min(1024 * 1024, batch_memory_headroom() // 8)
    if not budget:
        raise MemoryError('history query would use the system memory reserve')
    return max(1, min(64, count * 2, int(count * .4 / max(.001, elapsed)),
                      count * budget // max(1, size)))


class HistoryScheduler:
    def __init__(self, hub, stop):
        self.hub = hub
        self.stop = stop
        self.executor = KeyedExecutor(workers=4, max_pending=128, name='cfquant-center-history')
        self.lock = threading.Lock()
        self.trades = Counter()
        self.last_batch = {}

    def submit_trade(self, bridge, executor, key, execute, reject):
        with self.lock:
            self.trades[bridge] += 1

        released = False

        def release():
            nonlocal released
            with self.lock:
                if released:
                    return
                released = True
                self.trades[bridge] -= 1
                if not self.trades[bridge]:
                    del self.trades[bridge]

        def run():
            try:
                execute()
            finally:
                release()

        def cancelled(error):
            release()
            reject(error)

        run.load_group = execute.load_group
        try:
            executor.submit([key], run, cancelled)
        except Exception:
            release()
            raise

    def _busy(self, bridge, channels):
        with self.lock:
            if self.trades[bridge]:
                return True
        if not hasattr(self.hub, 'pending'):
            return False
        with self.hub.state_lock:
            return any(row.get('request_channel') in channels and
                       (row.get('action') or '').startswith(('xttrader.', 'cftrader.',
                                                            'xtdata.get_market_data'))
                       for row in self.hub.pending.values())

    def run(self, msg, route, deadline, request, reply):
        action = msg['action']
        bridge = route['bridge_id']
        channels = set(channels_for_bridge(bridge).values()) | {route['request_channel']}
        params = dict(msg.get('params') or {})
        if route.get('account_id') and not params.get('account'):
            params.setdefault('account_id', route['account_id'])
            params.setdefault('account_type', route['account_type'])
        codes = params.get('stock_list')
        split = action == 'xtdata.get_market_data_ex' and isinstance(codes, list) and len(codes) > 4
        timing = msg.get('_center_timing')
        meta = {} if timing is not None else None
        offset, limit, batches = 0, 4, 0
        combined = {}
        while True:
            while self._busy(bridge, channels) and time.monotonic() < deadline:
                if self.stop.wait(.01):
                    break
            if self.stop.is_set():
                raise RuntimeError('center stopped before history dispatch')
            if not batch_memory_headroom():
                raise MemoryError('history query would use the system memory reserve')
            body = dict(params, stock_list=codes[offset:offset + limit]) if split else params
            started = time.monotonic()
            if started >= deadline:
                raise TimeoutError('history deadline exceeded before next batch')
            if timing is not None and not batches:
                timing['forward_at'] = time.time()
            result = request(msg, action, body, deadline - started, route=route, response_meta=meta)
            elapsed = time.monotonic() - started
            batches += 1
            if split and not isinstance(result, dict):
                raise ValueError('expected a stock mapping from get_market_data_ex')
            encoded = json.dumps(result, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
            size = len(encoded.encode('utf-8'))
            count = len(body.get('stock_list') or [])
            with self.lock:
                self.last_batch = dict(bridge_id=bridge, stocks=count, elapsed_ms=round(elapsed * 1000, 2),
                                       result_bytes=size, batch_number=batches)
            if not split:
                break
            combined.update(result)
            offset += count
            if offset >= len(codes):
                del result, encoded
                encoded = json.dumps(combined, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
                combined.clear()
                break
            limit = next_size(count, elapsed, size)
            del result, encoded
        if time.monotonic() >= deadline:
            raise TimeoutError('history deadline exceeded while collecting batches')
        if timing is not None:
            timing.update(response_received_at=time.time(), history_batches=batches,
                          roundtrip_ms=round((time.time() - timing['forward_at']) * 1000, 3))
        reply(msg, encoded_result=(encoded, {}), qmt=meta.get('qmt') if meta and batches == 1 else None)

    def status(self):
        with self.lock:
            return dict(self.executor.status(), last_batch=self.last_batch, priority_requests=sum(self.trades.values()))
