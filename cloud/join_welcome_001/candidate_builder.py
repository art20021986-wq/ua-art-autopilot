"""Build the JOIN-WELCOME-001 candidate from the live «Мій кабінет» (after JOIN-TEXT-001).

Owner 07.12 («Да» to picture 99-CABINET-WELCOME): after the sign-in by an invite the client lands in the cabinet at once
(no «Ви підтверджені» screen), «👋 Ласкаво просимо, <ім'я>!» with «Ваша група в Telegram вже створена…» on top, and the
Telegram group opens by itself (tg://join).
- video/kabinet.html only: join-v3 taken off byte for byte (page_strip), join-v4 put in; other layers stay.
"""
import hashlib

import cabinet_join
import page_strip

CABINET = 'video/kabinet.html'
REPLACED, NEW = (), ()
SOURCE_SHA256 = {CABINET: '194002f75b5ffdab36f24540cd7c5b24518525a2d3c58d7ad9b755d46d28599b'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    return cabinet_join.apply(page_strip.strip(live))


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    return {CABINET: page(source[CABINET].decode('utf-8')).encode('utf-8')}
