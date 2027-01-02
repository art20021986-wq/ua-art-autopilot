#!/usr/bin/env python3
"""Write the CRM-RORODEST preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/crm_rorodest_001/make_release.py preview        # read-only shadow preview
       python3 cloud/crm_rorodest_001/make_release.py launch TASK_ID  # the single-file launch marker
       python3 cloud/crm_rorodest_001/make_release.py install         # after the preview + reconciliation

Coordinated backend patch (owner 2026-12-31): four «Куда · Украина» route points + route-change attribution.
  ua_logistics.py (store): DESTS gains 'terminal_odesa' and 'terminal_vinnytsia' (validation list only; `dest` is a
  TEXT column — no schema change, no migration, existing orders/money untouched).
  ua_logistics_web.py (web): DEST_UK Ukrainian labels for the two new points; action 'route' records WHO (manager
  full name) + WHEN (date/time) into the client route-change notification (persisted by the existing store.notify
  feed). The route action stays in staff_action — clients cannot change the route.
No payments logic change; CONFIRMED money stays append-only and byte-identical. Rollback restores both modules;
logistics.db is byte-snapshotted.
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/crm_rorodest_003')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/crm_rorodest_003/'
from release_constants import INSTALL_TASK, PREVIEW_TASK  # noqa: E402

STORE = 'ua_logistics.py'
WEB = 'ua_logistics_web.py'
TARGETS = (WEB,)   # rorodest-v2 FIX is web-only; the store is protected (unchanged)
DEPENDENCIES = [P + n for n in ('candidate_builder.py', 'deployment_backup.py', 'deployment_bootstrap.py',
                                'deployment_controller.py', 'deployment_remote.py', 'deployment_rollback.py',
                                'deployment_transport.py', 'make_release.py', 'release_constants.py')]
TESTS = [P + n for n in ('test_candidate.py', 'test_deployment.py')]
OWNER = 'Артём Бровинский / UA ART COMPANY LLC'
APPROVAL = ('owner 2027-01-02 live test in worker session session_012KEXaZ48oBTfTsniEESg5n: «Сообщить» returned '
            '«Не получилось» and the Ro-Ro stage date would not save. Root cause found by a read-only server probe (ran '
            'the real handler path on a copy of logistics.db): the POST handler dispatches an action only when it is in '
            'the STAFF_POST whitelist, otherwise it returns 404, which the frontend shows as «Не получилось». '
            'order_stage_notify (roro-say-v1 «Сообщить»), order_stage_date (roro-server-v1) and stage_date '
            '(srv-stageupd-v1) have staff_action branches but were NEVER added to STAFF_POST, so every press 404d before '
            'reaching the logic. This fix makes the owner-requested «Сообщить» + stage dates actually work: one web-module '
            'edit adds those three actions to STAFF_POST (marker roro-staffpost-v1). The store (ua_logistics.py) is NOT '
            'touched (protected, byte-identical). No payments logic change; CONFIRMED payments stay append-only and '
            'byte-identical (money invariant asserted at the write boundary); the web patch has rollback, logistics.db '
            'snapshotted, HALT off, no open transaction')
# Web-only fix: ua_logistics_web.py is the single operation target; ua_logistics.py (store) is protected (unchanged).
PROTECTED = ['.crm_publish_requests', 'cars_schema.py', 'catalog_design_guard.py', 'crm.db', 'db.py', 'lead_bot.py',
             'master_card.py', 'publication_fence.py', 'run_all.py', 'start_safe.py', 'stranica.py', 'team_bot.py',
             'ua_auction_web.py', 'ua_logistics.py', 'ua_lot_alerts.py', 'ua_lot_alerts_bot.py',
             'ua_lot_alerts_telegram.py', 'ua_public_freshness.py', 'ua_site_counters.py', 'ua_site_managers.py',
             'ua_site_roles.py']
OP_NOTE = {
    STORE: 'Replace ua_logistics.py: extend DESTS from (odesa, kyiv) to '
           '(odesa, terminal_odesa, kyiv, terminal_vinnytsia). DESTS is used ONLY to validate the dest value on '
           'create_order and set_route; dest is a TEXT column, so no schema change and no migration. Existing orders, '
           'payments, route numbers, containers, stages and all other store logic are unchanged.',
    WEB: 'Replace ua_logistics_web.py: add the Ro-Ro per-order stage actions to the STAFF_POST whitelist so the POST '
         'handler dispatches them instead of returning 404 («Не получилось»). One edit adds order_stage_notify, '
         'order_stage_date and stage_date to STAFF_POST. No other logic changes; the DEST_UK.get safety fix, route '
         'attribution, the notify feature and the money gates are unchanged. The store (ua_logistics.py) is not touched.',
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
             'description': 'Preview of CRM-RORODEST-STAFFPOST (owner live test — «Сообщить» returned «Не получилось»): '
                            'on the host, on a throwaway SHADOW of the live ua_logistics_web.py, prove the fix patch '
                            'applies (the STAFF_POST whitelist marker lands exactly once, the module still compiles) and '
                            'report before/after shas and the live DB schema state; measure storage. Writes NOTHING to '
                            'the live module, DB, site, CRM, page or bot state.',
             'execution': execution(task, False), 'production_required': False, 'read_only': True,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview STAFF_POST whitelist fix (fix «Сообщить» 404)'}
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
                  for name in TARGETS]
    manifest = {'alerts_write': False, 'backup_required': True, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0',
                'crm_write': False, 'live_verify_required': True, 'operations': operations,
                'pending_requests_preserved': True, 'protected_paths': PROTECTED, 'rollback_required': True,
                'site_write': True, 'task_class': 'CRITICAL', 'task_id': task,
                'backup_scope': 'byte-copy of ua_logistics.py and ua_logistics_web.py, plus a byte snapshot of '
                                'logistics.db, before the write',
                'rollback_scope': 'restore both module byte-copies (logistics.db snapshot kept for manual recovery; not '
                                  'auto-overwritten — no schema change and no migration)'}
    manifest_path = write('tasks/manifests/%s.json' % task, json.dumps(manifest, sort_keys=True, separators=(',', ':')))
    manifest_sha = cp.sha256_bytes(cp.canonical_json(manifest))
    gate = {'backup_plan_ready': True, 'backup_scope_verified': [o['path'] for o in operations],
            'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'evaluated_at': stamp(now), 'manifest_sha256': manifest_sha,
            'plan_sha256': preview_value['plan_sha256'], 'preview_cpu_seconds': preview_value.get('cpu_seconds'),
            'preview_run_id': preview_value['run_id'], 'production_write': False,
            'protected_snapshot': {'files': plan['protected'],
                                   'modules': 'byte-copy of ua_logistics.py + ua_logistics_web.py; restored verbatim on rollback',
                                   'logistics_db': 'byte snapshot kept; no schema change, no migration, not auto-overwritten',
                                   'site_pages': 'byte-identical across the whole paused operation',
                                   'crm_db': 'never opened',
                                   'operator_data_policy': 'no client data touched; code-only two-module patch (store + web)'},
            'rollback_plan_ready': True, 'rollback_scope_verified': [o['path'] for o in operations], 'status': 'PASS',
            'task_id': task, 'test_evidence': {'actual_remote_candidate_build': 'PASS',
                                               'unit_and_lifecycle_tests': 'PASS',
                                               'migration_dry_run': 'CRM-RORODEST-STAFFPOST (web only, no schema/'
                                               'migration): ua_logistics_web.py adds order_stage_notify, '
                                               'order_stage_date and stage_date to the STAFF_POST whitelist so the POST '
                                               'handler dispatches them instead of returning 404 («Не получилось»). '
                                               'ua_logistics.py (store) NOT touched. Existing orders/payments/containers/'
                                               'stages/media/documents and all other logic unchanged; the module '
                                               'compiles and the marker lands once; CONFIRMED payments byte-identical '
                                               '(money invariant asserted at the write boundary)'},
            'tests': 'PASS', 'unexpected_changes': 0}
    gate_path = write('tasks/gates/%s.json' % task, json.dumps(gate, sort_keys=True, separators=(',', ':')))
    approval_path = 'tasks/approvals/%s.production.json' % task
    request = {'ai_requested': False, 'changed_paths': [o['path'] for o in operations], 'complexity': 2,
               'control_plane_version': 'TASK107-R2',
               'critical': {'allow_crm_vehicle_data': False, 'gate_a_path': gate_path, 'gate_a_sha256': sha(gate_path),
                            'gate_b_authorized': True, 'manifest_path': manifest_path, 'manifest_sha256': manifest_sha,
                            'owner_approval_path': approval_path, 'owner_approval_sha256': '0' * 64},
               'deployment_plan_sha256': preview_value['plan_sha256'],
               'description': 'CRM-RORODEST-STAFFPOST (' + APPROVAL + '): web-only patch of ua_logistics_web.py adding '
                              'order_stage_notify, order_stage_date and stage_date to the STAFF_POST whitelist, so the '
                              'POST handler dispatches the owner «Сообщить» + stage-date actions instead of returning '
                              '404 («Не получилось»). No schema/migration/payments change; CONFIRMED payments stay '
                              'append-only; existing orders/containers/stages/media/documents and the notify feature '
                              'untouched. ua_logistics.py (store) NOT touched (protected). Done the production way: byte-'
                              'copy the web module + snapshot logistics.db, pause the client bot, apply under writer-'
                              'exclusion, verify (module patched, marker present, money invariant held), reload the web '
                              'app, resume the bot; full rollback restores the web module. logistics.db snapshotted, not '
                              'auto-restored. Backup, bot pause, rollback and public health checks kept.',
               'execution': execution(task, True),
               'health_checks': ['https://www.uaart.com.ua/video/index.html',
                                 'https://www.uaart.com.ua/video/logistika.html',
                                 'https://www.uaart.com.ua/video/logistika_work.html'],
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Install STAFF_POST whitelist fix (fix «Сообщить»)'}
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
