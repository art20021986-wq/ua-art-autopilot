#!/usr/bin/env python3
"""USA-LOTLIST: the remote smoke accepts the built candidate and the package modules compile/import cleanly."""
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
        self.dir = Path(tempfile.mkdtemp(dir=str(HERE))).resolve()
        out = cb.build({cb.USA: LIVE}, {})
        (self.dir / 'before' / 'video').mkdir(parents=True)
        (self.dir / 'after' / 'video').mkdir(parents=True)
        (self.dir / 'before' / cb.USA).write_bytes(LIVE)
        (self.dir / 'after' / cb.USA).write_bytes(out[cb.USA])
        (self.dir / 'plan.json').write_bytes(dr.canonical({'files': {cb.USA: {}}}))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_smoke_passes_all_checks(self):
        checks = dr.smoke(self.dir)
        self.assertTrue(all(checks.values()), checks)
        for key in ('pages', 'lot_grid', 'usa_data', 'single_lots_anchor', 'amc_kept', 'deterministic', 'reversible'):
            self.assertTrue(checks[key], key)

    def test_smoke_rejects_extra_change(self):
        bad = (self.dir / 'after' / cb.USA).read_text('utf-8').replace('</body>', '<!--x--></body>')
        (self.dir / 'after' / cb.USA).write_text(bad, encoding='utf-8')
        with self.assertRaises(dr.DeploymentError):
            dr.smoke(self.dir)


class PackageTests(unittest.TestCase):
    def test_targets_and_pages(self):
        self.assertEqual(cb.targets('/home/Carix'), cb.PAGES)
        self.assertEqual(cb.PAGES, (cb.USA,))
        self.assertEqual(cb.DEPENDENCY_SHA256, {})

    def test_build_edits_usa(self):
        out = cb.build({cb.USA: LIVE}, {})
        self.assertEqual(sorted(out), [cb.USA])
        self.assertIsInstance(out[cb.USA], bytes)


if __name__ == '__main__':
    unittest.main()
