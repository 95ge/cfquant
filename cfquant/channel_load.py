"""Bounded, passive request counters for the center's diagnostics snapshot."""
from collections import Counter
import threading
import time


def request_group(action):
    if action.startswith(('xtdata.', 'qmt_inner.')):
        return 'market'
    if action.startswith(('xttrader.query_', 'cftrader.query_')):
        return 'account'
    if action.startswith(('xttrader.order_', 'xttrader.cancel_', 'cftrader.')):
        return 'trade'
    return 'other'


class ChannelLoad:
    """Aggregate complete seconds. Never retain RPC bodies or return values."""
    window = 5
    max_keys = 512

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.lock = threading.Lock()
        self.buckets = {}

    def record(self, msg, action, group):
        client = str(msg.get('client_id') or msg.get('reply_channel') or '-')[:96]
        pid = msg.get('client_pid')
        pid = pid if type(pid) is int and 0 < pid <= 0xffffffff else None
        key = (client, pid, action[:96])
        with self.lock:
            second = int(self.clock())
            if second not in self.buckets:
                self.buckets = {k: v for k, v in self.buckets.items() if k >= second - self.window}
                self.buckets[second] = (Counter(), Counter())
            totals, calls = self.buckets[second]
            totals[group] += 1
            if len(calls) < self.max_keys or key in calls:
                calls[key] += 1

    def snapshot(self):
        with self.lock:
            now = int(self.clock())
            # Completed buckets are immutable once we release the lock.
            buckets = [v for k, v in self.buckets.items() if now - self.window <= k < now]
        groups, clients, actions = Counter(), Counter(), {}
        for totals, calls in buckets:
            groups.update(totals)
            for (client, pid, action), count in calls.items():
                identity = (client, pid)
                clients[identity] += count
                actions.setdefault(identity, Counter())[action] += count
        top = []
        for identity, count in clients.most_common(10):
            action, hits = actions[identity].most_common(1)[0]
            top.append(dict(client=identity[0], pid=identity[1], count=count,
                            action=action, action_count=hits))
        return dict(window_seconds=self.window, counts=dict(groups), top=top,
                    active_clients=len(clients), omitted=sum(groups.values()) - sum(clients.values()))


def load_report(state, parent_pid, now=None):
    """Allowlist the local monitor response instead of exposing the entire hub."""
    center = state.get('center') or {}
    sample = center.get('channel_load')
    if not sample or not state.get('running') or (parent_pid and parent_pid != state.get('pid')):
        return dict(available=False)
    now = time.time() if now is None else now
    at = state.get('sampled_at', 0)
    tcp = center.get('tcp') or {}
    queues = {name: center.get(name) or {} for name in ('requests', 'trade_requests', 'control_requests')}
    def usage(row, name):
        limit = row.get('max_' + name)
        used = row.get('buffered_' + name, row.get('max_peer_buffered_' + name))
        return used / limit if limit and used is not None else 0

    senders = state.get('send_queues') or []
    def pressure(rows):
        return max((max(usage(row, 'bytes'), usage(row, 'frames')) for row in rows), default=0)

    return dict(available=True, sampled_at=at, stale=now - at > 10 or not center.get('connected'),
                traffic=sample, queues=queues, tcp_clients=tcp.get('clients'),
                pending=state.get('pending_count'), channels=state.get('channel_activity', []),
                waiting=state.get('waiting_by_group', {}), reply_wait_ms=state.get('oldest_reply_ms', 0),
                max_wait_ms=max(q.get('oldest_age_ms', 0) for q in queues.values()),
                send_wait_ms=max((s.get('oldest_age_ms', 0) for s in senders), default=0),
                pipe_pressure=pressure(senders), tcp_pressure=pressure([tcp]))
