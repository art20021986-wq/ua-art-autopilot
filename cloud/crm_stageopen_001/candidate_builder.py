"""Build the CRM-STAGEOPEN-001 candidate — open the route stages from the start (owner 2026-12-30, «верно, открыть
сразу»). In the client card (S.s1b), the «📍 Маршрут и этапы» block is currently locked behind two conditions
(подтверждён аванс + загружены документы). The owner's rule is «всё открыто, пока нет GPS»: the stages must show as
soon as the car is in a route, from acceptance, with no advance/documents lock. This removes that gate — the block
renders stageBlock(c,true) whenever the car is in a route (c), otherwise a soft hint. Everything else (route select,
оплата, приём авто, документы, Ro-Ro branch, container 9 stages, money, docs) is unchanged. One surgical anchor-based
replace (marker stageopen-v1); built inline JS is node --check'd. No backend change.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: 'ec500d89d193e571ba09b1f458a2b540437d2fd2c7d304c3acd430b8da7d47c0'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'stageopen-v1'

_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1',
         'homeproto-v1', 'live-v1', 'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-stages-v1', 'routetype-v1',
         'routeui-v1', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageupdf-v1')

# Remove the advance+documents lock so the route stages open from the start (open until GPS).
_A_OLD = (
    "var _adv=o.paid>0,_docs=(o.docs&&o.docs.length>0);/*stagegate-v1*/ "
    "if(!_adv||!_docs){h+='<div class=\"nb\">\U0001F512 \u0414\u0430\u043b\u044c\u043d\u0435\u0439\u0448\u0438\u0439 "
    "\u043c\u0430\u0440\u0448\u0440\u0443\u0442 \u043e\u0442\u043a\u0440\u043e\u0435\u0442\u0441\u044f \u043f\u043e\u0441\u043b\u0435 "
    "\u0434\u0432\u0443\u0445 \u0443\u0441\u043b\u043e\u0432\u0438\u0439: \u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0451\u043d "
    "\u0430\u0432\u0430\u043d\u0441'+(_adv?' \u2713':'')+' \u0438 \u0437\u0430\u0433\u0440\u0443\u0436\u0435\u043d\u044b "
    "\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u044b'+(_docs?' \u2713':'')+'.</div>';} "
    "else if(c){h+=stageBlock(c,true);} "
    "else {h+='<div class=\"nb\">\u0410\u0432\u0430\u043d\u0441 \u0438 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u044b "
    "\u0435\u0441\u0442\u044c \u2713 \u2014 \u044d\u0442\u0430\u043f\u044b \u043f\u043e\u044f\u0432\u044f\u0442\u0441\u044f, "
    "\u043a\u0430\u043a \u0442\u043e\u043b\u044c\u043a\u043e \u0430\u0432\u0442\u043e \u043f\u043e\u043f\u0430\u0434\u0451\u0442 "
    "\u0432 \u043a\u043e\u043d\u0442\u0435\u0439\u043d\u0435\u0440.</div>';}"
)
_A_NEW = (
    "/*stageopen-v1*/ if(c){h+=stageBlock(c,true);} "
    "else {h+='<div class=\"nb\">\u042d\u0442\u0430\u043f\u044b \u043e\u0442\u043a\u0440\u043e\u044e\u0442\u0441\u044f, "
    "\u043a\u0430\u043a \u0442\u043e\u043b\u044c\u043a\u043e \u0430\u0432\u0442\u043e \u043f\u043e\u043f\u0430\u0434\u0451\u0442 "
    "\u0432 \u043c\u0430\u0440\u0448\u0440\u0443\u0442.</div>';}"
)

EDITS = ((_A_OLD, _A_NEW),)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*stageopen-v1*/') == 1,
        'open_branch': out.count('/*stageopen-v1*/ if(c){h+=stageBlock(c,true);}') == 1,
        'lock_gone': out.count('\U0001F512 \u0414\u0430\u043b\u044c\u043d\u0435\u0439\u0448\u0438\u0439 \u043c\u0430\u0440\u0448\u0440\u0443\u0442') == 0,
        'stagegate_gone': out.count('stagegate-v1') == 0,
        'stageblock_still_called': out.count('h+=stageBlock(c,true)') == 1,
        'stageblock_kept': out.count('function stageBlock(') == 1,
        'container_loop_kept': out.count('for(var k=1;k<=9;k++)') == 1,
        'roro_branch_kept': out.count('cs[0].route_type==="Ro-Ro"') == 1,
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
