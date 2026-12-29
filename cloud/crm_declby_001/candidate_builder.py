"""Build the CRM-DECLBY-001 candidate from the installed owner/manager CRM page.

Owner request 2026-12-29 (задача 7: «там должно быть, кто зафиксировал эту предоплату, написано, какой управляющий»):
the pending-declared row in the order card's «💳 Оплата» block (payCard, moneyui-v1) shows the date and amount but not
WHO recorded it. The server release stage 1 (crm_server_001) now returns the declarer name as `x.by` on each pending
item; this surfaces it in the row: «<date> · <amount> $ · внёс <manager name>». One surgical anchor-based replacement
(marker /*declby-v1*/). No logic/data/server change; every other screen, block and marker stays. Only
video/logistika_work.html is rebuilt.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: 'd2eb81632474a87fb272c11ce2d972e23dbafdfacf3d42a7d1ba78e55a393627'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'declby-v1'

# markers already live on the page — all must survive the patch unchanged
_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1', 'live-v1',
         'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'routetype-v1', 'routeui-v1', 'sitebtn-v1', 'stagegate-v1')

_ANCHOR = '+money(x.amount)+\' $</span><i class="x" data-deldecl="\''
_NEW = '+money(x.amount)+\' $\'+(x.by?\' · внёс \'+esc(x.by):\'\')/*declby-v1*/+\'</span><i class="x" data-deldecl="\''

EDITS = (
    (_ANCHOR, _NEW),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """Show the declarer name on each pending-declared row of the order card's payment block."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*declby-v1*/') == 1,
        'declarer_shown': out.count("(x.by?' · внёс '+esc(x.by):'')") == 1,
        'deldecl_kept': out.count('data-deldecl="') == 1,
        'paycard_kept': out.count('function payCard(o)') == 1,
    }
    for m in _KEEP:
        checks['keep_' + m] = out.count(m) == live.count(m) and live.count(m) >= 1
    if not all(checks.values()):
        raise ValueError('PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[TARGET] = page(source[TARGET].decode('utf-8')).encode('utf-8')
    return candidate
