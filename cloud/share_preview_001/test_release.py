#!/usr/bin/env python3
"""SHARE-PREVIEW-001: the candidate on copies of the live web app and lot-share.js, and the preview renderer."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import release_constants  # noqa: E402
import ua_lot_share  # noqa: E402

FIX = HERE/'fixtures'


def source():
    return {candidate_builder.WEB: (FIX/'ua_auction_web.txt').read_bytes(),
            candidate_builder.SCRIPT: (FIX/'video'/'order'/'lot-share.js').read_bytes()}


class CandidateTests(unittest.TestCase):
    def test_candidate_is_the_module_and_two_additive_patches(self):
        src = source()
        files = candidate_builder.build(src, {})
        self.assertEqual(set(files), {'ua_lot_share.py', 'ua_auction_web.py', 'video/order/lot-share.js'})
        self.assertEqual(files['ua_lot_share.py'], (HERE/'ua_lot_share.py').read_bytes())
        web = files['ua_auction_web.py'].decode('utf-8')
        self.assertIn(candidate_builder.WEB_MARKER, web)
        self.assertIn('ua_lot_share.respond', web)
        compile(web, 'ua_auction_web.py', 'exec')
        self.assertEqual(candidate_builder.unweb(web).encode('utf-8'), src['ua_auction_web.py'])  # nothing else changes
        js = files['video/order/lot-share.js'].decode('utf-8')
        self.assertIn(candidate_builder.JS_MARKER, js)
        self.assertIn("'/s/' + c[1] + '/' + m[1]", js)
        self.assertEqual(candidate_builder.unscript(js).encode('utf-8'), src['video/order/lot-share.js'])

    def test_web_refuses_twice_and_a_file_without_the_anchors(self):
        once = candidate_builder.web(source()['ua_auction_web.py'].decode('utf-8'))
        with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
            candidate_builder.web(once)
        with self.assertRaisesRegex(ValueError, 'SHAPE'):
            candidate_builder.web('def __call__(self):\n    pass\n')

    def test_js_refuses_twice_and_a_file_without_the_anchor(self):
        once = candidate_builder.script(source()['video/order/lot-share.js'].decode('utf-8'))
        with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
            candidate_builder.script(once)
        with self.assertRaisesRegex(ValueError, 'SHAPE'):
            candidate_builder.script('function link() { return 1; }')

    def test_health_checks_are_existing_public_urls(self):
        for url in release_constants.HEALTH_CHECKS:
            self.assertTrue(url.startswith('https://www.uaart.com.ua/video/'))

    def test_no_partner_or_auction_names_leak(self):
        text = (candidate_builder.NEW_LINK + (HERE/'ua_lot_share.py').read_text(encoding='utf-8')).lower()
        for word in ('2mcars', 'vsbrothers', 'vs brothers', 'copart', 'iaai', 'autoplus', 'sellca', 'glovis', 'lotte'):
            self.assertNotIn(word, text)


class RenderTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp())
        (self.base/'japan').mkdir()
        (self.base/'japan'/'lots.json').write_text(json.dumps({'lots': [
            {'id': '20261209034634', 'title': 'Mercedes-Benz G Class', 'year': 2016,
             'photos': ['/video/japan/lots/20261209034634-16106b6af0de.jpg', '/video/japan/lots/x2.jpg']}]}),
            encoding='utf-8')

    def render(self, path):
        return ua_lot_share.render(path, base=self.base)

    def test_real_lot_previews_its_own_photo(self):
        html = self.render('/s/japan/20261209034634')
        self.assertIn('og:image" content="https://www.uaart.com.ua/video/japan/lots/20261209034634-16106b6af0de.jpg"', html)
        self.assertIn('Mercedes-Benz G Class, 2016 — UA ART', html)
        self.assertIn('summary_large_image', html)
        self.assertIn('url=/video/japan.html#lot-20261209034634', html)
        self.assertIn('location.replace("/video/japan.html#lot-20261209034634")', html)
        self.assertIn('og:url" content="https://www.uaart.com.ua/s/japan/20261209034634"', html)

    def test_unknown_lot_falls_back_to_the_brand_image(self):
        html = self.render('/s/japan/not-a-real-lot')
        self.assertIn('og:image" content="https://www.uaart.com.ua/video/brand/ua-art/share-preview-20260928.jpg"', html)
        self.assertIn('url=/video/japan.html"', html)

    def test_unreadable_lots_json_falls_back(self):
        html = ua_lot_share.render('/s/korea/anything', base=self.base)  # no korea/lots.json in this base
        self.assertIn('share-preview-20260928.jpg', html)

    def test_only_our_paths(self):
        for path in ('/s/france/1', '/s/japan/', '/video/japan.html', '/s/japan/../x', '/s/japan/' + 'a'*65):
            self.assertIsNone(self.render(path))

    def test_html_escaped_title(self):
        (self.base/'japan'/'lots.json').write_text(json.dumps({'lots': [
            {'id': 'x1', 'title': 'A & B <script>', 'year': 2020, 'photos': ['/video/japan/lots/x1.jpg']}]}),
            encoding='utf-8')
        html = self.render('/s/japan/x1')
        self.assertIn('A &amp; B &lt;script&gt;', html)
        self.assertNotIn('<script>A', html)

    def test_respond_serves_html_or_hands_off(self):
        captured = {}
        served = ua_lot_share.respond('/s/japan/20261209034634', {},
                                      lambda s, h: captured.update(status=s, headers=dict(h)),
                                      lambda e, sr: ['app'])
        self.assertEqual(captured['status'], '200 OK')
        self.assertEqual(captured['headers']['Content-Type'], 'text/html; charset=utf-8')
        self.assertNotEqual(served, ['app'])
        self.assertEqual(ua_lot_share.respond('/s/france/1', {}, lambda s, h: None, lambda e, sr: ['app']), ['app'])


if __name__ == '__main__':
    unittest.main()
