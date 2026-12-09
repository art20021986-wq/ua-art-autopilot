"""Build the PERF-CWV-002 candidate (owner «да» 2026-12-09: light WebP copies of the car photos).

- ua_light_photo.py (new): the catalogue photos, the card's main photo and the card's thumbnails get a srcset of WebP
  copies in video/opt/w/ (made from the originals, at most MAX_NEW per page write); src and the originals stay as they are.
- site_ge_inject.py: a wrapper appended at the end, so every page writer (cards, catalogue) uses it.
- ua_own_strip.py (hourly writer of the home strip of our cars, video/home/own.html): its build() passes the strip
  through the same module (the live HOME-BLOCKS-002 copy only, by hash).
- ua_seo_metadata.py SEO_REVISION: the CRM sync republishes every card once, which makes the copies and the srcset.
No page is written by the install itself; texts, links, photos and CRM data do not change.
"""
import hashlib
from pathlib import Path
import re

HERE = Path(__file__).resolve().parent
NEW_MODULES = ('ua_light_photo.py',)
TAG = 'PERF-CWV-002'
REVISION = re.compile(r"^SEO_REVISION = '[A-Z0-9-]+'$", re.M)
NEW_REVISION = "SEO_REVISION = '%s'" % TAG
INJECT_TAIL = ("\n\n# PERF-CWV-002: light WebP copies (srcset) for the catalogue and card gallery photos.\n"
               "_ua_light_photo_base_inject = inject_html\n"
               "def inject_html(source):\n"
               "    import ua_light_photo\n"
               "    return ua_light_photo.apply(_ua_light_photo_base_inject(source))\n")
EDITS = ('site_ge_inject.py', 'ua_seo_metadata.py', 'ua_own_strip.py')
# The installed home strip writer this release edits (HOME-BLOCKS-002; read by PERF-CWV-PROBE-20261209).
OWN_STRIP_SHA256 = '7a948e97dd18a987d75e6e6a176c814fd97870c6d4426069925cae5a4364f107'
OWN_STRIP_OLD = '    return render(cars(page, catalog, collect), ticker)\n'
OWN_STRIP_NEW = ('    import ua_light_photo  # PERF-CWV-002: light WebP copies of the strip photos\n'
                 '    return ua_light_photo.apply(render(cars(page, catalog, collect), ticker))\n')
DEPENDENCY_SHA256 = {}


def sha(value):
    return hashlib.sha256(value).hexdigest()


def targets(root):
    """Existing files the candidate replaces (the new module is added beside them)."""
    return EDITS


def edit(name, value):
    text = value.decode('utf-8')
    if TAG in text or 'ua_light_photo' in text:
        raise ValueError('PERF_PHOTO_ALREADY_APPLIED:' + name)
    if name == 'ua_own_strip.py':
        if sha(value) != OWN_STRIP_SHA256 or text.count(OWN_STRIP_OLD) != 1:
            raise ValueError('PERF_PHOTO_LIVE_MODULE_UNEXPECTED:' + name)
        return text.replace(OWN_STRIP_OLD, OWN_STRIP_NEW).encode('utf-8')
    if name == 'site_ge_inject.py':
        if 'def inject_html(' not in text:
            raise ValueError('PERF_PHOTO_INJECT_MISSING')
        return (text.rstrip('\n') + INJECT_TAIL).encode('utf-8')
    if len(REVISION.findall(text)) != 1:
        raise ValueError('PERF_PHOTO_REVISION')
    return REVISION.sub(NEW_REVISION, text).encode('utf-8')


def build(source, dependencies):
    """{name: new bytes}."""
    result = {name: (HERE/name).read_bytes() for name in NEW_MODULES}
    for name, value in source.items():
        result[name] = edit(name, value)
    return result


def is_page(name):
    return False
