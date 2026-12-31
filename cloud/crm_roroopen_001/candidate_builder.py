"""Build the CRM-ROROOPEN-001 candidate — the Ro-Ro route becomes EDITABLE straight in the client card, exactly as the
owner approved (the full A-Z card, «картинка 14»): choose Ro-Ro → the 4 Ro-Ro stages show right there with dates and
photo/video, no extra button, no «container» step.

Root cause being fixed: the card renders stages only when the order is in a container (`c=o.container_id?...:null`),
and Ro-Ro orders never get a container — so the live Ro-Ro branch (roro-stages-v1) never ran and the owner could not
set dates or add photos. A Ro-Ro route is a route of one car; `form_container([order_id])` already makes exactly that
(a route record) from an accepted order with no container. So, with NO backend change and NO new button, draw() gets a
post-render hook: when the open card is a Ro-Ro order that is accepted and has no route yet, it opens the route once
(act('form',{ids:[id]})) — the board reloads, the order gets its route, and the card redraws with the 4 editable Ro-Ro
stages (dates via stage_date, media via the existing add button). Guarded so it fires once per order. Container orders
(9 stages, formed in «Формирование контейнера») are untouched. One surgical anchor-based pair of inserts (marker
roroopen-v1); built inline JS is node --check'd.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: '649181ed2f1e37ea0923e5d446dcdc8478ca368e6a8a9a6f0140fa46a5b78395'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'roroopen-v1'

_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1',
         'homeproto-v1', 'live-v1', 'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-stages-v1', 'routetype-v1',
         'routeui-v1', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageopen-v1', 'stageupdf-v1')

# 1) a long-lived guard object so the one-time open fires once per order.
_A_OLD = "function draw(){var f=S[cur]"
_A_NEW = "var _roroForm={};function draw(){var f=S[cur]"

# 2) post-render hook in draw(): open the Ro-Ro route once when the card shows an accepted, route-less Ro-Ro order.
_B_OLD = 'if(cur==="stat")loadStat();}'
_B_NEW = (
    'if(cur==="stat")loadStat();'
    'if(cur==="s1b"){var _ro=O(arg);'
    'if(_ro&&_ro.route_type==="Ro-Ro"&&_ro.accepted_at&&!_ro.container_id&&!_roroForm[_ro.id]){'
    '_roroForm[_ro.id]=1;act("form",{ids:[_ro.id]});}}/*roroopen-v1*/}'
)

EDITS = ((_A_OLD, _A_NEW), (_B_OLD, _B_NEW))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:30]))
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*roroopen-v1*/') == 1,
        'guard': out.count('var _roroForm={};function draw(') == 1,
        'hook_scope': out.count('if(cur==="s1b"){var _ro=O(arg);') == 1,
        'hook_cond': out.count('_ro.route_type==="Ro-Ro"&&_ro.accepted_at&&!_ro.container_id') == 1,
        'opens_route': out.count('act("form",{ids:[_ro.id]})') == 1,
        'draw_kept': out.count('function draw(){var f=S[cur]') == 1,
        'stat_hook_kept': out.count('if(cur==="stat")loadStat();') == 1,
        'roro_branch_kept': out.count('cs[0].route_type==="Ro-Ro"') == 1,
        'container_loop_kept': out.count('for(var k=1;k<=9;k++)') == 1,
        'stageopen_kept': out.count('/*stageopen-v1*/') == 1,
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
