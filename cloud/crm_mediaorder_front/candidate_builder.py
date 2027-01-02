# -*- coding: utf-8 -*-
"""Build the CRM-MEDIAORDER-FRONT candidate — video/logistika_work.html only (owner backlog #4, page side).

Manager ◀ ▶ controls to reorder a stage's photos/videos. Three surgical anchor edits (marker mediaorder-front-v1) on
the CURRENT live page (sha 4f863fef, post paynotif-v1). The store/web side (crm_mediaorder_001) provides the
'media_order' action (reorder_media) this page calls.

  A. thumbs() — in manager edit mode (the same `del` flag that shows the ✕ delete control) each tile also gets a
     ◀ (earlier) and ▶ (later) control carrying data-mord=id + data-dir=up|down.
  B. click handler — right after the existing data-del branch, a data-mord branch calls act('media_order',
     {id, dir}) and stops propagation, so tapping an arrow reorders (and reloads the board) without opening the viewer.
  C. CSS — .mv arrow buttons pinned to the bottom-left/right of a tile, styled like the ✕ control.

Purely additive, frontend only. The viewer, delete, add-photo (slots), documents, money, routes and the CRM shell are
untouched. The built inline JS is node --check'd before any install.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: '4f863fef49c64c885201ac17788907de788b5d51a68f61f285bf530197356bf9'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'mediaorder-front-v1'

# markers that must survive unchanged
_KEEP = ('clients-live-v1', 'clisearch-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1',
         'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-order-v1', 'roro-stages-v1', 'roroundo-v1', 'routetype-v1',
         'routeui-v1', 'saybtn-v1', 'saybtn-v2', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageopen-v1',
         'stageupdf-v1', 'rorodest-front-v1', 'paynotif-v1')

# EDIT A — ◀ ▶ reorder controls on each tile in manager edit mode (del flag)
_EA_OLD = "(del?'<i class=\"x\" data-del=\"'+m.id+'\">\u2715</i>':'')"
_EA_NEW = ("(del?'<i class=\"x\" data-del=\"'+m.id+'\">\u2715</i>"
           "<i class=\"mv ml\" data-mord=\"'+m.id+'\" data-dir=\"up\">\u25c0</i>"
           "<i class=\"mv mr\" data-mord=\"'+m.id+'\" data-dir=\"down\">\u25b6</i>':'')/*mediaorder-front-v1*/")

# EDIT B — click handler: a data-mord branch right after the data-del branch
_EB_OLD = ('var x=el.closest("[data-del]");if(x){e.stopPropagation();'
           'if(confirm("\u0423\u0431\u0440\u0430\u0442\u044c \u044d\u0442\u043e \u0444\u043e\u0442\u043e / '
           '\u0432\u0438\u0434\u0435\u043e?"))act("media_delete",{id:+x.getAttribute("data-del")},'
           '"\u0423\u0431\u0440\u0430\u043d\u043e");return;}')
_EB_NEW = (_EB_OLD + ' var mo=el.closest("[data-mord]");if(mo){e.stopPropagation();'
           'act("media_order",{id:+mo.getAttribute("data-mord"),dir:mo.getAttribute("data-dir")},'
           '"\u2194 \u041f\u043e\u0440\u044f\u0434\u043e\u043a \u043e\u0431\u043d\u043e\u0432\u043b\u0451\u043d");'
           'return;}/*mediaorder-front-v1*/')

# EDIT C — CSS for the ◀ ▶ controls, appended after the ✕ control rule
_EC_OLD = ('.th b .x{position:absolute;top:3px;right:3px;font-size:15px;background:rgba(0,0,0,.6);'
           'border-radius:50%;width:24px;height:24px;display:flex;align-items:center;justify-content:center}')
_EC_NEW = (_EC_OLD + '.th b .mv{position:absolute;bottom:3px;font-size:13px;color:#fff;background:rgba(0,0,0,.6);'
           'border-radius:50%;width:24px;height:24px;display:flex;align-items:center;justify-content:center;'
           'cursor:pointer}.th b .ml{left:3px}.th b .mr{right:3px}/*mediaorder-front-v1*/')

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
        'mark3': out.count('/*mediaorder-front-v1*/') == 3,
        'tile_arrows': out.count('data-mord="\'+m.id+\'" data-dir="up"') == 1 and out.count('data-dir="down"') == 1,
        'handler_branch': out.count('var mo=el.closest("[data-mord]");if(mo){') == 1,
        'handler_calls_action': out.count('act("media_order",{id:+mo.getAttribute("data-mord"),dir:mo.getAttribute("data-dir")}') == 1,
        'css_mv': out.count('.th b .mv{') == 1 and out.count('.th b .ml{left:3px}') == 1 and out.count('.th b .mr{right:3px}') == 1,
        # the existing delete control + tile viewer stay intact
        'del_control_kept': out.count('data-del="\'+m.id+\'">\u2715</i>') == 1,
        'del_handler_kept': out.count('act("media_delete",{id:+x.getAttribute("data-del")}') == 1,
        'viewer_kept': out.count('var m=el.closest("[data-m]");if(m){') == 1,
        'thumbs_fn_kept': out.count('function thumbs(list,stage,del){') == 1,
        'slots_fn_kept': out.count('function slots(list,stage,q){') == 1,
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
