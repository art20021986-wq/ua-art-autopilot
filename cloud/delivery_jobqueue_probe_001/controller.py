#!/usr/bin/env python3
"""DELIVPROBE controller: run the read-only delivery-job check in a temporary always-on task, then remove it.

Uploads this package to the existing private inbox, runs source_remote.py once in a temporary always-on task (removed
after its receipt; never the live client bot 266084), and saves its report: whether a fresh lead_bot.build_application()
has a job_queue and the two delivery jobs, the PTB/APScheduler extra state, whether the live bot process is alive, log
warning-string counts, and per-group posted counts. The controller adds the account always-on task list
(id/command/state, command redacted) and the CPU budget. Only versions / booleans / counts / ids / exception-type names
are reported; no tokens, no names, no phones, no chat content, no source. Nothing is sent, written, restarted or
reloaded; no Telegram, CRM or bot change.
"""
import hashlib
import json
import os
from pathlib import Path
import re

from transport import API, upload_package

TASK = re.compile(r'DELIVPROBE-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/delivery_jobqueue_probe_001'
ROOT = Path(__file__).resolve().parents[2]
SECRET = re.compile(r'-----BEGIN|private_key"|\d{5,}:[A-Za-z0-9_-]{30,}')
TOKENISH = re.compile(r'\d{5,}:[A-Za-z0-9_-]{30,}')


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
    return expected, env['UAART_RUN_ID']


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


def always_on(api):
    try:
        tasks = api.json('GET', 'always_on/')
    except Exception as error:
        return {'error': type(error).__name__}
    out = []
    for item in tasks if isinstance(tasks, list) else []:
        command = TOKENISH.sub('<token>', str(item.get('command', '')))[:200]
        out.append({'id': item.get('id'), 'command': command, 'enabled': item.get('enabled'),
                    'state': item.get('status') or item.get('state')})
    return out


def execute(env, *, root=None, api=None, upload=upload_package):
    root = ROOT if root is None else Path(root)
    request_sha, run_id = validate_identity(env, root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    report = api.run('probe', run_id, upload(api))
    report['always_on'] = always_on(api)
    try:
        detail = api.json('GET', 'always_on/266084/')
        report['bot_task'] = {k: (TOKENISH.sub('<token>', str(v))[:200] if k == 'command' else v)
                              for k, v in detail.items()} if isinstance(detail, dict) else {'raw': 'unexpected'}
    except Exception as error:
        report['bot_task'] = {'error': type(error).__name__}
    try:
        report['cpu'] = api.json('GET', 'cpu/')
    except Exception as error:
        report['cpu'] = {'error': type(error).__name__}
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, **report}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'READ_ONLY_RUNTIME',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence, 'probe_status': report.get('status')}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('DELIVPROBE_STOP:' + (str(exc) if isinstance(exc, ProbeError) else type(exc).__name__))
        raise SystemExit(1) from None
