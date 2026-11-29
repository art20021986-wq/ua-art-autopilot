"""Build the AUCTION-SEO-001 candidate from the installed sources: the new ua_auction_schema.py; ua_seo_sitemap.py with
japan.html and usa.html; ua_korea_ru.py with the JSON-LD tail; and the static auction pages (korea, japan, usa in video/
and site/ when present) with their JSON-LD block. The two modules must be the ones read by AUCTION-SEO-PROBE-20261129.
Visible page content does not change (checked by the preview: page without the block == live page)."""
import hashlib
import importlib.util
from pathlib import Path

import edits
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
MODULES = (edits.SITEMAP, edits.KOREA_RU)
PAGES = ('video/korea.html', 'video/japan.html', 'video/usa.html', 'site/korea.html', 'site/japan.html', 'site/usa.html')
# Read by AUCTION-SEO-PROBE-20261129 (run 21:02Z).
LIVE_SHA256 = {edits.SITEMAP: '92c3d433d4762cad3d2b46e937938963040b615553077f959d78cb3374c47f1a',
               edits.KOREA_RU: '8e561c695dacfeee21745908ea6c3f7c0bbd6746c205427f0b7712fc30ae9bf7'}
DEPENDENCY_SHA256 = {}


def schema():
    spec = importlib.util.spec_from_file_location('ua_auction_schema_candidate', HERE / 'ua_auction_schema.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def targets(root):
    return MODULES + tuple(name for name in PAGES if (Path(root) / name).is_file())


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {edits.SITEMAP: edits.sitemap(source[edits.SITEMAP]), edits.KOREA_RU: edits.korea_ru(source[edits.KOREA_RU])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    apply = schema().apply
    for name, value in source.items():
        if name.endswith('.html'):
            page = apply(value.decode('utf-8')).encode('utf-8')
            if page != value:
                candidate[name] = page
    if not any(name.endswith('.html') for name in candidate):
        raise ValueError('NO_PAGE_CHANGED')
    return candidate
