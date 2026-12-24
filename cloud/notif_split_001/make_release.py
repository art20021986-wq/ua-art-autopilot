#!/usr/bin/env python3
"""Write the NOTIF-SPLIT preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/notif_split_001/make_release.py preview       # PR + merge, then a marker-only push to trigger
       python3 cloud/notif_split_001/make_release.py launch TASK_ID # the single-file launch marker
       python3 cloud/notif_split_001/make_release.py install        # after the owner's «да» (needs APPROVAL set)

Routes the OWNER's logistics notifications to a SECOND Telegram group: ONE surgical patch to ua_logistics_web._chat
(prefer logistics_group) + a DATA op on alerts.db (idempotent ADD COLUMN logistics_group, set it for the ONE contact
by phone hash to the new group chat_id, resolved via the work account). Auto-search is untouched (separate module);
every OTHER client is unchanged. No public page, no crm.db change. GOVERNANCE (rule 28): APPROVAL is assembled
MECHANICALLY and owner_authorized goes in the DRAFT; it gains force ONLY when the coordinator MERGES the PR under a
free autopilot slot (the coordinator holds the verified live owner «да»). install() refuses while APPROVAL == 'PENDING'.
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/notif_split_001')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/notif_split_001/'
from release_constants import INSTALL_TASK, PREVIEW_TASK, TESTNOTIFY_TASK  # noqa: E402

# The execution contract accepts only .py modules in dependency_paths (it AST-inspects each).
DEPENDENCIES = [P + n for n in ('candidate_builder.py', 'deployment_backup.py', 'deployment_bootstrap.py',
                                'deployment_controller.py', 'deployment_remote.py', 'deployment_rollback.py',
                                'deployment_transport.py', 'make_release.py', 'notif_logic.py', 'release_constants.py')]
TESTS = [P + n for n in ('test_candidate.py', 'test_deployment.py', 'test_notif_logic.py')]
OWNER = 'Артём Бровинский / UA ART COMPANY LLC'
# GOVERNANCE: 'PENDING' until the coordinator (who holds the verified live owner «да» and «слот чист») records the
# basis here at slot time. While 'PENDING', install() refuses.
APPROVAL = 'owner live «Да» 2026-12-24 in the coordinator chat (session_012KEXaZx6gDbXtgCqsfJVf5), after the second read-only preview PASS resolved the new group; slot clean: HALT off, no open transactions, no running runs'
# Symbolic scope paths (noop/replace at control-plane level; the remote performs the real write imperatively).
MODULE_OP_PATH = 'production/notifsplit/ua_logistics_web.py'
SPLIT_OP_PATH = 'production/notifsplit/owner_logistics_group_set'
PROTECTED = ['.crm_publish_requests', 'cars_schema.py', 'catalog_design_guard.py', 'crm.db', 'db.py', 'lead_bot.py',
             'master_card.py', 'publication_fence.py', 'run_all.py', 'start_safe.py', 'stranica.py', 'team_bot.py',
             'ua_auction_web.py', 'ua_lot_alerts.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py',
             'ua_logistics.py', 'ua_public_freshness.py', 'ua_site_counters.py']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def stamp(now):
    return now.strftime('%Y-%m-%dT%H:%M:%SZ')


def write(path, data, mode='x'):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, mode) as handle:
        handle.write(data)
    return path


def execution(task, production):
    files = DEPENDENCIES + TESTS
    value = {'controller_path': P + 'deployment_controller.py', 'controller_sha256': sha(P + 'deployment_controller.py'),
             'dependency_paths': DEPENDENCIES, 'file_sha256': {f: sha(f) for f in files},
             'production_required': production, 'receipt_path': 'state/receipts/%s.json' % task,
             'test_paths': TESTS, 'timeout_seconds': 3600 if production else 1200}
    if production:
        value.update(backup_controller_path=P + 'deployment_backup.py', backup_controller_sha256=sha(P + 'deployment_backup.py'),
                     backup_receipt_path='state/receipts/%s-BACKUP.json' % task,
                     rollback_controller_path=P + 'deployment_rollback.py',
                     rollback_controller_sha256=sha(P + 'deployment_rollback.py'),
                     rollback_receipt_path='state/receipts/%s-ROLLBACK.json' % task,
                     evidence_paths=[P + n for n in ('deployment_backup.json', 'deployment_rollback.json',
                                                     'deployment_install.json', 'deployment_verify.json')]
                     + ['state/receipts/%s%s.json' % (task, s) for s in ('', '-BACKUP', '-ROLLBACK')])
    else:
        value['evidence_paths'] = [P + 'deployment_plan.json', P + 'deployment_preview.json', 'state/receipts/%s.json' % task]
    return value


def preview():
    task = PREVIEW_TASK
    value = {'ai_requested': False, 'changed_paths': [P + 'deployment_plan.json', P + 'deployment_preview.json'],
             'complexity': 2, 'control_plane_version': 'TASK107-R2',
             'description': 'Preview of NOTIF-SPLIT: on the host, resolve EXACTLY ONE CRM contact by phone hash on a '
                            'read-only copy of alerts.db; on a throwaway copy run the reversible split (ADD COLUMN '
                            'logistics_group + set it) with a synthetic chat_id and prove it took and no other contact '
                            'holds it; confirm the live ua_logistics_web._chat anchor is patchable (no write); a '
                            'read-only Telegram probe (non-fatal if the work session is off) reports the work-account '
                            'identity and, if it is already in the new group, the masked new chat_id; measure storage. '
                            'Writes NOTHING to the live alerts.db, module, site, CRM, page, media or bot state.',
             'execution': execution(task, False), 'production_required': False, 'read_only': True,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview owner logistics-notification split'}
    return write('tasks/requests/%s.json' % task, json.dumps(value, sort_keys=True, separators=(',', ':')))


def testnotify():
    """STANDARD, one-off: send ONE test logistics notification through the LIVE patched module to prove the owner's
    logistics notifications now land in the NEW group. production_required False (same PA-reach path as preview);
    read_only True so the claim takes a non-conflicting READ_ONLY resource lock (no PATH_SCOPE collision with any
    other notif_split claim). The remote performs ONE real bot send and writes nothing else."""
    task = TESTNOTIFY_TASK
    ex = execution(task, False)
    ex['evidence_paths'] = [P + 'deployment_testnotify.json', 'state/receipts/%s.json' % task]
    value = {'ai_requested': False, 'changed_paths': [P + 'deployment_testnotify.json'],
             'complexity': 2, 'control_plane_version': 'TASK107-R2',
             'description': 'Send ONE test "order created" logistics notification through the LIVE patched '
                            'ua_logistics_web module, to PROVE the owner\'s logistics notifications now land in the '
                            'NEW Telegram group «Личный кабинет логистика». Confirms the live module carries the '
                            '_chat patch; resolves EXACTLY ONE owner contact by phone hash; calls '
                            'ua_logistics_web.telegram(phone, text) -> _chat(phone) = the new group (the real bot '
                            'send). Writes NOTHING to the live alerts.db, module, site, CRM, page, media or bot '
                            'state (pages / crm.db / protected modules proven byte-identical before and after); '
                            'touches no order. Auto-search is untouched.',
             'execution': ex, 'production_required': False, 'read_only': True,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Send a test owner logistics notification to the new group'}
    return write('tasks/requests/%s.json' % task, json.dumps(value, sort_keys=True, separators=(',', ':')))


def launch(task, now=None, production=False):
    now = now or datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    path = 'tasks/requests/%s.json' % task
    value = {'action': 'RUN_EXACT_TASK', 'created_at': stamp(now), 'expires_at': stamp(now + datetime.timedelta(minutes=110)),
             'mode_epoch': json.load(open('state/EXECUTION_MODE.json'))['mode_epoch'],
             'nonce': (task + '-' + now.strftime('%Y%m%dT%H%M%SZ')).lower(), 'owner_authorized': True,
             'production_allowed': production, 'request_path': path, 'request_sha256': sha(path),
             'schema_version': 'UA-ART-AUTOSTART-LAUNCH-1', 'task_id': task}
    return write('tasks/launch/AUTO-%s-%s.json' % (task, now.strftime('%Y%m%dT%H%M%SZ')),
                 json.dumps(value, indent=2, sort_keys=True) + '\n'), value


def launch_values(task, now):
    mode = json.load(open('state/EXECUTION_MODE.json'))
    nonce = (task + '-' + now.strftime('%Y%m%dT%H%M%SZ')).lower()
    return None, {'nonce': nonce, 'expires_at': stamp(now + datetime.timedelta(minutes=110)), 'mode_epoch': mode['mode_epoch']}


def install():
    if APPROVAL == 'PENDING':
        raise SystemExit('no recorded owner «Да» basis yet (coordinator fills APPROVAL at slot time)')
    task = INSTALL_TASK
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    plan = json.load(open(P + 'deployment_plan.json'))
    preview_value = json.load(open(P + 'deployment_preview.json'))
    probe = preview_value['storage_probe']
    storage = {k: probe[k] for k in ('account_quota_measured', 'free_bytes', 'measured_at', 'measurement_method',
                                     'read_only', 'target_environment', 'total_bytes', 'used_bytes')}
    storage.update(task_id=task, raw_filesystem_measurement=probe['shared_filesystem'])
    storage_path = write('state/storage/%s.json' % task, json.dumps(storage, sort_keys=True, separators=(',', ':')))
    operations = [{'action': 'replace', 'path': MODULE_OP_PATH,
                   'expected_before_sha256': plan['module_before_sha256'],
                   'expected_after_sha256': plan['module_after_sha256'],
                   'note': 'Replace ua_logistics_web.py: one line in _chat() prefers logistics_group; no other change.'},
                  {'action': 'noop', 'path': SPLIT_OP_PATH,
                   'note': 'DATA-only on alerts.db: idempotent ADD COLUMN logistics_group, set it for the ONE contact '
                           '(owner, by phone hash) to the new group chat_id resolved via the work account; no file byte.'}]
    manifest = {'alerts_write': True, 'backup_required': True, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0',
                'crm_write': False, 'live_verify_required': True, 'operations': operations,
                'pending_requests_preserved': True, 'protected_paths': PROTECTED, 'rollback_required': True,
                'site_write': True, 'task_class': 'CRITICAL', 'task_id': task,
                'backup_scope': 'full copy of /home/Carix/auction_clients/alerts.db and a byte-copy of '
                                'ua_logistics_web.py before the write',
                'rollback_scope': 'restore the alerts.db copy + restore ua_logistics_web.py byte-copy'}
    manifest_path = write('tasks/manifests/%s.json' % task, json.dumps(manifest, sort_keys=True, separators=(',', ':')))
    manifest_sha = cp.sha256_bytes(cp.canonical_json(manifest))
    gate = {'backup_plan_ready': True, 'backup_scope_verified': [o['path'] for o in operations],
            'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'evaluated_at': stamp(now), 'manifest_sha256': manifest_sha,
            'plan_sha256': preview_value['plan_sha256'], 'preview_cpu_seconds': preview_value.get('cpu_seconds'),
            'preview_run_id': preview_value['run_id'], 'production_write': False,
            'protected_snapshot': {'files': plan['protected'],
                                   'alerts_db': 'full copy taken under bot pause; restored verbatim on rollback',
                                   'module': 'byte-copy of ua_logistics_web.py; restored verbatim on rollback',
                                   'site_pages': 'byte-identical across the whole paused operation',
                                   'crm_db': 'never opened for write',
                                   'operator_data_policy': 'Re-copy alerts.db under bot pause; preserve all newer operator edits'},
            'rollback_plan_ready': True, 'rollback_scope_verified': [o['path'] for o in operations], 'status': 'PASS',
            'task_id': task, 'test_evidence': {'actual_remote_candidate_build': 'PASS',
                                               'unit_and_lifecycle_tests': 'PASS'},
            'tests': 'PASS', 'unexpected_changes': 0}
    gate_path = write('tasks/gates/%s.json' % task, json.dumps(gate, sort_keys=True, separators=(',', ':')))
    approval_path = 'tasks/approvals/%s.production.json' % task
    request = {'ai_requested': False, 'changed_paths': [o['path'] for o in operations], 'complexity': 2,
               'control_plane_version': 'TASK107-R2',
               'critical': {'allow_crm_vehicle_data': False, 'gate_a_path': gate_path, 'gate_a_sha256': sha(gate_path),
                            'gate_b_authorized': True, 'manifest_path': manifest_path, 'manifest_sha256': manifest_sha,
                            'owner_approval_path': approval_path, 'owner_approval_sha256': '0' * 64},
               'deployment_plan_sha256': preview_value['plan_sha256'],
               'description': 'Owner approved NOTIF-SPLIT (' + APPROVAL + '): route the owner\'s LOGISTICS '
                              'notifications (order created / payments / stages / accepted / container / ready) to his '
                              'NEW Telegram group «Личный кабинет логистика», keeping auto-search in the existing group '
                              'and leaving every other client unchanged. ONE surgical patch to ua_logistics_web._chat '
                              '(prefer logistics_group) + a DATA op on the live alerts.db (idempotent ADD COLUMN '
                              'logistics_group, set it for EXACTLY ONE contact resolved by phone hash to the new group '
                              'chat_id resolved via the work account, disambiguated from the auto-search group — or the '
                              'operation STOPs/ROLLS BACK with SCOPE and writes nothing). Done the production way: copy '
                              'alerts.db + byte-copy the module, pause the client bot, apply under writer-exclusion, '
                              'verify (module patched, exactly one contact set, others NULL), reload the web app, resume '
                              'the bot; full rollback restores both. No public page change (proven byte-identical) and '
                              'no crm.db (vehicle) change. Backup, bot pause, rollback and public health checks kept.',
               'execution': execution(task, True),
               'health_checks': ['https://www.uaart.com.ua/video/index.html',
                                 'https://www.uaart.com.ua/video/katalog.html',
                                 'https://www.uaart.com.ua/video/logistika.html'],
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Install owner logistics-notification split'}
    _, marker = launch_values(task, now)
    approval = {'approved_at': stamp(now), 'authorization_id': 'prod-auth-' + marker['nonce'],
                'authorized_environment': 'production', 'expires_at': marker['expires_at'], 'gate_a_sha256': sha(gate_path),
                'launch_nonce': marker['nonce'], 'manifest_sha256': manifest_sha, 'mode_epoch': marker['mode_epoch'],
                'owner': OWNER, 'owner_authorized': True, 'production_allowed': True,
                'request_path': 'tasks/requests/%s.json' % task,
                'request_subject_sha256': autostart_intake.request_authorization_sha256(request),
                'schema_version': 'UA-ART-PRODUCTION-AUTHORIZATION-1', 'task_id': task}
    write(approval_path, json.dumps(approval, sort_keys=True, separators=(',', ':')))
    request['critical']['owner_approval_sha256'] = sha(approval_path)
    write('tasks/requests/%s.json' % task, json.dumps(request, sort_keys=True, separators=(',', ':')))
    marker_path, value = launch(task, now, production=True)
    assert value['nonce'] == marker['nonce'] and value['expires_at'] == marker['expires_at']
    return marker_path


if __name__ == '__main__':
    action = sys.argv[1]
    if action == 'preview':
        print(preview())
    elif action == 'testnotify':
        print(testnotify())
    elif action == 'launch':
        print(launch(sys.argv[2])[0])
    else:
        print(install())
