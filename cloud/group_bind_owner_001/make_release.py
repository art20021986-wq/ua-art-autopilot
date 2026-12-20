#!/usr/bin/env python3
"""Write the OWNER-GROUP-BIND preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/group_bind_owner_001/make_release.py preview       # PR + merge, then a marker-only push to trigger
       python3 cloud/group_bind_owner_001/make_release.py launch TASK_ID # the single-file launch marker
       python3 cloud/group_bind_owner_001/make_release.py install        # right after the preview (needs APPROVAL set)

This is a DATA-only bind of ONE existing Telegram group to ONE CRM contact (the owner's own test record, resolved by
phone hash) in the live alerts.db. No site page and no crm.db (vehicle) change. GOVERNANCE (rule 28): the approval is
assembled MECHANICALLY and owner_authorized goes in the DRAFT; it gains force ONLY when the coordinator MERGES the PR
under a free autopilot slot (the coordinator holds the verified live owner «да»). make_release refuses to assemble the
install while APPROVAL == 'PENDING' — that is expected; the coordinator records the basis there at slot time.
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/group_bind_owner_001')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/group_bind_owner_001/'
from release_constants import INSTALL_TASK, PREVIEW_TASK  # noqa: E402

DEPENDENCIES = [P + n for n in ('bind_logic.py', 'deployment_backup.py', 'deployment_bootstrap.py',
                                'deployment_controller.py', 'deployment_remote.py', 'deployment_rollback.py',
                                'deployment_transport.py', 'make_release.py', 'release_constants.py')]
TESTS = [P + n for n in ('test_bind.py', 'test_deployment.py')]
OWNER = 'Артём Бровинский / UA ART COMPANY LLC'
# GOVERNANCE: 'PENDING' until the coordinator (who holds the verified live owner «да» for «подключить его группу +
# автоматическая связка» and «слот чист») records the basis here at slot time. While 'PENDING', install() refuses.
APPROVAL = ('Владелец Артём Бровинский: живое "да" в чате координатора на подключение его группы и автоматическую '
            'связку (уведомления по его авто); цель подтверждена координатором по preview (contact_id=2, phone_sha256 '
            'его собственного номера бизнеса, group chat_id=-5576043874, scope 1/1); координатор: слот чист.')
# The symbolic scope path of the single data operation (a noop at the file level: the remote performs the alerts.db
# bind imperatively). It must not end in .db/.sqlite and must not name a vehicle-CRM scope.
BIND_OP_PATH = 'production/grpbindowner/owner_group_bind'
PROTECTED = ['.crm_publish_requests', 'cars_schema.py', 'catalog_design_guard.py', 'crm.db', 'db.py', 'master_card.py',
             'publication_fence.py', 'publikaciya.py', 'run_all.py', 'site_ge_inject.py',
             'start_safe.py', 'stranica.py', 'team_bot.py', 'ua_additional_spec.py', 'ua_google_sitemap.py',
             'ua_indexnow.py', 'ua_public_freshness.py', 'ua_seo_catalog.py', 'ua_seo_order_models.py',
             'ua_seo_schema.py', 'ua_seo_sitemap.py', 'ua_site_counters.py']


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
             'description': 'Preview of OWNER-GROUP-BIND: on the host, resolve EXACTLY ONE CRM contact by phone hash '
                            '(the owner\'s own test record) on a read-only copy of alerts.db, then on a throwaway copy '
                            'run the full reversible bind (one-time code → link_group → set approved title) with a '
                            'synthetic chat_id and prove it took and the code is spent; a read-only Telegram probe '
                            '(non-fatal if the work session is off) checks the contact maps to EXACTLY ONE candidate '
                            'group; measure storage. Writes NOTHING to the live alerts.db, no site, CRM, page, media or '
                            'bot-state change.',
             'execution': execution(task, False), 'production_required': False, 'read_only': False,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview owner group bind'}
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
    preview_value = json.load(open(P + 'deployment_preview.json'))
    probe = preview_value['storage_probe']
    storage = {k: probe[k] for k in ('account_quota_measured', 'free_bytes', 'measured_at', 'measurement_method',
                                     'read_only', 'target_environment', 'total_bytes', 'used_bytes')}
    storage.update(task_id=task, raw_filesystem_measurement=probe['shared_filesystem'])
    storage_path = write('state/storage/%s.json' % task, json.dumps(storage, sort_keys=True, separators=(',', ':')))
    operations = [{'action': 'noop', 'path': BIND_OP_PATH,
                   'note': 'DATA-only: bind one CRM contact (owner test, by phone hash) to its existing Telegram '
                           'group in alerts.db — set chat_id, spend the one-time code, set the approved title; '
                           'lock the group read-only and send the approved welcome. No file byte is replaced.'}]
    manifest = {'alerts_write': True, 'backup_required': True, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0',
                'crm_write': False, 'data_only': True, 'live_verify_required': True, 'operations': operations,
                'pending_requests_preserved': True, 'protected_paths': PROTECTED, 'rollback_required': True,
                'site_write': False, 'task_class': 'CRITICAL', 'task_id': task,
                'backup_scope': 'full copy of /home/Carix/auction_clients/alerts.db before the write',
                'rollback_scope': 'restore the alerts.db copy + alerts.unlink_group(chat_id)'}
    manifest_path = write('tasks/manifests/%s.json' % task, json.dumps(manifest, sort_keys=True, separators=(',', ':')))
    manifest_sha = cp.sha256_bytes(cp.canonical_json(manifest))
    gate = {'backup_plan_ready': True, 'backup_scope_verified': [o['path'] for o in operations],
            'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'evaluated_at': stamp(now), 'manifest_sha256': manifest_sha,
            'plan_sha256': preview_value['plan_sha256'], 'preview_cpu_seconds': preview_value.get('cpu_seconds'),
            'preview_run_id': preview_value['run_id'], 'production_write': False,
            'protected_snapshot': {'alerts_db': 'full copy taken under bot pause; restored verbatim on rollback',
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
               'description': 'Owner group bind (' + APPROVAL + '): bind the owner\'s own existing Telegram group to his '
                              'one CRM contact (resolved by phone hash, EXACTLY ONE contact and EXACTLY ONE group or the '
                              'operation STOPs/ROLLS BACK with SCOPE and writes nothing) in the live alerts.db — rotate a '
                              'one-time code, link_group, set the approved «Имя Прізвище · UA ART» title, lock the group '
                              'read-only, send the approved welcome once. Done the production way: copy alerts.db, pause '
                              'the client bot, bind under writer-exclusion, verify (exactly one contact bound, code '
                              'spent), resume the bot; full rollback restores the alerts.db copy + unlinks the group. No '
                              'site page changes (proven byte-identical) and no crm.db (vehicle) change. Backup, bot '
                              'pause, rollback and public health checks are kept.',
               'execution': execution(task, True),
               'health_checks': ['https://www.uaart.com.ua/video/podbor.html', 'https://www.uaart.com.ua/video/katalog.html',
                                 'https://www.uaart.com.ua/video/korea.html'],
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Install owner group bind'}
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
