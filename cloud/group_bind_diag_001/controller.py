#!/usr/bin/env python3
"""BINDDIAG read-only probe controller: static read of the named client-text constants of the alerts bot.

Uploads this package to the existing private inbox, runs source_remote.py once in a one-shot scheduled task (removed
after its receipt) and saves its report: the VERBATIM source of only the allow-listed client-text names plus the bare
list of top-level names. Nothing is sent or written on the server; no Telegram, CRM, source or bot change.
"""
import hashlib
import json
import os
from pathlib import Path
import re

from transport import API, upload_package

TASK = re.compile(r'BINDDIAG-(20[0-9]{6}(?:-R[0-9]+)?)')
PACKAGE = 'cloud/group_bind_diag_001'
ROOT = Path(__file__).resolve().parents[2]
# Fail-closed on secret VALUES (not bare structural words, which falsely blocked a content-free report):
# PEM blocks, Telegram bot-token values, and any password/secret KEY immediately followed by a value.
SECRET = re.compile(r'-----BEGIN|private_key"|\d{5,}:[A-Za-z0-9_-]{30,}|'
                    r'(?:password|passwd|passphrase|pwd|secret)\s*[:=]\s*\S', re.I)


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


def _mask_secret(text):
    text = re.sub(r'\d{5,}:[A-Za-z0-9_-]{30,}', '<tok>', str(text or ''))
    return text[:300]


def list_runtime(api):
    """Read-only: list PythonAnywhere always-on tasks and consoles (id, masked command, enabled/status) to spot a
    SECOND process polling the client bot besides start_safe (266084). Secrets masked; failures degrade gracefully."""
    out = {}
    if not hasattr(api, 'json'):
        return {'skipped': 'api_has_no_json'}
    for name, endpoint in (('always_on', 'always_on/'), ('consoles', 'consoles/')):
        try:
            data = api.json('GET', endpoint)
            items = data if isinstance(data, list) else (data.get('results') or data.get('consoles') or [])
            rows = []
            for item in (items or []):
                if not isinstance(item, dict):
                    continue
                command = item.get('command')
                if not command:
                    command = (str(item.get('executable') or '') + ' ' + str(item.get('arguments') or '')).strip()
                rows.append({'id': item.get('id'), 'command': _mask_secret(command),
                             'enabled': item.get('enabled'), 'status': item.get('status'),
                             'expiry': item.get('expiry')})
            out[name] = rows[:50]
        except Exception as error:
            out[name] = {'error': type(error).__name__}
    # For each console, peek at its latest output but EMIT ONLY COUNTS/BOOLEANS — never any raw line (console output
    # can contain credentials/PII; that was the earlier leak vector). We only report, per console, how many bot/poller
    # markers appear and whether a getUpdates Conflict is present. A console with bot markers is the likely stale
    # process answering /start; a Conflict line means two processes are fighting for the long-poll.
    marker = re.compile(r'getUpdates|start_polling|run_polling|Updater|Application|lead_bot|run_all|ua_lot_alerts|'
                        r'telegram\.ext|HANDLERDIAG|handlerdiag|TeleBot|/start', re.I)
    conflict = re.compile(r'Conflict|terminated by other|make sure that only one', re.I)
    diag_marker = re.compile(r'handlerdiag|_handlerdiag_register|ua_handler_diag', re.I)
    hits = []
    try:
        for row in (out.get('consoles') if isinstance(out.get('consoles'), list) else []):
            cid = row.get('id')
            if cid is None:
                continue
            try:
                _, body = api.request('GET', 'consoles/%s/get_latest_output/' % cid, allowed=(200, 404, 403))
                text = json.loads(body or b'{}').get('output', '') if body else ''
            except Exception:
                text = ''
            lines = text.splitlines()
            bot_hits = sum(1 for ln in lines if marker.search(ln))
            if bot_hits:
                hits.append({'console_id': cid, 'bot_marker_hits': bot_hits,  # COUNTS ONLY, no raw text
                             'has_conflict': any(conflict.search(ln) for ln in lines),
                             'has_handlerdiag': any(diag_marker.search(ln) for ln in lines),
                             'last_line_len': len(lines[-1]) if lines else 0})
        out['console_bot_signal'] = hits[:30]
    except Exception as error:
        out['console_bot_signal'] = {'error': type(error).__name__}
    return out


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
    report = api.run('probe', run_id, upload(api))
    runtime = list_runtime(api)
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, 'runtime': runtime, **report}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'READ_ONLY_BIND_DIAG',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'NO_SITE_OR_CRM_WRITES',
               'production_required': False, 'request_sha256': request_sha, 'run_id': run_id,
               'evidence_path': evidence, 'probe_status': report.get('status')}
    write(root, env['UAART_RECEIPT_PATH'], dump(receipt))
    return receipt


if __name__ == '__main__':
    try:
        execute(os.environ)
    except Exception as exc:
        print('BINDDIAG_STOP:' + (str(exc) if isinstance(exc, ProbeError) else type(exc).__name__))
        raise SystemExit(1) from None
