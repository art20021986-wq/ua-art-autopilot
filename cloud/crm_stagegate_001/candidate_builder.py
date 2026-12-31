"""Build the CRM-STAGEGATE-001 candidate from the installed owner/manager CRM page.

Owner request 2026-12-29 («после документов загруженных, не фотографий, появляется весь список редактирования дальнейшего
маршрута. После 2 видов действий: Оплата, предоплата и документы. Пока этих пунктов не будет, дальнейшие типы редактирования
невозможны»): the «📍 Маршрут и этапы» section of the order card (S.s1b, ordcard-v1) is currently gated on the car being in a
container. Re-gate it on TWO conditions — advance confirmed (o.paid>0) AND documents uploaded (o.docs non-empty): until both
hold the stage-editing stays locked with a note showing which condition is still missing; once both hold it shows the stages
(stageBlock) exactly as before. One surgical anchor-based replacement of the single gate line (marker /*stagegate-v1*/). No
new data, server module or CRM write. The two-folders split (deliv2-v1), route-type rename (routetype-v1), money (moneyui-v1),
documents (docsui-v1), route editor (routeui-v1) and the CRM shell stay. Only video/logistika_work.html is rebuilt.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: '865653c1eeeba3fe2b70245f73e7608751e16b5719b3deb68b674d9d2db561c9'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'stagegate-v1'

_ANCHOR_GATE = ' if(c)h+=stageBlock(c,true); else h+=\'<div class="nb">Авто ещё не в контейнере — этапы появятся после формирования контейнера.</div>\';'
_GATE = ' var _adv=o.paid>0,_docs=(o.docs&&o.docs.length>0);/*stagegate-v1*/ if(!_adv||!_docs){h+=\'<div class="nb">🔒 Дальнейший маршрут откроется после двух условий: подтверждён аванс\'+(_adv?\' ✓\':\'\')+\' и загружены документы\'+(_docs?\' ✓\':\'\')+\'.</div>\';} else if(c){h+=stageBlock(c,true);} else {h+=\'<div class="nb">Аванс и документы есть ✓ — этапы появятся, как только авто попадёт в контейнер.</div>\';}'

EDITS = (
    (_ANCHOR_GATE, _GATE),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The order card «📍 Маршрут и этапы» section gated on advance confirmed AND documents uploaded."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*stagegate-v1*/') == 1,
        'gate_two_conditions': out.count('var _adv=o.paid>0,_docs=(o.docs&&o.docs.length>0)') == 1,
        'lock_note': out.count('🔒 Дальнейший маршрут откроется после двух условий') == 1,
        'stageblock_kept': out.count('h+=stageBlock(c,true)') == 1,
        'old_container_gate_gone': 'этапы появятся после формирования контейнера' not in out,
        # retention of everything this change must leave intact:
        'ordcard_kept': out.count('ordcard-v1') == 1,
        'deliv2_kept': out.count('deliv2-v1') == 1,
        'routetype_kept': out.count('routetype-v1') == 1,
        'money_kept': out.count('moneyui-v1') == 1 and out.count('function payCard(o)') == 1,
        'docsui_kept': out.count('docsui-v1') == 1 and out.count('function docList(o)') == 1,
        'routeui_kept': out.count('routeui-v1') == 1 and out.count('function routeEditor(o)') == 1,
        'sitebtn_kept': out.count('sitebtn-v1') == 1,
        'crmfull_kept': out.count('crmfull-v1') == 1,
        'clients_live_kept': out.count('clients-live-v1') == 1,
    }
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
