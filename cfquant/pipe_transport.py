from .diagnostic_context import versioned_message
# -*- coding: utf-8 -*-
import ctypes
import json
import os
import queue
import struct
import sys
import threading
import time
import uuid
from ctypes import wintypes

from .logging_i18n import get_log_enabled, translate_log
from .flow_control import OrderedSender, transport_frame_limit


DEFAULT_PIPE_NAME = os.environ.get("CFQUANT_PIPE_NAME", r"\\.\pipe\cfquant_pipe_hub")
PIPE_MESSAGE_PREFIX = "cfpipe:"

GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
OPEN_EXISTING = 3
PIPE_ACCESS_DUPLEX = 0x00000003
PIPE_TYPE_BYTE = 0x00000000
PIPE_READMODE_BYTE = 0x00000000
PIPE_WAIT = 0x00000000
PIPE_UNLIMITED_INSTANCES = 255
NMPWAIT_WAIT_FOREVER = 0xFFFFFFFF

ERROR_FILE_NOT_FOUND = 2
ERROR_ACCESS_DENIED = 5
ERROR_BROKEN_PIPE = 109
ERROR_PIPE_BUSY = 231
ERROR_NO_DATA = 232
ERROR_PIPE_NOT_CONNECTED = 233
ERROR_PIPE_CONNECTED = 535

DEFAULT_BUFFER_SIZE = 65536
DEFAULT_MAX_FRAME_SIZE = 128 * 1024 * 1024


def is_windows():
    return os.name == "nt"


def normalize_pipe_name(pipe_name=None):
    pipe_name = str(pipe_name or DEFAULT_PIPE_NAME)
    if pipe_name.lower().startswith("\\\\.\\pipe\\"):
        return pipe_name
    name = pipe_name.strip("\\/")
    return r"\\.\pipe\%s" % name


def dumps_pipe_message(payload):
    data = dict(payload)
    data.setdefault("protocol", "cfquant_pipe")
    data.setdefault("ts", int(time.time() * 1000))
    return PIPE_MESSAGE_PREFIX + json.dumps(data, ensure_ascii=False, separators=(",", ":"))


def loads_pipe_message(raw):
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    if not isinstance(raw, str) or not raw.startswith(PIPE_MESSAGE_PREFIX):
        return None
    try:
        data = json.loads(raw[len(PIPE_MESSAGE_PREFIX):])
    except Exception:
        return None
    if not isinstance(data, dict) or data.get("protocol") != "cfquant_pipe":
        return None
    return data


class _Kernel32(object):
    def __init__(self):
        if not is_windows():
            raise OSError("named pipe transport requires Windows")
        self.dll = ctypes.WinDLL("kernel32", use_last_error=True)
        self.INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

        self.dll.CreateFileW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.HANDLE,
        ]
        self.dll.CreateFileW.restype = wintypes.HANDLE

        self.dll.CreateNamedPipeW.argtypes = [
            wintypes.LPCWSTR,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.LPVOID,
        ]
        self.dll.CreateNamedPipeW.restype = wintypes.HANDLE

        self.dll.ConnectNamedPipe.argtypes = [wintypes.HANDLE, wintypes.LPVOID]
        self.dll.ConnectNamedPipe.restype = wintypes.BOOL

        self.dll.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
        self.dll.DisconnectNamedPipe.restype = wintypes.BOOL

        self.dll.ReadFile.argtypes = [
            wintypes.HANDLE,
            wintypes.LPVOID,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            wintypes.LPVOID,
        ]
        self.dll.ReadFile.restype = wintypes.BOOL

        self.dll.WriteFile.argtypes = [
            wintypes.HANDLE,
            wintypes.LPCVOID,
            wintypes.DWORD,
            ctypes.POINTER(wintypes.DWORD),
            wintypes.LPVOID,
        ]
        self.dll.WriteFile.restype = wintypes.BOOL

        self.dll.FlushFileBuffers.argtypes = [wintypes.HANDLE]
        self.dll.FlushFileBuffers.restype = wintypes.BOOL

        self.dll.CloseHandle.argtypes = [wintypes.HANDLE]
        self.dll.CloseHandle.restype = wintypes.BOOL

        self.dll.WaitNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD]
        self.dll.WaitNamedPipeW.restype = wintypes.BOOL

        self.cancel_io_ex = getattr(self.dll, "CancelIoEx", None)
        if self.cancel_io_ex is not None:
            self.cancel_io_ex.argtypes = [wintypes.HANDLE, wintypes.LPVOID]
            self.cancel_io_ex.restype = wintypes.BOOL

    def last_error(self):
        return ctypes.get_last_error()

    def raise_last_error(self, message):
        error = self.last_error()
        raise OSError(error, "%s failed with winerror=%s" % (message, error))

    def invalid_handle(self, handle):
        return handle in (None, 0, self.INVALID_HANDLE_VALUE)


_kernel32 = None
_kernel32_lock = threading.Lock()


def kernel32():
    global _kernel32
    with _kernel32_lock:
        if _kernel32 is None:
            _kernel32 = _Kernel32()
        return _kernel32


class NamedPipeConnection(object):
    def __init__(self, handle, name="", owner_server_side=False, max_frame_size=DEFAULT_MAX_FRAME_SIZE):
        self.handle = handle
        self.name = name
        self.owner_server_side = bool(owner_server_side)
        self.max_frame_size = int(max_frame_size)
        self.write_lock = threading.RLock()
        self.closed = False

    def read_frame(self):
        header = self._read_exact(8)
        if header is None:
            return None
        size = struct.unpack("!Q", header)[0]
        if size > self.max_frame_size:
            raise ValueError("named pipe frame too large: %s > %s" % (size, self.max_frame_size))
        if size == 0:
            return ""
        data = self._read_exact(size)
        if data is None:
            return None
        return data.decode("utf-8", errors="replace")

    def write_frame(self, payload):
        if isinstance(payload, str):
            data = payload.encode("utf-8")
        else:
            data = bytes(payload)
        frame = struct.pack("!Q", len(data)) + data
        self._write_all(frame)

    def close(self):
        if self.closed:
            return
        self.closed = True
        k32 = kernel32()
        try:
            if k32.cancel_io_ex is not None:
                try:
                    k32.cancel_io_ex(self.handle, None)
                except Exception:
                    pass
            if self.owner_server_side:
                try:
                    k32.dll.DisconnectNamedPipe(self.handle)
                except Exception:
                    pass
        finally:
            try:
                k32.dll.CloseHandle(self.handle)
            except Exception:
                pass

    def _read_exact(self, size):
        chunks = []
        remaining = int(size)
        k32 = kernel32()
        while remaining > 0:
            chunk_size = min(remaining, DEFAULT_BUFFER_SIZE)
            buf = ctypes.create_string_buffer(chunk_size)
            read = wintypes.DWORD(0)
            ok = k32.dll.ReadFile(self.handle, buf, chunk_size, ctypes.byref(read), None)
            if not ok:
                error = k32.last_error()
                if error in (ERROR_BROKEN_PIPE, ERROR_NO_DATA, ERROR_PIPE_NOT_CONNECTED):
                    return None
                raise OSError(error, "ReadFile failed with winerror=%s" % error)
            if read.value == 0:
                return None
            chunks.append(buf.raw[:read.value])
            remaining -= read.value
        return b"".join(chunks)

    def _write_all(self, data):
        offset = 0
        total = len(data)
        k32 = kernel32()
        with self.write_lock:
            while offset < total:
                chunk = data[offset:offset + DEFAULT_BUFFER_SIZE]
                buf = ctypes.create_string_buffer(chunk)
                written = wintypes.DWORD(0)
                ok = k32.dll.WriteFile(self.handle, buf, len(chunk), ctypes.byref(written), None)
                if not ok:
                    error = k32.last_error()
                    raise OSError(error, "WriteFile failed with winerror=%s" % error)
                if written.value <= 0:
                    raise OSError("WriteFile wrote zero bytes")
                offset += written.value


def connect_pipe(pipe_name=None, timeout_ms=3000, stop_event=None):
    pipe_name = normalize_pipe_name(pipe_name)
    k32 = kernel32()
    deadline = time.monotonic() + max(float(timeout_ms), 1.0) / 1000.0
    last_error = None
    while True:
        if stop_event is not None and stop_event.is_set():
            raise ConnectionAbortedError("named pipe connection cancelled")
        handle = k32.dll.CreateFileW(
            pipe_name,
            GENERIC_READ | GENERIC_WRITE,
            0,
            None,
            OPEN_EXISTING,
            0,
            None,
        )
        if not k32.invalid_handle(handle):
            conn = NamedPipeConnection(handle, pipe_name, owner_server_side=False)
            if stop_event is not None and stop_event.is_set():
                conn.close()
                raise ConnectionAbortedError("named pipe connection cancelled")
            return conn
        last_error = k32.last_error()
        if last_error == ERROR_PIPE_BUSY:
            wait_ms = min(50 if stop_event is not None else 250,
                          max(1, int((deadline - time.monotonic()) * 1000)))
            k32.dll.WaitNamedPipeW(pipe_name, wait_ms)
        elif stop_event is not None:
            stop_event.wait(0.05)
        else:
            time.sleep(0.05)
        if stop_event is not None and stop_event.is_set():
            raise ConnectionAbortedError("named pipe connection cancelled")
        if time.monotonic() >= deadline:
            raise OSError(last_error or 0, "connect named pipe timeout pipe=%s winerror=%s" % (pipe_name, last_error))


def create_pipe_instance(pipe_name=None, in_buffer_size=DEFAULT_BUFFER_SIZE, out_buffer_size=DEFAULT_BUFFER_SIZE):
    pipe_name = normalize_pipe_name(pipe_name)
    k32 = kernel32()
    handle = k32.dll.CreateNamedPipeW(
        pipe_name,
        PIPE_ACCESS_DUPLEX,
        PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT,
        PIPE_UNLIMITED_INSTANCES,
        int(out_buffer_size),
        int(in_buffer_size),
        0,
        None,
    )
    if k32.invalid_handle(handle):
        k32.raise_last_error("CreateNamedPipeW")
    return NamedPipeConnection(handle, pipe_name, owner_server_side=True)


def wait_for_pipe_client(connection):
    k32 = kernel32()
    ok = k32.dll.ConnectNamedPipe(connection.handle, None)
    if ok:
        return True
    error = k32.last_error()
    if error == ERROR_PIPE_CONNECTED:
        return True
    raise OSError(error, "ConnectNamedPipe failed with winerror=%s" % error)


class PipeTxClient(object):
    """
    QMT-side tx-like adapter over a named pipe hub.

    It intentionally exposes start_tx/start_txg/push/close so bridge classes can
    reuse the existing channel dispatch code without changing behavior.
    """

    def __init__(
        self,
        pipe_name=None,
        request_channel="cfquant.request",
        request_channels=None,
        bridge_id="default",
        endpoint_name="qmt",
        show=True,
        connect_timeout_ms=3000,
        reconnect_interval=1.0,
        heartbeat_interval=None,
    ):
        self.pipe_name = normalize_pipe_name(pipe_name)
        self.request_channel = request_channel
        self.request_channels = self._normalize_channels(request_channels or [request_channel])
        self.bridge_id = bridge_id or "default"
        self.endpoint_name = endpoint_name or "qmt"
        self.show = show
        self.connect_timeout_ms = int(connect_timeout_ms)
        self.reconnect_interval = float(reconnect_interval)
        if heartbeat_interval is None:
            heartbeat_interval = os.environ.get("CFQUANT_PIPE_HEARTBEAT_SECONDS", "10")
        try:
            self.heartbeat_interval = max(0.0, float(heartbeat_interval))
        except Exception:
            self.heartbeat_interval = 10.0
        self.process_id = os.getpid()
        self.instance_id = os.environ.get("CFQUANT_PIPE_INSTANCE_ID") or "%s.%s.%s.%s" % (
            self.bridge_id,
            self.endpoint_name,
            self.process_id,
            uuid.uuid4().hex[:12],
        )
        self.Q = queue.Queue(maxsize=10000)
        self.running = False
        self.rx_conn = None
        self.tx_conn = None
        self.connection_generation = 0
        self.last_connected_at = 0.0
        self.last_error = ""
        self.conn_lock = threading.RLock()
        self.thread = None
        self.heartbeat_thread = None
        self._sender = None
        self._sender_conn = None
        self._last_send_failure = None
        self._stop_event = threading.Event()
        self._closed = False
        self._connecting_conns = set()
        self.send_max_frames = transport_frame_limit("CFQUANT_PIPE_SEND_MAX_FRAMES")
        self.send_max_bytes = int(os.environ.get("CFQUANT_PIPE_SEND_MAX_BYTES", 256 * 1024 * 1024))
        self.send_timeout = float(os.environ.get("CFQUANT_PIPE_SEND_TIMEOUT", "15"))
        # QMT bridge instances may attach a lightweight status provider.  The
        # provider is included in heartbeat envelopes so the web process can
        # observe callback/quote counters without issuing a request on the
        # already busy QMT thread.
        self.status_provider = None
        self.quote_conn = None
        self._quote_sender = None
        self._quote_thread = None
        self._quote_demand = (None, -1, 0.0)
        self.quote_error = ''

    def start(self):
        with self.conn_lock:
            # A strategy restart creates a new client. Reusing this stop event
            # could reactivate workers still exiting from the previous run.
            if self._closed:
                raise RuntimeError("pipe tx client is closed")
            if self.running:
                return self
            self.running = True
            self.thread = threading.Thread(target=self._connect_loop, name="cfquant-pipe-connect")
            self.thread.daemon = True
            self.thread.start()
            self._quote_thread = threading.Thread(target=self._quote_connect_loop,
                                                   name='cfquant-pipe-quotes', daemon=True)
            self._quote_thread.start()
            if self.heartbeat_interval > 0 or self.send_timeout > 0:
                self.heartbeat_thread = threading.Thread(target=self._heartbeat_loop, name="cfquant-pipe-heartbeat")
                self.heartbeat_thread.daemon = True
                self.heartbeat_thread.start()
        return self

    def start_tx(self):
        return self.start()

    def start_txg(self, request_channel=None):
        if request_channel:
            self.request_channel = request_channel
        return {"code": 0, "msg": "pipe request channel registered"}

    def push(self, key, payload, channel):
        if channel == 'all_gp_hq':
            return self._push_quote(key, payload, channel)
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8", errors="replace")
        conn, generation = self._get_tx_state()
        if conn is None:
            rx_conn, rx_generation = self._get_rx_state()
            if rx_conn is not None:
                self._drop_pair(rx_generation, reason="pipe tx connection missing", conns=(rx_conn,))
            return {"code": -1, "msg": "pipe not connected"}
        try:
            # Strings/bytes are already frozen by the bridge. Never enqueue a
            # mutable native QMT callback object or replay after reconnecting.
            if not isinstance(payload, str):
                raise TypeError("pipe publish payload must be an encoded string")
            with self.conn_lock:
                if self._closed:
                    return {"code": -1, "msg": "pipe tx client is closed"}
                if (self.tx_conn, self.connection_generation) != (conn, generation):
                    raise RuntimeError("pipe connection changed before send")
                if self._sender is None or self._sender_conn is not conn:
                    def send(item):
                        kind, body, target = item
                        envelope = self._pipe_envelope("heartbeat", "qmt_tx") if kind == "__cfquant_heartbeat__" else self._pipe_envelope("publish", "qmt_tx", {
                            "key": kind, "channel": target, "payload": body,
                            "event_passthrough": kind == "event" and body.startswith("cfquant:"),
                        })
                        conn.write_frame(dumps_pipe_message(envelope))
                    self._sender = OrderedSender(send, lambda error: self._drop_pair(
                        generation, reason="pipe sender failed: %s" % error, conns=(conn,)),
                        max_items=self.send_max_frames, max_bytes=self.send_max_bytes)
                    self._sender_conn = conn
                sender = self._sender
            sender.submit((key, payload, channel), size=sys.getsizeof(payload) + 1024)
            return {"code": 0, "msg": "queued"}
        except Exception as e:
            message = "pipe push failed: %s" % e
            self._log(message)
            self._drop_pair(generation, reason=message, conns=(conn,))
            return {"code": -1, "msg": str(e)}

    def close(self):
        with self.conn_lock:
            self._closed = True
            self.running = False
            self._stop_event.set()
            connecting = tuple(self._connecting_conns)
            self._connecting_conns.clear()
            sender = self._sender
            workers = (self.thread, self.heartbeat_thread)
        self._drop_quote()
        workers += (self._quote_thread,)
        # Interrupt ReadFile/WriteFile, including either hello handshake,
        # before joining. Native cleanup and joins must not hold conn_lock.
        self._drop_pair(None, reason="pipe tx client closed", conns=connecting)
        # A concurrent submit may have started the sender just before it was
        # closed. Read its thread only after close prevents further submits.
        workers += (getattr(sender, "_thread", None),)
        try:
            self.Q.put_nowait(None)
        except queue.Full:
            pass
        deadline = time.monotonic() + 1.0
        for worker in workers:
            if worker is not None and worker is not threading.current_thread() and worker.is_alive():
                worker.join(max(0.0, deadline - time.monotonic()))

    def _open_connection(self, role):
        conn = connect_pipe(self.pipe_name, timeout_ms=self.connect_timeout_ms,
                            stop_event=self._stop_event)
        try:
            with self.conn_lock:
                if self._closed:
                    raise ConnectionAbortedError("pipe tx client is closed")
                self._connecting_conns.add(conn)
            conn.write_frame(dumps_pipe_message(self._pipe_envelope("hello", role)))
            if self._stop_event.is_set():
                raise ConnectionAbortedError("pipe tx client is closed")
            return conn
        except BaseException:
            with self.conn_lock:
                self._connecting_conns.discard(conn)
            self._close_conns((conn,))
            raise

    def _connect_loop(self):
        while self.running and not self._stop_event.is_set():
            rx_conn = None
            tx_conn = None
            generation = None
            try:
                rx_conn = self._open_connection("qmt_rx")
                tx_conn = self._open_connection("qmt_tx")
                with self.conn_lock:
                    if self._closed:
                        raise ConnectionAbortedError("pipe tx client is closed")
                    self._connecting_conns.difference_update((rx_conn, tx_conn))
                    self.connection_generation += 1
                    generation = self.connection_generation
                    self.rx_conn = rx_conn
                    self.tx_conn = tx_conn
                    self.last_connected_at = time.time()
                    self.last_error = ""
                self._log(
                    "pipe connected pipe=%s request_channel=%s bridge_id=%s"
                    % (self.pipe_name, self.request_channel, self.bridge_id)
                )
                self._read_loop(rx_conn, generation)
            except Exception as e:
                with self.conn_lock:
                    if self.running and not self._closed:
                        self.last_error = str(e)
                        self._log("pipe connect/read failed: %s" % e)
            finally:
                with self.conn_lock:
                    self._connecting_conns.difference_update((rx_conn, tx_conn))
                if generation is None:
                    self._close_conns((rx_conn, tx_conn))
                else:
                    self._drop_pair(generation, conns=(rx_conn, tx_conn))
            if self._stop_event.wait(max(0.0, self.reconnect_interval)):
                break

    class _TimedRequest(str):
        """Keep the original wire data and the local read time together in Q."""

    def _read_loop(self, conn, generation):
        while self.running and not self._stop_event.is_set() and self._get_rx_state() == (conn, generation):
            raw = conn.read_frame()
            if raw is None:
                break
            received_at = time.time()
            received_monotonic = time.perf_counter()
            envelope = loads_pipe_message(raw)
            if envelope:
                payload = envelope.get("payload")
                if envelope.get("collect_timing") and isinstance(payload, str):
                    payload = self._TimedRequest(payload)
                    payload.received_at = received_at
                    payload.received_monotonic = received_monotonic
                if isinstance(payload, str) and payload.startswith('cfquant.uplink:'):
                    self._set_quote_demand(json.loads(payload[len('cfquant.uplink:'):]))
                    continue
                if payload and not self._queue_received(payload):
                    return
                continue
            if not self._queue_received(raw):
                return

    def _queue_received(self, payload):
        # A stopped bridge no longer drains Q. Never leave the reader blocked
        # forever in put() when its bounded queue is full at shutdown.
        while self.running and not self._stop_event.is_set():
            try:
                self.Q.put(payload, timeout=0.1)
                return True
            except queue.Full:
                pass
        return False

    def _get_rx_conn(self):
        with self.conn_lock:
            return self.rx_conn

    def _get_tx_conn(self):
        with self.conn_lock:
            return self.tx_conn

    def _get_rx_state(self):
        with self.conn_lock:
            return self.rx_conn, self.connection_generation

    def _get_tx_state(self):
        with self.conn_lock:
            return self.tx_conn, self.connection_generation

    def _get_conn(self):
        with self.conn_lock:
            if self.rx_conn is not None and self.tx_conn is not None:
                return self.rx_conn
            return None

    def _get_conns(self):
        with self.conn_lock:
            return self.rx_conn, self.tx_conn

    def _drop_conn(self, conn):
        if conn is None:
            return
        with self.conn_lock:
            generation = self.connection_generation if conn is self.rx_conn or conn is self.tx_conn else None
        if generation is None:
            self._close_conns((conn,))
            return
        self._drop_pair(generation, conns=(conn,))

    def _drop_conns(self, conns):
        self._drop_pair(None, conns=conns)

    def _drop_pair(self, generation=None, reason="", conns=()):
        close_conns = []
        with self.conn_lock:
            if generation is None or self.connection_generation == generation:
                if self._sender is not None:
                    self._sender.close()
                    if reason and not self._closed:
                        self._last_send_failure = dict(self._sender.status(), reason=reason)
                self._sender = None
                self._sender_conn = None
                for conn in (self.rx_conn, self.tx_conn):
                    if conn is not None and conn not in close_conns:
                        close_conns.append(conn)
                self.rx_conn = None
                self.tx_conn = None
                self._quote_demand = (None, -1, 0.0)
                if reason:
                    self.last_error = reason
            for conn in conns or ():
                if conn is None:
                    continue
                if conn not in close_conns:
                    close_conns.append(conn)
        self._close_conns(close_conns)

    def _close_conns(self, conns):
        for conn in conns or ():
            if conn is None:
                continue
            try:
                conn.close()
            except Exception:
                pass

    def _heartbeat_loop(self):
        next_heartbeat = time.monotonic() + self.heartbeat_interval
        while self.running:
            self._stop_event.wait(0.5)
            if not self.running:
                break
            conn, generation = self._get_tx_state()
            if conn is None:
                continue
            sender = self._sender
            if sender is not None and self.send_timeout > 0 and sender.status()["oldest_age_ms"] > self.send_timeout * 1000:
                self._drop_pair(generation, reason="pipe send backlog timed out", conns=(conn,))
                continue
            if self.heartbeat_interval <= 0 or time.monotonic() < next_heartbeat:
                continue
            next_heartbeat = time.monotonic() + self.heartbeat_interval
            try:
                # Queue behind data; the watchdog must never block in WriteFile.
                self.push("__cfquant_heartbeat__", "", "")
            except Exception as e:
                message = "pipe heartbeat failed: %s" % e
                self._log(message)
                self._drop_pair(generation, reason=message, conns=(conn,))

    def _pipe_envelope(self, msg_type, role, extra=None):
        data = {
            "type": msg_type,
            "role": role,
            "bridge_id": self.bridge_id,
            "request_channel": self.request_channel,
            "request_channels": self.request_channels,
            "endpoint_name": self.endpoint_name,
            "instance_id": self.instance_id,
            "process_id": self.process_id,
            "heartbeat_interval": self.heartbeat_interval,
        }
        if msg_type in ("hello", "heartbeat") and callable(self.status_provider):
            try:
                telemetry = self.status_provider()
                if isinstance(telemetry, dict):
                    data["telemetry"] = telemetry.get("telemetry", telemetry)
            except Exception as error:
                data["telemetry_error"] = str(error)
        if extra:
            data.update(extra)
        return data

    def send_status(self):
        sender = self._sender
        result = sender.status() if sender is not None else {"queued_frames": 0, "buffered_bytes": 0, "error": self.last_error}
        result['max_frames'] = self.send_max_frames
        result['max_bytes'] = self.send_max_bytes
        result['last_failure'] = self._last_send_failure
        result['quotes'] = self._quote_sender.status() if self._quote_sender else {'error': self.quote_error}
        result['quote_demand'] = self.quote_demand_active()
        return result

    def _set_quote_demand(self, data):
        epoch, revision = data.get('epoch'), int(data.get('revision', 0))
        with self.conn_lock:
            if self._quote_demand[0] == epoch and revision < self._quote_demand[1]:
                return
            expires = time.monotonic() + min(15, max(0, float(data.get('ttl', 0)))) if data.get('enabled') else 0.0
            self._quote_demand = (epoch, revision, expires)

    def quote_demand_active(self):
        return self.quote_conn is not None and time.monotonic() < self._quote_demand[2]

    def _quote_connect_loop(self):
        # The large uplink has its own connection, FIFO writer and watchdog.
        # Never reconnect or write synchronously inside the native callback.
        while not self._stop_event.is_set():
            conn = None
            try:
                if time.monotonic() >= self._quote_demand[2]:
                    self._stop_event.wait(.1)
                    continue
                conn = self._open_connection('qmt_quote')
                with self.conn_lock:
                    self._connecting_conns.discard(conn)
                    if self._closed:
                        raise ConnectionAbortedError('pipe quote client closed')
                    self._quote_sender = OrderedSender(
                        # This connection's hello fixes source and channel.
                        # Forward the frozen event without a second JSON envelope.
                        lambda item, target=conn: target.write_frame(item[1]),
                        lambda error, target=conn: self._drop_quote(str(error), target),
                        max_items=self.send_max_frames, max_bytes=self.send_max_bytes)
                    self.quote_conn = conn
                while not self._stop_event.wait(.2) and self.quote_conn is conn:
                    sender = self._quote_sender
                    if time.monotonic() >= self._quote_demand[2]:
                        break
                    if sender and self.send_timeout > 0 and sender.status()['oldest_age_ms'] > self.send_timeout * 1000:
                        raise TimeoutError('quote uplink backlog expired')
            except Exception as error:
                self.quote_error = str(error)
            finally:
                if conn is not None:
                    with self.conn_lock:
                        self._connecting_conns.discard(conn)
                    self._drop_quote(conn=conn)
            self._stop_event.wait(self.reconnect_interval)

    def _push_quote(self, key, payload, channel):
        with self.conn_lock:
            sender, conn = self._quote_sender, self.quote_conn
        if sender is None or conn is None:
            return {'code': -1, 'msg': 'quote uplink is not connected'}
        try:
            if not isinstance(payload, str):
                raise TypeError('quote payload must be an encoded string')
            sender.submit((key, payload, channel), size=sys.getsizeof(payload) + 1024)
            return {'code': 0, 'msg': 'queued'}
        except Exception as error:
            self._drop_quote(str(error), conn)
            return {'code': -1, 'msg': str(error)}

    def _drop_quote(self, reason='', conn=None):
        with self.conn_lock:
            target = conn or self.quote_conn
            if conn is None or self.quote_conn is conn:
                if self._quote_sender:
                    self._quote_sender.close()
                self._quote_sender = None
                self.quote_conn = None
                if reason:
                    self.quote_error = reason
        self._close_conns((target,))

    def _log(self, msg):
        if self.show and get_log_enabled():
            print(versioned_message("cfquant pipe tx %s" % translate_log(msg)))

    def _normalize_channels(self, channels):
        result = []
        for channel in channels or []:
            channel = str(channel or "").strip()
            if channel and channel not in result:
                result.append(channel)
        return result or [self.request_channel]
