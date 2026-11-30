"""Recovery rehearsal against temporary files and a temporary CRM database."""
from contextlib import nullcontext
from io import BytesIO
from pathlib import Path
import sqlite3
import re
import tempfile
import unittest
import urllib.error
import urllib.parse
from unittest.mock import patch
from types import SimpleNamespace

import importlib.util
import shutil
import sys

# The installed header chain (on the server: /home/Carix) for the candidate: ua_brand_home (SITE-MENU-001), ua_logo_c
# (LOGO-001), ua_header_nav (LOGO-CARD-001), from their packages, in a temporary "server" folder.
_CLOUD = Path(__file__).resolve().parents[1]
_SERVER = Path(tempfile.mkdtemp())
for _source in ('site_menu_001/ua_brand_home.py', 'logo_site_001/ua_logo_c.py', 'logo_card_001/ua_header_nav.py'):
    shutil.copy(_CLOUD/_source, _SERVER)
_VIDEO = _SERVER/'video'
for _page in ('index.html', 'katalog.html', 'podbor.html', 'info.html', 'kabinet.html', 'korea.html', 'japan.html',
              'usa.html', 'ru/korea.html'):
    (_VIDEO/_page).parent.mkdir(parents=True, exist_ok=True)
    (_VIDEO/_page).write_text('x')
import os  # noqa: E402
os.environ['UA_SITE_MENU_VIDEO'] = str(_VIDEO)
import candidate_builder  # noqa: E402
candidate_builder.SERVER = _SERVER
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
             patch.object(remote, 'no_bot_processes'), \
             patch.object(remote, 'seo_refresh', side_effect=self.refresh):
            return remote.lifecycle(mode, '123', self.plan_sha, 'a'*64)

    def refresh(self):
        self.events.append('refresh')
        return {'status': 'PASS'}

    def test_install_and_real_file_rollback(self):
        result = self.lifecycle('install')
        self.assertTrue(result['installed'])
        self.assertEqual(result['seo_refresh'], {'status': 'PASS'})
        remote.verify_files(self.plan, True)
        result = self.lifecycle('rollback')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_unchanged'])
        remote.verify_files(self.plan, False)
        self.assertEqual(self.events, [False, 'refresh', True, False, True])

    def test_interrupted_install_restores_and_resumes(self):
        remote.atomic(self.root/'new_module.py', b'policy')
        remote.atomic(self.saved/'journal-install.json', canonical({
            'stage': 'APPLYING', 'mode': 'install', 'backup_sha256': 'a'*64}))
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertTrue(result['restored'])
        self.assertTrue(result['crm_resume']['enabled'])
        remote.verify_files(self.plan, False)

    def test_finished_install_retry_only_resumes(self):
        self.lifecycle('install')
        self.events.clear()
        result = self.lifecycle('install')
        self.assertTrue(result['installed'])
        self.assertEqual(self.events, [True])
        remote.verify_files(self.plan, True)

    def test_drift_before_install_resumes_without_changes(self):
        (self.root/'db.py').write_bytes(b'other editor')
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertEqual((self.root/'db.py').read_bytes(), b'other editor')
        self.assertFalse((self.root/'new_module.py').exists())
        self.assertTrue(result['crm_resume']['enabled'])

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

    def test_refresh_failure_restores_files_and_resumes(self):
        def broken():
            raise remote.DeploymentError('SEO_REFRESH')
        self.refresh = broken
        result = self.lifecycle('install')
        self.assertEqual(result['status'], 'FAIL')
        self.assertIn('SEO_REFRESH', result['error'])
        self.assertTrue(result['crm_resume']['enabled'])
        remote.verify_files(self.plan, False)

    def test_planned_page_is_not_protected_data(self):
        (self.root/'video').mkdir()
        (self.root/'video/index.html').write_bytes(b'home')
        (self.root/'video/katalog.html').write_bytes(b'catalog')
        pages = remote.protected_data({'files': {'video/index.html': {}}})['pages_and_pending_ledger']
        self.assertEqual(list(pages), ['video/katalog.html'])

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
        self.assertTrue(result['crm_resume']['enabled'])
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
    def response(self,request,timeout):
        mail='<a href="mailto:uaartcompanyllc@gmail.com">x</a>'
        body=('<html><head><style>.ua-sm-n{}</style></head><body><header><!--UA-SITE-MENU-V1-->'+mail
              +'<!--/UA-SITE-MENU-V1--></header>')
        if request.full_url.endswith('/video/info.html'):
            body+=mail
        body+='x'*300+'</body></html>'
        response=BytesIO(body.encode())
        response.url=request.full_url;response.status=200
        return response

    def test_exact_canonical_pages(self):
        with patch.object(controller.urllib.request,'urlopen',side_effect=self.response) as fetch:
            result=controller.public_verify(None,'a'*64,'b'*64,{})
        self.assertEqual(result,{path:'PASS' for path in controller.EXPECTED})
        self.assertEqual(fetch.call_count,len(controller.EXPECTED))

    def test_missing_change_is_not_success(self):
        def old(request,timeout):
            response=BytesIO(b'<html><head></head><body><a href="UA-0001.html">'+b'x'*300+b'</body></html>')
            response.url=request.full_url;response.status=200
            return response
        with patch.object(controller.urllib.request,'urlopen',side_effect=old):
            with self.assertRaisesRegex(RuntimeError,'PUBLIC_CHANGE_MISSING:/video/index.html'):
                controller.public_verify(None,'a'*64,'b'*64,{})

    def test_redirect_is_not_success(self):
        def wrong(*args,**kwargs):
            response=self.response(*args,**kwargs);response.url='https://www.uaart.com.ua/'
            return response
        with patch.object(controller.urllib.request,'urlopen',side_effect=wrong):
            with self.assertRaisesRegex(RuntimeError,'PUBLIC_CANONICAL_HEALTH'):
                controller.public_verify(None,'a'*64,'b'*64,{})

    def test_network_failure_propagates(self):
        with patch.object(controller.urllib.request,'urlopen',side_effect=urllib.error.URLError('offline')), \
                patch.object(controller.time,'sleep'):
            with self.assertRaises(urllib.error.URLError):
                controller.public_verify(None,'a'*64,'b'*64,{})


class BotPauseTests(unittest.TestCase):
    """The pause ends only at «stopped» (a «stopping» bot still writes pages: ADS-AWTAG lesson), waiting up to 480 s."""

    def test_stopping_is_not_stopped(self):
        api = API('test-token')
        states = iter(['running', 'stopping', 'stopping', 'stopped'])
        seen = []
        def answer(method, endpoint, fields=None, allowed=(200,)):
            if method == 'PATCH':
                return {}
            state = next(states)
            seen.append(state)
            return {'id': BOT_ID, 'command': BOT_COMMAND, 'enabled': state == 'running', 'state': state}
        with patch.object(api, 'json', side_effect=answer), patch('deployment_transport.time.sleep'):
            self.assertEqual(api.set_bot(False), {'id': BOT_ID, 'enabled': False, 'state': 'stopped'})
        self.assertEqual(seen, ['running', 'stopping', 'stopping', 'stopped'])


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



class RewrittenPageRollbackTests(unittest.TestCase):
    """A page another writer rewrote after the install gets the menu and header style blocks back as the page had them on
    rollback; nothing else of the newer page is lost."""

    def test_rewind_takes_out_the_release(self):
        fixtures = Path(__file__).resolve().parent/'fixtures'
        for name in ('index', 'katalog', 'korea', 'podbor', 'ua_UA-0001', 'seo_ua_kia-k5-koreya-kyiv', 'kabinet',
                     'info', 'privacy'):
            with self.subTest(name):
                before = (fixtures/(name + '.html')).read_bytes()
                newer = before.decode('utf-8').replace('</body>', '<p>new</p></body>', 1)  # a writer's edit since
                rewritten = candidate_builder.page(newer).encode('utf-8')
                self.assertTrue(remote.rows_once(rewritten.decode('utf-8')))
                self.assertIn('.ua-sm-n{', rewritten.decode('utf-8'))
                if name != 'privacy':
                    self.assertEqual(remote.menu_block(rewritten.decode('utf-8')).count(candidate_builder.MAIL), 1)
                self.assertEqual(remote.rewind_row(rewritten, before), newer.encode('utf-8'))


class CandidateTests(unittest.TestCase):
    """The candidate is built only on the installed SITE-EMAIL-001 files; only the menu block and its style change."""

    def source(self):
        here = Path(__file__).resolve().parent
        fixtures = here/'fixtures'
        source = {'ua_site_menu.py': (_CLOUD/'site_email_001/ua_site_menu.py').read_bytes(),
                  'ua_site_menu_daily.py': (_CLOUD/'site_menu_001/ua_site_menu_daily.py').read_bytes(),
                  'ua_seo_metadata.py': b"X = 1\nSEO_REVISION = 'SITE-EMAIL-001'\n",
                  'catalog_design_golden.html': (fixtures/'katalog.html').read_bytes(),
                  'video/index.html': (fixtures/'index.html').read_bytes(),
                  'video/info.html': (fixtures/'info.html').read_bytes(),
                  'video/kabinet.html': (fixtures/'kabinet.html').read_bytes(),
                  'video/privacy.html': (fixtures/'privacy.html').read_bytes()}
        dependencies = {'ua_brand_home.py': (_CLOUD/'site_menu_001/ua_brand_home.py').read_bytes(),
                        'ua_logo_c.py': (_CLOUD/'logo_site_001/ua_logo_c.py').read_bytes(),
                        'ua_header_nav.py': (_CLOUD/'logo_card_001/ua_header_nav.py').read_bytes()}
        return source, dependencies

    def test_build(self):
        source, dependencies = self.source()
        result = candidate_builder.build(source, dependencies)
        self.assertEqual(sorted(result), sorted(['ua_site_menu.py', 'ua_site_menu_daily.py', 'ua_seo_metadata.py',
                                                 'catalog_design_golden.html', 'video/index.html', 'video/info.html',
                                                 'video/kabinet.html', 'video/privacy.html']))
        self.assertIn(b"SEO_REVISION = 'MENU-SECTIONS-001'", result['ua_seo_metadata.py'])
        self.assertEqual(result['video/info.html'].decode('utf-8').count(candidate_builder.MAIL), 2)
        # Only the menu block and the header style block differ from the installed page (the cabinet header stays).
        menu = candidate_builder.brand().ua_site_menu
        style = re.compile(r'<!--UA-BRAND-HOME-V1-->.*?<!--/UA-BRAND-HOME-V1-->', re.S)
        for name in ('video/index.html', 'video/info.html', 'video/kabinet.html', 'video/privacy.html'):
            with self.subTest(name):
                after = result[name].decode('utf-8')
                before = source[name].decode('utf-8')
                self.assertEqual(style.sub('', menu.remove(after)), style.sub('', menu.remove(before)))
        self.assertIn('ua-cab-back', result['video/kabinet.html'].decode('utf-8'))
        self.assertNotIn(b'mailto:', result['video/privacy.html'])

    def test_unexpected_installed_module_refused(self):
        source, dependencies = self.source()
        with self.assertRaisesRegex(ValueError, 'MENU_SECTIONS_LIVE_MODULE_UNEXPECTED:ua_site_menu.py'):
            candidate_builder.build(dict(source, **{'ua_site_menu.py': b'x'}), dependencies)
        with self.assertRaisesRegex(ValueError, 'MENU_SECTIONS_LIVE_MODULE_UNEXPECTED:ua_site_menu_daily.py'):
            candidate_builder.build(dict(source, **{'ua_site_menu_daily.py': b'x'}), dependencies)
        with self.assertRaisesRegex(ValueError, 'MENU_SECTIONS_LIVE_MODULE_UNEXPECTED:ua_brand_home.py'):
            candidate_builder.build(source, dict(dependencies, **{'ua_brand_home.py': b'x'}))


class MenuChangeTests(unittest.TestCase):
    """Owner 2026-11-30: the 8 countries strip in the drawer (as on the home page), the iPhone tap fix, the email."""

    def setUp(self):
        self.menu = candidate_builder.brand().ua_site_menu
        self.root = str(_VIDEO)

    def test_flags_strip(self):
        block = self.menu.render('uk', '/video/katalog.html', self.root)
        drawer = block[block.index('<dialog'):]
        strip = drawer[drawer.index('ua-sm-flags'):]
        self.assertEqual(strip.count('class="ua-sm-flag'), 8)
        self.assertLess(drawer.index('ua-sm-flags'), drawer.index('href="/video/info.html"'))
        for slug in ('korea', 'japan', 'usa'):
            self.assertIn('class="ua-sm-flag ua-sm-on" href="/video/%s.html"' % slug, drawer)
        for slug in ('europe', 'china', 'canada', 'uae', 'georgia'):
            self.assertIn('class="ua-sm-flag" href="/video/podbor.html?strana=%s"' % slug, drawer)
            self.assertIn('/video/order/flags/%s.svg' % slug, drawer)

    def test_russian_link_only_from_a_russian_page(self):
        self.assertIn('href="/video/korea.html"', self.menu.render('ru', '/video/katalog.html', self.root))
        self.assertNotIn('/video/ru/korea.html', self.menu.render('ru', '/video/katalog.html', self.root))
        self.assertIn('href="/video/ru/korea.html"', self.menu.render('ru', '/video/ru/korea.html', self.root))

    def test_tap_fix(self):
        js = self.menu.JS
        self.assertIn('document.body.appendChild(d)', js)  # the drawer out of the header
        self.assertNotIn('e.target.closest("a")', js)  # a link is not closed under the finger
        self.assertIn('e.target.closest("[data-ua-login]")', js)

    def test_email_last_in_contacts(self):
        block = self.menu.render('uk', '', self.root)
        foot = block[block.index('ua-sm-foot'):]
        self.assertGreater(foot.index('mailto:uaartcompanyllc@gmail.com'), foot.index('maps.app.goo.gl'))


class SectionsTests(unittest.TestCase):
    """Owner «Да» 2026-11-30: the menu repeats the numbered home page sections; it follows the home page by itself."""

    HOME = ''.join('<section id="razdil-%s"></section>' % k for k in ('auc', 'ord', 'own', 'fin', 'how', 'rev'))

    def setUp(self):
        self.menu = candidate_builder.brand().ua_site_menu
        self.root = str(_VIDEO)

    def drawer(self, home=None, path='/video/katalog.html'):
        block = self.menu.render('uk', path, self.root, home)
        return block, block[block.index('<dialog'):]

    def test_sections_numbered_in_home_order(self):
        block, drawer = self.drawer(self.HOME)
        hrefs = re.findall(r'href="(/video/index\.html#razdil-[a-z]+)"', drawer)
        self.assertEqual(hrefs, ['/video/index.html#razdil-' + k for k in ('auc', 'ord', 'own', 'fin', 'how', 'rev')])
        self.assertEqual(re.findall(r'class="ua-sm-n" aria-hidden="true">(\d)<', drawer), list('123456'))
        self.assertNotIn('href="/video/katalog.html"', drawer)
        self.assertNotIn('href="/video/podbor.html"', drawer)
        self.assertLess(drawer.index('#razdil-ord'), drawer.index('ua-sm-flags'))
        self.assertLess(drawer.index('ua-sm-flags'), drawer.index('#razdil-own'))
        self.assertLess(drawer.index('#razdil-rev'), drawer.index('href="/video/info.html"'))
        self.assertIn('Усі аукціони', drawer)
        row = block[block.index('ua-sm-row'):block.index('</nav>')]
        self.assertEqual(re.findall(r'data-uk="([^"]+)"', row)[:2], ['Аукціони', 'Усі аукціони'])
        self.assertIn('data-uk="Під замовлення"', row)
        self.assertIn('data-uk="Відгуки"', row)

    def test_without_sections_the_pages_stay(self):
        block, drawer = self.drawer('<p>old home</p>')
        self.assertNotIn('razdil-', drawer)
        self.assertNotIn('class="ua-sm-n"', drawer)
        self.assertIn('href="/video/podbor.html"', drawer)
        self.assertIn('href="/video/katalog.html"', drawer)
        self.assertLess(drawer.index('ua-sm-flags'), drawer.index('href="/video/info.html"'))

    def test_part_of_the_sections(self):
        block, drawer = self.drawer('<i id="razdil-own"></i><i id="razdil-rev"></i>')
        self.assertIn('href="/video/index.html#razdil-own"', drawer)
        self.assertIn('href="/video/podbor.html"', drawer)  # section 2 not there yet: the order form
        self.assertNotIn('razdil-fin', drawer)

    def test_home_page_reads_its_own_sections_others_the_file(self):
        index = _VIDEO/'index.html'
        old = index.read_text()
        try:
            index.write_text(self.HOME)
            self.assertEqual(self.menu.state(self.root)['sections'], ['auc', 'ord', 'own', 'fin', 'how', 'rev'])
            self.assertIn('#razdil-fin', self.menu.render('uk', '/video/katalog.html', self.root))
        finally:
            index.write_text(old)
        self.assertEqual(self.menu.state(self.root)['sections'], [])
        page = (Path(__file__).resolve().parent/'fixtures/index.html').read_text().replace('</body>', self.HOME + '</body>')
        self.assertIn('#razdil-fin', self.menu.apply(page, self.root))  # the home page being written

    def test_same_page_section_closes_and_scrolls(self):
        js = self.menu.JS
        self.assertIn('a.pathname!==location.pathname', js)
        self.assertIn('scrollIntoView', js)
        self.assertIn('[id^="razdil-"]{scroll-margin-top', self.menu.CSS)

    def test_daily_check_reports_sections(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        spec = importlib.util.spec_from_file_location('menusec1_daily', Path(__file__).resolve().parent/'ua_site_menu_daily.py')
        daily = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(daily)
        old = {'items': ['home', 'auctions', 'podbor', 'katalog', 'info'], 'countries': ['korea'], 'cabinet': True,
               'other_pages': []}
        new = dict(old, items=['home', 'auctions', 'podbor', 'katalog', 'fin', 'how', 'rev', 'info'],
                   sections=['auc', 'ord', 'own', 'fin', 'how', 'rev'], other_pages=[])
        with patch.dict(sys.modules, {'ua_site_menu': self.menu}):
            lines, fresh = daily.changes(old, new)
            self.assertIn('➕ Кредит і лізинг', lines)
            self.assertIn('➕ Розділ головної → 2 Авто під замовлення', lines)
            self.assertEqual(daily.changes(old, old), ([], []))


if __name__ == '__main__':
    unittest.main()
