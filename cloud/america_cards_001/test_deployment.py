#!/usr/bin/env python3
"""AMERICA-CARDS ①: the remote smoke accepts the built candidate and the package modules compile/import cleanly."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402
import deployment_remote as dr  # noqa: E402

LIVE = (HERE / 'fixtures' / 'usa_live.html').read_bytes()


class SmokeTests(unittest.TestCase):
    def setUp(self):
        dr.MENU_ROOT = HERE / 'fixtures'  # the bundled ua_site_menu.py snapshot (the server uses the live one)
        self.dir = Path(tempfile.mkdtemp(dir=str(HERE))).resolve()
        out = cb.build({cb.USA: LIVE}, {})
        (self.dir / 'before' / 'video').mkdir(parents=True)
        (self.dir / 'after' / 'video').mkdir(parents=True)
        (self.dir / 'before' / cb.USA).write_bytes(LIVE)
        (self.dir / 'after' / cb.USA).write_bytes(out[cb.USA])
        (self.dir / 'after' / cb.CANADA).write_bytes(out[cb.CANADA])
        (self.dir / 'plan.json').write_bytes(dr.canonical({'files': {cb.USA: {}, cb.CANADA: {}}}))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_smoke_passes_all_checks(self):
        checks = dr.smoke(self.dir)
        self.assertTrue(all(checks.values()), checks)
        self.assertTrue(checks['pages'])
        for key in ('usa_cards', 'usa_canada_pill', 'canada_card', 'canada_current',
                    'canada_menu_online', 'canada_no_usa_identity', 'deterministic', 'no_lot_feed'):
            self.assertTrue(checks[key], key)

    def test_smoke_rejects_tampered_canada(self):
        # drop the Canada card: smoke must refuse
        bad = (self.dir / 'after' / cb.CANADA).read_text('utf-8').replace('Copart Canada', 'XXX')
        (self.dir / 'after' / cb.CANADA).write_text(bad, encoding='utf-8')
        with self.assertRaises(dr.DeploymentError):
            dr.smoke(self.dir)


class MenuFlipTests(unittest.TestCase):
    def test_menu_marks_canada_online_once_page_exists(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('menu_snapshot', str(HERE / 'fixtures' / 'ua_site_menu.py'))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertTrue(cb.menu_autoflip_ok(module))


class PackageTests(unittest.TestCase):
    def test_targets_and_pages(self):
        self.assertEqual(cb.targets('/home/Carix'), (cb.USA,))
        self.assertEqual(sorted(cb.PAGES), [cb.CANADA, cb.USA])
        self.assertEqual(cb.DEPENDENCY_SHA256, {})

    def test_build_creates_both_pages(self):
        out = cb.build({cb.USA: LIVE}, {})
        self.assertEqual(sorted(out), sorted(cb.PAGES))
        self.assertTrue(all(isinstance(v, bytes) for v in out.values()))


if __name__ == '__main__':
    unittest.main()
