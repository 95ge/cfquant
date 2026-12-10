"""CFQDLT01: gzip-compressed copy/literal operations over the original signed APK.

Content-defined chunk boundaries survive ZIP offset changes. The reconstructed
file is byte-for-byte identical to the signed target; APK signatures are intact.
No third-party binary patching dependency is needed on Android or the build host.
"""
import gzip
import hashlib
import struct
from pathlib import Path

MAGIC = b'CFQDLT01'
MAX_APK = 256 * 1024 * 1024
GEAR = [int.from_bytes(hashlib.sha256(bytes([i])).digest()[:4], 'big') for i in range(256)]


def chunks(data):
    start, rolling = 0, 0
    for index, value in enumerate(data):
        rolling = ((rolling << 1) + GEAR[value]) & 0xffffffff
        length = index + 1 - start
        if length >= 1024 and (rolling & 2047 == 0 or length >= 8192):
            yield start, data[start:index + 1]
            start, rolling = index + 1, 0
    if start < len(data):
        yield start, data[start:]


def create_patch(base: Path, target: Path, destination: Path):
    if not 0 < base.stat().st_size <= MAX_APK or not 0 < target.stat().st_size <= MAX_APK:
        raise ValueError('APK size is outside supported limits')
    old, new = base.read_bytes(), target.read_bytes()
    index = {}
    for offset, data in chunks(old):
        index.setdefault(hashlib.sha256(data).digest(), (offset, len(data)))
    operations = []
    for _, data in chunks(new):
        match = index.get(hashlib.sha256(data).digest())
        if match and old[match[0]:match[0] + match[1]] == data:
            if operations and operations[-1][0] == 0 and operations[-1][1] + operations[-1][2] == match[0]:
                operations[-1][2] += match[1]
            else:
                operations.append([0, *match])
        elif operations and operations[-1][0] == 1:
            operations[-1][1].extend(data)
        else:
            operations.append([1, bytearray(data)])
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open('wb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', mtime=0, filename='') as output:
        output.write(MAGIC + hashlib.sha256(old).digest() + hashlib.sha256(new).digest())
        output.write(struct.pack('>qi', len(new), len(operations)))
        for operation in operations:
            output.write(bytes([operation[0]]))
            if operation[0] == 0:
                output.write(struct.pack('>qq', *operation[1:]))
            else:
                output.write(struct.pack('>q', len(operation[1])))
                output.write(operation[1])
    return {'base_sha256': hashlib.sha256(old).hexdigest(), 'target_sha256': hashlib.sha256(new).hexdigest(),
            'sha256': hashlib.sha256(destination.read_bytes()).hexdigest(), 'size': destination.stat().st_size,
            'format': 'CFQDLT01'}
