"""Direct TCP client for A. No broker, disk spool, pickle, or request replay."""
import queue
import socket
import threading
import time
import uuid

from .flow_control import OrderedSender, transport_frame_limit
from .tcp_wire import FrameReader, frame, encode, decode


class ReceiveQueue(queue.Queue):
    def __init__(self, max_bytes=256 * 1024 * 1024, max_age=10, max_frames=None):
        super().__init__(maxsize=transport_frame_limit('CFQUANT_SOCKET_MAX_FRAMES', max_frames))
        self.bytes = 0
        self.max_bytes, self.max_age = max_bytes, max_age

    def _put(self, value):
        import sys
        size = sys.getsizeof(value)
        if self.bytes + size > self.max_bytes or (self.queue and
                time.monotonic() - self.queue[0][2] > self.max_age):
            raise BufferError('TCP receive backlog exceeded byte/age budget')
        self.queue.append((value, size, time.monotonic()))
        self.bytes += size

    def _get(self):
        value, size, _ = self.queue.popleft()
        self.bytes -= size
        return value


class _Connection:
    def __init__(self, owner, lane):
        self.owner, self.lane = owner, lane
        self.closed = False
        self.pending = {}
        self.lock = threading.RLock()
        self.sock = socket.create_connection((owner.ip, owner.port), owner.connect_timeout)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        self.reader = FrameReader(self.sock)
        try:
            with owner._lock:
                if not owner.run_on:
                    raise ConnectionAbortedError('TCP transport closed during connection')
                owner._connecting.add(self.sock)
            self.sock.sendall(frame(dict(op='hello', token=owner.token, lane=lane)))
            meta, _ = self.reader.read()
            if meta.get('op') != 'ready':
                raise PermissionError(meta.get('error') or 'TCP authentication failed')
            self.sock.settimeout(None)
        except BaseException:
            self.sock.close()
            raise
        finally:
            with owner._lock:
                owner._connecting.discard(self.sock)
        self.sender = OrderedSender(self.sock.sendall, self.fail, max_items=owner.max_frames,
                                    max_bytes=owner.max_bytes)
        self.thread = threading.Thread(target=self.run, name='cfquant-tcp-' + lane, daemon=True)

    def send(self, meta, body=b''):
        self.sender.submit(frame(meta, body))

    def call(self, op, body=b'', **kwargs):
        identity, waiter = uuid.uuid4().hex, queue.Queue(1)
        with self.lock:
            if self.closed:
                raise ConnectionError('TCP connection is closed')
            self.pending[identity] = waiter
        try:
            self.send(dict(kwargs, op=op, id=identity), body)
            try:
                meta, payload = waiter.get(timeout=self.owner.connect_timeout)
            except queue.Empty:
                self.fail(TimeoutError('TCP control acknowledgement timed out'))
                raise TimeoutError('TCP control acknowledgement timed out')
            if meta.get('error'):
                raise ConnectionError(meta['error'])
            return meta, payload
        finally:
            with self.lock:
                self.pending.pop(identity, None)

    def run(self):
        try:
            while not self.closed:
                body = payload = None
                meta, body = self.reader.read()
                if meta.get('op') == 'ack':
                    with self.lock:
                        waiter = self.pending.get(meta.get('id'))
                    if waiter:
                        waiter.put_nowait((meta, body))
                elif meta.get('op') == 'quote_demand':
                    self.owner._set_demand(meta)
                elif meta.get('op') == 'message':
                    try:
                        payload = decode(meta.get('encoding'), body)
                        handler = self.owner.probe_handler
                        if not handler or not handler(payload):
                            self.owner.Q.put_nowait(payload)
                    except queue.Full:
                        raise BufferError('TCP receive backlog exceeded frame limit (max_frames=%s)'
                                          % self.owner.Q.maxsize)
                elif meta.get('op') == 'error':
                    raise ConnectionError(meta.get('error') or 'TCP peer rejected stream')
        except Exception as error:
            self.fail(error)

    def fail(self, error):
        self.close(str(error))
        self.owner._failed(self, str(error))

    def close(self, reason='TCP connection closed'):
        with self.lock:
            if self.closed:
                return
            self.closed = True
            self.sender.close()
            for waiter in self.pending.values():
                try:
                    waiter.put_nowait(({'error': reason}, b''))
                except queue.Full:
                    pass
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


class SocketTransport:
    """Internal adapter retaining the project's channel/metadata call contract.

    A subscription is usable only after its server ACK. A lost stream terminates
    that generation; callers explicitly reconnect, never replay queued orders.
    """
    def __init__(self, ip='127.0.0.1', port=2049, token='cfquant', show=False,
                 connect_timeout=5, max_bytes=256 * 1024 * 1024, max_frames=None, **kwargs):
        self.ip, self.port, self.token = ip, int(port), token
        self.connect_timeout, self.max_bytes = float(connect_timeout), int(max_bytes)
        self.max_frames = transport_frame_limit('CFQUANT_SOCKET_MAX_FRAMES', max_frames)
        self.Q = ReceiveQueue(max_bytes, max_frames=self.max_frames)
        self.probe_handler = None
        self.txg_dict = {}
        self.run_on = True
        self.tx_running = False
        self.last_error = ''
        self._connections = {}
        self._connecting = set()
        self._connect_locks = {lane: threading.Lock() for lane in ('rpc', 'quotes', 'metadata')}
        self._lock = threading.RLock()
        self._demand = (None, -1, 0.0)
        self.bridge_id = None
        self._watchdog_thread = None
        self._stop = threading.Event()

    def _connection(self, lane='rpc'):
        with self._connect_locks[lane]:
            with self._lock:
                if not self.run_on:
                    raise ConnectionError(self.last_error or 'TCP transport closed')
                conn = self._connections.get(lane)
            if conn is None or conn.closed:
                conn = _Connection(self, lane)
                with self._lock:
                    if not self.run_on:
                        conn.close()
                        raise ConnectionAbortedError('TCP transport closed during connection')
                    self._connections[lane] = conn
                    conn.thread.start()
            with self._lock:
                self.tx_running = self.run_on
                if self._watchdog_thread is None:
                    self._watchdog_thread = threading.Thread(target=self._watchdog, name='cfquant-tcp-watchdog', daemon=True)
                    self._watchdog_thread.start()
            return conn

    def _watchdog(self):
        while not self._stop.wait(2):
            if self.bridge_id is not None and time.monotonic() < self._demand[2]:
                try:
                    self._connection('quotes')
                except Exception as error:
                    self.last_error = str(error)
            with self._lock:
                conns = list(self._connections.values())
            for conn in conns:
                if conn.closed:
                    continue
                try:
                    if conn.sender.status()['oldest_age_ms'] > 10000:
                        raise TimeoutError('TCP send backlog expired')
                    conn.send({'op': 'ping'})
                except Exception as error:
                    conn.fail(error)

    def start_tx(self):
        self._connection()
        return {'code': 0, 'msg': 'connected to A'}

    def start_txg(self, channel):
        conn = self._connection()
        channels = [item for item in str(channel).split('@') if item]
        conn.call('subscribe', channels=channels)
        with self._lock:
            for item in channels:
                self.txg_dict[item] = {'txg_running': not conn.closed}
        return {'code': 0, 'msg': 'subscribed'}

    def stop_txg(self, channel):
        self._connection().call('unsubscribe', channels=str(channel).split('@'))
        for item in str(channel).split('@'):
            self.txg_dict.pop(item, None)

    def push(self, key, value, channel):
        try:
            kind, body = encode(value)
            lane = 'quotes' if channel in ('all_gp_hq', 'cfquant.center.quotes') else 'rpc'
            if lane == 'quotes' and self.bridge_id is not None:
                conn = self._connections.get(lane)
                if conn is None or conn.closed:
                    raise ConnectionError('quote uplink is not connected')
            else:
                conn = self._connection(lane)
            conn.send(dict(op='publish', key=key, channel=channel,
                                             encoding=kind, bridge_id=self.bridge_id), body)
            return {'code': 0, 'msg': 'queued'}
        except Exception as error:
            return {'code': -1, 'msg': str(error)}

    def put(self, key, value):
        kind, body = encode(value)
        self._connection('metadata').call('put', body, key=key, encoding=kind)
        return {'code': 0}

    def get(self, key):
        meta, body = self._connection('metadata').call('get', key=key)
        return decode(meta.get('encoding'), body) if meta.get('found') else None

    def register_quote_source(self, bridge_id, request_channel):
        self.bridge_id = bridge_id
        self._connection('quotes')
        self._connection().call('source', bridge_id=bridge_id, request_channel=request_channel)

    def _set_demand(self, meta):
        epoch, revision = meta.get('epoch'), int(meta.get('revision', 0))
        with self._lock:
            if self._demand[0] == epoch and revision < self._demand[1]:
                return
            self._demand = (epoch, revision, time.monotonic() + min(15, max(0, float(meta.get('ttl', 0))))
                            if meta.get('enabled') else 0.0)

    def quote_demand_active(self):
        conn = self._connections.get('quotes')
        return self.run_on and conn is not None and not conn.closed and time.monotonic() < self._demand[2]

    def _failed(self, connection, reason):
        self.last_error = reason
        # Losing a quote publisher does not tear down outstanding trading RPCs.
        if connection.lane == 'quotes':
            return
        self.close()

    def close(self):
        with self._lock:
            self.run_on = self.tx_running = False
            self._stop.set()
            conns = list(self._connections.values())
            connecting = list(self._connecting)
            self._connections.clear()
            for row in self.txg_dict.values():
                row['txg_running'] = False
        for conn in conns:
            conn.close()
        for sock in connecting:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
        try:
            self.Q.put_nowait(None)
        except (queue.Full, BufferError):
            # A full receive queue must still wake a waiting RPC consumer.
            with self.Q.mutex:
                self.Q.queue.clear()
                self.Q.bytes = 0
            self.Q.put_nowait(None)

    def status(self):
        with self._lock:
            return dict(connected=self.tx_running, error=self.last_error,
                        connections={key: conn.sender.status() for key, conn in self._connections.items()})
