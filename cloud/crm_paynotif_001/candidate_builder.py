# -*- coding: utf-8 -*-
"""Build the CRM-PAYNOTIF candidate — video/logistika_work.html only (owner backlog #7).

Owner notification when a manager declares a prepayment, and a tap that jumps straight to that order's card.
Two surgical anchor edits (marker paynotif-v1) on the CURRENT live page (sha a3ca8dfa, post rorodest-front-v1):

  A. events() — owner's 🔔 notification feed is derived from board data. It had events for CONFIRMED payments but none
     for a DECLARED (not-yet-confirmed) prepayment. Add one per pending declared entry (o.declared_list already carries
     {amount, at, by}), labelled «💳 Внесена предоплата N $ · ждёт подтверждения · <name·car> · внёс <manager>»,
     pointing at the order card (go:'s1b', a:o.id).
  B. ev(x) — render a data-arg on a notification when the event carries one (x.a), so a tap opens that specific order
     card s1b(id). Other events (no x.a) keep navigating to their step screen exactly as before.

Purely additive, frontend only. No backend/store/DB/money change (declared_list is already in staff_view). The built
inline JS is node --check'd. saybtn-v2 date work, money, documents, photos, routes and the CRM shell are untouched.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
# the CURRENT installed live page (post rorodest-front-v1); verified byte-identical to the live PA file.
SOURCE_SHA256 = {TARGET: 'a3ca8dfa4f6bba3a2cee8276fd37e5ec1a95dc8975975094738ac02f783f8a40'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'paynotif-v1'

# markers that must survive unchanged
_KEEP = ('clients-live-v1', 'clisearch-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1',
         'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'roro-order-v1', 'roro-stages-v1', 'roroundo-v1', 'routetype-v1',
         'routeui-v1', 'saybtn-v1', 'saybtn-v2', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stageopen-v1',
         'stageupdf-v1', 'rorodest-front-v1')

# EDIT A — add a declared-prepayment event to the owner's notification feed, pointing at the order card
_EA_OLD = ("  (o.payments||[]).forEach(function(p){e.push({at:p.confirmed_at,t:'💳 Оплата '+money(p.amount)+' $ "
           "подтверждена · '+w+(o.route?' · '+o.route:''),s:2,go:'s2'});});")
_EA_NEW = (_EA_OLD + "\n"
           "  (o.declared_list||[]).forEach(function(d){e.push({at:d.at,t:'💳 Внесена предоплата '+money(d.amount)+"
           "' $ · ждёт подтверждения · '+w+(d.by?' · внёс '+esc(d.by):''),s:2,go:'s1b',a:o.id});});/*paynotif-v1*/")

# EDIT B — a notification carries data-arg when the event has one (x.a), so a tap opens that order's card
_EB_OLD = ("function ev(x){return '<div class=\"ne\" data-go=\"'+x.go+'\">'+x.t+'<small>'+dt(x.at)+' · шаг '+x.s+"
           "'</small></div>';}")
_EB_NEW = ("function ev(x){return '<div class=\"ne\" data-go=\"'+x.go+'\"'+(x.a!=null?' data-arg=\"'+x.a+'\"':'')+"
           "'>'+x.t+'<small>'+dt(x.at)+' · шаг '+x.s+'</small></div>';}/*paynotif-v1*/")

EDITS = ((_EA_OLD, _EA_NEW), (_EB_OLD, _EB_NEW))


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
        'mark2': out.count('/*paynotif-v1*/') == 2,
        'declared_event_added': out.count("(o.declared_list||[]).forEach(function(d){e.push({at:d.at") == 1,
        'declared_event_goes_to_card': out.count("go:'s1b',a:o.id});});/*paynotif-v1*/") == 1,
        'declared_label': out.count('💳 Внесена предоплата ') == 1,
        'ev_dataarg': out.count("(x.a!=null?' data-arg=\"'+x.a+'\"':'')") == 1,
        'old_ev_gone': out.count("function ev(x){return '<div class=\"ne\" data-go=\"'+x.go+'\">'+x.t") == 0,
        # confirmed-payment event + feed plumbing stay intact
        'confirmed_event_kept': out.count("t:'💳 Оплата '+money(p.amount)+' $ подтверждена") == 1,
        'bell_kept': out.count('function bell(){') == 1,
        'nt_screen_kept': out.count('S.nt=function(){') == 1,
        'go_coerces_arg': out.count('arg=a==null?null:+a;') == 1,
        's1b_card_kept': out.count('S.s1b=function(id){') == 1,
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
