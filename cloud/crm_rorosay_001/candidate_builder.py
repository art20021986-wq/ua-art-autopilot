# -*- coding: utf-8 -*-
"""Build the CRM-ROROSAYBTN-001 candidate — video/logistika_work.html only (owner 2026-12-31).
On the per-order Ro-Ro card (roroOrderBlock) add a green «🔔 Сообщить» button next to «Добавить фото/видео»: pressing it
(after a confirm) calls the backend action order_stage_notify, which publishes the stage (sets its date) AND notifies the
client with that stage's photos/videos. The manual «Сохранить дату» row (osdrow call) is REMOVED — the stage's date now
appears once it is published via «Сообщить» (the existing done-date «sd» line). Nothing sends until the owner presses.
Also renames the Ro-Ro stage #2 label from «Прибытие · <порт>» to «<порт> · Выезд из порта, доставка в Одессу»
(owner 2026-12-31), on both the per-order card and the container view, keeping the europort variable.
Five surgical anchor-based edits (marker saybtn-v1); the built inline JS is node --check'd. The container route,
money, documents, route editor and the CRM shell are untouched. Requires the CRM-RORONOTIFY-001 backend
(web action order_stage_notify + client text kind rorostage) to be live first.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
# the CURRENT installed page (post CRM-ROROPERORDER-001 card); verified byte-identical to the PA file.
SOURCE_SHA256 = {TARGET: '09826cf87ee39a9ada9ea35a05b3acc7e0fdc2dafa1a2d1b6863fb33956dc243'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'saybtn-v1'

# markers that must survive unchanged (one surgical edit set must not disturb anything else on the page)
_KEEP = ('clients-live-v1', 'clisearch-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1',
         'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-order-v1', 'roro-stages-v1', 'roroundo-v1', 'routetype-v1',
         'routeui-v1', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageopen-v1', 'stageupdf-v1')

# EDIT 1 — define the sayBtn helper just before roroOrderBlock
_E1_OLD = 'function roroOrderBlock(o,editable){'
_E1_NEW = ('function sayBtn(id,k){return \'<div class="ad" style="flex:1;min-width:130px;'
           'background:linear-gradient(180deg,#2e8b57,#1f6b41)" data-say="\'+id+\'-\'+k+\'">\U0001f514 '
           '\u0421\u043e\u043e\u0431\u0449\u0438\u0442\u044c</div>\';}/*saybtn-v1*/\n'
           'function roroOrderBlock(o,editable){')

# EDIT 2 — in the card, put «Добавить фото/видео» and «Сообщить» side by side; drop the «Сохранить дату» (osdrow) row
_E2_OLD = 'addBtn("order="+o.id,k)+osdrow(o.id,k,done||\'\',true)'
_E2_NEW = ('\'<div style="display:flex;gap:8px;flex-wrap:wrap">\'+addBtn("order="+o.id,k)+sayBtn(o.id,k)+\'</div>\'')

# EDIT 3 — click handler for «Сообщить»: confirm, then publish+notify the stage via order_stage_notify
_E3_OLD = 'var osv=el.closest("[data-osdsave]");if(osv){'
_E3_NEW = ('var _say=el.closest("[data-say]");if(_say){var _sk=_say.getAttribute("data-say").split("-");'
           'if(confirm("\u0421\u043e\u043e\u0431\u0449\u0438\u0442\u044c \u043a\u043b\u0438\u0435\u043d\u0442\u0443?")){'
           'act("order_stage_notify",{id:+_sk[0],stage:+_sk[1]},"\U0001f514 '
           '\u0421\u043e\u043e\u0431\u0449\u0435\u043d\u043e \u043a\u043b\u0438\u0435\u043d\u0442\u0443");}return;}/*saybtn-v1*/'
           'var osv=el.closest("[data-osdsave]");if(osv){')

# EDIT 4 — per-order Ro-Ro card, stage #2 label: «Прибытие · <порт>» -> «<порт> · Выезд из порта, доставка в Одессу»
# (owner 2026-12-31). The europort variable is kept, so Варна renders exactly the approved text.
_E4_OLD = '[3,"Прибытие · "+(o.europort||"порт ЕС")]'
_E4_NEW = '[3,(o.europort||"порт ЕС")+" · Выезд из порта, доставка в Одессу"]'

# EDIT 5 — container Ro-Ro view: same stage #2 label, kept consistent with the order card
_E5_OLD = '"2. Прибытие · "+(_o.europort||"порт ЕС")'
_E5_NEW = '"2. "+(_o.europort||"порт ЕС")+" · Выезд из порта, доставка в Одессу"'

EDITS = ((_E1_OLD, _E1_NEW), (_E2_OLD, _E2_NEW), (_E3_OLD, _E3_NEW), (_E4_OLD, _E4_NEW), (_E5_OLD, _E5_NEW))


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
        'saybtn_mark2': out.count('/*saybtn-v1*/') == 2,
        'saybtn_def': out.count('function sayBtn(id,k){') == 1,
        'say_handler': out.count('el.closest("[data-say]")') == 1,
        'notify_act': out.count('act("order_stage_notify",{id:+_sk[0],stage:+_sk[1]}') == 1,
        'say_button_in_card': out.count('sayBtn(o.id,k)') == 1,
        'addbtn_in_card': out.count('addBtn("order="+o.id,k)') == 1,
        'osdrow_call_removed': out.count("osdrow(o.id,k,done||''") == 0,
        'mark4': out.count('/*roro-order-v1*/') == 4,
        'roroOrderBlock_def': out.count('function roroOrderBlock(o,editable){') == 1,
        'callsite_roro': out.count('if(o.route_type==="Ro-Ro"){h+=roroOrderBlock(o,true);') == 1,
        'stageblock_kept': out.count('function stageBlock(c,editable){') == 1,
        'container_loop_kept': out.count('for(var k=1;k<=9;k++)') == 1,
        'osd_handler_kept': out.count('var osv=el.closest("[data-osdsave]");if(osv){') == 1,
        'stage2_newtext': out.count('+" · Выезд из порта, доставка в Одессу"') == 2,
        'stage2_order_old_gone': out.count('[3,"Прибытие · "+(o.europort') == 0,
        'stage2_cont_old_gone': out.count('"2. Прибытие · "+(_o.europort') == 0,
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
