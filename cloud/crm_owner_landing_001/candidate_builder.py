"""Build the CRM-OWNER-LANDING-001 candidate from the installed files.

Owner 26.12 (direct words in the session chat): «когда я захожу под телефоном и паролем … должен сразу
открываться владелец», «Я должен открывать кабинет владельца сразу», «В свой личный кабинет я зайду, как и в
другие кабинеты любого пользователя». On login a staff/owner account must land straight on the owner CRM
cabinet (video/logistika_work.html), not on the client «Мій кабінет». The approved click-prototype crm_proto_001
confirms it: the owner role opens «Кабінет CRM» (home_owner) — never a client cabinet.

The fix is one surgical point inside the ua-logist-entry layer's init(): right after the staff flag is finalised,
a staff visitor is redirected (location.replace) to WORK = video/logistika_work.html. Non-staff clients keep the
client «Мій кабінет» exactly as it is. Only the one static page video/kabinet.html is rebuilt — no server module,
no CRM write, no client record changes. The removed manager layer stays removed (this is built on ec66cdf4).
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    CABINET: 'ec66cdf4128c879862ad349d705d53986921b5666dfd1d9ce9671019e2c9d59e',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)

# The unique point in the ua-logist-entry init(): the staff flag is finalised (acting-as-client already honoured),
# then the data is stored and drawn. We insert the staff redirect between the two.
ANCHOR = 'if(x[1]&&x[1].client&&x[1].client.acting)d.staff=false;D=d;draw();'
PATCHED = ('if(x[1]&&x[1].client&&x[1].client.acting)d.staff=false;'
           'if(d.staff){location.replace(WORK)/*ownerland-v1*/;return;}'
           'D=d;draw();')
MARK = 'ownerland-v1'


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The new «Мій кабінет»: on login staff goes straight to the owner CRM cabinet; clients are unchanged."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    n = live.count(ANCHOR)
    if n != 1:
        raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
    out = live.replace(ANCHOR, PATCHED, 1)
    if out.count(MARK) != 1 or 'location.replace(WORK)' not in out:
        raise ValueError('PATCH_FAILED')
    return out


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[CABINET] = page(source[CABINET].decode('utf-8')).encode('utf-8')
    return candidate
