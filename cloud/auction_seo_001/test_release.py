#!/usr/bin/env python3
"""Release-specific checks: pinned inputs, the edits on the live sources and the preview smoke (AUCTION-SEO-001)."""
import json
import sqlite3
import tempfile
from pathlib import Path
import types
import unittest
from unittest.mock import patch

import candidate_builder
import deployment_remote as remote
import edits

HERE = Path(__file__).resolve().parent
PAGE = ('<html lang="uk"><head><title>Авто з Кореї — UA ART</title>'
        '<link rel="canonical" href="https://www.uaart.com.ua/video/korea.html"></head><body><h1>Авто</h1>'
        '<section id="faq"><h3>Скільки?</h3><p>Від 10 днів.</p></section></body></html>')
PAGE_KO = {'same_visible': True, 'types': ['BreadcrumbList', 'FAQPage'], 'faq': 1}
GOOD = {'pages': {'video/korea.html': PAGE_KO, 'video/japan.html': {**PAGE_KO, 'types': ['BreadcrumbList'], 'faq': 0}},
        'ru_blocks': 1, 'ru_home': 'Главная', 'ru_url': 'https://www.uaart.com.ua/video/ru/korea.html',
        'ru_faq_lang': ['ru'], 'sitemap_japan': True, 'sitemap_usa': True}


def fixture(name):
    return (HERE / 'fixtures' / (name[:-3] + '.txt')).read_bytes()


class BuildTests(unittest.TestCase):
    def live(self):
        return {name: fixture(name) for name in candidate_builder.MODULES}

    def test_fixtures_are_the_probed_sources(self):
        # The fixtures are the sanitized probe copies: the pinned hashes are the server ones, so a changed fixture is
        # refused like a changed server file.
        with self.assertRaisesRegex(ValueError, 'INPUT_HASH'):
            candidate_builder.build({**self.live(), edits.SITEMAP: b'other'}, {})

    def test_edits_on_the_live_sources(self):
        sitemap = edits.sitemap(fixture(edits.SITEMAP))
        compile(sitemap, edits.SITEMAP, 'exec')
        self.assertIn(b"'japan.html', 'usa.html')  # AUCTION-SEO-001", sitemap)
        korea = edits.korea_ru(fixture(edits.KOREA_RU))
        compile(korea, edits.KOREA_RU, 'exec')
        self.assertEqual(korea[:len(fixture(edits.KOREA_RU).rstrip(b'\n'))], fixture(edits.KOREA_RU).rstrip(b'\n'))
        with self.assertRaises(ValueError):
            edits.sitemap(sitemap)
        with self.assertRaises(ValueError):
            edits.korea_ru(korea)

    def test_build_changes_only_pages_with_a_new_block(self):
        source = {**self.live(), 'video/korea.html': PAGE.encode(), 'video/usa.html': b'<html><head></head></html>'}
        with patch.object(candidate_builder, 'LIVE_SHA256', {}):
            candidate = candidate_builder.build(source, {})
        self.assertEqual(sorted(candidate), ['ua_auction_schema.py', 'ua_korea_ru.py', 'ua_seo_sitemap.py',
                                             'video/korea.html'])
        self.assertIn(b'id="ua-auction-ld"', candidate['video/korea.html'])
        with patch.object(candidate_builder, 'LIVE_SHA256', {}), self.assertRaisesRegex(ValueError, 'NO_PAGE_CHANGED'):
            candidate_builder.build({**self.live(), 'video/korea.html': candidate['video/korea.html']}, {})

    def test_targets_only_existing_pages(self):
        with patch.object(Path, 'is_file', lambda path: path.name == 'korea.html'):
            self.assertEqual(candidate_builder.targets('/x'), candidate_builder.MODULES + ('video/korea.html',
                                                                                          'site/korea.html'))


class SmokeTests(unittest.TestCase):
    def run_smoke(self, stdout, returncode=0):
        result = types.SimpleNamespace(stdout=stdout, stderr='Traceback: boom', returncode=returncode)
        with patch.object(remote.subprocess, 'run', return_value=result) as run:
            value = remote.smoke(remote.Path('/tmp/x'))
        self.assertEqual(run.call_args.args[0][:3], ['python3.10', '-B', '-c'])
        return value

    def test_accepts_expected_result(self):
        self.assertEqual(self.run_smoke('noise\n' + json.dumps(GOOD)), GOOD)

    def test_rejects_failure_or_wrong_result(self):
        with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE:Traceback: boom'):
            self.run_smoke('', 1)
        bad_page = {'video/korea.html': {**PAGE_KO, 'same_visible': False}}
        for change in ({'pages': bad_page}, {'pages': {}}, {'ru_blocks': 2}, {'ru_home': 'Головна'},
                       {'ru_faq_lang': []}, {'sitemap_japan': False}, {'sitemap_usa': False},
                       {'pages': {'video/korea.html': {**PAGE_KO, 'faq': 0}}}):
            with self.assertRaisesRegex(remote.DeploymentError, 'SMOKE_RESULT'):
                self.run_smoke(json.dumps({**GOOD, **change}))

    def test_smoke_reads_no_crm_and_writes_nothing(self):
        self.assertIn('RLIMIT_FSIZE, (0, 0)', remote.SMOKE)
        self.assertNotIn('crm.db', remote.SMOKE)
        self.assertNotIn('write', remote.SMOKE)


class RefreshTests(unittest.TestCase):
    def test_refresh_runs_the_existing_reconcilers_under_the_fence(self):
        for part in ('publication_fence(timeout=60)', 'ua_korea_ru.reconcile(video)', 'ua_seo_index.refresh(video)'):
            self.assertIn(part, remote.REFRESH)
        compile(remote.REFRESH, 'refresh', 'exec')
        done = types.SimpleNamespace(stdout='PASS\n', stderr='', returncode=0)
        with patch.object(remote.subprocess, 'run', return_value=done):
            self.assertEqual(remote.refresh()['status'], 'PASS')
        failed = types.SimpleNamespace(stdout='', stderr='Traceback\nFenceTimeout: 1234567', returncode=1)
        with patch.object(remote.subprocess, 'run', return_value=failed):
            self.assertEqual(remote.refresh(), {'status': 'FAIL', 'error': 'FenceTimeout: [N]'})


class LiveFilesTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        patcher = patch.object(remote, 'ROOT', self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        (self.root / 'video/ru').mkdir(parents=True)
        sqlite3.connect(self.root / 'crm.db').close()
        block = '<script type="application/ld+json" id="ua-auction-ld">{"name":"%s"}</script>'
        for name in ('korea', 'japan', 'usa'):
            (self.root / 'video' / (name + '.html')).write_text(block % 'Головна', encoding='utf-8')
        (self.root / 'video/ru/korea.html').write_text(block % 'Главная', encoding='utf-8')
        (self.root / 'video/index.html').write_text('home', encoding='utf-8')
        (self.root / 'video/sitemap.xml').write_text(
            '<loc>https://www.uaart.com.ua/video/japan.html</loc><loc>https://www.uaart.com.ua/video/usa.html</loc>')

    def test_pages_changed_by_the_plan_are_not_protected_twice(self):
        plan = {'files': {'video/korea.html': {}}}
        before = remote.protected_data(plan)
        self.assertNotIn('video/korea.html', before['pages_and_pending_ledger'])
        self.assertIn('video/index.html', before['pages_and_pending_ledger'])
        (self.root / 'video/korea.html').write_text('new', encoding='utf-8')
        self.assertEqual(remote.protected_data(plan), before)
        (self.root / 'video/index.html').write_text('other', encoding='utf-8')
        self.assertNotEqual(remote.protected_data(plan), before)

    def test_pages_check_after_install(self):
        self.assertEqual(remote.pages_check(), {'pages': 4, 'sitemap': ['japan.html', 'usa.html']})
        (self.root / 'video/sitemap.xml').write_text('<loc>https://www.uaart.com.ua/video/japan.html</loc>')
        (self.root / 'video/ru/korea.html').write_text('no block', encoding='utf-8')
        with self.assertRaisesRegex(remote.DeploymentError, 'BLOCK:video/ru/korea.html,RU_BLOCK_LANGUAGE,SITEMAP:usa.html'):
            remote.pages_check()


if __name__ == '__main__':
    unittest.main()
