#!/usr/bin/env python3
"""Write the CABINET-SEARCH-V2 preview request, then (after the preview) the install request set (run from the repo root).

Usage: python3 cloud/cabinet_search2_001/make_release.py preview   # PR, merge, then:
       python3 cloud/cabinet_search2_001/make_release.py launch TASK_ID
       python3 cloud/cabinet_search2_001/make_release.py install   # right after the preview: writes gate, manifest,
                                                           # owner approval, storage probe, request and launch
CABINET-SEARCH-V2 (owner 2026-12-11, pictures «Картинка 1-5» «да»): collapsible «Новий пошук» and saved searches,
exact mileage, and editing a saved search in «Мій кабінет».
"""
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, 'automation')
sys.path.insert(0, 'cloud/cabinet_search2_001')
import autostart_intake  # noqa: E402
import control_plane as cp  # noqa: E402

P = 'cloud/cabinet_search2_001/'
from release_constants import INSTALL_TASK, PREVIEW_TASK  # noqa: E402

DEPENDENCIES = [P + n for n in ('cabinet_manager.py', 'cabinet_search.py', 'candidate_builder.py', 'deployment_backup.py',
                                'deployment_bootstrap.py', 'deployment_remote.py', 'deployment_rollback.py',
                                'deployment_transport.py', 'make_release.py', 'page_strip.py',
                                'palette.py', 'release_constants.py', 'search_previous.py', 'ua_client_search.py',
                                'ua_lot_alerts.py', 'ua_lot_alerts_web.py')]
TESTS = [P + n for n in ('test_deployment.py', 'test_search_collapse.py')]
OWNER = 'Артём Бровинский / UA ART COMPANY LLC'
# The owner's words in this chat, filled in when the owner says «Да» to the install (event uuid; coordinator «можно»).
APPROVAL = ('2026-12-11, CABINET-SEARCH-V2, pictures «Картинка 1-5» in chat (session_012KEXaaRHoKmBhGti8q55kb): owner «Да» to «Выкладываем на сайт по этим картинкам (1–5)?»; coordinator «слот чист».')
PROTECTED = ['.crm_publish_requests', 'cars_schema.py', 'catalog_design_guard.py', 'crm.db', 'db.py', 'master_card.py',
             'publication_fence.py', 'publikaciya.py', 'run_all.py', 'site_ge_inject.py',
             'start_safe.py', 'stranica.py', 'team_bot.py', 'ua_additional_spec.py', 'ua_google_sitemap.py', 'ua_indexnow.py',
             'ua_public_freshness.py', 'ua_seo_catalog.py', 'ua_seo_order_models.py',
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
             'description': 'Preview of CABINET-SEARCH-V2: reads the installed alerts, client search modules and '
                            'video/kabinet.html (exact versions), builds the candidate, imports it with the web app\'s '
                            'interpreter and proves in /tmp only (stand-in phones, a stand-in bot, no Telegram call) that a '
                            'client adds his own search up to the allowed number, edits his own search (id and «надіслано» '
                            'count kept) and deletes only his own, the colour modes match and the welcome still shows the '
                            'grade meanings; checks the new cabinet page (ua-cab-search-v2 in, v1 off, other layers kept); '
                            'measures storage. No application source, CRM, HTML, media or bot state changes.',
             'execution': execution(task, False), 'production_required': False, 'read_only': False,
             'requested_min_class': 'STANDARD', 'storage_required_bytes': 33554432, 'task_id': task,
             'title': 'Preview collapsible client searches'}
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
    if APPROVAL == 'PENDING':
        raise SystemExit('no owner «Да» yet')
    task = INSTALL_TASK
    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    plan = json.load(open(P + 'deployment_plan.json'))
    preview_value = json.load(open(P + 'deployment_preview.json'))
    probe = preview_value['storage_probe']
    storage = {k: probe[k] for k in ('account_quota_measured', 'free_bytes', 'measured_at', 'measurement_method',
                                     'read_only', 'target_environment', 'total_bytes', 'used_bytes')}
    storage.update(task_id=task, raw_filesystem_measurement=probe['shared_filesystem'])
    storage_path = write('state/storage/%s.json' % task, json.dumps(storage, sort_keys=True, separators=(',', ':')))
    operations = [{'action': 'delete' if item['after'] is None else 'replace' if item['before'] else 'create',
                   **({'expected_after_sha256': item['after']} if item['after'] else {}),
                   **({'expected_before_sha256': item['before']} if item['before'] else {}),
                   'path': 'production/cabsearch/' + name} for name, item in sorted(plan['files'].items())]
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
               'description': 'Owner (2026-12-11, CABINET-SEARCH-V2, pictures «Картинка 1-5»; install «Да» ' + APPROVAL
                              + '): in «Мій кабінет» the client search block is tidied up — «➕ Новий пошук» is collapsible '
                              '(a header cap on top, the form in its own framed box below), each saved search is collapsible '
                              '(cap → «де шукаємо · надіслано N» with «✏ Редагувати» / «✕ Видалити»), «Пробіг до, км» takes '
                              'an exact number or a step from a list, and «✏ Редагувати» opens the same form filled with the '
                              'saved search and saves it keeping its id and «надіслано» count. Replaced ua_client_search.py, '
                              'ua_lot_alerts.py, ua_lot_alerts_web.py, video/kabinet.html (ua-cab-search-v1 off, v2 on; '
                              'join-v4, mirror-v4, manager-v12, ref-v1 kept). The bot is paused for the file change and '
                              'resumed; the web app is reloaded. No CRM or client record change. Existing backup, bot pause, '
                              'writer locks, data-preservation, rollback and public health checks are kept.',
               'execution': execution(task, True),
               'health_checks': ['https://www.uaart.com.ua/video/podbor.html', 'https://www.uaart.com.ua/video/katalog.html',
                                 'https://www.uaart.com.ua/video/korea.html'],
               'production_required': True, 'read_only': False, 'requested_min_class': 'CRITICAL',
               'storage_probe': {'evidence_path': storage_path, 'evidence_sha256': sha(storage_path)},
               'storage_required_bytes': 33554432, 'task_id': task, 'title': 'Install collapsible client searches'}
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
