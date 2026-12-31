"""Verify and unpack the fixed deployment package (CRM-REMOVE-MANAGER-001)."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import sys
import zipfile

BASE = Path('/home/Carix/autopilot_inbox/cloud/crm_roroperorder_001')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', required=True)
    parser.add_argument('--run', required=True)
    parser.add_argument('--mode', choices=('preview', 'backup', 'install', 'verify', 'rollback'), required=True)
    parser.add_argument('--plan', default='')
    parser.add_argument('--backup', default='')
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9a-f]{64}', args.bundle) or not re.fullmatch(r'[0-9]+', args.run):
        raise ValueError('IDENTITY')
    # Liveness marker: proves PA actually executed this worker. Written before any heavy work so that a controller which
    # times out can tell "PA never ran the worker" (no marker) from "the worker ran but failed before the receipt" (marker
    # present). Best-effort: never let the diagnostic itself break the run.
    try:
        (BASE / ('worker-live-' + args.run + '.flag')).write_text(args.mode, encoding='utf-8')
    except OSError:
        pass
    for value in (args.plan, args.backup):
        if value and not re.fullmatch(r'[0-9a-f]{64}', value):
            raise ValueError('HASH')
    archive = BASE / ('roroperorder-' + args.bundle + '.zip')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != args.bundle:
        raise ValueError('BUNDLE_HASH')
    package = BASE / ('roroperorder-' + args.bundle)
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
        sys.executable, '-B', str(package / 'deployment_remote.py'),
        '--mode', args.mode, '--run', args.run, '--plan', args.plan, '--backup', args.backup,
    ], timeout=1500, check=False, capture_output=True, text=True)
    if result.returncode != 0:
        # Capture the worker's own output so a controller that sees no receipt can read WHY it failed (otherwise the
        # worker's stderr is lost to the PA task log). Best-effort diagnostic; never masks the real return code.
        try:
            (BASE / ('worker-error-' + args.run + '.txt')).write_text(
                'rc=%d\n--- stdout ---\n%s\n--- stderr ---\n%s' % (
                    result.returncode, (result.stdout or '')[-3000:], (result.stderr or '')[-6000:]),
                encoding='utf-8')
        except OSError:
            pass
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
