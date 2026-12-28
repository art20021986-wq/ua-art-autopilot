"""Build the CRM-MONEYUI-001 candidate from the installed owner/manager CRM page.

Stage 3 FRONTEND (owner 2026-12-27 «2 вариант» → «Да» on the money screen): replace the old fixed-part payment widget
(payCard with 50%/100%/2-я половина buttons + payPart state) in video/logistika_work.html with the approved prototype
money screen, matching cloud/crm_proto_001/index.html (pay_owner/pay_mgr): an editable delivery cost («Сохранить» →
set_price), an «Оплачено: X $ · Y % · осталось» row with a «ждёт подтверждения» chip while a declared amount is pending,
a «Клиент оплатил — внести сумму» input («➕ Внести» → declare_payment), the «История внесений» list (confirmed payments
«зафиксировано», and each pending declared amount with a ✕ that removes it → delete_declared before confirmation), and a
«🔔 Подтвердить оплату» button (→ the owner-only confirm — confirm_declared). The confirm button is shown to all staff;
the server's OWNERPAY gate rejects a non-owner (that is exactly how the live page already behaves), so a manager who taps
it gets a clear message and no payment is written. These endpoints (price / declare / declare_delete / pay=confirm_declared,
and o.price / o.paid / o.declared / o.declared_list on the board) are added by the CRM-MONEY backend patch, which goes
live first (back-to-back). Reuses the page's own re-render model and existing classes (.pc, .gb/.gb.off, .pp/.pp.f, .nb,
.x, the global input style) — no new CSS, no client record changes. Only the single static page is rebuilt.

Five surgical, anchor-based edits (marker /*moneyui-v1*/ makes the change detectable):
  1. rewrite payCard(o) to the prototype money block;
  2. drop the now-duplicated confirmed-payments box above payCard in the order card (payCard shows history itself);
  3. drop the dead payPart state (the fixed-part selector is gone);
  4. replace the data-part selector handler with the price / declare / declare_delete click handlers;
  5. rewrite the data-pay (confirm) handler to call confirm via {id} and stay on the card.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: '56c69c5d9d34f7b64bb345956131aafaf0b67b97ccbfcbc5fe9d6c57fb61dca8',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'moneyui-v1'

# 1) Rewrite payCard(o): the whole old fixed-part widget -> the prototype money block (marker /*moneyui-v1*/ inside).
_ANCHOR_PAYCARD = (
    'function payCard(o){var part=o.paid?"second":(payPart[o.id]||"half"),amount=part==="second"?o.price-o.paid:part==="full"?o.price:o.price/2;\n'
    ' var tag=part==="second"?"2-я половина":part==="full"?"100 %":"1-я половина · 50 %";\n'
    ' return \'<div class="pc"><div class="a"><span>\'+esc(o.name)+\' · \'+money(amount)+\' $</span><span class="tag">\'+tag+\'</span></div><div class="b">\'+esc(o.car)+(o.route?\' · \'+o.route:\'\')+\' · \'+esc(o.origin)+\' → \'+city(o.dest)+(o.paid?\'<br>было \'+money(o.paid)+\' из \'+money(o.price)+\' $\':\'\')+\'</div>\'+\n'
    ' (o.paid?\'\':\'<div class="chips"><span data-part="half" data-id="\'+o.id+\'"\'+(part==="half"?\' class="on"\':\'\')+\'>50 % · \'+money(o.price/2)+\' $</span><span data-part="full" data-id="\'+o.id+\'"\'+(part==="full"?\' class="on"\':\'\')+\'>100 % · \'+money(o.price)+\' $</span></div>\')+\n'
    ' \'<div class="gb" data-pay="\'+o.id+\'" data-part="\'+part+\'">✅ Подтвердить</div></div>\';}'
)
_PAYCARD = (
    'function payCard(o){/*moneyui-v1*/'
    'var left=o.price-o.paid,pend=o.declared_list||[],ds=o.declared||0,'
    'bs="font:inherit;font-weight:800;border:0;border-radius:10px;padding:8px 12px;background:#f4b740;color:#1f0610;cursor:pointer;white-space:nowrap",'
    'rw="display:flex;gap:8px;align-items:center;margin:6px 0 10px";\n'
    ' var h=\'<div class="pc">\';\n'
    ' h+=\'<div class="mt" style="font-weight:800">Стоимость доставки — сколько клиент должен оплатить</div>\';\n'
    ' h+=\'<div style="\'+rw+\'"><input id="price\'+o.id+\'" type="number" value="\'+o.price+\'"><button data-price="\'+o.id+\'" style="\'+bs+\'">Сохранить</button></div>\';\n'
    ' h+=\'<div class="r" style="margin:4px 0"><span class="mt">Оплачено: <b>\'+money(o.paid)+\' $ · \'+pct(o)+\' %</b> · осталось \'+money(left<0?0:left)+\' $</span>\'+(ds>0?\'<span class="pp">ждёт подтверждения</span>\':\'\')+\'</div>\';\n'
    ' h+=\'<div class="mt" style="font-weight:800;margin-top:8px">Клиент оплатил — внести сумму</div>\';\n'
    ' h+=\'<div style="\'+rw+\'"><input id="decl\'+o.id+\'" type="number" placeholder="0"><button data-declare="\'+o.id+\'" style="\'+bs+\'">➕ Внести</button></div>\';\n'
    ' var rows=(o.payments||[]).map(function(x){return \'<div class="r" style="padding:5px 0"><span class="mt">\'+dt(x.confirmed_at,1)+\' · \'+money(x.amount)+\' $</span><span class="pp f">зафиксировано</span></div>\';}).join(\'\')+pend.map(function(x){return \'<div class="r" style="padding:5px 0"><span class="mt">\'+dt(x.at,1)+\' · \'+money(x.amount)+\' $</span><i class="x" data-deldecl="\'+x.id+\'" style="cursor:pointer">✕</i></div>\';}).join(\'\');\n'
    ' if(rows)h+=\'<div class="mt" style="font-weight:800;margin:8px 0 2px">История внесений</div>\'+rows;\n'
    ' h+=\'<div class="gb\'+(ds>0?\'" data-pay="\'+o.id+\'"\':\' off"\')+\'>🔔 Подтвердить оплату\'+(ds>0?\'\':\' · сначала внесите сумму\')+\'</div>\';\n'
    ' h+=\'<div class="nb" style="margin-top:8px">Клиент платит в любой момент любой суммой. Процент считается сам. Подтверждает оплату только владелец — после подтверждения клиенту уходит уведомление. Номер маршрута ставится автоматически по порядку оплат.</div>\';\n'
    ' return h+\'</div>\';}'
)

# 2) In the order card (s1b), drop the confirmed-payments box that sits right above payCard — payCard shows it now.
_ANCHOR_OKB = (
    'if(o.payments&&o.payments.length)h+=\'<div class="okb">\'+o.payments.map(function(x){return \'✅ \'+money(x.amount)+\' $ подтверждено: <b>\'+dt(x.confirmed_at,1)+\'</b>\';}).join(\'<br>\')+\'</div>\';'
)
_OKB = ''

# 3) Drop the dead payPart state (the fixed-part selector no longer exists).
_ANCHOR_STATE = ',docTarget=null,payPart={};'
_STATE = ',docTarget=null;'

# 4) Replace the data-part selector handler with the money handlers (price / declare / declare_delete).
_ANCHOR_PART = (
    ' var t=el.closest("[data-part]");if(t&&!t.hasAttribute("data-pay")){payPart[+t.getAttribute("data-id")]=t.getAttribute("data-part");draw();return;}\n'
)
_PART = (
    ' var pr=el.closest("[data-price]");if(pr){var pid=+pr.getAttribute("data-price"),pe=document.getElementById("price"+pid),pv=pe?+pe.value:0;if(!(pv>0)){toast("Введите стоимость больше нуля",1);return;}act("price",{id:pid,price:pv},"💾 Стоимость сохранена");return;}\n'
    ' var dcl=el.closest("[data-declare]");if(dcl){var cid=+dcl.getAttribute("data-declare"),ce=document.getElementById("decl"+cid),cv=ce?+ce.value:0;if(!(cv>0)){toast("Введите сумму больше нуля",1);return;}act("declare",{id:cid,amount:cv},"➕ Сумма внесена — ждёт подтверждения").then(function(r){if(r&&ce)ce.value="";});return;}\n'
    ' var xdl=el.closest("[data-deldecl]");if(xdl){e.stopPropagation();if(confirm("Убрать эту внесённую сумму (ещё не подтверждена)?"))act("declare_delete",{id:+xdl.getAttribute("data-deldecl")},"Убрано");return;}\n'
)

# 5) Rewrite the data-pay (confirm) handler: confirm with {id} (the backend sums the pending declared), stay on the card.
_ANCHOR_PAY = (
    ' var p=el.closest("[data-pay]");if(p){var oid=+p.getAttribute("data-pay");act("pay",{id:oid,part:p.getAttribute("data-part")},"✅ Оплата подтверждена — клиенту уведомление").then(function(r){if(r)go("s2b",oid);});return;}'
)
_PAY = (
    ' var p=el.closest("[data-pay]");if(p){var oid=+p.getAttribute("data-pay");act("pay",{id:oid},"🔔 Оплата подтверждена — клиенту уведомление");return;}'
)

EDITS = (
    (_ANCHOR_PAYCARD, _PAYCARD),
    (_ANCHOR_OKB, _OKB),
    (_ANCHOR_STATE, _STATE),
    (_ANCHOR_PART, _PART),
    (_ANCHOR_PAY, _PAY),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The owner/manager CRM order card (s1b) with the prototype money screen, replacing the fixed-part widget."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:28]))
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*moneyui-v1*/') == 1,
        'paycard_inputs': out.count('data-price="') == 1 and out.count('data-declare="') == 1 and out.count('data-deldecl="') == 1,
        'confirm_button': out.count('data-pay="') == 1,                       # only the new payCard renders it
        'price_handler': out.count('act("price"') == 1,
        'declare_handler': out.count('act("declare"') == 1,
        'declare_delete_handler': out.count('act("declare_delete"') == 1,
        'pay_handler': out.count('act("pay",{id:oid}') == 1,
        'old_part_gone': out.count('data-part=') == 0 and 'payPart' not in out,
        'old_okb_gone': out.count('$ подтверждено: <b>') == 1,   # s1b duplicate removed; the read-only archive (archc) keeps its history box
        # everything the money patch must leave intact:
        'docsui_kept': out.count('docsui-v1') == 1 and out.count('function docList(o)') == 1,
        'routeui_kept': out.count('routeui-v1') == 1 and out.count('function routeEditor(o)') == 1,
        'sitebtn_kept': out.count('sitebtn-v1') == 1,
        'crmfull_kept': out.count('crmfull-v1') == 1,
        'clients_live_kept': out.count('clients-live-v1') == 1,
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
