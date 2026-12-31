# -*- coding: utf-8 -*-
"""Build the CRM-RORODEST-FRONT candidate — video/logistika_work.html only (owner 2026-12-31).

Expose the four «Куда · Украина» route points on the manager Ro-Ro card and add the governance note the owner asked for.
Three surgical anchor-based edits (marker rorodest-front-v1) on the CURRENT live page (post saybtn-v2):

  A. «Куда · Украина» pills: odesa/kyiv  ->  odesa, terminal_odesa, kyiv, terminal_vinnytsia (matches the backend store
     DESTS and the web DEST_UK Ukrainian labels installed by CRM-RORODEST-001).
  B. city(d): map the two new codes to their display names for the route line (terminal_odesa / terminal_vinnytsia).
  C. add a note at the bottom of the route editor: «⚠ Маршрут меняет только управляющий. Клиент маршрут не меняет.»

The route editor is already staff-only (clients never see routeEditor), so this only makes the existing rule visible.
The built inline JS is node --check'd. saybtn-v2 (date + «Сообщить»), money, documents, photos and the CRM shell are
untouched. REQUIRES the CRM-RORODEST-001 backend (store DESTS with the two terminals) to be live first, otherwise the
store rejects the new dest codes.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
# the CURRENT installed page (post saybtn-v2); verified byte-identical to the live PA file.
SOURCE_SHA256 = {TARGET: '582205741bf03b91033fda9225e4f6970cd20bbe37d7f95c0f0ba7f6bd857d6f'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'rorodest-front-v1'

# markers that must survive unchanged (saybtn-v2 date work included)
_KEEP = ('clients-live-v1', 'clisearch-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1',
         'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-order-v1', 'roro-stages-v1', 'roroundo-v1', 'routetype-v1',
         'routeui-v1', 'saybtn-v1', 'saybtn-v2', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageopen-v1',
         'stageupdf-v1')

# EDIT A — four «Куда · Украина» destination pills (was two)
_EA_OLD = 'rpills(o.id,"dest",[["odesa","Одесса"],["kyiv","Киев"]])'
_EA_NEW = ('rpills(o.id,"dest",[["odesa","Одесса"],["terminal_odesa","Таможенный терминал Одесса"],'
           '["kyiv","Киев"],["terminal_vinnytsia","Таможенный терминал Винница"]])')

# EDIT B — city(d) resolves the two new codes for the route line (default stays Одесса)
_EB_OLD = 'function city(d){return d==="kyiv"?"Киев":"Одесса";}'
_EB_NEW = ('function city(d){return d==="kyiv"?"Киев":d==="terminal_odesa"?"Таможенный терминал Одесса":'
           'd==="terminal_vinnytsia"?"Таможенный терминал Винница":"Одесса";}/*rorodest-front-v1*/')

# EDIT C — governance note at the bottom of the (staff-only) route editor
_EC_OLD = 'Каждое изменение уходит клиенту.</div>\';}'
_EC_NEW = ('Каждое изменение уходит клиенту.</div>\'+\'<div class="nb" style="margin-top:6px;color:#b45309">'
           '<b>⚠ Маршрут меняет только управляющий. Клиент маршрут не меняет.</b></div>\';}/*rorodest-front-v1*/')

EDITS = ((_EA_OLD, _EA_NEW), (_EB_OLD, _EB_NEW), (_EC_OLD, _EC_NEW))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:40]))
        out = out.replace(old, new, 1)
    checks = {
        'mark2': out.count('/*rorodest-front-v1*/') == 2,
        'dest_pills_4': (out.count('["terminal_odesa","Таможенный терминал Одесса"]') == 1
                         and out.count('["terminal_vinnytsia","Таможенный терминал Винница"]') == 1),
        'old_2pills_gone': out.count('rpills(o.id,"dest",[["odesa","Одесса"],["kyiv","Киев"]])') == 0,
        'city_terminal_odesa': out.count('d==="terminal_odesa"?"Таможенный терминал Одесса"') == 1,
        'city_terminal_vinnytsia': out.count('d==="terminal_vinnytsia"?"Таможенный терминал Винница"') == 1,
        'old_city_gone': out.count('function city(d){return d==="kyiv"?"Киев":"Одесса";}') == 0,
        'note_added': out.count('⚠ Маршрут меняет только управляющий. Клиент маршрут не меняет.') == 1,
        # saybtn-v2 date work stays intact
        'saybtn_v2_kept': out.count('/*saybtn-v2*/') == 2,
        'datein_kept': out.count('function dateIn(id,k,val){') == 1,
        'datein_in_card': out.count('dateIn(o.id,k,done)') == 1,
        'say_sends_at': out.count('at:_sdv') == 1,
        'saybtn_v1_kept': out.count('/*saybtn-v1*/') == 2,
        'notify_act_kept': out.count('order_stage_notify') == 1,
        'routeEditor_def': out.count('function routeEditor(o){') == 1,
        'routesave_kept': out.count('data-route-save="') == 1,
        'city_used_in_line': out.count('s.dest?city(s.dest):') == 1,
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
