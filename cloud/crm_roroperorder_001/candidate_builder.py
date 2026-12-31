# -*- coding: utf-8 -*-
"""Build the CRM-ROROPERORDER-001 candidate — render Ro-Ro route stages PER ORDER in the client card (owner 2026-12-30,
approved Картинка 14). Ro-Ro orders never ride a container, so the container-based stage block never showed for them.
This adds, in the client card (S.s1b), a per-order Ro-Ro block: приём авто stays the «Оформление авто» block (no
duplicate Приём stage), and the three route stages — Прибытие · <порт ЕС>, Одесса · растаможка, Выдача · <город> — each
take a date (new web action order_stage_date) and photo/video (addBtn order=<id>) stored PER ORDER (backend
CRM-ROROSRV-001). A Ro-Ro order is also excluded from «Формирование контейнера» (S.s4). Everything else — container
routes, приём, оплата, документы, money — is unchanged. Four surgical anchor-based edits (marker roro-order-v1); the
built inline JS is node --check'd. Requires the CRM-ROROSRV-001 backend (board item['ostages'], order_stage_date action,
per-order media) to be live first.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: '4106d04a174c8a8cd6ba4654d593d921147c1ff67b0d7dbe94489ef9f7e1644f'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'roro-order-v1'

_KEEP = ('clients-live-v1', 'clisearch-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1',
         'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-stages-v1', 'roroundo-v1', 'routetype-v1', 'routeui-v1',
         'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageopen-v1', 'stageupdf-v1')

# 1) new helpers (osdrow + roroOrderBlock), inserted before stageBlock
_E1_OLD = "function stageBlock(c,editable){"
_E1_NEW = (
    "function osdrow(id,k,val,ed){if(!ed)return '';return '<label class=\"sdl\" style=\"display:block;margin:7px 0 3px;"
    "font-size:12px;color:#789\">\U0001F4C5 \u0414\u0430\u0442\u0430 <input type=\"date\" class=\"sdt\" data-osdt=\"'+id+"
    "'-'+k+'\" value=\"'+(val||'').slice(0,10)+'\" style=\"font-size:13px;padding:3px 6px;border:1px solid #cbd5e1;"
    "border-radius:6px\"></label><span class=\"sdsave\" data-osdsave=\"'+id+'-'+k+'\" style=\"display:inline-block;"
    "margin:4px 0;padding:6px 14px;font-size:13px;background:#2e8b57;border-radius:8px;color:#fff;font-weight:700;"
    "cursor:pointer\">\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442\u044c \u0434\u0430\u0442\u0443</span>';}\n"
    "function roroOrderBlock(o,editable){var os=o.ostages||{},md=o.media||[],"
    "RR=[[2,\"\u041f\u043e\u0433\u0440\u0443\u0437\u043a\u0430 \u043d\u0430 \u043f\u0430\u0440\u043e\u043c \u00b7 \"+(o.origin||\"\u0413\u0440\u0443\u0437\u0438\u044f\")],"
    "[3,\"\u041f\u0440\u0438\u0431\u044b\u0442\u0438\u0435 \u00b7 \"+(o.europort||\"\u043f\u043e\u0440\u0442 \u0415\u0421\")],"
    "[4,\"\u0420\u0430\u0441\u0442\u0430\u043c\u043e\u0436\u043a\u0430 \u00b7 \u041e\u0434\u0435\u0441\u0441\u0430\"]];"
    "if(city(o.dest)!==\"\u041e\u0434\u0435\u0441\u0441\u0430\")RR.push([5,city(o.dest)]);var h='<div class=\"sth\">';"
    "for(var i=0;i<RR.length;i++){var k=RR[i][0],done=os[k];h+='<div class=\"st'+(done?' done':' cur')+'\"><div class=\"sn\">'+(i+1)+'. '+RR[i][1]+'</div>'+"
    "(done?'<div class=\"sd\">'+dt(done)+'</div>':'')+(editable?'<div class=\"th\">'+thumbs(md,k,true)+'</div>'+addBtn(\"order=\"+o.id,k)+osdrow(o.id,k,done||'',true):'')+'</div>';}"
    "return h+'</div>';}/*roro-order-v1*/\n"
    "function stageBlock(c,editable){"
)

# 2) save handler for the per-order date, inserted before the container stage_date handler
_E2_OLD = "var sv=el.closest(\"[data-sdsave]\");"
_E2_NEW = (
    "var osv=el.closest(\"[data-osdsave]\");if(osv){var _ok=osv.getAttribute(\"data-osdsave\");var _op=_ok.split(\"-\");"
    "var _odi=document.querySelector('[data-osdt=\"'+_ok+'\"]');act(\"order_stage_date\",{id:+_op[0],stage:+_op[1],"
    "at:(_odi&&_odi.value)?_odi.value:null},\"\U0001F4C5 \u0414\u0430\u0442\u0430 \u044d\u0442\u0430\u043f\u0430 "
    "\u0441\u043e\u0445\u0440\u0430\u043d\u0435\u043d\u0430\");return;}/*roro-order-v1*/\n "
    "var sv=el.closest(\"[data-sdsave]\");"
)

# 3) card call-site: a Ro-Ro order renders the per-order block (no container needed)
_E3_OLD = ("/*stageopen-v1*/ if(c){h+=stageBlock(c,true);} else {h+='<div class=\"nb\">\u042d\u0442\u0430\u043f\u044b "
           "\u043e\u0442\u043a\u0440\u043e\u044e\u0442\u0441\u044f, \u043a\u0430\u043a \u0442\u043e\u043b\u044c\u043a\u043e "
           "\u0430\u0432\u0442\u043e \u043f\u043e\u043f\u0430\u0434\u0451\u0442 \u0432 \u043c\u0430\u0440\u0448\u0440\u0443\u0442."
           "</div>';}")
_E3_NEW = ("/*stageopen-v1*/ if(o.route_type===\"Ro-Ro\"){h+=roroOrderBlock(o,true);/*roro-order-v1*/}else if(c){h+=stageBlock(c,true);} "
           "else {h+='<div class=\"nb\">\u042d\u0442\u0430\u043f\u044b \u043e\u0442\u043a\u0440\u043e\u044e\u0442\u0441\u044f, "
           "\u043a\u0430\u043a \u0442\u043e\u043b\u044c\u043a\u043e \u0430\u0432\u0442\u043e \u043f\u043e\u043f\u0430\u0434\u0451\u0442 "
           "\u0432 \u043c\u0430\u0440\u0448\u0440\u0443\u0442.</div>';}")

# 4) container formation excludes Ro-Ro orders
_E4_OLD = "S.s4=function(){var q=B.orders.filter(function(o){return o.accepted_at&&o.container_id==null;})"
_E4_NEW = "S.s4=function(){var q=B.orders.filter(function(o){return o.accepted_at&&o.container_id==null&&o.route_type!==\"Ro-Ro\";})/*roro-order-v1*/"

EDITS = ((_E1_OLD, _E1_NEW), (_E2_OLD, _E2_NEW), (_E3_OLD, _E3_NEW), (_E4_OLD, _E4_NEW))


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
        'mark4': out.count('/*roro-order-v1*/') == 4,
        'roroOrderBlock_def': out.count('function roroOrderBlock(o,editable){') == 1,
        'osdrow_def': out.count('function osdrow(id,k,val,ed){') == 1,
        'osd_handler': out.count('act("order_stage_date",{id:+_op[0],stage:+_op[1],') == 1,
        'callsite_roro': out.count('if(o.route_type==="Ro-Ro"){h+=roroOrderBlock(o,true);') == 1,
        's4_excludes_roro': out.count('o.container_id==null&&o.route_type!=="Ro-Ro";') == 1,
        'stageblock_kept': out.count('function stageBlock(c,editable){') == 1,
        'sdsave_handler_kept': out.count('var sv=el.closest("[data-sdsave]");') == 1,
        'container_loop_kept': out.count('for(var k=1;k<=9;k++)') == 1,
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
