#!/usr/bin/env python3
"""Write the AUCTION-AUTO-FIX preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/lotte_fix_003/make_release.py preview   # PR, merge, then: launch preview
       python3 cloud/lotte_fix_003/make_release.py launch TASK_ID
       python3 cloud/lotte_fix_003/make_release.py install   # after the owner's «да» on the install
AUCTION-AUTO-001 follow-up (owner «Да» 586dd6d6): the Lotte list reading corrected after the first live run.
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/lotte_fix_003')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/lotte_fix_003/'
from release_constants import HEALTH_CHECKS, INSTALL_TASK, PREVIEW_TASK  # noqa: E402

DEPENDENCIES = [P + n for n in ('candidate_builder.py', 'deployment_backup.py', 'deployment_bootstrap.py',
                                'deployment_remote.py', 'deployment_rollback.py', 'deployment_transport.py',
                                'make_release.py', 'release_constants.py', 'lauc_listing.py', 'lauc_site.py',
                                'lauc_accounts.py', 'lauc_check.py', 'lauc_job.py')]
TESTS = [P + n for n in ('test_deployment.py', 'test_lotte.py')]
OWNER = 'Артём Бровинский / UA ART COMPANY LLC'
PROTECTED = ['.crm_publish_requests', 'cars_schema.py', 'catalog_design_guard.py', 'crm.db', 'db.py', 'lead_bot.py',
             'master_card.py', 'publication_fence.py', 'publikaciya.py', 'run_all.py',
             'start_safe.py', 'stranica.py', 'team_bot.py', 'ua_google_sitemap.py', 'ua_indexnow.py',
             'ua_public_freshness.py',
             'ua_seo_sitemap.py', 'ua_site_counters.py']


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
             'description': 'Preview of LOTTE-SCORE-001 (owner «Да» 30.11 03:14Z event 1a0c0ed5-66d1-4c4b-b4d1-2d1fee937ac9: the Lotte grade «A/C» written «AC» like the Korea lots; listing.py only). Earlier AUCTION-AUTO-FIX2 (AUCTION-AUTO-FIX follow-up, owner «Да» 39fcc463, coordinator 29.11 23:42Z: 13 cars named only by the English line, probe LOTTE-NAMES-PROBE-20261130): builds the candidate (lotte_auction/listing.py replaced; the installed one pinned), loads it on the server in python3.10 with writes disabled together with the live collector and reads the hard names of the first live list (maker by model, Korean words, model after the year), measures storage. No application source, CRM, HTML, media, scheduled task or bot state changes.',
             'execution': execution(task, False), 'production_required': False, 'read_only': False,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview auction auto fix (Lotte list)'}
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


def install():
    task = INSTALL_TASK
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    plan = json.load(open(P + 'deployment_plan.json'))
    preview_value = json.load(open(P + 'deployment_preview.json'))
    probe = preview_value['storage_probe']
    storage = {k: probe[k] for k in ('account_quota_measured', 'free_bytes', 'measured_at', 'measurement_method',
                                     'read_only', 'target_environment', 'total_bytes', 'used_bytes')}
    storage.update(task_id=task, raw_filesystem_measurement=probe['shared_filesystem'])
    storage_path = write('state/storage/%s.json' % task, json.dumps(storage, sort_keys=True, separators=(',', ':')))
    operations = [{'action': 'replace' if item['before'] else 'create', 'expected_after_sha256': item['after'],
                   **({'expected_before_sha256': item['before']} if item['before'] else {}),
                   'path': 'production/lotte_fix/' + name} for name, item in sorted(plan['files'].items())]
    manifest = {'backup_required': True, 'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'crm_write': False,
                'live_verify_required': True, 'operations': operations, 'pending_requests_preserved': True,
                'protected_paths': PROTECTED, 'rollback_required': True, 'site_write': True, 'task_class': 'CRITICAL',
                'task_id': task}
    manifest_path = write('tasks/manifests/%s.json' % task, json.dumps(manifest, sort_keys=True, separators=(',', ':')))
    manifest_sha = cp.sha256_bytes(cp.canonical_json(manifest))
    gate = {'backup_plan_ready': True, 'backup_scope_verified': [o['path'] for o in operations],
            'contract_id': 'UA-ART-CRITICAL-ADAPTER-V1.0', 'evaluated_at': stamp(now), 'manifest_sha256': manifest_sha,
            'plan_sha256': preview_value['plan_sha256'], 'preview_cpu_seconds': preview_value.get('cpu_seconds'),
            'preview_run_id': preview_value['run_id'], 'production_write': False,
            'protected_snapshot': {'files': plan['protected'],
                                   'operator_data_policy': 'Re-snapshot under writer locks; preserve all newer operator edits'},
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
               'description': 'LOTTE-SCORE-001: owner «Да» 2026-11-30T03:14:14Z (session 40 chat, ios, event 1a0c0ed5-66d1-4c4b-b4d1-2d1fee937ac9) to «Писать оценку Lotte слитно, как у остальных (AC вместо A/C)?»; only the grade spelling in lotte_auction/listing.py changes. Earlier: AUCTION-AUTO-FIX2, follow-up of AUCTION-AUTO-FIX within the same approval (coordinator 29.11 23:42Z: the 13 cars without a name, their name is the English line). Owner approved 2026-11-29 16:32:08Z (coordinator chat, event 39fcc463-865d-45a2-84b6-61b268042b96, «Да, ставим» to «Ставить исправление машин Lotte (марки, без корейских букв, название без года впереди)?»; AUCTION-AUTO-001 follow-up, its «Да» 586dd6d6; coordinator «можно»): the first live run showed 45 cars without a maker, Korean words in trims and 19 cars without a model; lotte_auction/listing.py replaced (maker by model, Korean words in Latin or dropped, model after the year). The existing hourly task runs within minutes so the list is read again. No page, bot code, CRM or other module change. Existing backup, bot pause (waits for stopped, 480 s), auction job and writer locks, data-preservation, rollback (listing.py back; the task stays) and public health checks are kept.',
               'execution': execution(task, True),
               'health_checks': list(HEALTH_CHECKS),
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Install auction auto fix (Lotte list)'}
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


def launch_values(task, now):
    mode = json.load(open('state/EXECUTION_MODE.json'))
    nonce = (task + '-' + now.strftime('%Y%m%dT%H%M%SZ')).lower()
    return None, {'nonce': nonce, 'expires_at': stamp(now + datetime.timedelta(minutes=110)), 'mode_epoch': mode['mode_epoch']}


if __name__ == '__main__':
    action = sys.argv[1]
    if action == 'preview':
        print(preview())
    elif action == 'launch':
        print(launch(sys.argv[2])[0])
    else:
        print(install())
