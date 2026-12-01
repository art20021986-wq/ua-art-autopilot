"""Build the GOOGLE-ID-001 candidate: one new file, the owner's Google Client ID (not a secret).

Owner 01.12 (chat 51): «давай подключать идентификацию»; the Client ID of his web client «Автопилот UA ART» (screenshot;
checked with Google: the client exists), with https://www.uaart.com.ua added to its JavaScript origins. ua_google_id
reads it on every request: no code change, the Google button appears on the invite page and under the login.
- new: auction_clients/google_client_id.txt (644).
Nothing else changes.
"""
import hashlib
import re

from release_constants import CLIENT_ID

NAME = 'auction_clients/google_client_id.txt'
NEW = (NAME,)
SOURCE_SHA256 = {}
DEPENDENCY_SHA256 = {'ua_google_id.py': 'a2cef7025ffffd2c95efb5311c23dd9a800bcdf621fc306a681b039d19c2148e'}
SOURCE_FILES = ()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def build(source, dependencies):
    for name, digest in DEPENDENCY_SHA256.items():
        if _sha(dependencies[name]) != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    if not re.fullmatch(r'[0-9]+-[0-9a-z]+\.apps\.googleusercontent\.com', CLIENT_ID):
        raise ValueError('CLIENT_ID')
    return {NAME: CLIENT_ID.encode() + b'\n'}
