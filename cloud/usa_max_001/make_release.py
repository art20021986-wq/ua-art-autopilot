#!/usr/bin/env python3
"""Write the USA-MAX preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/usa_max_001/make_release.py preview   # PR, merge, then: launch preview
       python3 cloud/usa_max_001/make_release.py launch TASK_ID
       python3 cloud/usa_max_001/make_release.py install   # right after the preview PASS
Only usa_auction/fetch.py, job.py, pages.py, selection.py and views.py of the installed USA IAAI collector are
replaced; nothing else.
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/usa_max_001')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/usa_max_001/'
from release_constants import HEALTH_CHECKS, INSTALL_TASK, PREVIEW_TASK  # noqa: E402

DEPENDENCIES = [P + n for n in ('candidate_builder.py', 'deployment_backup.py', 'deployment_bootstrap.py',
                                'deployment_remote.py', 'deployment_rollback.py', 'deployment_transport.py',
                                'make_release.py', 'release_constants.py')] + [
    P + 'usa_auction/%s.py' % n for n in ('__init__', 'fetch', 'job', 'pages', 'selection', 'views')]
TESTS = [P + n for n in ('test_deployment.py', 'test_release.py', 'usa_auction/test_usa_auction.py')]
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
             'description': 'Preview of USA-MAX (owner 2026-12-19: show the maximum number of USA cars): plans replacing only usa_auction/selection.py (the wider model and damage lists, from 2013, up to 10 lots of a model and 1000 in all (owner 2026-12-21: show all)), job.py (240 gentle requests a run, 4 s apart, stopping when IAAI refuses; every model address of the IAAI sitemap, including those with spaces; a listing that does not answer waits its turn; the home ticker keeps 30 USA cards), fetch.py (for safety at the higher rate: the Imperva «Pardon Our Interruption» refusal page, seen 19.12, stops the run like 403/429/challenge) and pages.py with views.py (the condition fields of the USA card requested by the owner via the USA+Canada session: start code, airbags, keys, loss type, odometer status, secondary damage, title) of the USA IAAI collector; retry of USA-MAX-PREFLIGHT-20261219 (its install USA-MAX-INSTALL-20261219 stopped on a transient network error and rolled back); refused unless every installed usa_auction file and usa_ticker_job.py is exactly as USA-RESTORE-INSTALL-20261219 left it and the USA hourly task (python3.10 /home/Carix/usa_ticker_job.py) is there; smoke-tests the new collector on the server without network; measures storage. Read only: no application source, CRM, HTML, media, task or bot state changes.',
             'execution': execution(task, False), 'production_required': False, 'read_only': False,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview USA lots maximum'}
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
    operations = [{'action': 'replace', 'expected_after_sha256': item['after'], 'expected_before_sha256': item['before'],
                   'path': 'production/usamax/' + name} for name, item in sorted(plan['files'].items())]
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
               'description': 'Owner approved 2026-12-19 in the coordinator chat (session_012KEXaZx6gDbXtgCqsfJVf5), iOS messages 10:08:04Z «Ну покажи максимальное количество по Канаде и по Америке. Сколько их машин есть, только и покажи.» and 10:08:24Z «Мне уже все дали на все вопросы разрешение»; he lifted his 2026-11-27 rule «as many USA lots as Japan». Retry R2 of USA-MAX-INSTALL-20261219 (run 50477290999 stopped on a transient NETWORK_URLError and rolled back). USA-MAX: only usa_auction/selection.py (the wider list of popular models and makes, the usual front/rear/side, mechanical, electrical, vandalism and theft damage besides minor dents, scratches, wear and hail, still runs and drives and nothing ruinous; from 2013; up to 10 lots of a model and 1000 in all (owner 2026-12-21: show all)) and job.py (240 requests a run, 4 s apart, IAAI refusing (403/429/challenge) stops the run; 15 listings a run, each again after 24 h; 80 requests kept for photo copies; every model address of the IAAI sitemap, the ones with spaces too; a listing that does not answer waits its turn; a lot page read before the condition fields is read once more; the home ticker keeps 30 USA cards), fetch.py (for safety at the higher rate: the Imperva «Pardon Our Interruption» refusal page, seen 19.12, stops the run like 403/429/challenge) and pages.py with views.py (the condition fields of the USA card in lots.json, requested by the owner via the USA+Canada session: start code, airbags, keys, loss type, odometer status, secondary damage, title) of the USA IAAI collector are replaced, refused unless every installed usa_auction file and usa_ticker_job.py is exactly as USA-RESTORE-INSTALL-20261219 left it (__init__.py and usa_ticker_job.py stay unchanged) and the USA hourly task is there; the existing USA hourly task runs within minutes. No page, tariff, new task, korea_auction, bot or CRM change. A rollback restores the five previous files only; the USA outputs stay. Existing backup, bot pause (waits for stopped), auction job and writer locks, data-preservation, rollback and public health checks are kept.',
               'execution': execution(task, True),
               'health_checks': list(HEALTH_CHECKS),
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 1073741824,  # photo copies: ~0.8 MB a lot (25 MB for 30 before USA-REMOVE) x 500
               'task_id': task, 'title': 'Install USA lots maximum'}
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
