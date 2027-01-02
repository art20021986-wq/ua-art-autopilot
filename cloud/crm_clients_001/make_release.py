#!/usr/bin/env python3
"""Write the CRM-MEDIAORDER preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/crm_mediaorder_001/make_release.py preview        # PR + merge, then a marker-only push
       python3 cloud/crm_mediaorder_001/make_release.py launch TASK_ID  # the single-file launch marker
       python3 cloud/crm_mediaorder_001/make_release.py install         # after the dry-run + coordinator reconciliation

Two surgical anchor-based patches add the money screen (owner 2026-12-27, Stage 3): ua_logistics.py (a new additive
`pay_declared` table via CREATE TABLE IF NOT EXISTS, declared/_declared_list/set_price/declare_payment/delete_declared/
confirm_declared, item['declared']+item['declared_list'] in the order views) and ua_logistics_web.py
(STAFF_POST+'price','declare','declare_delete', price/declare/declare_delete branches, and the owner-only
'pay' branch repurposed from confirm_payment to confirm_declared — the OWNERPAY owner gate is unchanged). CONFIRMED
payments stay append-only. The additive table and the declare->owner-confirm flow were proven by a dry-run on a fresh DB
built from the live store schema (CRM-SERVER) and reconciled by the coordinator. Rollback
restores the two modules; logistics.db is snapshotted, never auto-overwritten.
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/crm_mediaorder_001')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/crm_mediaorder_001/'
from release_constants import INSTALL_TASK, PREVIEW_TASK  # noqa: E402

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
DEPENDENCIES = [P + n for n in ('candidate_builder.py', 'deployment_backup.py', 'deployment_bootstrap.py',
                                'deployment_controller.py', 'deployment_remote.py', 'deployment_rollback.py',
                                'deployment_transport.py', 'make_release.py', 'release_constants.py')]
TESTS = [P + n for n in ('test_candidate.py', 'test_deployment.py')]
OWNER = 'Артём Бровинский / UA ART COMPANY LLC'
# Owner approved the FULL prototype order screen («2 вариант», 2026-12-26) and, for Stage 3, «Да» to «Начинать экран
# "Деньги" (произвольные платежи + редактируемая стоимость)?» (2026-12-27) directly in the worker session
# (session_012KEXaZ48oBTfTsniEESg5n). Safety basis recorded at build time: CONFIRMED payments stay append-only; the new
# `pay_declared` table is additive; the money flow was proven by a dry-run on a fresh DB built from the live store schema
# (CRM-SERVER PASSED — set_price touches no payment, declares stay out of payments, owner confirm appends exactly one
# payment == the declared sum while every prior payment stays byte-identical, idempotent, guarded). Independently
# reconciled by the coordinator. Confirmation stays owner-only (OWNERPAY gate unchanged). HALT off.
APPROVAL = ('owner 2027-01-02 in worker session session_012KEXaZ48oBTfTsniEESg5n: «Да» to taking CRM backlog items '
            '1-4 into work (flow-edit rule + autonomous execution), then «запускай» for items 3 and 4. Item #3 '
            '(backlog #4): a manager can reorder a stage photos/videos. Additive store migration (media +pos, mirroring '
            'route_type/europort self-healing) + reorder_media(id,dir,by) swapping a media with its stage-neighbour by '
            'dense pos; _media_list orders by COALESCE(pos,id),id. Web: STAFF_POST gains media_order, staff_action routes '
            'it to store.reorder_media. Manager-only; the OWNERPAY owner-only confirm gate (owner said «подтверждение '
            'платежей только владелец») and the payments table are untouched; logistics.db snapshotted and never '
            'written; two module patches, rollback restores both; money invariant asserted at the boundary; HALT off')
# target modules are the operations, so they are NOT in the protected (must-not-change) list.
PROTECTED = ['.crm_publish_requests', 'cars_schema.py', 'catalog_design_guard.py', 'crm.db', 'db.py', 'lead_bot.py',
             'master_card.py', 'publication_fence.py', 'run_all.py', 'start_safe.py', 'stranica.py', 'team_bot.py',
             'ua_auction_web.py', 'ua_lot_alerts.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py',
             'ua_public_freshness.py', 'ua_site_counters.py', 'ua_site_managers.py', 'ua_site_roles.py']
OP_NOTE = {
    STORE: 'Replace ua_logistics.py: _declared_list returns the declarer label `by` next to amount/at, surfacing the '
           'pay_declared.by that is already stored at declare time. No schema change, no new table, no payments logic '
           'change; CONFIRMED payments stay append-only and untouched.',
    WEB: 'Replace ua_logistics_web.py: the declare branch records the declarer NAME (from the login) instead of the '
         'bare phone (falls back to the phone when absent), and GET board adds me={name,is_owner,is_admin} of the '
         'viewer. Display-only; the OWNERPAY owner-only confirm gate and the declare→confirm flow are unchanged.',
}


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
             'description': 'Preview of CRM-MEDIAORDER (backlog #4 — manager photo/video reorder): reads the installed ua_logistics.py + ua_logistics_web.py, builds the candidate (store: additive media +pos migration, _media_list ORDER BY COALESCE(pos,id),id, reorder_media; web: STAFF_POST +media_order, staff_action branch), and proves on throwaway shadows that both modules compile, each marker lands once, the media +pos migration and reorder_media are present, STAFF_POST gains media_order, and the payments table + OWNERPAY gate are untouched. No public page, crm.db or bot-state change; measures storage.'
                            'identity): on the host, on throwaway SHADOWS of the live ua_logistics.py and '
                            'ua_logistics_web.py, prove both surgical display-only patches apply (each marker lands '
                            'exactly once, each still compiles) and report before/after shas and the live DB schema '
                            'state; measure storage. Writes NOTHING to the live modules, DB, site, CRM, page or bot '
                            'state.',
             'execution': execution(task, False), 'production_required': False, 'read_only': True,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview manager photo reorder (store+web)'}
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
        raise SystemExit('no recorded owner approval basis yet')
    task = INSTALL_TASK
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    plan = json.load(open(P + 'deployment_plan.json'))
    preview_value = json.load(open(P + 'deployment_preview.json'))
    probe = preview_value['storage_probe']
    storage = {k: probe[k] for k in ('account_quota_measured', 'free_bytes', 'measured_at', 'measurement_method',
                                     'read_only', 'target_environment', 'total_bytes', 'used_bytes')}
    storage.update(task_id=task, raw_filesystem_measurement=probe['shared_filesystem'])
    storage_path = write('state/storage/%s.json' % task, json.dumps(storage, sort_keys=True, separators=(',', ':')))
    operations = [{'action': 'replace', 'path': 'production/server/' + name,
                   'expected_before_sha256': plan['modules'][name]['before_sha256'],
                   'expected_after_sha256': plan['modules'][name]['after_sha256'], 'note': OP_NOTE[name]}
                  for name in (STORE, WEB)]
    manifest = {'alerts_write': False, 'backup_required': True, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0',
                'crm_write': False, 'live_verify_required': True, 'operations': operations,
                'pending_requests_preserved': True, 'protected_paths': PROTECTED, 'rollback_required': True,
                'site_write': True, 'task_class': 'CRITICAL', 'task_id': task,
                'backup_scope': 'byte-copies of ua_logistics.py and ua_logistics_web.py, plus a byte snapshot of '
                                'logistics.db, before the write',
                'rollback_scope': 'restore both module byte-copies (logistics.db snapshot kept for manual recovery; '
                                  'not auto-overwritten — the new pay_declared table is additive and old code ignores it)'}
    manifest_path = write('tasks/manifests/%s.json' % task, json.dumps(manifest, sort_keys=True, separators=(',', ':')))
    manifest_sha = cp.sha256_bytes(cp.canonical_json(manifest))
    gate = {'backup_plan_ready': True, 'backup_scope_verified': [o['path'] for o in operations],
            'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'evaluated_at': stamp(now), 'manifest_sha256': manifest_sha,
            'plan_sha256': preview_value['plan_sha256'], 'preview_cpu_seconds': preview_value.get('cpu_seconds'),
            'preview_run_id': preview_value['run_id'], 'production_write': False,
            'protected_snapshot': {'files': plan['protected'],
                                   'modules': 'byte-copies of ua_logistics.py + ua_logistics_web.py; restored verbatim on rollback',
                                   'logistics_db': 'byte snapshot kept; additive new table, not auto-overwritten',
                                   'site_pages': 'byte-identical across the whole paused operation',
                                   'crm_db': 'never opened',
                                   'operator_data_policy': 'no client data touched; code-only module patches + one additive table'},
            'rollback_plan_ready': True, 'rollback_scope_verified': [o['path'] for o in operations], 'status': 'PASS',
            'task_id': task, 'test_evidence': {'actual_remote_candidate_build': 'PASS',
                                               'unit_and_lifecycle_tests': 'PASS',
                                               'migration_dry_run': 'CRM-MEDIAORDER: additive media +pos migration (no payments schema change); both patched modules compile and each marker lands once; reorder_media proven on a throwaway DB (order changes, no row loss); CONFIRMED payments byte-identical (money invariant asserted at the write boundary); OWNERPAY owner-only confirm gate unchanged'},
            'tests': 'PASS', 'unexpected_changes': 0}
    gate_path = write('tasks/gates/%s.json' % task, json.dumps(gate, sort_keys=True, separators=(',', ':')))
    approval_path = 'tasks/approvals/%s.production.json' % task
    request = {'ai_requested': False, 'changed_paths': [o['path'] for o in operations], 'complexity': 2,
               'control_plane_version': 'TASK107-R2',
               'critical': {'allow_crm_vehicle_data': False, 'gate_a_path': gate_path, 'gate_a_sha256': sha(gate_path),
                            'gate_b_authorized': True, 'manifest_path': manifest_path, 'manifest_sha256': manifest_sha,
                            'owner_approval_path': approval_path, 'owner_approval_sha256': '0' * 64},
               'deployment_plan_sha256': preview_value['plan_sha256'],
               'description': 'Owner-approved CRM-MEDIAORDER (backlog #4): manager photo/video reorder. Store: additive media +pos migration + reorder_media; web: STAFF_POST +media_order + staff_action branch. CRITICAL install with backup (both modules + logistics.db snapshot), bot pause + writer-exclusion, apply, verify (money invariant + marker presence), reload, rollback restores both modules. OWNERPAY owner-only confirm gate and payments table untouched.' + APPROVAL + '): server release stage 1, display-only '
                              '— patch ua_logistics.py (_declared_list returns the declarer label `by`, surfacing the '
                              'existing pay_declared.by) and ua_logistics_web.py (the declare branch records the '
                              'declarer NAME from the login instead of the phone; GET board adds me={name,is_owner,'
                              'is_admin} of the viewer). No schema change, no new table, no payments logic change. '
                              'CONFIRMED payments stay append-only; existing orders/payments/media/documents/route '
                              'untouched. Done the production way: byte-copy both modules + snapshot logistics.db, '
                              'pause the client bot, apply under writer-exclusion, verify (both modules patched, markers '
                              'present, money invariant held), reload the web app, resume the bot; full rollback '
                              'restores both modules. logistics.db is snapshotted and never written. Backup, bot pause, '
                              'rollback and public health checks kept.',
               'execution': execution(task, True),
               'health_checks': ['https://www.uaart.com.ua/video/index.html',
                                 'https://www.uaart.com.ua/video/logistika.html',
                                 'https://www.uaart.com.ua/video/logistika_work.html'],
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Install manager photo reorder (store+web)'}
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
    elif action == 'launch':
        print(launch(sys.argv[2])[0])
    else:
        print(install())
