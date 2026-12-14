#!/usr/bin/env python3
"""GE-UA-CRM-002: the candidate on copies of the live kabinet.html and the installed logistics pages."""
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402

FIX = HERE/'fixtures'


def source():
    return {cb.KABINET: (FIX/'kabinet.html').read_bytes(), 'video/logistika.html': (FIX/'logistika_live.html').read_bytes(),
            'video/logistika_work.html': (FIX/'logistika_work_live.html').read_bytes()}


class CandidateTests(unittest.TestCase):
    def test_three_pages_and_the_layer_is_reversible(self):
        src = source()
        files = cb.build(src, {})
        self.assertEqual(set(files), set(cb.TARGETS))
        kab = files[cb.KABINET].decode('utf-8')
        self.assertIn(cb.MARKER, kab)
        self.assertEqual(kab.count('</body>'), 1)
        self.assertEqual(cb.unkabinet(kab).encode('utf-8'), src[cb.KABINET])  # nothing else in the page changes
        self.assertLess(kab.index('ua-logist-entry-v1-js'), kab.index('</body>'))

    def test_refuses_twice_and_a_page_without_body(self):
        once = cb.kabinet(source()[cb.KABINET].decode('utf-8'))
        with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
            cb.kabinet(once)
        with self.assertRaisesRegex(ValueError, 'SHAPE'):
            cb.kabinet('<html>no end</html>')

    def test_layer_links_and_texts(self):
        layer = cb.layer()
        for need in ('/api/logistics/my', 'PAGE="/video/logistika.html"', "'+PAGE+'#order", '/video/logistika_work.html',
                     'Кабінет логістики ›', 'Кабинет владельца ›', 'Мультимодальна доставка авто з Грузії в Україну'):
            self.assertIn(need, layer)
        self.assertNotRegex(layer.lower(), r'carix|carx|карикс')
        self.assertNotIn('http://', layer)

    def test_pages_change_only_what_is_asked(self):
        client = (HERE/'logistika.html').read_text(encoding='utf-8')
        live = (FIX/'logistika_live.html').read_text(encoding='utf-8')
        self.assertIn('location.hash==="#order"', client)
        self.assertEqual(re.sub(r'if\(location\.hash==="#order".*?\}', '', client), live)
        work = (HERE/'logistika_work.html').read_text(encoding='utf-8')
        self.assertIn('function bell()', work)
        self.assertIn('S.nt=function', work)

    def test_work_page_is_built_from_its_builder(self):
        import work_page
        if not work_page.PROTO.exists():
            self.skipTest('mockup not in this checkout')
        self.assertEqual((work_page.PAGE % (work_page.css(), work_page.EXTRA, work_page.JS)).encode('utf-8'),
                         (HERE/'logistika_work.html').read_bytes())


if __name__ == '__main__':
    unittest.main()
