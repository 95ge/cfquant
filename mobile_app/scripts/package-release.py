"""Prepare immutable APK/delta files and an atomic UTF-8 website manifest."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from apk_delta import create_patch


def inspect(apk, tools):
    result = subprocess.run([str(tools / 'apksigner.bat'), 'verify', '--print-certs', str(apk)],
                            check=True, capture_output=True, text=True, encoding='utf-8', errors='replace')
    certificates = re.findall(r'certificate SHA-256 digest: ([a-fA-F0-9]+)', result.stdout)
    if not certificates:
        raise ValueError('APK signing certificate not found')
    badging = subprocess.run([str(tools / 'aapt.exe'), 'dump', 'badging', str(apk)], check=True,
                             capture_output=True, text=True, encoding='utf-8', errors='replace').stdout
    identity = re.search(r"package: name='([^']+)' versionCode='(\d+)' versionName='([^']+)'", badging)
    sdk = re.search(r"sdkVersion:'(\d+)'", badging)
    if not identity or identity[1] != 'org.cfquant.mobile' or not sdk:
        raise ValueError('APK identity does not match CFQuant Mobile')
    return {'package_id': identity[1], 'version_code': int(identity[2]), 'version': identity[3],
            'min_sdk': int(sdk[1]), 'certificates': sorted(certificates)}


def publish_file(source, output, extension):
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    destination = output / (digest + extension)
    if destination.exists() and hashlib.sha256(destination.read_bytes()).hexdigest() != digest:
        raise ValueError('Immutable artifact collision')
    if not destination.exists():
        temporary = destination.with_suffix(destination.suffix + '.tmp')
        shutil.copyfile(source, temporary)
        os.replace(temporary, destination)
    return {'sha256': digest, 'size': destination.stat().st_size}


def verify_patch(base, target, patch, output):
    # Run exactly the Java engine embedded in the APK, not a Python approximation.
    with tempfile.TemporaryDirectory(prefix='verify-', dir=output) as temporary:
        directory = Path(temporary).resolve()
        runner = directory / 'VerifyDelta.java'
        runner.write_text('''import java.io.File;
import org.cfquant.mobile.ApkDelta;
public class VerifyDelta {
  public static void main(String[] a) throws Exception {
    ApkDelta.apply(new File(a[0]),new File(a[1]),new File(a[2]),a[3],Long.parseLong(a[4]));
  }
}''', encoding='utf-8')
        source = Path(__file__).resolve().parents[1] / 'android/app/src/main/java/org/cfquant/mobile/ApkDelta.java'
        subprocess.run(['javac', '-encoding', 'UTF-8', '-d', str(directory), str(source), str(runner)], check=True, capture_output=True)
        rebuilt = directory / 'rebuilt.apk'
        subprocess.run(['java', '-cp', str(directory), 'VerifyDelta', str(base.resolve()), str(patch.resolve()), str(rebuilt),
                        hashlib.sha256(target.read_bytes()).hexdigest(), str(target.stat().st_size)], check=True, capture_output=True)
        if rebuilt.read_bytes() != target.read_bytes():
            raise ValueError('The native patch engine did not reconstruct the signed APK exactly')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apk', required=True, type=Path)
    parser.add_argument('--base', action='append', type=Path, default=[])
    parser.add_argument('--output', type=Path, default=Path('artifacts/mobile-release'))
    parser.add_argument('--notes', type=Path, default=Path('release-notes.txt'))
    parser.add_argument('--build-tools', type=Path, default=Path('D:/android-sdk/build-tools/36.0.0'))
    args = parser.parse_args()
    current = inspect(args.apk, args.build_tools)
    notes = args.notes.read_text(encoding='utf-8').strip()
    if not re.search(r'[\u4e00-\u9fff]', notes) or '?' in notes or '\ufffd' in notes:
        raise ValueError('Release notes must be verified Simplified Chinese UTF-8')
    args.output.mkdir(parents=True, exist_ok=True)
    manifest = {key: current[key] for key in ('package_id', 'version_code', 'version', 'min_sdk')}
    manifest.update(title=f"CFQuant 安卓 App {current['version']} 测试版", notes=notes,
                    published_at=datetime.now(timezone.utc).isoformat(timespec='seconds'),
                    apk=publish_file(args.apk, args.output, '.apk'), deltas=[])
    for base in args.base:
        previous = inspect(base, args.build_tools)
        if previous['version_code'] >= current['version_code'] or previous['certificates'] != current['certificates']:
            raise ValueError('Each base must have the same signer and a lower versionCode')
        temporary = args.output / '.building.cfdiff'
        try:
            delta = create_patch(base, args.apk, temporary)
            verify_patch(base, args.apk, temporary, args.output)
            if delta['size'] < manifest['apk']['size'] * 0.9:
                entry = publish_file(temporary, args.output, '.cfdiff')
                manifest['deltas'].append(dict(entry, base_sha256=delta['base_sha256'], format=delta['format']))
        finally:
            temporary.unlink(missing_ok=True)
    encoded = json.dumps(manifest, ensure_ascii=False, indent=2) + '\n'
    (args.output / f"release-{current['version_code']}.json").write_text(encoded, encoding='utf-8')
    (args.output / 'latest.json.tmp').write_text(encoded, encoding='utf-8')
    os.replace(args.output / 'latest.json.tmp', args.output / 'latest.json')
    print(json.dumps({'version': current['version'], 'apk_bytes': manifest['apk']['size'],
                      'delta_bytes': [d['size'] for d in manifest['deltas']], 'output': str(args.output)}, ensure_ascii=True))


if __name__ == '__main__':
    main()
