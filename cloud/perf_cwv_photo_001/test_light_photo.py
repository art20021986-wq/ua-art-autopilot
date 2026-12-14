"""PERF-CWV-002: light WebP copies in srcset for the catalogue and card gallery photos; src never changes."""
from io import BytesIO
from pathlib import Path
import re
import tempfile
import unittest

import ua_light_photo as light

HERE = Path(__file__).resolve().parent
CATALOG = (HERE/'fixtures/katalog.html').read_text(encoding='utf-8')
CARD = (HERE/'fixtures/UA-0010.html').read_text(encoding='utf-8')
OWN = (HERE/'fixtures/own.html').read_text(encoding='utf-8')


def fake(relative, widths, budget):
    return [('/video/opt/w/%s-%d.webp' % (relative.replace('/', '_')[:-4], w), w) for w in widths]


def srcs(html):
    return re.findall(r'<img\b[^>]*?\ssrc="([^"]*)"', html)


class Markup(unittest.TestCase):
    def test_catalog_photos_get_srcset_src_unchanged(self):
        out = light.apply(CATALOG, fake)
        self.assertEqual(srcs(out), srcs(CATALOG))
        photos = re.findall(r'class="catalog-photo"[^>]*>\s*(<img\b[^>]*>)', out)
        self.assertGreaterEqual(len(photos), 10)
        for tag in photos:
            self.assertIn('-480.webp 480w, ', tag)
            self.assertIn('sizes="(max-width: 700px) 100vw, 400px"', tag)
            self.assertIn('data-mcf-foto="1"', tag)  # the catalogue writer's own mark stays
        self.assertEqual(out.count(light.MARK), len(photos))

    def test_card_main_and_thumbs(self):
        out = light.apply(CARD, fake)
        self.assertEqual(srcs(out), srcs(CARD))
        main = re.search(r'class="um-image-button"[^>]*>\s*(<img\b[^>]*>)', out).group(1)
        self.assertIn('foto_UA-0010_m_001-960.webp 960w', main)
        self.assertIn('fetchpriority="high"', main)
        thumbs = re.findall(r'class="um-thumb"[^>]*>\s*(<img\b[^>]*>)', out)
        self.assertEqual(len(thumbs), CARD.count('class="um-thumb"'))
        self.assertTrue(all('240w" sizes="80px"' in t for t in thumbs))

    def test_only_these_images(self):
        out = light.apply(CARD, fake)
        other = [t for t in re.findall(r'<img\b[^>]*>', out) if light.MARK in t]
        self.assertEqual(len(other), 1 + CARD.count('class="um-thumb"'))

    def test_home_strip_of_our_cars(self):
        out = light.apply(OWN, fake)
        self.assertEqual(srcs(out), srcs(OWN))
        tags = re.findall(r'<img\b[^>]*>', out)
        self.assertEqual(len(tags), OWN.count('class="kt-item kt-own"'))
        self.assertTrue(all('sizes="(max-width: 700px) 85vw, 340px"' in t and '-960.webp 960w' in t for t in tags))
        self.assertIn('loading="lazy"', tags[0])

    def test_catalog_reader_still_reads_src(self):
        out = light.apply(CATALOG, fake)
        reader = re.compile(r'<img[^>]+src="([^"]+)"')  # korea_auction.catalog.parse
        self.assertEqual(reader.findall(out), reader.findall(CATALOG))
        main = re.compile(r'<img\b[^>]*\bsrc\s*=\s*["\']([^"\']+)["\']')  # catalog_design_guard.extract_main_photo
        self.assertEqual(main.findall(out), main.findall(CATALOG))
        card = re.compile(r'src=["\']([^"\']*/foto/(UA-\d{4})/([^"\']+))["\']')  # master_card
        self.assertEqual(card.findall(out), card.findall(CATALOG))

    def test_idempotent_and_rollback_exact(self):
        for page in (CATALOG, CARD, OWN):
            once = light.apply(page, fake)
            self.assertEqual(light.apply(once, fake), once)
            self.assertEqual(light.remove(once), page)

    def test_recomputed_from_current_src(self):
        once = light.apply(CARD, fake)
        changed = once.replace('src="/video/foto/UA-0010/m/001.jpg"', 'src="/video/foto/UA-0010/m/003.jpg"', 1)
        again = light.apply(changed, fake)
        main = re.search(r'class="um-image-button"[^>]*>\s*(<img\b[^>]*>)', again).group(1)
        self.assertIn('m_003-960.webp', main)
        self.assertNotIn('m_001-', main)

    def test_no_copy_leaves_page(self):
        self.assertEqual(light.apply(CARD, lambda *a: []), CARD)
        self.assertEqual(light.apply('<html><body>x</body></html>'), '<html><body>x</body></html>')
        self.assertIsNone(light.apply(None))

    def test_foreign_srcset_untouched(self):
        page = '<a class="catalog-photo" href="x"><img srcset="a 1w" src="/video/foto/UA-0001/001.jpg"></a>'
        self.assertEqual(light.apply(page, fake), page)

    def test_other_hosts_and_paths_untouched(self):
        page = ('<a class="catalog-photo" href="x"><img src="https://evil.example/video/foto/UA-0001/001.jpg"></a>'
                '<a class="catalog-photo" href="y"><img src="/video/stage/UA-0001.webp"></a>')
        self.assertEqual(light.apply(page, fake), page)


class Copies(unittest.TestCase):
    def setUp(self):
        from PIL import Image
        self.temp = tempfile.TemporaryDirectory()
        self.old = light.VIDEO
        light.VIDEO = Path(self.temp.name)
        folder = light.VIDEO/'foto/UA-0001'
        folder.mkdir(parents=True)
        noise = Image.effect_noise((1280, 960), 60).convert('RGB')
        noise.save(folder/'001.jpg', quality=92)
        Image.new('RGB', (200, 150), 'red').save(folder/'tiny.jpg', quality=95)

    def tearDown(self):
        light.VIDEO = self.old
        self.temp.cleanup()

    def test_writes_real_widths_once(self):
        budget = [10]
        got = light.ensure('foto/UA-0001/001.jpg', (480, 960), budget)
        self.assertEqual([w for _, w in got], [480, 960])
        self.assertEqual(budget, [8])
        for url, width in got:
            path = light.VIDEO/url[len('/video/'):]
            self.assertTrue(path.is_file())
            self.assertLess(path.stat().st_size, (light.VIDEO/'foto/UA-0001/001.jpg').stat().st_size)
        self.assertEqual(light.ensure('foto/UA-0001/001.jpg', (480, 960), budget), got)
        self.assertEqual(budget, [8])  # nothing remade
        self.assertFalse(list((light.VIDEO/'opt/w').glob('.*')))  # no temporary left

    def test_small_original_one_copy_at_own_width(self):
        got = light.ensure('foto/UA-0001/tiny.jpg', (480, 960), [10])
        self.assertLessEqual(len(got), 1)
        self.assertTrue(all(w == 200 for _, w in got))

    def test_budget_and_missing(self):
        self.assertEqual(light.ensure('foto/UA-0001/001.jpg', (480, 960), [1]), [])
        self.assertEqual(light.ensure('foto/UA-0001/none.jpg', (480,), [10]), [])

    def test_broken_original_never_raises(self):
        (light.VIDEO/'foto/UA-0001/bad.jpg').write_bytes(b'not a picture')
        self.assertEqual(light.ensure('foto/UA-0001/bad.jpg', (480,), [10]), [])

    def test_page_with_real_copies(self):
        page = '<a class="catalog-photo" href="UA-0001.html"><img src="https://www.uaart.com.ua/video/foto/UA-0001/001.jpg" alt="x"></a>'
        out = light.apply(page)
        self.assertIn('/video/opt/w/foto_UA-0001_001-480.webp 480w, /video/opt/w/foto_UA-0001_001-960.webp 960w', out)
        self.assertEqual(light.remove(out), page)


if __name__ == '__main__':
    unittest.main()
