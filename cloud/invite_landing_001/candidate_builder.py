"""Build the INVITE-LANDING-001 candidate from the live «Мій кабінет» (after REFERRAL-001 stage 1).

Owner 01.12 (through the coordinator; reference «ОСОБИСТЕ ЗАПРОШЕННЯ» «да»): a friend opening kabinet.html?i=<code>
sees the branded invite page with the real Google sign-in (code kept), Apple «скоро», the live auctions count and a
branded «Запрошення недійсне або прострочене»; normal sign-in unchanged.
- video/kabinet.html only: join-v1 taken off byte for byte (page_strip), join-v2 put in; manager-v10, mirror-v4,
  search-v1 and ref-v1 stay. Nothing else changes.
"""
import hashlib

import cabinet_join
import page_strip

CABINET = 'video/kabinet.html'
REPLACED, NEW = (), ()
SOURCE_SHA256 = {CABINET: 'd8f4b32ec3ec3a1b7832453c20f4e03927973ba8d6880aa929e8f509ebd4567f'}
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
