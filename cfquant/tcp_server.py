"""A's embedded TCP endpoint: opaque fan-out and isolated bounded writers."""
import asyncio
import collections
import secrets
import socket
import threading
import time

from .tcp_wire import HEADER, MAGIC, MAX_BODY, frame, lengths, metadata, encode
from .flow_control import transport_frame_limit


class _Peer:
    def __init__(self, server, reader, writer):
        self.server, self.reader, self.writer = server, reader, writer
        self.channels = set()
        self.source = None
        self.quote_source = None
        self.queue = asyncio.Queue(maxsize=server.max_frames)
        self.bytes = 0
        self.sending = False
        self.closed = False
        self.sender = None
        self.last_seen = time.monotonic()

    def offer(self, data):
        if self.closed:
            return False
        count = self.queue.qsize() + self.sending
        if self.bytes + len(data) > self.server.max_bytes or count >= self.server.max_frames:
            self.close('subscriber send backlog exceeded budget '
                       '(buffered_frames=%s max_frames=%s buffered_bytes=%s max_bytes=%s next_bytes=%s)'
                       % (count, self.server.max_frames, self.bytes,
                          self.server.max_bytes, len(data)))
            return False
        self.bytes += len(data)
        self.queue.put_nowait((data, time.monotonic()))
        return True

    async def send(self):
        sent = 0
        try:
            while not self.closed:
                data, entered = await self.queue.get()
                self.sending = True
                remaining = self.server.max_age - (time.monotonic() - entered)
                if remaining <= 0:
                    raise TimeoutError('subscriber send backlog expired')
                self.writer.write(data)
                await asyncio.wait_for(self.writer.drain(), remaining)
                self.bytes -= len(data)
                self.sending = False
                sent += 1
                if sent % 32 == 0:
                    await asyncio.sleep(0)
        except (Exception, asyncio.CancelledError) as error:
            self.close(str(error))

    def close(self, reason=''):
        if self.closed:
            return
        self.closed = True
        if reason:
            self.server.failures += 1
            self.server.last_error = reason
        self.server.remove(self)
        self.writer.close()
        if self.sender:
            self.sender.cancel()


class TcpServer:
    """Owned by BridgeCenter, never launched as an independent service.

    Each client has its own writer budget. Cross-thread ingress is also bounded;
    a slow receiver cannot block another topic or grow the loop's callback list.
    """
    def __init__(self, host, port, token, on_message=None, on_demand=None,
                 max_bytes=256 * 1024 * 1024, max_age=10, on_source_lost=None, max_frames=None):
        self.host, self.port, self.token = host, int(port), str(token)
        self.on_message, self.on_demand = on_message, on_demand
        self.on_source_lost = on_source_lost
        self.max_bytes, self.max_age = int(max_bytes), float(max_age)
        self.max_frames = transport_frame_limit('CFQUANT_SOCKET_MAX_FRAMES', max_frames)
        self.channels = collections.defaultdict(set)
        self.peers = set()
        self.values = {}
        self.value_bytes = 0
        self.loop = self.thread = self.listener = None
        self.running = False
        self.error = None
        self.failures, self.last_error = 0, ''
        self._ready = threading.Event()
        self._lock = threading.Lock()
        self._ingress_bytes = 0
        self._counts = {}
        self._watchdog = None
        self._message_headers = {}

    def start(self):
        self.thread = threading.Thread(target=self._run, name='cfquant-A-tcp', daemon=True)
        self.thread.start()
        if not self._ready.wait(10):
            self.close()
            raise TimeoutError('A TCP endpoint startup timed out')
        if self.error:
            raise self.error
        return self

    def _run(self):
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.listener = self.loop.run_until_complete(asyncio.start_server(
                self.accept, self.host, self.port, limit=65536))
            self.port = self.listener.sockets[0].getsockname()[1]
            self.running = True
            self._watchdog = self.loop.create_task(self.watchdog())
            self._ready.set()
            self.loop.run_forever()
        except Exception as error:
            self.error = error
            self._ready.set()
        finally:
            self.running = False
            if self.listener:
                self.listener.close()
            for peer in list(self.peers):
                peer.close()
            tasks = asyncio.all_tasks(self.loop)
            for task in tasks:
                task.cancel()
            if tasks:
                self.loop.run_until_complete(asyncio.gather(*tasks, return_exceptions=True))
            if self.listener:
                self.loop.run_until_complete(self.listener.wait_closed())
            self.loop.close()

    async def read(self, reader):
        meta_size, body_size = lengths(await reader.readexactly(HEADER.size))
        meta = metadata(await reader.readexactly(meta_size))
        return meta, await reader.readexactly(body_size)

    async def accept(self, reader, writer):
        peer = None
        try:
            sock = writer.get_extra_info('socket')
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            meta, body = await asyncio.wait_for(self.read(reader), 5)
            if meta.get('op') != 'hello' or body or not secrets.compare_digest(
                    str(meta.get('token', '')).encode('utf-8'), self.token.encode('utf-8')):
                writer.write(frame(dict(op='error', error='authentication failed')))
                await writer.drain()
                return
            peer = _Peer(self, reader, writer)
            self.peers.add(peer)
            peer.sender = asyncio.create_task(peer.send())
            peer.offer(frame(dict(op='ready', version=1)))
            received = 0
            while not peer.closed:
                meta, body = await self.read(reader)
                peer.last_seen = time.monotonic()
                self.handle(peer, meta, body)
                received += 1
                if received % 32 == 0:
                    # Buffered reads may otherwise monopolize an entire burst.
                    await asyncio.sleep(0)
        except (Exception, asyncio.CancelledError) as error:
            if peer:
                peer.close(str(error) if not isinstance(error, (EOFError, asyncio.CancelledError)) else '')
        finally:
            if peer:
                peer.close()
            writer.close()

    def ack(self, peer, meta, body=b'', **kwargs):
        peer.offer(frame(dict(kwargs, op='ack', id=meta.get('id')), body))

    def handle(self, peer, meta, body):
        op = meta.get('op')
        if op == 'ping':
            return
        if op in ('subscribe', 'unsubscribe'):
            channels = meta.get('channels')
            if not isinstance(channels, list) or len(channels) > 256 or any(
                    not isinstance(c, str) or not c or len(c) > 512 for c in channels):
                raise ValueError('invalid subscription channels')
            # Queue the ACK before enabling upstream production.
            self.ack(peer, meta)
            for channel in channels:
                if op == 'subscribe':
                    if len(peer.channels) >= 256 and channel not in peer.channels:
                        raise ValueError('too many subscriptions')
                    self.channels[channel].add(peer)
                    peer.channels.add(channel)
                else:
                    self.channels[channel].discard(peer)
                    peer.channels.discard(channel)
            self.changed()
        elif op == 'publish':
            channel = meta.get('channel')
            if not isinstance(channel, str) or not channel or len(channel) > 512:
                raise ValueError('invalid publication channel')
            if meta.get('encoding') not in ('text', 'bytes', 'value'):
                raise ValueError('invalid publication encoding')
            if channel == 'cfquant.center.quotes':
                peer.quote_source = meta.get('bridge_id') or 'default'
            handled = self.on_message(meta, body) if self.on_message else False
            if not handled:
                self._publish(meta, body)
        elif op == 'get':
            value = self.values.get(str(meta.get('key')))
            self.ack(peer, meta, value[1] if value else b'', found=value is not None,
                     encoding=value[0] if value else 'value')
        elif op == 'put':
            key = str(meta.get('key'))
            previous = self.values.get(key, ('', b''))
            if len(key) > 512 or (key not in self.values and len(self.values) >= 10000) or (
                    self.value_bytes + len(body) - len(previous[1]) > MAX_BODY):
                self.ack(peer, meta, error='metadata store capacity exceeded')
                return
            self.value_bytes += len(body) - len(previous[1])
            self.values[key] = (meta.get('encoding'), body)
            self.ack(peer, meta)
        elif op == 'source':
            peer.source = dict(bridge_id=meta.get('bridge_id'), request_channel=meta.get('request_channel'))
            self.ack(peer, meta)
            self.changed()
        else:
            raise ValueError('unsupported TCP operation')

    def _publish(self, meta, body):
        targets = tuple(self.channels.get(meta['channel'], ()))
        if targets:
            identity = (meta.get('key'), meta['channel'], meta['encoding'])
            prefix = self._message_headers.get(identity)
            if prefix is None:
                prefix = frame(dict(op='message', key=meta.get('key'), channel=meta['channel'],
                                    encoding=meta['encoding']))[HEADER.size:]
                if len(self._message_headers) >= 1024:
                    self._message_headers.clear()
                self._message_headers[identity] = prefix
            data = HEADER.pack(MAGIC, len(prefix), len(body)) + prefix + body
            for peer in targets:
                peer.offer(data)

    def publish(self, key, payload, channel):
        kind, body = encode(payload)
        if len(body) > MAX_BODY:
            raise ValueError('TCP payload exceeds frame limit')
        self._schedule(lambda: self._publish(dict(key=key, channel=channel, encoding=kind), body), len(body))

    def abort_channel(self, channel, reason):
        def close():
            for peer in tuple(self.channels.get(channel, ())):
                peer.close(reason)
        if self.running:
            self._schedule(close)

    def put(self, key, value):
        kind, body = encode(value)
        def update():
            old = self.values.get(key, ('', b''))
            self.value_bytes += len(body) - len(old[1])
            self.values[key] = (kind, body)
        self._schedule(update, len(body))

    def _schedule(self, fn, size=0):
        if not self.running:
            raise ConnectionError('A TCP endpoint is not running')
        if threading.current_thread() is self.thread:
            fn()
            return
        with self._lock:
            if self._ingress_bytes + size > self.max_bytes:
                raise BufferError('A TCP ingress backlog exceeded budget')
            self._ingress_bytes += size
        def run():
            try:
                fn()
            finally:
                with self._lock:
                    self._ingress_bytes -= size
        self.loop.call_soon_threadsafe(run)

    def subscriber_count(self, channel):
        with self._lock:
            return self._counts.get(channel, 0)

    async def watchdog(self):
        while self.running:
            await asyncio.sleep(1)
            for peer in tuple(self.peers):
                if time.monotonic() - peer.last_seen > 15:
                    peer.close('TCP client lease expired')

    def demand(self, bridge_id, payload):
        def send():
            data = frame(dict(payload, op='quote_demand'))
            for peer in tuple(self.peers):
                if peer.source:
                    peer.offer(data if peer.source.get('bridge_id') == bridge_id else
                               frame(dict(payload, enabled=False, op='quote_demand')))
        self._schedule(send)

    def changed(self):
        with self._lock:
            self._counts = {channel: len(peers) for channel, peers in self.channels.items() if peers}
        if self.on_demand and self.running:
            try:
                self.on_demand()
            except Exception as error:
                self.failures += 1
                self.last_error = 'subscription reconciliation failed: %s' % error

    def remove(self, peer):
        self.peers.discard(peer)
        for channel in peer.channels:
            self.channels[channel].discard(peer)
            if not self.channels[channel]:
                self.channels.pop(channel, None)
        self.changed()
        if peer.quote_source and self.running and self.on_source_lost:
            self.on_source_lost(peer.quote_source)

    def status(self):
        with self._lock:
            peers = tuple(self.peers)
            return dict(connected=self.running, clients=len(self.peers), channels=dict(self._counts),
                        bind_host=self.host, port=self.port,
                        max_frames=self.max_frames, max_bytes=self.max_bytes, max_age=self.max_age,
                        max_peer_buffered_bytes=max((p.bytes for p in peers), default=0),
                        max_peer_buffered_frames=max((p.queue.qsize() + int(p.sending) for p in peers), default=0),
                        ingress_bytes=self._ingress_bytes, failures=self.failures, error=self.last_error)

    def close(self):
        if self.loop and not self.loop.is_closed():
            self.loop.call_soon_threadsafe(self.loop.stop)
        if self.thread and self.thread is not threading.current_thread():
            self.thread.join(3)
