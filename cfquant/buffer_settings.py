"""Persistent budgets for A's TCP and pipe send buffers (applied on restart)."""
import json
import os
import threading
import time
import uuid

_lock = threading.RLock()
DEFAULTS = dict(tcp_frames=65536, tcp_mib=256, pipe_frames=65536, pipe_mib=256)


def settings_path():
    from .center_services import runtime_root
    return runtime_root() / 'config/buffers.json'


def normalize(body):
    if not isinstance(body, dict) or set(body) != set(DEFAULTS):
        raise ValueError('请提供 TCP 和管道缓冲的帧数与 MiB 容量')
    result = {}
    for key in DEFAULTS:
        try:
            value = int(str(body[key]))
        except (TypeError, ValueError):
            raise ValueError('缓冲容量必须是整数')
        maximum = 1048576 if key.endswith('frames') else 4096
        if not 1 <= value <= maximum:
            raise ValueError('%s 必须为 1–%s' % (key, maximum))
        result[key] = value
    return result


def load_settings():
    from .flow_control import transport_frame_limit
    with _lock:
        path = settings_path()
        if path.exists():
            return normalize(json.loads(path.read_text(encoding='utf-8')))
    return normalize(dict(
        tcp_frames=transport_frame_limit('CFQUANT_SOCKET_MAX_FRAMES'), tcp_mib=DEFAULTS['tcp_mib'],
        pipe_frames=transport_frame_limit('CFQUANT_PIPE_SEND_MAX_FRAMES'),
        pipe_mib=max(1, int(os.environ.get('CFQUANT_PIPE_SEND_MAX_BYTES', DEFAULTS['pipe_mib'] * 1048576)) // 1048576)))


def save_settings(body):
    settings = normalize(body)
    with _lock:
        path = settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            temporary.write_text(json.dumps(settings), encoding='utf-8')
            os.replace(str(temporary), str(path))
        finally:
            if temporary.exists():
                temporary.unlink()
    return settings


def queue_metrics(used, capacity, unit='条', rejected=0):
    percent = used / capacity * 100 if capacity and used is not None else None
    return dict(used=used, capacity=capacity, unit=unit, percent=percent,
                state='unknown' if percent is None else 'full' if percent >= 100 else 'warning' if percent >= 80 else 'normal',
                rejected=rejected)


def system_performance(status, collector):
    """Only numeric diagnostics; never persist connection identities or credentials."""
    state = status.get('status') or status
    center = state.get('center') or status.get('center') or {}
    tcp = center.get('tcp') or {}
    queues = {}
    if tcp:
        queues['tcp_ingress'] = queue_metrics(tcp.get('ingress_bytes', 0), tcp.get('max_bytes'), 'bytes', tcp.get('failures', 0))
        queues['tcp_send'] = queue_metrics(tcp.get('max_peer_buffered_bytes'), tcp.get('max_bytes'), 'bytes', tcp.get('failures', 0))
        queues['tcp_frames'] = queue_metrics(tcp.get('max_peer_buffered_frames'), tcp.get('max_frames'), '帧')
    for key in ('requests', 'trade_requests', 'control_requests'):
        row = center.get(key) or {}
        if row:
            queues[key] = queue_metrics(row.get('queued_requests', 0), row.get('max_pending'), rejected=row.get('rejected_requests', 0))
    senders = state.get('send_queues') or []
    for key, used, capacity, unit in [('pipe_bytes', 'buffered_bytes', 'max_bytes', 'bytes'), ('pipe_frames', 'buffered_frames', 'max_frames', '帧')]:
        if senders:
            row = max(senders, key=lambda s: s.get(used, 0) / (s.get(capacity) or 1))
            queues[key] = queue_metrics(row.get(used, 0), row.get(capacity), unit, sum(s.get('rejected_frames', 0) for s in senders))
        elif state.get('send_max_frames'):
            queues[key] = queue_metrics(0, state.get('send_max_bytes' if key == 'pipe_bytes' else 'send_max_frames'), unit)
    queues['collector'] = queue_metrics(collector.get('queue_size', 0), collector.get('queue_capacity'), rejected=collector.get('dropped', 0))
    return dict(available=True, buffers=queues, sampled_at=time.time())
