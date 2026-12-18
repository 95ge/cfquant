# -*- coding: utf-8 -*-
import queue
import threading
import time

from .config import get_config
from .callback_dispatcher import CallbackDispatcher, dispatch_callbacks
from .pipe_transport import (
    DEFAULT_PIPE_NAME,
    connect_pipe,
    dumps_pipe_message,
    loads_pipe_message,
    normalize_pipe_name,
)
from .protocol import decode_value, dumps_message, loads_message, new_id, pack_request
from .rpc_timing import RpcTiming


class PipeRpcClient(object):
    """
    External Python RPC client over the cfquant named-pipe hub.
    """

    def __init__(self, pipe_name=None, request_channel=None, timeout=None, client_id=None, connect_timeout_ms=None):
        cfg = get_config()
        self.pipe_name = normalize_pipe_name(pipe_name or cfg.get("pipe_name") or DEFAULT_PIPE_NAME)
        self.request_channel = request_channel or cfg["request_channel"]
        self.timeout = float(timeout or cfg["timeout"])
        self.client_id = client_id or cfg.get("client_id") or new_id("pipe_client")
        self.reply_channel = self.client_id
        self.connect_timeout_ms = int(connect_timeout_ms or cfg.get("pipe_connect_timeout_ms") or 3000)
        self._rx_conn = None
        self._tx_conn = None
        self._pending = {}
        self._callbacks = {}
        self._lock = threading.RLock()
        self._pending_lock = threading.RLock()
        self._started = False
        self._closed = False
        self._recv_thread = None
        self._event_dispatcher = CallbackDispatcher(self._dispatch_event, self._callback_buffer_failed)

    def start(self):
        with self._lock:
            self._event_dispatcher.check_request()
            if self._started and self._recv_thread is not None and self._recv_thread.is_alive():
                return
            if self._started:
                self._started = False
                self._close_conns_locked()
            try:
                self._rx_conn = connect_pipe(self.pipe_name, timeout_ms=self.connect_timeout_ms)
                self._rx_conn.write_frame(dumps_pipe_message({
                    "type": "hello",
                    "role": "api_rx",
                    "client_id": self.client_id,
                }))
                self._tx_conn = connect_pipe(self.pipe_name, timeout_ms=self.connect_timeout_ms)
                self._tx_conn.write_frame(dumps_pipe_message({
                    "type": "hello",
                    "role": "api_tx",
                    "client_id": self.client_id,
                }))
            except BaseException:
                # A retry must not orphan the receive pipe when opening or
                # registering the send pipe failed halfway through startup.
                self.close()
                raise
            self._started = True
            self._closed = False
            generation = self._event_dispatcher.start()
            self._recv_thread = threading.Thread(target=self._recv_loop, args=(self._rx_conn, generation))
            self._recv_thread.daemon = True
            self._recv_thread.start()

    def close(self):
        with self._lock:
            self._event_dispatcher.stop()
            self._started = False
            self._closed = True
            self._close_conns_locked()
            self._fail_pending("cfquant pipe client closed")

    _decode_result = staticmethod(decode_value)

    def request(self, action, params=None, timeout=None, request_channel=None, response_meta=None):
        effective_timeout = float(timeout or self.timeout)
        request_id = new_id("req")
        raw = pack_request(
            action,
            params=params,
            reply_channel=self.reply_channel,
            client_id=self.client_id,
            request_id=request_id,
            timeout=effective_timeout,
            collect_timing=response_meta is not None,
        )
        q = queue.Queue(maxsize=1)
        timing = RpcTiming(response_meta, request_id)
        try:
            with self._lock:
                self.start()
                with self._pending_lock:
                    self._pending[request_id] = q
                try:
                    self._send_request(raw, request_channel or self.request_channel)
                    timing.sent()
                except Exception:
                    self.close()
                    raise
            try:
                from .client import _wait_response

                msg = _wait_response(q, effective_timeout)
            except queue.Empty:
                from .client import CfquantTimeout

                raise CfquantTimeout("cfquant pipe request timeout: %s" % action)
            timing.received(msg)
            if not msg.get("ok"):
                err = msg.get("error") or {}
                from .client import CfquantError

                raise CfquantError(err.get("message") or str(err), details=err)
            return timing.decode(msg.get("result"), self._decode_result)
        except (KeyboardInterrupt, SystemExit):
            self.close()
            raise
        finally:
            timing.finish()
            with self._pending_lock:
                self._pending.pop(request_id, None)

    def publish_event(self, channel, payload):
        raw = dumps_message(payload)
        self.start()
        self._send_request(raw, channel)

    def add_callback(self, event, callback):
        if callback is None:
            return
        self._callbacks.setdefault(event, []).append(callback)

    def remove_callback(self, event, callback):
        callbacks = self._callbacks.get(event) or []
        if callback in callbacks:
            callbacks.remove(callback)

    def _send_request(self, payload, request_channel):
        conn = self._tx_conn
        if conn is None:
            from .client import CfquantError

            raise CfquantError("cfquant pipe client not started")
        conn.write_frame(dumps_pipe_message({
            "type": "request",
            "role": "api_tx",
            "client_id": self.client_id,
            "request_channel": request_channel,
            "payload": payload,
        }))

    def _recv_loop(self, expected_conn, generation):
        disconnect_message = "cfquant pipe connection closed"
        while True:
            try:
                with self._lock:
                    if not self._started or self._rx_conn is not expected_conn:
                        return
                    conn = expected_conn
                if conn is None:
                    disconnect_message = "cfquant pipe receive connection missing"
                    break
                raw = conn.read_frame()
                if raw is None:
                    disconnect_message = "cfquant pipe receive connection closed"
                    break
                parse_started = time.perf_counter()
                envelope = loads_pipe_message(raw)
                payload = envelope.get("payload") if envelope else raw
                msg = loads_message(payload)
                if not msg:
                    continue
                with self._lock:
                    if not self._started or self._rx_conn is not expected_conn:
                        return
                    msg_type = msg.get("type")
                    if msg_type == "response":
                        msg["_client_parse_ms"] = round((time.perf_counter() - parse_started) * 1000, 3)
                        with self._pending_lock:
                            q = self._pending.pop(msg.get("id"), None)
                        if q:
                            q.put(msg)
                    elif msg_type == "event":
                        self._event_dispatcher.submit(generation, msg, raw=payload)
            except Exception as e:
                disconnect_message = "cfquant pipe receive failed: %s" % e
                break
        self._mark_disconnected(disconnect_message, expected_conn=expected_conn)

    def _mark_disconnected(self, message, expected_conn=None):
        with self._lock:
            if expected_conn is not None and self._rx_conn is not expected_conn:
                return
            if not self._started and self._rx_conn is None and self._tx_conn is None:
                return
            self._started = False
            self._event_dispatcher.stop()
            self._close_conns_locked()
            self._fail_pending(message)

    def callback_status(self):
        return self._event_dispatcher.status()

    def _callback_buffer_failed(self, error, generation=None):
        with self._lock:
            if generation is not None and not self._event_dispatcher.is_generation(generation):
                return
            self._mark_disconnected("cfquant callback buffering failed: %s" % error)

    def _close_conns_locked(self):
        conns = [self._rx_conn, self._tx_conn]
        self._rx_conn = None
        self._tx_conn = None
        for conn in conns:
            if conn is None:
                continue
            try:
                conn.close()
            except Exception:
                pass

    def _fail_pending(self, message):
        with self._pending_lock:
            pending = list(self._pending.values())
            self._pending.clear()
        for q in pending:
            try:
                q.put_nowait({"ok": False, "error": {"message": message}})
            except Exception:
                pass

    def _dispatch_event(self, msg):
        dispatch_callbacks(self._callbacks, msg, self._event_dispatcher.is_current_callback)
