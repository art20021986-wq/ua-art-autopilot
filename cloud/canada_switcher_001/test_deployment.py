#!/usr/bin/env python3
"""CANADA-SWITCHER: the remote smoke accepts the built candidate and the package modules compile/import cleanly."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402
import deployment_remote as dr  # noqa: E402

LIVE = {cb.KOREA: (HERE / 'fixtures' / 'korea_live.html').read_bytes(),
        cb.JAPAN: (HERE / 'fixtures' / 'japan_live.html').read_bytes()}


class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(dir=str(HERE))).resolve()
        out = cb.build(LIVE, {})
        (self.dir / 'before' / 'video').mkdir(parents=True)
        (self.dir / 'after' / 'video').mkdir(parents=True)
        for name in cb.PAGES:
            (self.dir / 'before' / name).write_bytes(LIVE[name])
            (self.dir / 'after' / name).write_bytes(out[name])
        (self.dir / 'plan.json').write_bytes(dr.canonical({'files': {name: {} for name in cb.PAGES}}))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_smoke_passes_all_checks(self):
        checks = dr.smoke(self.dir)
        self.assertTrue(all(checks.values()), checks)
        self.assertTrue(checks['pages'])
        for name in cb.PAGES:
            for suffix in (':canada_pill', ':four_pills', ':order', ':deterministic', ':only_pill_added'):
                self.assertTrue(checks[name + suffix], name + suffix)

    def test_smoke_rejects_extra_change(self):
        # change anything else on the page besides the pill: smoke must refuse (length / determinism break)
        bad = (self.dir / 'after' / cb.KOREA).read_text('utf-8').replace('</body>', '<!--x--></body>')
        (self.dir / 'after' / cb.KOREA).write_text(bad, encoding='utf-8')
        with self.assertRaises(dr.DeploymentError):
            dr.smoke(self.dir)


class PackageTests(unittest.TestCase):
    def test_targets_and_pages(self):
        self.assertEqual(cb.targets('/home/Carix'), cb.PAGES)
        self.assertEqual(sorted(cb.PAGES), [cb.JAPAN, cb.KOREA])
        self.assertEqual(cb.DEPENDENCY_SHA256, {})

    def test_build_edits_both_pages(self):
        out = cb.build(LIVE, {})
        self.assertEqual(sorted(out), sorted(cb.PAGES))
        self.assertTrue(all(isinstance(v, bytes) for v in out.values()))


if __name__ == '__main__':
    unittest.main()
