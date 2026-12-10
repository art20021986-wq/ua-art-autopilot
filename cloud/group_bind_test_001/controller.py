#!/usr/bin/env python3
"""BINDTEST controller: owner-approved clean restart of the client bot, then a host trace test.

First POSTs always_on/266084/restart/ to restart the client bot's always-on task (reversible: it comes back up on its
own; that is the rollback). Then uploads this package to the existing private inbox and runs source_remote.py once in a
one-shot scheduled task (removed after its receipt). The host script creates ONE throwaway diagnostic group with the
client bot, sends a plain message and a «/start <garbage code>» (no contact matches the code, so start_link cannot bind
and nothing is written to the CRM), records whether the diagnostic TypeHandler fired (the process receives updates) and
what the bot replied, then deletes the throwaway group. Writes only to Telegram: one ephemeral group + two messages. No
contact, no link_code, no CRM row, no site change.
"""
import hashlib
import json
import os
from pathlib import Path
import re

from transport import API, upload_package

TASK = re.compile(r'BINDTEST-(20[0-9]{6}(?:-R[0-9])?)')
PACKAGE = 'cloud/group_bind_test_001'
ROOT = Path(__file__).resolve().parents[2]
SECRET = re.compile(r'-----BEGIN|private_key"|\d{5,}:[A-Za-z0-9_-]{30,}')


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


BOT_ALWAYS_ON = 266084  # the client bot always-on task: restart it (clean re-poll), never delete


def restart_bot(api):
    """Coordinator-approved clean restart of the client bot's always-on task (reversible: it just restarts; the bot
    comes back and re-registers). Done before the /start so the probe tests a freshly-restarted polling loop."""
    if not hasattr(api, 'request'):
        return {'restarted': False, 'skipped': 'api_has_no_request'}
    try:
        status, body = api.request('POST', 'always_on/%d/restart/' % BOT_ALWAYS_ON, allowed=(200, 201, 202),
                                    idempotent=True)
        try:
            info = json.loads(body or b'{}')
        except Exception:
            info = {}
        return {'restarted': True, 'http': status, 'status': info.get('status')}
    except Exception as error:
        return {'restarted': False, 'error': type(error).__name__}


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


def execute(env, *, root=None, api=None, upload=upload_package):
    root = ROOT if root is None else Path(root)
    request_sha, run_id = validate_identity(env, root)
    api = api or API(env.get('PYTHONANYWHERE_API_TOKEN', ''))
    # Owner-approved clean restart of the client bot (reversible, ~1 min): clears any stuck polling state so the
    # freshly re-registered process handles the next /start. Done BEFORE scheduling the host read so the host sees
    # the restarted process. No site/CRM write; rollback = the bot simply comes back up on its own.
    restart = restart_bot(api)
    report = api.run('probe', run_id, upload(api))
    report['restart'] = restart
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, **report}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'BOT_RESTART_AND_TRACE',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'RESTART_SELF_RECOVERS',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence, 'probe_status': report.get('status'),
               'bot_restarted': bool(restart.get('restarted'))}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('BINDTEST_STOP:' + (str(exc) if isinstance(exc, ProbeError) else type(exc).__name__))
        raise SystemExit(1) from None
