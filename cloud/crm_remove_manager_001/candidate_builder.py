"""Build the CRM-REMOVE-MANAGER-001 candidate from the installed files.

Owner 26.12 (direct «Да» in session chat, repeated): «удали эту страничку полностью, оставь кабинет CRM». The staff
manager/owner web cabinet shown inside «Мій кабінет» — the ua-manager-v13 layer: nav «👥 Люди · 🔎 Автопідбір ·
🗂 Клієнти та групи» + the dark «ВЛАДЕЛЕЦ» card + the staff people/clients sections — is taken off video/kabinet.html
byte for byte and NOTHING is put back. Every other layer stays untouched: the client «Мій кабінет», the «Оформити
доставку» logistics form, mirror-v4, search/Автопідбір, join, ref and the newstyle-client styling. No server module,
CRM write or client record changes — only the one static page is rebuilt.
"""
import hashlib
from pathlib import Path

import page_strip

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    CABINET: '81007d0999b8a2c03abe94cbfa8e11ae0729212fbf5c33739ea0d015d978fbf1',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The new «Мій кабінет»: the live one with the manager layer stripped and nothing added back."""
    return page_strip.strip(live)


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate
