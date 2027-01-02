# -*- coding: utf-8 -*-
"""Build the CRM-CLIENTS-FRONT candidate — video/logistika_work.html only (owner 02.01 «добавь клиентов»).

The CRM «Клиенты» screen (S.clients) builds its client map only from B.orders (clients that have a logistics order).
The backend package CRM-CLIENTS adds a `registered` list to the board (all registered site clients). This merges them
in: after the orders loop fills the map `m` (keyed by phone), every registered client whose phone is not already present
is added with an empty car list (marked _reg). So managers see EVERY client in the CRM, not only those with an order.

One surgical anchor edit (marker clientsreg-front-v1) on the CURRENT live page (sha 4f863fef, post paynotif-v1). Purely
additive: order-clients, sorting, totals, search and the rest of S.clients are untouched; a registered client already
having an order keeps its order entry (not overwritten). Built inline JS is node --check'd.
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
MARK = 'clientsreg-front-v1'

_KEEP = ('clients-live-v1', 'clisearch-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1',
         'moneyui-v1', 'ordcard-v1', 'paynotif-v1', 'photoui-v1', 'roro-order-v1', 'roro-stages-v1', 'roroundo-v1',
         'routetype-v1', 'routeui-v1', 'saybtn-v1', 'saybtn-v2', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1',
         'stageopen-v1', 'stageupdf-v1', 'rorodest-front-v1')

# EDIT — after the orders loop fills `m`, merge registered clients (by phone) that have no order yet
_OLD = ("for(i=0;i<ord.length;i++){o=ord[i];k=o.phone||('#'+o.id);"
        "if(!m[k])m[k]={name:o.name,phone:o.phone,cars:[]};m[k].cars.push(o);}")
_NEW = (_OLD + "var reg=(B&&B.registered)||[];for(i=0;i<reg.length;i++){var rp=reg[i].phone;"
        "if(rp&&!m[rp])m[rp]={name:reg[i].name||'',phone:rp,cars:[],_reg:true};}/*clientsreg-front-v1*/")

EDITS = ((_OLD, _NEW),)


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
        'mark1': out.count('/*clientsreg-front-v1*/') == 1,
        'merge_registered': out.count('var reg=(B&&B.registered)||[];') == 1,
        'adds_missing_phone': out.count("m[rp]={name:reg[i].name||'',phone:rp,cars:[],_reg:true};") == 1,
        # S.clients itself and its order-loop stay intact
        'clients_fn_kept': out.count('S.clients=function(){') == 1,
        'orders_loop_kept': out.count('m[k].cars.push(o);}') == 1,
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
