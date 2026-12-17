"""Versioned TCP framing. Business payloads remain opaque during fan-out."""
import json
import struct

HEADER = struct.Struct('!4sIQ')
MAGIC = b'CFQ1'
MAX_META = 16 * 1024
MAX_BODY = 128 * 1024 * 1024


def frame(meta, body=b''):
    header = json.dumps(meta, ensure_ascii=True, separators=(',', ':')).encode('ascii')
    if len(header) > MAX_META or len(body) > MAX_BODY:
        raise ValueError('TCP frame exceeds configured limit')
    return HEADER.pack(MAGIC, len(header), len(body)) + header + body


def lengths(raw):
    magic, meta_size, body_size = HEADER.unpack(raw)
    if magic != MAGIC or not 0 < meta_size <= MAX_META or body_size > MAX_BODY:
        raise ValueError('invalid CFQuant TCP frame header')
    return meta_size, body_size


def metadata(raw):
    value = json.loads(raw.decode('ascii'))
    if not isinstance(value, dict):
        raise ValueError('TCP metadata must be an object')
    return value


def encode(value):
    if isinstance(value, bytes):
        return 'bytes', value
    if isinstance(value, str):
        return 'text', value.encode('utf-8')
    from .protocol import encode_value
    return 'value', json.dumps(encode_value(value), ensure_ascii=False,
                              separators=(',', ':'), allow_nan=False).encode('utf-8')


def decode(kind, body):
    if kind == 'bytes':
        return body
    text = body.decode('utf-8')
    if kind == 'text':
        return text
    if kind != 'value':
        raise ValueError('unknown TCP payload encoding')
    from .protocol import decode_value
    return decode_value(json.loads(text))


class FrameReader:
    """Buffered reads handle both split and coalesced frames."""
    def __init__(self, sock):
        self.sock, self.buffer = sock, bytearray()
        self.offset = 0

    def take(self, size):
        while len(self.buffer) - self.offset < size:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise EOFError('TCP connection closed during frame')
            self.buffer.extend(chunk)
        end = self.offset + size
        value = bytes(self.buffer[self.offset:end])
        self.offset = end
        if self.offset >= 65536 or self.offset == len(self.buffer):
            del self.buffer[:self.offset]
            self.offset = 0
        return value

    def read(self):
        meta_size, body_size = lengths(self.take(HEADER.size))
        return metadata(self.take(meta_size)), self.take(body_size)
