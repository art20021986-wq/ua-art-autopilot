#!/usr/bin/env python3
"""Read-only wrapper that runs cloud/advisor_admin_001/pa_readprobe.py under the autopilot (ADVADMIN-READPROBE).

pa_readprobe only issues GET requests to PythonAnywhere (never a write of any kind); this controller runs it once
in the GitHub Actions runner, where the PA API token exists as a secret, and saves the single JSON report it prints.
The token is passed to pa_readprobe as API_TOKEN for that one subprocess only. No site, CRM, source, Telegram, task
or bot change — this task never opens a transaction (production_required is false).
"""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

TASK = re.compile(r'ADVADMIN-READPROBE-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/advisor_readprobe_001'
PROBE = 'cloud/advisor_admin_001/pa_readprobe.py'
ROOT = Path(__file__).resolve().parents[2]
HEX64 = re.compile(r'[0-9a-f]{64}')
SECRET = re.compile(r'-----BEGIN|private_key"|password')


class ProbeError(RuntimeError):
    pass


def sha(data):
    return hashlib.sha256(data).hexdigest()


def validate_identity(env, root):
    task = env.get('UAART_TASK_ID', '')
    if not TASK.fullmatch(task) or env.get('UAART_RECEIPT_PATH') != 'state/receipts/%s.json' % task \
            or env.get('UAART_REQUEST_PATH') != 'tasks/requests/%s.json' % task:
        raise ProbeError('IDENTITY')
    request = root / env['UAART_REQUEST_PATH']
    expected = env.get('UAART_REQUEST_SHA256', '')
    if sha(request.read_bytes()) != expected or not re.fullmatch(r'\d+', env.get('UAART_RUN_ID', '')):
        raise ProbeError('BINDING')
    raw = json.loads(request.read_bytes())
    if raw.get('production_required') is not False:
        raise ProbeError('SCOPE')
    args = raw.get('probe_args', [])
    if not isinstance(args, list) or not all(isinstance(a, str) and HEX64.fullmatch(a) for a in args) or len(args) > 2:
        raise ProbeError('PROBE_ARGS')
    return expected, env['UAART_RUN_ID'], args


def dump(value):
    data = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    if SECRET.search(data.decode()):
        raise ProbeError('KEY_MATERIAL_IN_REPORT')
    return data


def write(root, relative, data):
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target, 'xb') as handle:
        handle.write(data)


def default_runner(root, args, token):
    """Run pa_readprobe once with the PA token in API_TOKEN; return its parsed JSON report."""
    proc = subprocess.run([sys.executable, '-B', str(root / PROBE), *args],
                          env={**os.environ, 'API_TOKEN': token}, capture_output=True, text=True, timeout=300)
    if proc.returncode == 2:
        raise ProbeError('TOKEN_MISSING')
    if proc.returncode != 0:
        raise ProbeError('PROBE_RC_%d:%s' % (proc.returncode, (proc.stderr or '')[:200]))
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        raise ProbeError('PROBE_OUTPUT_NOT_JSON:' + (proc.stdout or '')[:120])


def execute(env, *, root=None, runner=default_runner):
    root = ROOT if root is None else Path(root)
    request_sha, run_id, args = validate_identity(env, root)
    report = runner(root, args, env.get('PYTHONANYWHERE_API_TOKEN', ''))
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, 'probe_args': args, 'probe': report}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'READ_ONLY_PROBE',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence, 'probe_classification': report.get('classification')}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('ADVADMIN_READPROBE_STOP:' + (str(exc) if isinstance(exc, ProbeError) else type(exc).__name__))
        raise SystemExit(1) from None
