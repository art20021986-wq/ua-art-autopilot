"""Build the INVITE-PENDING-001 candidate from the installed ua_client_invite.py (CABINET-FIX-001 stage 3).

Owner 07.12 («Первое, да…», event 7a2a892d): a client who joined (by any way) was listed three times in «⏳ Ще не
увійшли» — one row per unused invite. pending() now gives one row per phone (the latest invite) and leaves out phones
that are already site clients. Replaced ua_client_invite.py only.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_client_invite.py',)
NEW = ()
SOURCE_SHA256 = {'ua_client_invite.py': '9fcd8afe58f9c3cbe6808f0529a6dd439f8979f4f3a3b4cec10a10cfb4374981'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    return {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
