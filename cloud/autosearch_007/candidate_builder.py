"""Build the AUTOSEARCH-007 candidate from the installed files (receipts AUTOSEARCH5-INSTALL, AUTOSEARCH6-INSTALL-R2).

Owner 29.11: «пусть будет у каждого пароль разный». The shared password goes:
- ua_site_managers_join.py: no shared password, no PREAPPROVED; the CRM bot creates a manager with a personal password
  shown once; personal() gives a personal password now (deployment_remote.issue: the owner and Alexander);
- ua_auction_web.py: _verify no longer asks preapproved() (each manager has his own password).
Nothing else changes.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_site_managers_join.py', 'ua_auction_web.py')
# Installed versions (AUTOSEARCH5 and AUTOSEARCH6-R2 receipts code_sha256); any other version stops the build.
SOURCE_SHA256 = {
    'ua_site_managers_join.py': 'a8bccfc7c88d0045a7782e16e3012d7fe790daf4be2a0328a3606533d03ae4b9',
    'ua_auction_web.py': 'c237bd08b0f1401fdc41b14451a707132e2fe75cd626f4904051a7b7c2d9eff5',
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
