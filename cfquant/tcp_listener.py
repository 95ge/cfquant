"""Persist A's listener separately from SDK destination addresses."""
import ipaddress
import json
import os
import socket
import threading
import uuid

_lock = threading.RLock()


def settings_path():
    from .center_services import runtime_root
    return runtime_root() / 'config/tcp-listener.json'


def normalize_settings(bind_host, port):
    try:
        address = ipaddress.ip_address(str(bind_host).strip())
    except ValueError:
        raise ValueError('TCP 监听地址必须是本机 IP，全部 IPv4 网卡使用 0.0.0.0')
    try:
        number = int(str(port))
    except (TypeError, ValueError):
        raise ValueError('TCP 端口必须是 1 到 65535 的整数')
    if not 1 <= number <= 65535:
        raise ValueError('TCP 端口必须是 1 到 65535 的整数')
    if address.is_multicast:
        raise ValueError('TCP 监听地址不能使用组播地址')
    host = str(address)
    connect_host = ('127.0.0.1' if address.version == 4 else '::1') if address.is_unspecified else host
    return dict(bind_host=host, port=number, connect_host=connect_host)


def load_settings(default_port=2049):
    # A saved UI choice wins over inherited launch values, including restarts.
    path = settings_path()
    with _lock:
        if path.exists():
            data = json.loads(path.read_text(encoding='utf-8'))
            return normalize_settings(data['bind_host'], data['port'])
    return normalize_settings(os.environ.get('CFQUANT_SOCKET_BIND_HOST') or '0.0.0.0',
                              os.environ.get('CFQUANT_SOCKET_PORT') or default_port)


def save_settings(body, current_port=None):
    if not isinstance(body, dict):
        raise ValueError('TCP 设置必须是 JSON 对象')
    settings = normalize_settings(body.get('bind_host', ''), body.get('port'))
    # Check local address ownership and, when changing ports, availability.
    # The current listener still owns its port until A exits.
    family = socket.AF_INET6 if ':' in settings['bind_host'] else socket.AF_INET
    probe_port = 0 if settings['port'] == current_port else settings['port']
    try:
        with socket.socket(family, socket.SOCK_STREAM) as probe:
            if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            probe.bind((settings['bind_host'], probe_port))
    except OSError as error:
        raise ValueError('TCP 地址不可用或端口已被占用：%s' % error)
    path = settings_path()
    with _lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + '.' + uuid.uuid4().hex + '.tmp')
        try:
            temporary.write_text(json.dumps(settings, ensure_ascii=False), encoding='utf-8')
            os.replace(str(temporary), str(path))
        finally:
            if temporary.exists():
                temporary.unlink()
    return settings
