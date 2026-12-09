"""PERF-CWV-002 candidate: the inject wrapper and the revision on copies of the installed sources."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

import candidate_builder as builder

HERE = Path(__file__).resolve().parent
INJECT = b'''"""Inject."""
def inject_html(source):
    return source

# CHAT-BRAND-001
_ua_brand_base_inject = inject_html
def inject_html(source):
    return _ua_brand_base_inject(source)
'''
SEO = b"x = 1\nSEO_REVISION = 'PERF-CWV-001'\ny = 2\n"
OWN = (HERE/'fixtures/ua_own_strip.py.txt').read_bytes()


def loaded(source, name):
    """The built source as a module, from a temporary file."""
    folder = tempfile.TemporaryDirectory()
    path = Path(folder.name)/(name + '.py')
    path.write_bytes(source)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module._folder = folder
    return module


class Candidate(unittest.TestCase):
    def build(self):
        return builder.build({'site_ge_inject.py': INJECT, 'ua_seo_metadata.py': SEO, 'ua_own_strip.py': OWN}, {})

    def test_files(self):
        out = self.build()
        self.assertEqual(sorted(out), ['site_ge_inject.py', 'ua_light_photo.py', 'ua_own_strip.py', 'ua_seo_metadata.py'])
        self.assertEqual(out['ua_light_photo.py'], (HERE/'ua_light_photo.py').read_bytes())
        for name, value in out.items():
            compile(value, name, 'exec')

    def test_wrapper_last_and_calls_module(self):
        text = self.build()['site_ge_inject.py'].decode()
        self.assertTrue(text.startswith(INJECT.decode().rstrip('\n')))
        self.assertTrue(text.endswith(builder.INJECT_TAIL))
        module = loaded(text.encode(), 'built_site_ge_inject')
        import ua_light_photo
        page = '<a class="catalog-photo" href="x"><img src="/video/foto/UA-0001/001.jpg"></a>'
        original = ua_light_photo.ensure
        ua_light_photo.ensure = lambda r, w, b: [('/video/opt/w/a-%d.webp' % x, x) for x in w]
        try:
            self.assertIn('data-ua-light="1"', module.inject_html(page))
        finally:
            ua_light_photo.ensure = original

    def test_revision_only(self):
        self.assertEqual(self.build()['ua_seo_metadata.py'], b"x = 1\nSEO_REVISION = 'PERF-CWV-002'\ny = 2\n")

    def test_own_strip_one_line(self):
        new = self.build()['ua_own_strip.py'].decode()
        old = OWN.decode()
        self.assertEqual(new.replace(builder.OWN_STRIP_NEW, builder.OWN_STRIP_OLD), old)
        self.assertEqual(new.count('ua_light_photo.apply(render('), 1)

    def test_own_strip_output_gets_copies(self):
        import ua_light_photo
        module = loaded(self.build()['ua_own_strip.py'], 'built_ua_own_strip')
        card = ('<a class="kt-item kt-own" href="x"><span>l</span><img src="https://www.uaart.com.ua/video/foto/'
                'UA-0001/001.jpg" width="240"></a>')
        module.render = lambda own, ticker: card
        module.cars = lambda page, catalog, collect: []
        module._modules = lambda root: (None, None, None)
        import tempfile, pathlib
        with tempfile.TemporaryDirectory() as root:
            (pathlib.Path(root)/'video').mkdir()
            (pathlib.Path(root)/'video/katalog.html').write_text('x')
            original = ua_light_photo.ensure
            ua_light_photo.ensure = lambda r, w, b: [('/video/opt/w/a-%d.webp' % x, x) for x in w]
            try:
                self.assertIn('data-ua-light="1"', module.build(root))
            finally:
                ua_light_photo.ensure = original

    def test_refuses_twice_or_unexpected(self):
        once = self.build()
        with self.assertRaisesRegex(ValueError, 'ALREADY_APPLIED'):
            builder.build({'site_ge_inject.py': once['site_ge_inject.py'], 'ua_seo_metadata.py': SEO}, {})
        with self.assertRaisesRegex(ValueError, 'REVISION'):
            builder.build({'site_ge_inject.py': INJECT, 'ua_seo_metadata.py': b'no revision'}, {})
        with self.assertRaisesRegex(ValueError, 'INJECT_MISSING'):
            builder.build({'site_ge_inject.py': b'x = 1', 'ua_seo_metadata.py': SEO}, {})
        with self.assertRaisesRegex(ValueError, 'LIVE_MODULE_UNEXPECTED'):
            builder.build({'site_ge_inject.py': INJECT, 'ua_seo_metadata.py': SEO, 'ua_own_strip.py': OWN + b'#'}, {})


if __name__ == '__main__':
    unittest.main()
