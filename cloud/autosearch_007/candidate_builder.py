"""Build the AUTOSEARCH-007 candidate from the installed AUTOSEARCH-005 ua_site_managers_join.py (receipt
AUTOSEARCH5-INSTALL-20261129).

Owner 29.11 («Давай, как ты сделал»): the owner logs in like Alexander, with his phone and the shared password, without
the CRM bot. One file changes: ua_site_managers_join.py gets one more PREAPPROVED entry (HMAC of the phone keyed by the
shared password -> «Артём»). Nothing else changes.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_site_managers_join.py',)
# Installed by AUTOSEARCH4-INSTALL-20261129 (receipt code_sha256); any other version stops the build.
SOURCE_SHA256 = {
    'ua_site_managers_join.py': 'a8bccfc7c88d0045a7782e16e3012d7fe790daf4be2a0328a3606533d03ae4b9',
}
DEPENDENCY_SHA256 = {
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
    'ua_auction_clients.py': 'b11af703b02c2b078db7e4bea55e95643f0c0d5a8232e259582664dbf312a797',
}
SOURCE_FILES = tuple(SOURCE_SHA256)


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    return {name: (HERE / name).read_bytes() for name in REPLACED}
