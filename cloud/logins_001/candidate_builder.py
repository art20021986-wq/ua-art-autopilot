"""Build the LOGINS-001 candidate from the installed sources: exact edits of ua_site_managers_join.py (edit_join.py).
The installed file must be the AUTOSEARCH-008 one; ua_site_managers.py and ua_site_roles.py pinned. No other change."""
import hashlib
from pathlib import Path

import edit_join
from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = (edit_join.NAME,)
LIVE_SHA256 = {edit_join.NAME: '9f3ffecd7cbe0d045843ef8f6ea6beb2eebdc569ba3a2be1b26e594cefe89ed8'}
DEPENDENCY_SHA256 = {
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
    'ua_site_roles.py': '13ff282999eaf9e44ac5e31fbedfe459e36289ae5c2b06b2d611f6d0d176a784',
}


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {edit_join.NAME: edit_join.build(source[edit_join.NAME])}
    candidate.update({name: (HERE / name).read_bytes() for name in NEW_MODULES})
    return candidate
