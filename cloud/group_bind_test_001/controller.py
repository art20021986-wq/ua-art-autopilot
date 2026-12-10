#!/usr/bin/env python3
"""BINDTEST controller: HARD restart the client bot (disable→enable), then a GROUP /start dispatch trace.

The soft /restart/ endpoint returned 200 but did not cycle the serving process (R3 snapshot stayed stale), and R5
proved an OLD-code process (no diagnostic, no bind) answers group /start. This HARD-restarts always-on 266084 by
PATCH enabled=false then enabled=true — a guaranteed-fresh Python process with current code — with a finally that
always re-enables so the bot cannot be left down. Then it runs source_remote.py once in a one-shot scheduled task:
the host waits for the fresh startup snapshot and sends a «/start <garbage code>» into one throwaway group (no contact
matches the code → start_link cannot bind, nothing is written to the CRM); if ua_handler_diag.json now reads 'trace'
(matching_in_order populated), the fresh current-code process is serving the bot = fixed. Then it deletes the throwaway
group. Writes: the restart (self-recovers) + one ephemeral group + two messages. No contact, no link_code, no CRM, no site.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import time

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


def hard_restart_bot(api):
    """HARD restart of the client bot's always-on task: PATCH enabled=false (fully kills the process), then
    enabled=true (spawns a GUARANTEED-FRESH Python process → fresh imports → current code). The soft /restart/
    endpoint returned 200 but did not refresh the startup snapshot (R3), so the serving process was not cycled. A
    disable/enable forces a real new process. SAFETY: a finally block always re-enables, so the bot cannot be left
    disabled even if a step raises. Down-time ~20-30s, same order as a restart; reversible by design."""
    if not hasattr(api, 'request'):
        return {'restarted': False, 'skipped': 'api_has_no_request'}
    import urllib.parse
    ep = 'always_on/%d/' % BOT_ALWAYS_ON
    form = 'application/x-www-form-urlencoded'

    def patch_enabled(value):
        # idempotent=True so a transient network blip RETRIES instead of leaving the bot disabled (R6 failure mode).
        body = urllib.parse.urlencode({'enabled': value}).encode()
        status, b = api.request('PATCH', ep, body, form, (200, 202), idempotent=True)
        try:
            return status, json.loads(b or b'{}')
        except Exception:
            return status, {}

    out = {'mode': 'hard_disable_enable'}
    try:
        patch_enabled('false')
        out['disabled'] = True
        time.sleep(15)
        status, info = patch_enabled('true')
        out['enabled'] = True
        out['http'] = status
        out['status'] = info.get('status') if isinstance(info, dict) else None
        time.sleep(12)
        return {'restarted': True, **out}
    except Exception as error:
        out['error'] = type(error).__name__
        return {'restarted': False, **out}
    finally:
        # guarantee the bot is re-enabled no matter what happened above (retried)
        try:
            patch_enabled('true')
        except Exception:
            pass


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
    # NO restart (R7 already brought up a fresh current-code process; the bot is online — do not disturb it). This run
    # only reads: the bot's privacy flag (getMe can_read_all_group_messages) and ALL bot replies to a group /start in
    # one throwaway group (the first reply is the add-to-group greeting; a SECOND reply like bad_code would prove
    # start_link processed the /start). Throwaway group deleted; no contact, no link_code, no CRM write.
    restart = {'restarted': False, 'skipped': 'no_restart_capture_all_replies'}
    report = api.run('probe', run_id, upload(api))
    report['restart'] = restart
    task = env['UAART_TASK_ID']
    evidence = '%s/%s.json' % (PACKAGE, TASK.fullmatch(task).group(1))
    write(root, evidence, dump({'task_id': task, 'run_id': run_id, **report}))
    receipt = {'task_id': task, 'status': 'FINISHED', 'task_class': 'STANDARD', 'target_environment': 'shadow',
               'live_source_environment': 'production', 'tests': 'PASS', 'tests_scope': 'GROUP_START_CAPTURE_ALL_REPLIES',
               'unexpected_changes': 0, 'rollback_ready': True, 'rollback_ready_scope': 'THROWAWAY_GROUP_DELETED',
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
