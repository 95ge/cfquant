"""Exercise the real Java patch applier with binary corruption and bounds cases."""
import gzip
import hashlib
import importlib.util
import os
from pathlib import Path
import struct
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('apk_delta', ROOT / 'scripts/apk_delta.py')
delta = importlib.util.module_from_spec(spec)
spec.loader.exec_module(delta)


@pytest.fixture(scope='module')
def java(tmp_path_factory):
    target = tmp_path_factory.mktemp('java-apk-delta')
    runner = target / 'DeltaCheck.java'
    runner.write_text('''import java.io.File;
import org.cfquant.mobile.ApkDelta;
public class DeltaCheck {
  public static void main(String[] a) throws Exception {
    ApkDelta.apply(new File(a[0]),new File(a[1]),new File(a[2]),a[3],Long.parseLong(a[4]));
  }
}''', encoding='utf-8')
    subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(target),
                    str(ROOT / 'android/app/src/main/java/org/cfquant/mobile/ApkDelta.java'), str(runner)], check=True, capture_output=True)
    def apply(base, patch, output, expected):
        return subprocess.run(['java', '-cp', str(target), 'DeltaCheck', str(base), str(patch), str(output),
                               hashlib.sha256(expected).hexdigest(), str(len(expected))], capture_output=True, timeout=30)
    return apply


def test_shifted_zip_like_data_reconstructs_exactly(java, tmp_path):
    old = os.urandom(400000)
    new = b'new-zip-header' + old[:100001] + b'updated-asset' * 300 + old[102000:] + b'new-signing-block'
    base, target, patch, output = [tmp_path / name for name in ('old.apk', 'new.apk', 'update.cfdiff', 'rebuilt.apk')]
    base.write_bytes(old); target.write_bytes(new)
    metadata = delta.create_patch(base, target, patch)
    assert metadata['size'] < len(new) * .15
    result = java(base, patch, output, new)
    assert result.returncode == 0, result.stderr
    assert output.read_bytes() == new


@pytest.mark.parametrize('damage', ['base', 'truncated', 'target_hash', 'copy_range', 'output_length', 'operation_count'])
def test_invalid_patch_never_leaves_installable_output(java, tmp_path, damage):
    old = os.urandom(20000); new = old + b'new-apk-data'
    base, target, patch, output = [tmp_path / name for name in ('base.apk', 'target.apk', 'update.cfdiff', 'output.apk')]
    base.write_bytes(old); target.write_bytes(new)
    delta.create_patch(base, target, patch)
    data = bytearray(gzip.decompress(patch.read_bytes()))
    if damage == 'base': base.write_bytes(b'wrong-apk')
    elif damage == 'truncated': data = data[:-3]
    elif damage == 'target_hash': data[40] ^= 1
    elif damage == 'copy_range': data[85:93] = struct.pack('>q', len(old) + 1)
    elif damage == 'output_length': data[72:80] = struct.pack('>q', delta.MAX_APK + 1)
    elif damage == 'operation_count': data[80:84] = struct.pack('>i', 200001)
    patch.write_bytes(gzip.compress(data, mtime=0))
    result = java(base, patch, output, new)
    assert result.returncode != 0
    assert not output.exists()
