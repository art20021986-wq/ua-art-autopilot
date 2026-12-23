#!/usr/bin/env python3
"""CARD-SWIPE: the remote smoke accepts the built candidate and the package modules compile/import cleanly."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402
import deployment_remote as dr  # noqa: E402

LIVE = {cb.STRIP: (HERE / 'fixtures' / 'photo-strip_live.js').read_bytes(),
        cb.STYLE: (HERE / 'fixtures' / 'lot-card_live.css').read_bytes()}


class SmokeTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(dir=str(HERE))).resolve()
        out = cb.build(LIVE, {})
        for side in ('before', 'after'):
            (self.dir / side / 'video' / 'order').mkdir(parents=True)
        for name in cb.FILES:
            (self.dir / 'before' / name).write_bytes(LIVE[name])
            (self.dir / 'after' / name).write_bytes(out[name])
        (self.dir / 'plan.json').write_bytes(dr.canonical({'files': {name: {} for name in cb.FILES}}))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_smoke_passes_all_checks(self):
        checks = dr.smoke(self.dir)
        self.assertTrue(all(checks.values()), checks)
        for name in cb.FILES:
            for suffix in (':mark', ':deterministic', ':only_delta'):
                self.assertTrue(checks[name + suffix], name + suffix)

    def test_smoke_rejects_extra_change(self):
        for name in cb.FILES:
            path = self.dir / 'after' / name
            good = path.read_text('utf-8')
            path.write_text(good + '\n/* x */', encoding='utf-8')
            with self.assertRaises(dr.DeploymentError, msg=name):
                dr.smoke(self.dir)
            path.write_text(good, encoding='utf-8')

    def test_smoke_rejects_unchanged_file(self):
        (self.dir / 'after' / cb.STRIP).write_bytes(LIVE[cb.STRIP])
        with self.assertRaises(dr.DeploymentError):
            dr.smoke(self.dir)


class PackageTests(unittest.TestCase):
    def test_targets(self):
        self.assertEqual(cb.targets('/home/Carix'), cb.FILES)
        self.assertEqual(sorted(cb.FILES), ['video/order/lot-card.css', 'video/order/photo-strip.js'])
        self.assertEqual(cb.DEPENDENCY_SHA256, {})
        self.assertFalse(any(cb.is_page(name) for name in cb.FILES))

    def test_build_edits_both_files(self):
        out = cb.build(LIVE, {})
        self.assertEqual(sorted(out), sorted(cb.FILES))
        self.assertTrue(all(isinstance(v, bytes) for v in out.values()))


if __name__ == '__main__':
    unittest.main()
