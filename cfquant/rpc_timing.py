"""Per-request diagnostics; never change the RPC method's return value."""
import time
from functools import wraps


def timing_options(response_meta):
    # Older clients and user-provided adapters may only accept the original arguments.
    return {} if response_meta is None else {"response_meta": response_meta}


def timed_sdk_call(function):
    """Measure the public call including routing and result conversion."""
    @wraps(function)
    def call(*args, **kwargs):
        output = kwargs.get("response_meta")
        if output is None:
            return function(*args, **kwargs)
        if not isinstance(output, dict):
            raise TypeError("response_meta must be a dict")
        started = time.perf_counter()
        started_at = time.time()
        output.clear()
        try:
            return function(*args, **kwargs)
        finally:
            output["sdk"] = {
                "started_at": started_at, "finished_at": time.time(),
                "total_ms": round((time.perf_counter() - started) * 1000, 3),
            }
    return call


class RpcTiming(object):
    def __init__(self, output, request_id):
        self.output = output
        self.started = time.perf_counter()
        self.received_at = None
        self.sent_at = None
        if output is not None:
            output.update({
                "request_id": request_id,
                "started_at": time.time(),
                "center": {"available": False, "reason": "no_response"},
                "qmt": {"available": False, "reason": "no_response"},
                "rpc": {"response_received": False},
            })

    def sent(self):
        self.sent_at = time.perf_counter()
        if self.output is not None:
            self.output["rpc"].update({
                "sent_at": time.time(),
                "connect_send_ms": round((self.sent_at - self.started) * 1000, 3),
            })

    def received(self, message):
        self.received_at = time.perf_counter()
        if self.output is None:
            return
        self.output["rpc"].update({
            "received_at": time.time(),
            "response_received": True,
            "response_ok": bool(message.get("ok")),
            "wait_ms": round((self.received_at - self.started) * 1000, 3),
            "json_decode_ms": message.get("_client_parse_ms"),
        })
        if self.sent_at is not None:
            self.output["rpc"]["response_wait_ms"] = round((self.received_at - self.sent_at) * 1000, 3)
        meta = message.get("meta") or {}
        if "web_queue_ms" in meta:
            self.output["web"] = {"queue_ms": meta["web_queue_ms"], "route": meta.get("route")}
        timing = meta.get("timing") or {}
        center = message.get("center_timing") or timing.get("center")
        self.output["center"] = dict(center) if isinstance(center, dict) else {
            "available": False, "reason": "center_timing_unavailable",
        }
        qmt = timing.get("qmt")
        self.output["qmt"] = dict(qmt) if isinstance(qmt, dict) else {
            "available": False, "reason": "bridge_timing_unavailable",
        }

    def decode(self, value, decoder):
        started = time.perf_counter()
        try:
            return decoder(value)
        finally:
            if self.output is not None:
                self.output["rpc"]["decode_ms"] = round((time.perf_counter() - started) * 1000, 3)

    def finish(self):
        if self.output is not None:
            elapsed = round((time.perf_counter() - self.started) * 1000, 3)
            self.output["rpc"]["total_ms"] = elapsed
            self.output["rpc"]["finished_at"] = time.time()
            if self.received_at is None:
                self.output["rpc"]["wait_ms"] = elapsed
                if self.sent_at is not None:
                    self.output["rpc"]["response_wait_ms"] = round((time.perf_counter() - self.sent_at) * 1000, 3)
