"""Build the CRM-ROUTEUI-001 candidate from the installed owner/manager CRM page.

Stage 2 FRONTEND (owner «2 вариант»): add the route editor UI to the order card (s1b) of video/logistika_work.html,
exactly like the approved prototype cloud/crm_proto_001/index.html (section «🧭 Маршрут»): pills for Тип маршрута
(Контейнеровоз / Ro-Ro), Откуда·Грузия (Рустави/Поти/Батуми), Порт прибытия·Европа (Констанца/Варна), Куда·Украина
(Одесса/Киев), a route summary line, and a «🧭 Сохранить маршрут» button. The button POSTs the already-live backend
action 'route' (store.set_route) with {id, route_type, origin, europort, dest}. Selection uses the page's own
re-render model (data-* + draw()), reusing the existing .chips / .gb / .on styles — no new CSS, no server module, no
CRM write, no client record changes. Only the single static page is rebuilt.

Three surgical, anchor-based injections (marker /*routeui-v1*/ makes the change detectable):
  1. route state + render helpers, right after the rl() helper;
  2. the route-editor section inside S.s1b, right before the «💳 Оплата» block;
  3. the click handlers (pill select + save), right before the [data-pay] handler.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: '303c0b898eb7f306fdf80b76380e39468560f8277f7ab82aec0459e0e0e8ddad',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'routeui-v1'

# 1) State + render helpers (inserted right after the one-liner rl() helper). routeSel holds the per-order pending
#    selection, seeded from the order's live route fields; rpills() renders one pill group reusing the page's .chips
#    styling; routeEditor() builds the whole «🧭 Маршрут» section matching the prototype.
_ANCHOR_HELPERS = 'function rl(o){return o.route||"";}'
_HELPERS = (
    'function rl(o){return o.route||"";}'
    '\nvar routeSel={};/*routeui-v1*/'
    '\nfunction rsel(o){var s=routeSel[o.id];if(!s){s=routeSel[o.id]={route_type:o.route_type||"",origin:o.origin||"",europort:o.europort||"",dest:o.dest||""};}return s;}'
    '\nfunction rlab(t){return \'<div style="font-size:12px;font-weight:700;color:var(--mut);margin:12px 0 6px">\'+t+\'</div>\';}'
    '\nfunction rpills(id,field,opts){var s=routeSel[id];return \'<div class="chips">\'+opts.map(function(op){return \'<span data-rset="\'+field+\'|\'+op[0]+\'" data-id="\'+id+\'"\'+(s[field]===op[0]?\' class="on"\':\'\')+\'>\'+op[1]+\'</span>\';}).join("")+\'</div>\';}'
    '\nfunction routeEditor(o){var s=rsel(o);var full=s.route_type&&s.origin&&s.europort&&s.dest;'
    'var line=(s.route_type||"—")+" · "+(s.origin||"—")+" → "+(s.europort||"—")+" → "+(s.dest?city(s.dest):"—");'
    'return \'<div class="fl" style="margin-top:14px;font-size:14px;font-weight:800">🧭 Маршрут <span style="font-weight:400;font-size:12px;color:var(--mut)">(менять можно в любой момент)</span></div>\''
    '+rlab("Тип маршрута")+rpills(o.id,"route_type",[["Контейнеровоз","Контейнеровоз"],["Ro-Ro","Ro-Ro"]])'
    '+rlab("Откуда · Грузия")+rpills(o.id,"origin",[["Рустави","Рустави"],["Поти","Поти"],["Батуми","Батуми"]])'
    '+rlab("Порт прибытия · Европа")+rpills(o.id,"europort",[["Констанца","Констанца"],["Варна","Варна"]])'
    '+rlab("Куда · Украина")+rpills(o.id,"dest",[["odesa","Одесса"],["kyiv","Киев"]])'
    '+\'<div class="kv" style="margin-top:10px"><span>Маршрут</span><b>\'+line+\'</b></div>\''
    '+\'<div class="gb\'+(full?\'" data-route-save="\'+o.id+\'"\':\' off"\')+\'>🧭 Сохранить маршрут\'+(full?"":" · выберите все пункты")+\'</div>\''
    '+\'<div class="nb" style="margin-top:8px">Маршрут можно менять в любой момент — до оплаты и во время. Каждое изменение уходит клиенту.</div>\';}'
)

# 2) Call the editor inside S.s1b, right before the «💳 Оплата» block (matches the prototype order: авто/клиент →
#    🧭 Маршрут → 💳 Оплата). The read-only route row in the kv list above stays as a summary of the saved route.
_ANCHOR_CARD = 'h+=\'<div class="fl" style="margin-top:14px;font-size:14px;font-weight:800">💳 Оплата</div>\';'
_CARD = 'h+=routeEditor(o);' + _ANCHOR_CARD

# 3) Click handlers (pill select re-renders; save POSTs the live backend action 'route'), right before [data-pay].
_ANCHOR_CLICK = ' var p=el.closest("[data-pay]");'
_CLICK = (
    ' var rs=el.closest("[data-rset]");if(rs){var kv=rs.getAttribute("data-rset").split("|");routeSel[+rs.getAttribute("data-id")][kv[0]]=kv[1];draw();return;}'
    ' var rv=el.closest("[data-route-save]");if(rv){var rid=+rv.getAttribute("data-route-save"),rsv=routeSel[rid];'
    'act("route",{id:rid,route_type:rsv.route_type,origin:rsv.origin,europort:rsv.europort,dest:rsv.dest},"🧭 Маршрут сохранён — клиенту уведомление").then(function(r){if(r){delete routeSel[rid];}});return;}'
    + _ANCHOR_CLICK
)

# 4) Owner request (2026-12-27): remove the «КАБИНЕТ ВЛАДЕЛЬЦА» title text from the cabinet header, keeping the
#    «ГРУЗИЯ → УКРАИНА» subtitle.
_ANCHOR_HEADER = '<div class="wm">КАБИНЕТ ВЛАДЕЛЬЦА<small>'
_HEADER = '<div class="wm"><small>'

EDITS = (
    (_ANCHOR_HELPERS, _HELPERS),
    (_ANCHOR_CARD, _CARD),
    (_ANCHOR_CLICK, _CLICK),
    (_ANCHOR_HEADER, _HEADER),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The owner/manager CRM order card (s1b) with the route editor added, matching the approved prototype."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:28]))
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*routeui-v1*/') == 1,
        'helpers': out.count('function routeEditor(o)') == 1 and out.count('function rpills(') == 1,
        'card_call': out.count('h+=routeEditor(o);') == 1,
        'save_handler': out.count('[data-route-save]') >= 1 and out.count('act("route",{id:rid') == 1,
        'pill_handler': out.count('[data-rset]') >= 1,
        'backend_contract': out.count('route_type:rsv.route_type') == 1 and out.count('europort:rsv.europort') == 1,
        'owner_header_removed': 'КАБИНЕТ ВЛАДЕЛЬЦА' not in out and out.count('<div class="wm"><small>') == 1,
    }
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
