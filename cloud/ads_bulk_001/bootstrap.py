"""Verify and unpack the fixed Google Ads bulk keywords package."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

BASE = Path('/home/Carix/autopilot_inbox/cloud/task_068_ferry_vin')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--korea-source', choices=('million',))  # absent: the current plan
    parser.add_argument('--korea-top', type=int)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{64}', args.bundle) or not re.fullmatch(r'[0-9]+', args.run) \
            or not (args.limit is None or 1 <= args.limit <= 12000) \
            or not (args.korea_top is None or (args.korea_source and 1 <= args.korea_top <= 2000000)):
        raise ValueError('IDENTITY')
    archive = BASE / ('adsbulk-' + args.bundle + '.zip')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != args.bundle:
        raise ValueError('BUNDLE_HASH')
    package = BASE / ('adsbulk-' + args.bundle)
    package.mkdir(mode=0o700, exist_ok=True)
    if package.is_symlink() or package.resolve() != package:
        raise ValueError('PACKAGE_PATH')
    with zipfile.ZipFile(archive) as bundle:
        for item in bundle.infolist():
            if (not re.fullmatch(r'[a-z_]+\.(?:py|sql)', item.filename)
                    or item.file_size > 1048576):
                raise ValueError('BUNDLE_ENTRY')
            target = package / item.filename
            payload = bundle.read(item)
            if target.exists():
                if target.is_symlink() or target.read_bytes() != payload:
                    raise ValueError('PACKAGE_CHANGED')
            else:
                with target.open('xb') as handle:
                    os.chmod(target, 0o600)
                    handle.write(payload)
    result = subprocess.run([
        sys.executable, '-B', str(package / 'source_remote.py'), '--run', args.run,
    ] + ([] if args.limit is None else ['--limit', str(args.limit)])
        + ([] if args.korea_source is None else ['--korea-source', args.korea_source])
        + ([] if args.korea_top is None else ['--korea-top', str(args.korea_top)]), timeout=600, check=False)
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
