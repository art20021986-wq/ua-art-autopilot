"""Build the CABINET-FIX-001 «Роздріб слева» candidate from the live «Мій кабінет» (after stage 3).

Owner 01.12 (through the coordinator, then «По роздребу опт первая да», mockup 85): in «➕ Новий клієнт» «🙋 Роздріб» on
the left and chosen at once, «🤝 Опт» on the right; the same order in «🗂 Клієнти та групи» and in «✏».
- video/kabinet.html only: v8 and mirror-v3 taken off byte for byte (page_strip), v9 and mirror-v4 put in; the Google
  layer (join-v1) stays. Nothing else changes.
"""
import hashlib

import cabinet_manager
import cabinet_mirror
import page_strip

CABINET = 'video/kabinet.html'
REPLACED, NEW = (), ()
SOURCE_SHA256 = {CABINET: '6163474972fd8d3c4eb01bd2081fd96da2074936bd32656aeb05599eca5c34e1'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    return cabinet_mirror.apply(cabinet_manager.cabinet(page_strip.strip(live)))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    return {CABINET: page(source[CABINET].decode('utf-8')).encode('utf-8')}
