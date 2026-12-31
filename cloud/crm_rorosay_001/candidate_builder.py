# -*- coding: utf-8 -*-
"""Build the CRM-ROROSAYBTN-002 candidate — video/logistika_work.html only (owner 2026-12-31).

Return the per-stage DATE field to the Ro-Ro order card (the owner reported stage dates are mandatory). A 📅 Дата input
(class sdt, data-osdt="id-k") is rendered above «Добавить фото/видео» / «Сообщить», prefilled with the stage's date.
«Сообщить» now REQUIRES that date: it reads the input, refuses with an alert if empty, and sends it to the backend as
`at`, so the stage is published on the OWNER's chosen date and the client is notified with it (order_stage_notify already
accepts at=data.get('at')).

Three surgical anchor-based edits (marker saybtn-v2); the built inline JS is node --check'd. The saybtn-v1 button/handler,
the container route, money, documents and the CRM shell are untouched. Requires the CRM-RORONOTIFY-001 backend
(web action order_stage_notify + client text kind rorostage) to be live, and the saybtn-v1 page as the base.
(The «Таможенный терминал Одесса» destination is NOT done here — it needs a change to the byte-protected store.)
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
# the CURRENT installed page (post saybtn-v1); verified byte-identical to the live PA file.
SOURCE_SHA256 = {TARGET: '56ac412965249ac6a1fbab93ee8a68cc08da5d97c03dc0f571ed2e7a73447c6c'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'saybtn-v2'

# markers that must survive unchanged
_KEEP = ('clients-live-v1', 'clisearch-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1',
         'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-order-v1', 'roro-stages-v1', 'roroundo-v1', 'routetype-v1',
         'routeui-v1', 'saybtn-v1', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageopen-v1', 'stageupdf-v1')

# EDIT 1 — define the dateIn helper (📅 Дата input only; reuses the sdt/data-osdt input so «Сообщить» can read it)
_E1_OLD = 'function sayBtn(id,k){'
_E1_NEW = ('function dateIn(id,k,val){return \'<label class="sdl" style="display:block;margin:7px 0 3px;font-size:12px;'
           'color:#789">\U0001f4c5 \u0414\u0430\u0442\u0430 <input type="date" class="sdt" data-osdt="\'+id+\'-\'+k+\'" '
           'value="\'+((val||\'\')+\'\').slice(0,10)+\'" style="font-size:13px;padding:3px 6px;border:1px solid #cbd5e1;'
           'border-radius:6px"></label>\';}/*saybtn-v2*/\n'
           'function sayBtn(id,k){')

# EDIT 2 — render the date input above the «Добавить фото/видео» + «Сообщить» row in the card (prefilled with the stage date)
_E2_OLD = '\'<div style="display:flex;gap:8px;flex-wrap:wrap">\'+addBtn("order="+o.id,k)+sayBtn(o.id,k)+\'</div>\''
_E2_NEW = ('dateIn(o.id,k,done)+\'<div style="display:flex;gap:8px;flex-wrap:wrap">\'+addBtn("order="+o.id,k)+'
           'sayBtn(o.id,k)+\'</div>\'')

# EDIT 3 — «Сообщить» requires the stage date: read the input, refuse if empty, send it to order_stage_notify as `at`
_E3_OLD = ('var _say=el.closest("[data-say]");if(_say){var _sk=_say.getAttribute("data-say").split("-");'
           'if(confirm("\u0421\u043e\u043e\u0431\u0449\u0438\u0442\u044c \u043a\u043b\u0438\u0435\u043d\u0442\u0443?")){'
           'act("order_stage_notify",{id:+_sk[0],stage:+_sk[1]},"\U0001f514 '
           '\u0421\u043e\u043e\u0431\u0449\u0435\u043d\u043e \u043a\u043b\u0438\u0435\u043d\u0442\u0443");}return;}')
_E3_NEW = ('var _say=el.closest("[data-say]");if(_say){var _sk=_say.getAttribute("data-say").split("-");'
           'var _sdi=document.querySelector(\'[data-osdt="\'+_sk[0]+\'-\'+_sk[1]+\'"]\');'
           'var _sdv=(_sdi&&_sdi.value)?_sdi.value:\'\';'
           'if(!_sdv){alert("\u0421\u043d\u0430\u0447\u0430\u043b\u0430 \u0443\u043a\u0430\u0436\u0438\u0442\u0435 '
           '\u0434\u0430\u0442\u0443 \u044d\u0442\u0430\u043f\u0430");return;}'
           'if(confirm("\u0421\u043e\u043e\u0431\u0449\u0438\u0442\u044c \u043a\u043b\u0438\u0435\u043d\u0442\u0443 '
           '\u0437\u0430 "+_sdv+"?")){'
           'act("order_stage_notify",{id:+_sk[0],stage:+_sk[1],at:_sdv},"\U0001f514 '
           '\u0421\u043e\u043e\u0431\u0449\u0435\u043d\u043e \u043a\u043b\u0438\u0435\u043d\u0442\u0443");}return;}'
           '/*saybtn-v2*/')

# NOTE: the new «Куда · Украина» destination «Таможенный терминал Одесса» is intentionally NOT bundled here. The store
# (ua_logistics.py) validates dest against a fixed DESTS=('odesa','kyiv) tuple and is byte-protected, so a brand-new
# destination code cannot be added without touching the protected core; that change is pending the owner's decision.

EDITS = ((_E1_OLD, _E1_NEW), (_E2_OLD, _E2_NEW), (_E3_OLD, _E3_NEW))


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
        'saybtn_v2_mark2': out.count('/*saybtn-v2*/') == 2,
        'datein_def': out.count('function dateIn(id,k,val){') == 1,
        'datein_in_card': out.count('dateIn(o.id,k,done)') == 1,
        'say_sends_at': out.count('at:_sdv') == 1,
        'say_requires_date': out.count('\u0421\u043d\u0430\u0447\u0430\u043b\u0430 \u0443\u043a\u0430\u0436\u0438\u0442\u0435 \u0434\u0430\u0442\u0443') == 1,
        'say_reads_osdt': out.count('document.querySelector(\'[data-osdt="\'+_sk[0]') == 1,
        # the «Куда · Украина» dest pills and city() are intentionally left unchanged here (see note above)
        'dest_pills_untouched': out.count('rpills(o.id,"dest",[["odesa","Одесса"],["kyiv","Киев"]])') == 1,
        'city_fn_untouched': out.count('function city(d){return d==="kyiv"?"Киев":"Одесса";}') == 1,
        # saybtn-v1 button + handler must stay intact
        'saybtn_v1_kept': out.count('/*saybtn-v1*/') == 2,
        'saybtn_def_kept': out.count('function sayBtn(id,k){') == 1,
        'notify_act_kept': out.count('order_stage_notify') == 1,
        'say_button_in_card': out.count('sayBtn(o.id,k)') == 1,
        'addbtn_in_card': out.count('addBtn("order="+o.id,k)') == 1,
        'roroOrderBlock_def': out.count('function roroOrderBlock(o,editable){') == 1,
        'mark4': out.count('/*roro-order-v1*/') == 4,
        'osd_handler_kept': out.count('var osv=el.closest("[data-osdsave]");if(osv){') == 1,
        # stage-2 wording already live stays
        'stage2_kept': out.count('+" · Выезд из порта, доставка в Одессу"') == 2,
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
