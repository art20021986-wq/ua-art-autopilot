"""Build the AUTOSEARCH-005 candidate from the installed AUTOSEARCH-004 files (receipt AUTOSEARCH4-INSTALL-20261129).

Owner 29.11: «Александр… просто должен заходить и делать свои дела, оформлять заявки. В бота CRM его вносить не нужно»;
«все должны зайти по одинаковым условиям: номер телефона и пароль». Two files change:
- ua_site_managers_join.py: PREAPPROVED (HMAC of the phone keyed by the shared password -> name) and preapproved(): the
  first correct login creates the manager record with the shared password;
- ua_auction_web.py: _verify() asks preapproved() when neither a client nor a manager matched.
Nothing else changes.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_site_managers_join.py', 'ua_auction_web.py')
# Installed by AUTOSEARCH4-INSTALL-20261129 (receipt code_sha256); any other version stops the build.
SOURCE_SHA256 = {
    'ua_site_managers_join.py': '83c47b3d3e8adc1677d40265b69c1d5bc4c9b33e4792872321f82410b7349758',
    'ua_auction_web.py': '88b76870f3c441ff208eeb351fc9bfe8d8968718eba89f5d503262a7e9a07a47',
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
