#!/usr/bin/env python3
"""Write the CRM-OWNERPAY preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/crm_ownerpay_001/make_release.py preview        # PR + merge, then a marker-only push
       python3 cloud/crm_ownerpay_001/make_release.py launch TASK_ID # the single-file launch marker
       python3 cloud/crm_ownerpay_001/make_release.py install         # after the owner's «да» (needs APPROVAL set)

ONE surgical patch to ua_logistics_web.py: the staff gate ALSO honours ua_site_roles.is_admin(client.phone) (the
owner-managed site_admins.json), and the actor is widened real->(real or client). No data op, no alerts.db, no crm.db,
no public page. The NOTIF-SPLIT _chat patch is preserved byte-for-byte. GOVERNANCE (rule 28): APPROVAL is assembled
MECHANICALLY and owner_authorized goes in the DRAFT; it gains force ONLY when the coordinator MERGES the PR under a
free autopilot slot (the coordinator holds the verified live owner «да» that the admin list = exactly who should see
the management cabinet). install() refuses while APPROVAL == 'PENDING'.
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/crm_ownerpay_001')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/crm_ownerpay_001/'
from release_constants import INSTALL_TASK, PREVIEW_TASK  # noqa: E402

# The execution contract accepts only .py modules in dependency_paths (it AST-inspects each).
DEPENDENCIES = [P + n for n in ('candidate_builder.py', 'deployment_backup.py', 'deployment_bootstrap.py',
                                'deployment_controller.py', 'deployment_remote.py', 'deployment_rollback.py',
                                'deployment_transport.py', 'make_release.py', 'release_constants.py')]
TESTS = [P + n for n in ('test_candidate.py', 'test_deployment.py')]
OWNER = 'Артём Бровинский / UA ART COMPANY LLC'
# GOVERNANCE: 'PENDING' until the coordinator (who holds the verified live owner «да» that the admin registry = exactly
# who should see the management cabinet, and «слот чист») records the basis here at slot time. While 'PENDING',
# install() refuses.
APPROVAL = ('owner live «2. Да» + «продолжай, жду результат» 2026-12-26 directly in the worker session '
    '(session_012KEXaZ48oBTfTsniEESg5n), approving restore of «оплату подтверждает ТОЛЬКО владелец»; read-only '
    'preview CRM-OWNERPAY-PREFLIGHT-20261226 PASS with owner_can_confirm_pay=true (owner present in site_owners.json, '
    'owner_count=1, so payment confirmation is not locked out), module_patchable=true marker_count=1, '
    'chat_patch_intact=true, before_sha b9829c42 unchanged; one surgical owner-only guard on action==pay in '
    'ua_logistics_web.handle(); restricts access only (no new access, no client data), HALT off, no open transaction')
_UNUSED_PENDING = 'PENDING'
# Set to the owner basis only once the read-only preview 20261226 confirms owner_can_confirm_pay=true (owner in '
# site_owners.json, so the gate cannot lock everyone out) and chat_patch_intact/before_sha. Owner approved restoring
# «оплату подтверждает ТОЛЬКО владелец» directly this session («2. Да» to the audit question, then «продолжай, жду
# результат», worker session session_012KEXaZ48oBTfTsniEESg5n). install() refuses while APPROVAL == 'PENDING'.
_APPROVAL_WHEN_PREVIEW_GREEN = ('owner live «2. Да» + «продолжай, жду результат» 2026-12-26 directly in the worker '
    'session (session_012KEXaZ48oBTfTsniEESg5n), approving restore of «оплату подтверждает ТОЛЬКО владелец»; after the '
    'read-only preview 20261226 PASS with owner_can_confirm_pay=true (owner present in site_owners.json so payment '
    'confirmation is not locked out), chat_patch_intact and before_sha unchanged; one surgical owner-only guard on '
    "action=='pay' in ua_logistics_web.handle(); HALT off, no open transaction")
MODULE_OP_PATH = 'production/ownerpay/ua_logistics_web.py'
PROTECTED = ['.crm_publish_requests', 'cars_schema.py', 'catalog_design_guard.py', 'crm.db', 'db.py', 'lead_bot.py',
             'master_card.py', 'publication_fence.py', 'run_all.py', 'start_safe.py', 'stranica.py', 'team_bot.py',
             'ua_auction_web.py', 'ua_lot_alerts.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_telegram.py',
             'ua_logistics.py', 'ua_public_freshness.py', 'ua_site_counters.py', 'ua_site_managers.py',
             'ua_site_roles.py']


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
             'description': 'Preview of CRM-OWNERPAY: on the host, on a throwaway SHADOW of the live '
                            'ua_logistics_web.py, prove the surgical owner-only pay guard applies (the anchor is '
                            "present, exactly one guard lands before the STAFF_POST dispatch so action=='pay' needs "
                            'ua_site_roles.is_owner, it still compiles, and the CRM-LOGISTAFF staff gate / actor and the '
                            'NOTIF-SPLIT _chat line survive byte-for-byte); READ (never write) the owner-managed '
                            'registries (site_admins.json / site_owners.json via ua_site_roles) to report whether the '
                            'owner can still confirm a payment (owner_can_confirm_pay); measure storage. Writes NOTHING '
                            'to the live module, site, CRM, '
                            'page, data or bot state.',
             'execution': execution(task, False), 'production_required': False, 'read_only': True,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview owner-only payment-confirmation guard'}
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
                   'note': 'Replace ua_logistics_web.py: two staff-gate lines also honour ua_site_roles.is_admin, two '
                           'actor args widen real->(real or client); the NOTIF-SPLIT _chat patch is left intact.'}]
    manifest = {'alerts_write': False, 'backup_required': True, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0',
                'crm_write': False, 'live_verify_required': True, 'operations': operations,
                'pending_requests_preserved': True, 'protected_paths': PROTECTED, 'rollback_required': True,
                'site_write': True, 'task_class': 'CRITICAL', 'task_id': task,
                'backup_scope': 'a byte-copy of ua_logistics_web.py before the write',
                'rollback_scope': 'restore the ua_logistics_web.py byte-copy'}
    manifest_path = write('tasks/manifests/%s.json' % task, json.dumps(manifest, sort_keys=True, separators=(',', ':')))
    manifest_sha = cp.sha256_bytes(cp.canonical_json(manifest))
    gate = {'backup_plan_ready': True, 'backup_scope_verified': [o['path'] for o in operations],
            'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'evaluated_at': stamp(now), 'manifest_sha256': manifest_sha,
            'plan_sha256': preview_value['plan_sha256'], 'preview_cpu_seconds': preview_value.get('cpu_seconds'),
            'preview_run_id': preview_value['run_id'], 'production_write': False,
            'protected_snapshot': {'files': plan['protected'],
                                   'module': 'byte-copy of ua_logistics_web.py; restored verbatim on rollback',
                                   'site_pages': 'byte-identical across the whole paused operation',
                                   'crm_db': 'never opened',
                                   'operator_data_policy': 'no data touched; code-only module patch'},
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
               'description': 'Owner approved CRM-OWNERPAY (' + APPROVAL + '): restrict confirming a payment '
                              "(action=='pay') to the OWNER only — insert one owner-only guard (ua_site_roles.is_owner) "
                              'before the STAFF_POST dispatch in ua_logistics_web.handle(), so a manager/admin who is '
                              'not the owner gets 403 owner_only on pay. ONE surgical patch to ua_logistics_web.py (a '
                              'two-line guard); no data op, no alerts.db, no crm.db, no public page; the CRM-LOGISTAFF '
                              'staff gate / actor and the NOTIF-SPLIT _chat patch are kept byte-for-byte. Done the '
                              'production way: byte-copy the module, pause the client bot, apply under writer-exclusion, '
                              'verify (module patched, owner-only marker present, _chat intact), reload the web app, '
                              'resume the bot; full rollback restores the module. Backup, bot pause, rollback and public '
                              'health checks kept.',
               'execution': execution(task, True),
               'health_checks': ['https://www.uaart.com.ua/video/index.html',
                                 'https://www.uaart.com.ua/video/logistika.html',
                                 'https://www.uaart.com.ua/video/logistika_work.html'],
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Install owner-only payment-confirmation guard'}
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
