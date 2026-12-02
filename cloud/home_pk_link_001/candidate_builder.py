"""Build the HOME-PK-LINK-001 candidate from the installed sources: the new ua_home_pk_link.py, site_ge_inject.py with a
tail that passes every written page through it last (pinned to the hash read by two read-only probes, 29.11 and
PIDKLUCH-PROBE-20261201), and the static home pages (video/, site/ when present) with the link, as the writers will
produce them. The home page code of session 50 (ua_home_blocks.py, ua_own_strip.py) is not changed."""
import hashlib
import importlib.util
from pathlib import Path

import edits
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
MODULES = (edits.INJECT,)
PAGES = ('video/index.html', 'site/index.html')
LIVE_SHA256 = {edits.INJECT: '4062bb297edfe3bf21cb85f4570cc92682f12dea4aa4aa13560b8f9987b2c44f'}
DEPENDENCY_SHA256 = {}


def link_module():
    spec = importlib.util.spec_from_file_location('ua_home_pk_link_candidate', HERE / 'ua_home_pk_link.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def targets(root):
    return MODULES + tuple(name for name in PAGES if (Path(root) / name).is_file())


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {edits.INJECT: edits.inject(source[edits.INJECT])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    apply = link_module().apply
    for name, value in source.items():
        if name.endswith('.html'):
            page = apply(value.decode('utf-8')).encode('utf-8')
            if page != value:
                candidate[name] = page
    if 'video/index.html' not in candidate:
        raise ValueError('HOME_NOT_CHANGED')
    return candidate
