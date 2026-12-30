"""Build the CRM-ROROUNDO-001 candidate — URGENT revert of CRM-ROROOPEN-001.

The roroopen draw() hook silently opened a route (act('form',{ids:[id]})) whenever an accepted Ro-Ro order's card was
viewed. That mutates data on a mere view: opening a card moved the order into a route/«container», disrupting the
owner's заявки/заказы workflow («не могу дальше работать»). This removes that hook entirely, restoring the page to the
previous good state (the stageopen page) plus a tiny sign marker. No silent writes on view anymore. The Ro-Ro branch,
open-stages, container stages, dates, media and all other features are untouched; Ro-Ro editing will be rebuilt
correctly (per order, no auto-container) in a separate change. One surgical reversal pair (marker roroundo-v1); built
inline JS is node --check'd.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: '3cc57a34a9328a02708e4f2606603a4282fa7a603394a79c07420db6a0ab7f61'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'roroundo-v1'

_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1',
         'homeproto-v1', 'live-v1', 'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-stages-v1', 'routetype-v1',
         'routeui-v1', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageopen-v1', 'stageupdf-v1')

# 1) drop the once-per-order guard.
_A_OLD = "var _roroForm={};function draw(){var f=S[cur]"
_A_NEW = "function draw(){var f=S[cur]"

# 2) remove the auto-open hook; restore the plain draw() tail and leave a sign marker.
_B_OLD = (
    'if(cur==="stat")loadStat();'
    'if(cur==="s1b"){var _ro=O(arg);'
    'if(_ro&&_ro.route_type==="Ro-Ro"&&_ro.accepted_at&&!_ro.container_id&&!_roroForm[_ro.id]){'
    '_roroForm[_ro.id]=1;act("form",{ids:[_ro.id]});}}/*roroopen-v1*/}'
)
_B_NEW = 'if(cur==="stat")loadStat();/*roroundo-v1*/}'

EDITS = ((_A_OLD, _A_NEW), (_B_OLD, _B_NEW))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    if '/*roroopen-v1*/' not in live:
        raise ValueError('NOT_ROROOPEN')  # only revert the page that carries the hook
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:30]))
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*roroundo-v1*/') == 1,
        'hook_gone': out.count('act("form",{ids:[_ro.id]})') == 0,
        'guard_gone': out.count('_roroForm') == 0,
        'roroopen_marker_gone': out.count('/*roroopen-v1*/') == 0,
        'draw_restored': out.count('function draw(){var f=S[cur]') == 1,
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
