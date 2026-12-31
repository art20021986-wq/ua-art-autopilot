"""Recovery rehearsal against temporary files and a temporary CRM database."""
from contextlib import nullcontext
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from unittest.mock import patch
from types import SimpleNamespace

import deployment_controller as controller
import deployment_remote as remote
from deployment_transport import canonical, sha
from deployment_transport import API, BOT_ID, BOT_COMMAND, TransportError


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.saved = self.root/'backup'
        self.saved.mkdir()
        self.root_patch = patch.object(remote, 'ROOT', self.root)
        self.root_patch.start()
        self.addCleanup(self.root_patch.stop)
        with sqlite3.connect(self.root/'crm.db') as connection:
            connection.execute('CREATE TABLE cars(id INTEGER PRIMARY KEY, status TEXT, vin TEXT, price INTEGER)')
            connection.execute("INSERT INTO cars VALUES(1,'archive','VIN-PRESERVED',12345)")
        (self.root/'protected.html').write_bytes(b'original photos and VIN')
        self.plan = {'files': {}, 'protected': {'protected.html': sha(b'original photos and VIN')},
                     'crm_sha256': remote.row_digest(remote.crm_rows()), 'counts': {'all': 0}}
        for name, before, after in [('new_module.py', None, b'policy'),
                                    ('db.py', b'original', b'candidate')]:
            self.plan['files'][name] = {'before': sha(before) if before else None,
                                       'after': sha(after), 'mode': 0o644}
            if before:
                remote.atomic(self.root/name, before)
                remote.atomic(self.saved/'before'/name, before)
            remote.atomic(self.saved/'after'/name, after)
        self.plan_sha = sha(canonical(self.plan))
        self.manifest = {'plan': self.plan, 'plan_sha256': self.plan_sha, 'run_id':'123'}
        self.events = []
        outer = self
        class FakeAPI:
            enabled = True
            def __init__(self, token):
                pass
            def bot(self):
                return {'enabled': self.enabled, 'state': 'running' if self.enabled else 'stopped'}
            def set_bot(self, enabled):
                self.enabled = enabled
                outer.events.append(enabled)
                return self.bot()
        self.api = FakeAPI

    def lifecycle(self, mode):
        with patch.object(remote, 'API', self.api), \
             patch.object(remote, 'load_backup', return_value=(self.saved, self.manifest)), \
             patch.object(remote, 'writer_exclusion', side_effect=nullcontext), \
             patch.object(remote, 'no_bot_processes'):
            return remote.lifecycle(mode, '123', self.plan_sha, 'a'*64)


    def test_install_and_real_file_rollback(self):
        result = self.lifecycle('install')
        self.assertTrue(result['installed'])
        remote.verify_files(self.plan, True)
        result = self.lifecycle('rollback')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_unchanged'])
        remote.verify_files(self.plan, False)
        self.assertEqual(self.events, [])  # the worker never touches the bot; the controller owns pause/resume

    def test_removed_file_goes_and_comes_back(self):
        remote.atomic(self.root/'old_desk.py', b'old desk')
        remote.atomic(self.saved/'before'/'old_desk.py', b'old desk')
        self.plan['files']['old_desk.py'] = {'before': sha(b'old desk'), 'after': None, 'mode': 0o644}
        self.plan_sha = sha(canonical(self.plan))
        self.manifest.update(plan=self.plan, plan_sha256=self.plan_sha)
        self.assertTrue(self.lifecycle('install')['installed'])
        self.assertFalse((self.root/'old_desk.py').exists())
        self.assertTrue(self.lifecycle('rollback')['restored'])
        self.assertEqual((self.root/'old_desk.py').read_bytes(), b'old desk')

    def test_interrupted_install_restores_and_resumes(self):
        remote.atomic(self.root/'new_module.py', b'policy')
        remote.atomic(self.saved/'journal-install.json', canonical({
            'stage': 'APPLYING', 'mode': 'install', 'backup_sha256': 'a'*64}))
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertTrue(result['restored'])
        self.assertNotIn('crm_resume', result)  # resume is the controller's responsibility now
        remote.verify_files(self.plan, False)

    def test_finished_install_retry_only_resumes(self):
        self.lifecycle('install')
        self.events.clear()
        result = self.lifecycle('install')
        self.assertTrue(result['installed'])
        self.assertEqual(self.events, [])  # retry on a FINISHED journal re-applies nothing and never touches the bot
        remote.verify_files(self.plan, True)

    def test_drift_before_install_resumes_without_changes(self):
        (self.root/'db.py').write_bytes(b'other editor')
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual((self.root/'db.py').read_bytes(), b'other editor')
        self.assertFalse((self.root/'new_module.py').exists())
        self.assertNotIn('crm_resume', result)  # resume is the controller's responsibility now

    def test_rollback_refuses_concurrent_file_edit(self):
        self.lifecycle('install')
        (self.root/'db.py').write_bytes(b'other editor')
        with self.assertRaisesRegex(remote.DeploymentError, 'ROLLBACK_CONCURRENT_CHANGE'):
            remote.restore(self.saved, self.plan)
        self.assertEqual((self.root/'new_module.py').read_bytes(), b'policy')

    def test_rollback_preserves_concurrent_crm_edit(self):
        self.lifecycle('install')
        with sqlite3.connect(self.root/'crm.db') as connection:
            connection.execute('UPDATE cars SET price=99999 WHERE id=1')
        result=self.lifecycle('rollback')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_unchanged'])
        self.assertEqual(remote.crm_rows()[0]['price'], 99999)
        self.assertEqual((self.root/'db.py').read_bytes(), b'original')

    def test_rollback_preserves_protected_files(self):
        self.lifecycle('install')
        (self.root/'protected.html').write_bytes(b'legitimate new photo')
        with self.assertRaisesRegex(remote.DeploymentError, 'PROTECTED_CHANGED'):
            remote.restore(self.saved, self.plan)
        self.assertEqual((self.root/'protected.html').read_bytes(), b'legitimate new photo')

    def test_sync_state_counts_ua115_failures(self):
        (self.root/'.crm_public_sync_state.json').write_text(json.dumps({'last_success': {'code': 'UA-0012'}, 'retry': {
            '10': {'count': 3, 'error': 'BASE_PUBLISH_FAILED:UA-0004 (UA115_UNAPPROVED_EXTERNAL_HOST:UA-0004:www.googletagmanager.com)'},
            '11': {'count': 1, 'error': 'other'}}}))
        self.assertEqual(remote.sync_state(), {'retry_cards': 2, 'ua115_retries': 1, 'last_success': {'code': 'UA-0012'}})

    def test_planned_page_is_not_collateral(self):
        (self.root/'video').mkdir()
        (self.root/'video/index.html').write_bytes(b'home')
        (self.root/'video/katalog.html').write_bytes(b'catalog')
        base = remote.collateral_baseline({'files': {'video/index.html': {}}})
        self.assertEqual(base['pages_present'], ['video/katalog.html'])
        self.assertTrue(base['crm']['present'] and base['crm']['ok'])

    def test_collateral_tolerates_live_regeneration_catches_loss(self):
        # Other pages being byte-rewritten (counters/freshness) and crm.db growing (a lead) are tolerated;
        # a page vanishing or the DB being corrupted is caught.
        (self.root/'video').mkdir()
        (self.root/'video/index.html').write_bytes(b'home')
        (self.root/'video/katalog.html').write_bytes(b'catalog')
        plan = {'files': {'video/index.html': {}}}
        before = remote.collateral_baseline(plan)
        (self.root/'video/katalog.html').write_bytes(b'catalog regenerated by ua_site_counters, different bytes')
        with sqlite3.connect(self.root/'crm.db') as c:
            c.execute("INSERT INTO cars VALUES(2,'active','VIN-NEW-LEAD',22222)")
        self.assertTrue(remote.collateral_intact(plan, before))
        (self.root/'video/katalog.html').unlink()
        self.assertFalse(remote.collateral_intact(plan, before))

    def test_atomic_write_rejects_symlink_on_read(self):
        (self.root/'alias.py').symlink_to(self.root/'db.py')
        with self.assertRaises(remote.DeploymentError):
            remote.read(self.root/'alias.py')

    def test_mid_install_write_failure_restores_every_file_and_resumes(self):
        original=remote.atomic
        failed=[]
        def interrupted(path,value,mode=0o600):
            if path==self.root/'db.py' and value==b'candidate' and not failed:
                failed.append(True)
                raise OSError('injected disk error')
            return original(path,value,mode)
        with patch.object(remote,'atomic',side_effect=interrupted):
            result=self.lifecycle('install')
        self.assertEqual(result['status'],'FAIL')
        self.assertNotIn('crm_resume', result)  # resume is the controller's responsibility now
        remote.verify_files(self.plan,False)
        self.assertEqual(remote.crm_rows()[0]['price'],12345)

    def test_pending_publication_requests_survive_install_and_rollback(self):
        ledger=self.root/'.crm_publish_requests/requests.sqlite3'
        ledger.parent.mkdir()
        ledger.write_bytes(b'pending publication must survive')
        self.lifecycle('install');self.lifecycle('rollback')
        self.assertEqual(ledger.read_bytes(),b'pending publication must survive')

    def test_wrong_backup_run_is_rejected_before_pause(self):
        self.manifest['run_id']='456'
        with self.assertRaisesRegex(remote.DeploymentError,'INSTALL_PLAN_IDENTITY'):
            self.lifecycle('install')
        self.assertEqual(self.events,[])

    def test_backup_integrity_catches_corruption(self):
        old_here=remote.HERE
        try:
            remote.HERE=self.root
            remote.atomic(self.saved/'crm.db',(self.root/'crm.db').read_bytes())
            self.manifest['database_backup_sha256']=sha((self.saved/'crm.db').read_bytes())
            digest=sha(canonical(self.manifest))
            remote.atomic(self.saved/'manifest.json',canonical(self.manifest))
            (self.root/'backups').mkdir()
            target=self.root/'backups'/digest
            self.saved.rename(target)
            remote.load_backup(digest)
            (target/'crm.db').write_bytes(b'corrupt')
            with self.assertRaisesRegex(remote.DeploymentError,'DATABASE_BACKUP_CHANGED'):
                remote.load_backup(digest)
        finally:
            remote.HERE=old_here


class StorageProbeTests(unittest.TestCase):
    def du(self, stdout, returncode=0):
        return SimpleNamespace(stdout=stdout, stderr='du: denied', returncode=returncode)

    def test_quota_measurement_keeps_shared_figure(self):
        shared = SimpleNamespace(total=6*10**12, used=5*10**12, free=10**12)
        with patch.object(remote.subprocess, 'run', return_value=self.du('8000000000\t/home/Carix\n200000000\t/tmp\n')), \
             patch.object(remote.shutil, 'disk_usage', return_value=shared):
            probe = remote.storage_probe()
        self.assertEqual((probe['total_bytes'], probe['used_bytes'], probe['free_bytes']),
                         (35*10**9, 8200000000, 26800000000))
        self.assertTrue(probe['account_quota_measured'])
        self.assertEqual(probe['shared_filesystem']['used_bytes'], 5*10**12)

    def test_incomplete_measurement_fails_closed(self):
        for result in (self.du('8000000000\t/home/Carix\n', 0), self.du('1\t/home/Carix\n2\t/tmp\n', 1)):
            with patch.object(remote.subprocess, 'run', return_value=result):
                with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_USAGE'):
                    remote.storage_probe()

    def test_over_quota_fails_closed(self):
        with patch.object(remote.subprocess, 'run', return_value=self.du('36000000000\t/home/Carix\n0\t/tmp\n')):
            with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_OVER_QUOTA'):
                remote.storage_probe()


class TransportTests(unittest.TestCase):
    def test_resume_does_not_reset_an_already_starting_bot(self):
        api = API('test-token')
        with patch.object(api, 'bot', side_effect=[
            {'enabled': True, 'state': 'Starting'},
            {'enabled': True, 'state': 'Running'},
        ]), patch.object(api, 'json') as mutate:
            self.assertTrue(api.set_bot(True)['enabled'])
            mutate.assert_not_called()

    def test_wrong_bot_identity_is_rejected_before_pause(self):
        api = API('test-token')
        with patch.object(api, 'json', return_value={
            'id': BOT_ID, 'command': BOT_COMMAND+' --other', 'enabled': True,
        }) as call:
            with self.assertRaisesRegex(TransportError, 'BOT_IDENTITY'):
                api.set_bot(False)
            self.assertEqual(call.call_count, 1)
            self.assertEqual(call.call_args.args[0], 'GET')


class PublicVerificationTests(unittest.TestCase):
    body = ('<html><script>fetch("/api/auction/alerts/seen")/*ownerland-v1*/</script><b>← На сайт/*routeui-v1*//*docsui-v1*//*roro-stages-v1*//*stageopen-v1*//*roro-order-v1*//*saybtn-v1*/</b>'
            .encode('utf-8') + b'x'*300 + b'</html>')

    def response(self, request, timeout):
        response = BytesIO(self.body)
        response.url = request.full_url; response.status = 200
        return response

    def test_exact_canonical_pages(self):
        with patch.object(controller.urllib.request, 'urlopen', side_effect=self.response):
            self.assertEqual(controller.public_verify(None, 'a'*64, 'b'*64, {}), {p: 'PASS' for p in controller.EXPECTED})

    def test_slow_answer_is_retried(self):
        answers = [TimeoutError('slow')]
        def slow_once(request, timeout):
            if answers:
                raise answers.pop()
            return self.response(request, timeout)
        with patch.object(controller.urllib.request, 'urlopen', side_effect=slow_once), \
             patch.object(controller.time, 'sleep') as sleep:
            self.assertEqual(controller.public_verify(None, 'a'*64, 'b'*64, {}), {p: 'PASS' for p in controller.EXPECTED})
        sleep.assert_called_once_with(15)

    def test_redirect_is_not_success(self):
        def wrong(*args, **kwargs):
            response = self.response(*args, **kwargs); response.url = 'https://www.uaart.com.ua/'
            return response
        with patch.object(controller.urllib.request, 'urlopen', side_effect=wrong):
            with self.assertRaisesRegex(RuntimeError, 'PUBLIC_CANONICAL_HEALTH'):
                controller.public_verify(None, 'a'*64, 'b'*64, {})


class WebappTests(unittest.TestCase):
    def test_reload_waits_for_the_new_web_code(self):
        answers = iter(['ERROR:down', 'absent', 'present'])
        with patch.object(controller, 'intake_field', side_effect=lambda: next(answers)), \
             patch.object(controller.time, 'sleep'):
            value = controller.reload_and_check(SimpleNamespace(reload_webapp=lambda: None), 'install')
        self.assertEqual(value, {'reload': 'PASS', 'intake_check': 'present'})

    def test_the_page_is_the_sign(self):
        self.assertEqual(controller.ABSENT, {'/video/kabinet.html': 'ua-manager-v13',
                                             '/video/logistika_work.html': 'location.href="/video/kabinet.html"'})
        self.assertEqual(controller.EXPECTED['/video/logistika_work.html'], 'saybtn-v1')
        for body, want in (('function sayBtn(id,k){/*saybtn-v1*/', 'present'), ('<b id="bt">Главная</b>', 'absent')):
            with patch.object(controller, 'fetch', return_value=body):
                self.assertEqual(controller.intake_field(), want)


class BundleNameTests(unittest.TestCase):
    def test_every_bundled_file_passes_the_server_unpacker(self):
        """deployment_bootstrap accepts only [a-z_]+.py|.sql (AUTOSEARCH2 preview 2026-11-17 failed on «cabinet_v1.py»)."""
        import re
        names = [p.name for p in Path(controller.HERE).iterdir() if p.is_file() and p.suffix in ('.py', '.sql')]
        self.assertEqual([n for n in names if not re.fullmatch(r'[a-z_]+\.(?:py|sql)', n)], [])


class BotPauseTests(unittest.TestCase):
    def test_bot_stop_and_start_wait_480_seconds(self):
        """USA-PAGE-INSTALL 2026-11-28 fell on a 120 s stop wait: both directions wait 480 s."""
        import inspect
        import deployment_transport
        source = inspect.getsource(deployment_transport.API.set_bot)
        self.assertIn('time.monotonic()+480', source)
        self.assertNotIn('else 120', source)


def installed_sources():
    """The one installed file this release rebuilds: the live owner cabinet page (sitebtn-v1 «← На сайт» button)."""
    mine = Path(controller.HERE)
    return ({'video/logistika_work.html': (mine/'fixtures'/'logistika_work.html').read_bytes()}, {})


class CandidateTests(unittest.TestCase):
    def test_build_from_installed_versions(self):
        import candidate_builder as builder
        source, dependencies = installed_sources()
        candidate = builder.build(source, dependencies)
        self.assertEqual(sorted(candidate), ['video/logistika_work.html'])
        source['video/logistika_work.html'] += b' '
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            builder.build(source, dependencies)

    def test_dest_points_added(self):
        """rorodest-front-v1: the staff-only route editor «Куда · Украина» pills become four (odesa, terminal_odesa,
        kyiv, terminal_vinnytsia), city() resolves the two new codes for the route line, and the note «⚠ Маршрут меняет
        только управляющий. Клиент маршрут не меняет.» is added at the bottom. The saybtn-v2 date / «Сообщить», saybtn-v1,
        the container route, money, documents, the route editor and the CRM shell stay intact."""
        import candidate_builder as builder
        live = (Path(controller.HERE)/'fixtures'/'logistika_work.html').read_text(encoding='utf-8')
        self.assertIn('roro-order-v1', live)
        self.assertIn('saybtn-v2', live)                                            # base already has the date work
        self.assertNotIn('rorodest-front-v1', live)                                 # not dest-patched yet
        self.assertEqual(live.count('rpills(o.id,"dest",[["odesa","Одесса"],["kyiv","Киев"]])'), 1)
        built = builder.page(live)
        self.assertEqual(built.count('/*rorodest-front-v1*/'), 2)                    # city() + note markers
        # four «Куда · Украина» points, matching the backend store DESTS + web DEST_UK
        self.assertEqual(built.count('["terminal_odesa","Таможенный терминал Одесса"]'), 1)
        self.assertEqual(built.count('["terminal_vinnytsia","Таможенный терминал Винница"]'), 1)
        self.assertEqual(built.count('rpills(o.id,"dest",[["odesa","Одесса"],["kyiv","Киев"]])'), 0)  # old two-pill gone
        # city() resolves the two new codes
        self.assertEqual(built.count('d==="terminal_odesa"?"Таможенный терминал Одесса"'), 1)
        self.assertEqual(built.count('d==="terminal_vinnytsia"?"Таможенный терминал Винница"'), 1)
        self.assertEqual(built.count('function city(d){return d==="kyiv"?"Киев":"Одесса";}'), 0)  # old city gone
        self.assertEqual(built.count('s.dest?city(s.dest):'), 1)                     # city() still used in the route line
        # the governance note
        self.assertEqual(built.count('⚠ Маршрут меняет только управляющий. Клиент маршрут не меняет.'), 1)
        # saybtn-v2 date work + saybtn-v1 button preserved
        self.assertEqual(built.count('/*saybtn-v2*/'), 2)
        self.assertEqual(built.count('function dateIn(id,k,val){'), 1)
        self.assertEqual(built.count('at:_sdv'), 1)
        self.assertEqual(built.count('/*saybtn-v1*/'), 2)
        self.assertEqual(built.count('function sayBtn(id,k){'), 1)
        self.assertEqual(built.count('order_stage_notify'), 1)
        self.assertEqual(built.count('function routeEditor(o){'), 1)
        self.assertEqual(built.count('data-route-save="'), 1)                        # route save button intact
        self.assertEqual(built.count('/*roro-order-v1*/'), 4)
        self.assertEqual(built.count('for(var k=1;k<=9;k++)'), 1)                    # container 9-stage path intact
        for keep in ('stageopen-v1', 'roroundo-v1', 'roro-stages-v1', 'stageupdf-v1', 'stagedatef-v1', 'stageadd-v1',
                     'declby-v1', 'photoui-v1', 'deliv2-v1', 'routetype-v1', 'ordcard-v1', 'moneyui-v1',
                     'function payCard(o)', 'docsui-v1', 'function docList(o)', 'routeui-v1', 'function routeEditor(o)',
                     'clients-live-v1', '/api/logistics', 'sitebtn-v1', 'saybtn-v1', 'saybtn-v2',
                     'function stageBlock(', 'function addBtn(', 'function osdrow(id,k,val,ed){'):
            self.assertIn(keep, built)

    def test_built_script_parses_as_javascript(self):
        """Guard against the incident: the built page's inline <script> must parse (node --check)."""
        import candidate_builder as builder, re, subprocess, tempfile, os, shutil
        if not shutil.which('node'):
            self.skipTest('node not available')
        built = builder.page((Path(controller.HERE)/'fixtures'/'logistika_work.html').read_text(encoding='utf-8'))
        code = "\n;\n".join(s for s in re.findall(r'<script\b[^>]*>(.*?)</script>', built, re.S | re.I) if s.strip())
        tf = tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8')
        tf.write(code); tf.close()
        try:
            r = subprocess.run(['node', '--check', tf.name], capture_output=True, text=True)
        finally:
            os.unlink(tf.name)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_patch_refuses_an_already_patched_page(self):
        import candidate_builder as builder
        live = (Path(controller.HERE)/'fixtures'/'logistika_work.html').read_text(encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'ALREADY_PATCHED'):
            builder.page(builder.page(live))


class SmokeTests(unittest.TestCase):
    """The page-only smoke against the built candidate (no server import, no network)."""
    def built_dir(self, page):
        folder = tempfile.mkdtemp()
        self.addCleanup(lambda: __import__('shutil').rmtree(folder, ignore_errors=True))
        (Path(folder)/'after'/'video').mkdir(parents=True)
        (Path(folder)/'after'/'video'/'logistika_work.html').write_text(page, encoding='utf-8')
        return Path(folder)

    def test_built_page_passes(self):
        import candidate_builder as builder
        page = builder.page((Path(controller.HERE)/'fixtures'/'logistika_work.html').read_text(encoding='utf-8'))
        value = remote.smoke(self.built_dir(page))
        self.assertTrue(value['no_bounce'])
        self.assertTrue(value['no_owner_header'])
        self.assertTrue(all(value[k] == 1 for k in remote.MARKS))

    def test_live_page_without_the_change_is_named_as_failing(self):
        live = (Path(controller.HERE)/'fixtures'/'logistika_work.html').read_text(encoding='utf-8')
        with self.assertRaisesRegex(remote.DeploymentError, r'^SMOKE_RESULT:.*(dest_terminal_odesa|city_terminal_odesa|note_manager_only|old_2pills_gone)'):
            remote.smoke(self.built_dir(live))


class AccountUsageTests(unittest.TestCase):
    def run_du(self, code, out, err):
        with patch.object(remote.subprocess, 'run', return_value=SimpleNamespace(returncode=code, stdout=out, stderr=err)):
            return remote.account_used_bytes()

    def test_vanished_file_is_tolerated(self):
        err = "du: cannot access '/home/Carix/x.db-journal': No such file or directory\n"
        self.assertEqual(self.run_du(1, '100\t/home/Carix\n20\t/tmp\n', err), 120)

    def test_other_errors_refuse(self):
        with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_USAGE'):
            self.run_du(1, '100\t/home/Carix\n20\t/tmp\n', "du: cannot read directory '/x': Permission denied\n")
        with self.assertRaisesRegex(remote.DeploymentError, 'ACCOUNT_USAGE'):
            self.run_du(1, '100\t/home/Carix\n', "du: cannot access 'y': No such file or directory\n")


class TransportSlotTests(unittest.TestCase):
    def test_spawn_selects_slot_by_kind(self):
        api = API('dummy-token')
        seen = {}

        def fake_json(method, endpoint, fields=None, allowed=(200,)):
            seen['endpoint'] = endpoint
            return {'id': 77}

        api.json = fake_json
        self.assertEqual(api.spawn('cmd', 'desc', always_on=True), ('always_on', 77))
        self.assertEqual(seen['endpoint'], 'always_on/')
        self.assertEqual(api.spawn('cmd', 'desc', always_on=False), ('schedule', 77))
        self.assertEqual(seen['endpoint'], 'schedule/')

    def test_find_orphans_matches_run_and_never_bot(self):
        from deployment_transport import INBOX
        api = API('dummy-token')
        boot = INBOX + '/rorosay_bootstrap.py'

        def worker(tid, run, mode='install'):
            return {'id': tid, 'command': 'python3.10 ' + boot + ' --bundle ' + 'a' * 64
                    + ' --run ' + run + ' --mode ' + mode + ' --plan  --backup '}

        always = [worker(BOT_ID, '5'), worker(900, '5'), worker(901, '7'),
                  {'id': 902, 'command': 'python3.10 /home/Carix/start_safe.py'}]
        sched = [worker(910, '5', 'rollback')]

        def fake_json(method, endpoint, fields=None, allowed=(200,)):
            return always if 'always_on' in endpoint else sched

        api.json = fake_json
        found = api.find_orphans('5')
        self.assertIn(('always_on', 900), found)
        self.assertIn(('schedule', 910), found)
        self.assertTrue(all(tid != BOT_ID for _, tid in found))
        self.assertTrue(all(tid not in (901, 902) for _, tid in found))

    def test_run_fast_despawns_orphan_before_spawn(self):
        api = API('dummy-token')
        events = []
        calls = {'n': 0}
        receipt = {'run_id': '5', 'mode': 'install', 'safe_to_stop': True, 'status': 'PASS'}

        def fake_file(path, missing=False):
            calls['n'] += 1
            return None if calls['n'] == 1 else json.dumps(receipt).encode()

        api.find_orphans = lambda run_id: [('always_on', 900), ('schedule', 910)]
        api.spawn = lambda command, description, always_on=False: events.append(('spawn', always_on)) or ('always_on', 42)
        api.despawn = lambda kind, trigger_id: events.append(('despawn', kind, trigger_id))
        api.file = fake_file
        out = api.run('install', '5', 'a' * 64, 'b' * 64, 'c' * 64, fast=True)
        self.assertEqual(out['status'], 'PASS')
        self.assertEqual(events[0], ('despawn', 'always_on', 900))
        self.assertEqual(events[1], ('despawn', 'schedule', 910))
        self.assertIn(('spawn', True), events)
        self.assertGreater(events.index(('spawn', True)), events.index(('despawn', 'schedule', 910)))

    def test_controller_resume_only_when_known_good(self):
        resumed = {'n': 0}

        class FakeAPI:
            def set_bot(self, enabled):
                resumed['n'] += 1
                return {'id': BOT_ID, 'enabled': enabled, 'state': 'running'}

        api = FakeAPI()
        self.assertIsNotNone(controller.resume_if_known_good(api, {'installed': True}))
        self.assertIsNotNone(controller.resume_if_known_good(api, {'restored': True}))
        self.assertIsNone(controller.resume_if_known_good(api, None))
        self.assertIsNone(controller.resume_if_known_good(api, {'restored': True, 'rollback_error': 'x'}))
        self.assertEqual(resumed['n'], 2)


class TransportRetryTests(unittest.TestCase):
    """spawn() must survive a transient PA 5xx/timeout on the create POST (the roronotify R2/R3 failure), retrying
    idempotently: adopt an already-created task instead of double-creating into the single always-on slot."""
    def _no_sleep(self):
        import deployment_transport as T
        orig = T.time.sleep
        T.time.sleep = lambda *a, **k: None
        self.addCleanup(lambda: setattr(T.time, 'sleep', orig))

    def test_transient_classifier(self):
        self.assertTrue(API._transient(TransportError('HTTP_500:x')))
        self.assertTrue(API._transient(TransportError('HTTP_503:x')))
        self.assertTrue(API._transient(TransportError('NETWORK_ReadTimeout')))
        self.assertFalse(API._transient(TransportError('HTTP_400:bad')))
        self.assertFalse(API._transient(TransportError('TRIGGER_IDENTITY')))

    def test_spawn_retries_transient_then_creates(self):
        self._no_sleep()
        api = API('dummy-token')
        calls = {'post': 0}

        def fake_json(method, endpoint, fields=None, allowed=(200,)):
            if method == 'POST':
                calls['post'] += 1
                if calls['post'] == 1:
                    raise TransportError('HTTP_503:busy')
                return {'id': 88}
            return []  # adopt check: nothing created yet

        api.json = fake_json
        self.assertEqual(api.spawn('cmd --run 5 --mode install', 'd', always_on=True), ('always_on', 88))
        self.assertEqual(calls['post'], 2)

    def test_spawn_adopts_task_created_despite_lost_response(self):
        self._no_sleep()
        api = API('dummy-token')
        cmd = 'cmd --run 5 --mode install'
        calls = {'post': 0}

        def fake_json(method, endpoint, fields=None, allowed=(200,)):
            if method == 'POST':
                calls['post'] += 1
                raise TransportError('HTTP_500:ReadTimeout')
            return [{'id': BOT_ID, 'command': BOT_COMMAND}, {'id': 555, 'command': cmd}]

        api.json = fake_json
        self.assertEqual(api.spawn(cmd, 'd', always_on=True), ('always_on', 555))
        self.assertEqual(calls['post'], 1)  # adopted after the lost POST, never double-created

    def test_spawn_does_not_retry_non_transient(self):
        self._no_sleep()
        api = API('dummy-token')
        calls = {'post': 0}

        def fake_json(method, endpoint, fields=None, allowed=(200,)):
            if method == 'POST':
                calls['post'] += 1
                raise TransportError('HTTP_400:bad')
            return []

        api.json = fake_json
        with self.assertRaises(TransportError):
            api.spawn('cmd --run 5 --mode install', 'd', always_on=True)
        self.assertEqual(calls['post'], 1)


if __name__ == '__main__':
    unittest.main()
