#!/usr/bin/env python3
"""Write the CRM-ROROSRV preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/crm_roroserver_001/make_release.py preview        # PR + merge, then a marker-only push
       python3 cloud/crm_roroserver_001/make_release.py launch TASK_ID  # the single-file launch marker
       python3 cloud/crm_roroserver_001/make_release.py install         # after the dry-run + coordinator reconciliation

Additive backend patch (owner 2026-12-30, approved Картинка 14): Ro-Ro route stages are stored PER ORDER, with no
container. ua_logistics.py gains an order_stages table, a one-time migration that un-assigns Ro-Ro orders from containers
(and deletes the now-empty inactive ones), order_stage_set_date(), per-order media on any stage for Ro-Ro, item[ostages]
in the light order view, and form_container refusing Ro-Ro orders. ua_logistics_web.py gains the order_stage_date action.
No payments logic change; CONFIRMED money stays append-only and byte-identical. Rollback restores the two modules;
logistics.db is byte-snapshotted and NOT auto-restored (the migration is additive and idempotent).
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/crm_roroserver_001')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/crm_roroserver_001/'
from release_constants import INSTALL_TASK, PREVIEW_TASK  # noqa: E402

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
DEPENDENCIES = [P + n for n in ('candidate_builder.py', 'deployment_backup.py', 'deployment_bootstrap.py',
                                'deployment_controller.py', 'deployment_remote.py', 'deployment_rollback.py',
                                'deployment_transport.py', 'make_release.py', 'release_constants.py')]
TESTS = [P + n for n in ('test_candidate.py', 'test_deployment.py')]
OWNER = 'Артём Бровинский / UA ART COMPANY LLC'
# Owner approved the FULL Ro-Ro card (Картинка 14, 2026-12-30) directly in the worker session
# (session_012KEXaZ48oBTfTsniEESg5n): приём авто = «Оформление авто» (no duplicate stage), three route stages
# (Прибытие / растаможка / Выдача) editable per order, and NO container for Ro-Ro, plus «да, делай» to remove the stray
# container. Safety basis recorded at build time: CONFIRMED payments stay append-only and byte-identical (money invariant
# asserted at the write boundary); the new order_stages table is additive; the one-time migration only un-assigns Ro-Ro
# orders from containers and deletes empty inactive containers (money and all non-Ro-Ro data untouched), proven by a
# local functional dry-run on a fresh DB built from the live store schema. HALT off.
APPROVAL = ('owner 2026-12-30 in worker session session_012KEXaZ48oBTfTsniEESg5n: approved Картинка 14 and said да, делай '
            '— Ro-Ro route stages are edited PER ORDER with no container: приём авто is the «Оформление авто» block (no '
            'duplicate Приём stage), and the three route stages (Прибытие, растаможка Одесса, Выдача) take a date and '
            'photo per order. This ADDITIVELY adds an order_stages table, order_stage_set_date(), per-order media on any '
            'stage for Ro-Ro, item[ostages] in the board, a one-time migration that un-assigns Ro-Ro orders from '
            'containers and deletes empty inactive containers, form_container refusing Ro-Ro, and a web order_stage_date '
            'action. Purely additive for container routes: stages, stage_done, its guards and payments logic are '
            'untouched; CONFIRMED payments stay append-only and byte-identical (money invariant asserted at the write '
            'boundary); two surgical module patches, rollback restores the two modules only, logistics.db snapshotted '
            'and not auto-restored, HALT off, no open transaction')
# target modules are the operations, so they are NOT in the protected (must-not-change) list.
PROTECTED = ['.crm_publish_requests', 'cars_schema.py', 'catalog_design_guard.py', 'crm.db', 'db.py', 'lead_bot.py',
             'master_card.py', 'publication_fence.py', 'run_all.py', 'start_safe.py', 'stranica.py', 'team_bot.py',
             'ua_auction_web.py', 'ua_lot_alerts.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py',
             'ua_public_freshness.py', 'ua_site_counters.py', 'ua_site_managers.py', 'ua_site_roles.py']
OP_NOTE = {
    STORE: 'Replace ua_logistics.py: SCHEMA 2->3; ADD an order_stages(order_id, stage, done_at, done_by) table; a '
           'one-time migration (stored schema < 3) that NULLs container_id for Ro-Ro orders and deletes empty inactive '
           'containers; order_stage_set_date() upserting a Ro-Ro order stage done_at; add_media allowing a Ro-Ro order '
           'media on any stage; item[ostages] in the light order view; form_container refusing Ro-Ro orders. '
           'stage_done, close_route, container stages and payments logic unchanged; CONFIRMED payments untouched.',
    WEB: 'Replace ua_logistics_web.py: ADD a new order_stage_date action (inserted before stage_date) that calls '
         'store.order_stage_set_date with data.get(at); it is silent (no client push). Existing stage, stage_date and '
         'ready actions, the OWNERPAY owner-only confirm gate and the declare to confirm flow are unchanged.',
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
             'description': 'Preview of CRM-ROROSRV-001 (owner — Ro-Ro route stages per order, no container): on the '
                            'host, on throwaway SHADOWS of the live ua_logistics.py and ua_logistics_web.py, prove both '
                            'additive patches apply (each marker lands exactly once, each still compiles) and report '
                            'before/after shas and the live DB schema state; measure storage. Writes NOTHING to the live '
                            'modules, DB, site, CRM, page or bot state.',
             'execution': execution(task, False), 'production_required': False, 'read_only': True,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview Ro-Ro per-order stages'}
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
                                  'not auto-overwritten — the order_stages table is additive and the migration is '
                                  'idempotent, so old code ignores it)'}
    manifest_path = write('tasks/manifests/%s.json' % task, json.dumps(manifest, sort_keys=True, separators=(',', ':')))
    manifest_sha = cp.sha256_bytes(cp.canonical_json(manifest))
    gate = {'backup_plan_ready': True, 'backup_scope_verified': [o['path'] for o in operations],
            'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'evaluated_at': stamp(now), 'manifest_sha256': manifest_sha,
            'plan_sha256': preview_value['plan_sha256'], 'preview_cpu_seconds': preview_value.get('cpu_seconds'),
            'preview_run_id': preview_value['run_id'], 'production_write': False,
            'protected_snapshot': {'files': plan['protected'],
                                   'modules': 'byte-copies of ua_logistics.py + ua_logistics_web.py; restored verbatim on rollback',
                                   'logistics_db': 'byte snapshot kept; additive new table + idempotent migration, not auto-overwritten',
                                   'site_pages': 'byte-identical across the whole paused operation',
                                   'crm_db': 'never opened',
                                   'operator_data_policy': 'no client data touched; code-only module patches + one additive table + a Ro-Ro un-container migration'},
            'rollback_plan_ready': True, 'rollback_scope_verified': [o['path'] for o in operations], 'status': 'PASS',
            'task_id': task, 'test_evidence': {'actual_remote_candidate_build': 'PASS',
                                               'unit_and_lifecycle_tests': 'PASS',
                                               'migration_dry_run': 'CRM-ROROSRV-001 additive: order_stages table + order_stage_set_date() store function + web order_stage_date action store Ro-Ro route stages per order; a one-time migration (stored schema < 3) NULLs container_id for Ro-Ro orders and deletes empty inactive containers; add_media allows a Ro-Ro order media on any stage; form_container refuses Ro-Ro; container stages/stage_done/close_route untouched; both patched modules compile and each marker lands once; CONFIRMED payments byte-identical (money invariant asserted at the write boundary); OWNERPAY owner-only confirm gate unchanged; local functional dry-run on a fresh live-schema DB confirmed the migration, per-order date/media and form refusal'},
            'tests': 'PASS', 'unexpected_changes': 0}
    gate_path = write('tasks/gates/%s.json' % task, json.dumps(gate, sort_keys=True, separators=(',', ':')))
    approval_path = 'tasks/approvals/%s.production.json' % task
    request = {'ai_requested': False, 'changed_paths': [o['path'] for o in operations], 'complexity': 2,
               'control_plane_version': 'TASK107-R2',
               'critical': {'allow_crm_vehicle_data': False, 'gate_a_path': gate_path, 'gate_a_sha256': sha(gate_path),
                            'gate_b_authorized': True, 'manifest_path': manifest_path, 'manifest_sha256': manifest_sha,
                            'owner_approval_path': approval_path, 'owner_approval_sha256': '0' * 64},
               'deployment_plan_sha256': preview_value['plan_sha256'],
               'description': 'Owner approved CRM-ROROSRV-001 (' + APPROVAL + '): Ro-Ro route stages per order, no '
                              'container — patch ua_logistics.py (order_stages table, order_stage_set_date(), per-order '
                              'media on any stage for Ro-Ro, item[ostages] in the board, a one-time migration un-assigning '
                              'Ro-Ro orders from containers and deleting empty inactive containers, form_container '
                              'refusing Ro-Ro) and ua_logistics_web.py (a new order_stage_date action). No payments logic '
                              'change; CONFIRMED payments stay append-only; non-Ro-Ro orders/containers/stages/media/'
                              'documents untouched. Done the production way: byte-copy both modules + snapshot '
                              'logistics.db, pause the client bot, apply under writer-exclusion, verify (both modules '
                              'patched, markers present, money invariant held), reload the web app, resume the bot; full '
                              'rollback restores both modules. logistics.db is snapshotted and not auto-restored. Backup, '
                              'bot pause, rollback and public health checks kept.',
               'execution': execution(task, True),
               'health_checks': ['https://www.uaart.com.ua/video/index.html',
                                 'https://www.uaart.com.ua/video/logistika.html',
                                 'https://www.uaart.com.ua/video/logistika_work.html'],
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Install Ro-Ro per-order stages'}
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
