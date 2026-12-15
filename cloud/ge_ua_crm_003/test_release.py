#!/usr/bin/env python3
"""GE-UA-CRM-003: the candidate on a copy of the live kabinet.html (with layer v1) and the installed work page."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

FIX = HERE/'fixtures'


def source():
    return {cb.KABINET: (FIX/'kabinet.html').read_bytes(),
            'video/logistika_work.html': (FIX/'logistika_work_live.html').read_bytes()}


class CandidateTests(unittest.TestCase):
    def test_v1_is_swapped_for_v2_and_reversible(self):
        src = source()
        files = cb.build(src, {})
        self.assertEqual(set(files), set(cb.TARGETS))
        kab = files[cb.KABINET].decode('utf-8')
        self.assertIn(cb.MARKER, kab)
        self.assertNotIn(cb.OLD_MARKER, kab)
        self.assertEqual(kab.count('</body>'), 1)
        self.assertEqual(cb.unkabinet(kab).encode('utf-8'), src[cb.KABINET])  # nothing else in the page changes

    def test_refuses_twice_and_a_page_without_v1(self):
        once = cb.kabinet(source()[cb.KABINET].decode('utf-8'))
        with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
            cb.kabinet(once)
        with self.assertRaisesRegex(ValueError, 'SHAPE'):
            cb.kabinet('<html><body></body></html>')

    def test_layer_is_navy_gold_and_same_content(self):
        layer, old = cb.layer(), cb.layer('kabinet_layer_v1.html')
        for burgundy in ('5e1230', '7a1b3e', '8a1c48'):
            self.assertNotIn(burgundy, layer)
        for colour in ('#f2b544', '#13233a', '#0b1524'):
            self.assertIn(colour, layer.lower())
        script = lambda s: s[s.index('<script'):]
        for need in ('/api/logistics/my', "'+PAGE+'#order", '/video/logistika_work.html', 'Кабінет логістики ›',
                     'Кабинет владельца ›', 'Мультимодальна доставка авто з Грузії в Україну'):
            self.assertIn(need, layer)
        # the script differs from v1 only by the marker and the «Ви дивитеся як» → client view rule
        self.assertIn('/api/auction/me', script(layer))
        self.assertIn('client.acting)d.staff=false', script(layer))
        self.assertNotRegex(layer.lower(), r'carix|carx|карикс')
        self.assertNotIn('http://', layer)

    def test_work_page_changes_only_the_back_button(self):
        work = (HERE/'logistika_work.html').read_text(encoding='utf-8')
        live = (FIX/'logistika_work_live.html').read_text(encoding='utf-8')
        self.assertIn('hist.length?"‹ Назад":"‹ Мой кабинет"', work)
        self.assertIn('location.href="/video/kabinet.html"', work)
        self.assertEqual(len(work.splitlines()), len(live.splitlines()))
        changed = [i for i, (a, b) in enumerate(zip(work.splitlines(), live.splitlines())) if a != b]
        self.assertLessEqual(len(changed), 2)

    def test_work_page_is_built_from_its_builder(self):
        import work_page
        if not work_page.PROTO.exists():
            self.skipTest('mockup not in this checkout')
        self.assertEqual((work_page.PAGE % (work_page.css(), work_page.EXTRA, work_page.JS)).encode('utf-8'),
                         (HERE/'logistika_work.html').read_bytes())


if __name__ == '__main__':
    unittest.main()
