"""Build the JOIN-TEXT-001 candidate from the live «Мій кабінет» (after INVITE-PHONE-001).

Owner 06.12 («Да» to picture 99-CABINET-GROUP): after the sign-in the client reads «Ми створили для вас групу в Telegram
«…». Зайдіть у неї — уся подальша робота ведеться там: підбір авто, аукціони та зв’язок з менеджером.»
- video/kabinet.html only: join-v2 taken off byte for byte (page_strip), join-v3 put in; other layers stay.
"""
import hashlib

import cabinet_join
import page_strip

CABINET = 'video/kabinet.html'
REPLACED, NEW = (), ()
SOURCE_SHA256 = {CABINET: 'b8646c4458a8bfa3a24b240be8fc34a93a494f476b4a62a0b0d1909654e9082e'}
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
