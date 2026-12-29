"""Build the CRM-DELIVERIES2-001 candidate from the installed owner/manager CRM page.

Owner request 2026-12-29 («Когда заходишь, должно быть две папки. Кто в заявке дал и кто в заказах»): the
«Доставки и заявки» screen (S.deliveries) shows one flat list of all orders. Split it into two folders —
«📥 Заявки» (new requests with no confirmed payment yet) and «📦 Заказы» (advance confirmed · in work) — grouping the
same B.orders by whether a payment has been confirmed (o.paid>0). One surgical, anchor-based replacement of the whole
S.deliveries function (marker /*deliv2-v1*/). The order cards and их открытие в карточку (s1b) не меняются; никаких
новых данных, server module или CRM-записи. Only the single static page video/logistika_work.html is rebuilt; the
route-type rename (routetype-v1), money screen (moneyui-v1), documents (docsui-v1), route editor (routeui-v1) and the
CRM shell stay.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: '9a5b88ee98efb14c135805d182e1b4dd5e681d8d3018195bc2c1eae13ca9bf41',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'deliv2-v1'

_ANCHOR_DELIVERIES = 'S.deliveries=function(){var ord=(B&&B.orders)||[];\n return [\'Доставки и заявки\',\'<div class="tl3">📦 Доставки и заявки</div><div class="sub2">Все заказы · нажмите, чтобы открыть</div>\'+\n  (ord.length?ord.map(function(o){var st=o.ready_at?\'готово к выдаче\':(o.accepted_at?\'в пути\':(o.paid>=o.price?\'оплачено 100% · заявка\':(o.paid?\'оплачено \'+pct(o)+\'% · заявка\':\'новая заявка\')));\n   return \'<div class="zc" data-go="s1b" data-arg="\'+o.id+\'"><div class="a"><span>\'+esc(o.car)+\'</span></div><div class="b">Клиент: \'+esc(o.name)+\' · VIN \'+esc(o.vin||\'—\')+\' · \'+esc(o.origin||\'\')+\' → \'+city(o.dest)+\'</div><span class="chip">\'+st+\'</span></div>\';}).join(\'\'):\'<div class="nb" style="margin:0">Заказов пока нет.</div>\')+\n  \'<div class="nb">Заявку здесь не создают — создаёт только клиент в своём кабинете.</div>\'];};'
_DELIVERIES = 'S.deliveries=function(){var ord=(B&&B.orders)||[];/*deliv2-v1*/\n var zay=[],zak=[],i;for(i=0;i<ord.length;i++){(ord[i].paid>0?zak:zay).push(ord[i]);}\n function drow(o){var st=o.ready_at?\'готово к выдаче\':(o.accepted_at?\'в пути\':(o.paid>=o.price?\'оплачено 100%\':(o.paid?\'оплачено \'+pct(o)+\'%\':\'новая заявка\')));\n  return \'<div class="zc" data-go="s1b" data-arg="\'+o.id+\'"><div class="a"><span>\'+esc(o.car)+\'</span></div><div class="b">Клиент: \'+esc(o.name)+\' · VIN \'+esc(o.vin||\'—\')+\' · \'+esc(o.origin||\'\')+\' → \'+city(o.dest)+\'</div><span class="chip">\'+st+\'</span></div>\';}\n function fold(t,s,l,e){return \'<div class="sh2" style="margin-top:12px">\'+t+\' <span>\'+s+\'</span></div>\'+(l.length?l.map(drow).join(\'\'):\'<div class="nb" style="margin:0">\'+e+\'</div>\');}\n return [\'Доставки и заявки\',\'<div class="tl3">📦 Доставки и заявки</div><div class="sub2">Две папки · заявки и заказы · нажмите, чтобы открыть</div>\'+\n  fold(\'📥 Заявки\',\'новые, без оплаты · \'+zay.length,zay,\'Заявок пока нет.\')+\n  fold(\'📦 Заказы\',\'оплачен аванс · в работе · \'+zak.length,zak,\'Заказов пока нет.\')+\n  \'<div class="nb">Заявку здесь не создают — создаёт только клиент в своём кабинете. Заявка становится заказом после подтверждения оплаты (аванса).</div>\'];};'

EDITS = (
    (_ANCHOR_DELIVERIES, _DELIVERIES),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The «Доставки и заявки» screen split into «Заявки» (no payment yet) and «Заказы» (advance confirmed)."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*deliv2-v1*/') == 1,
        'folder_zayavki': out.count('📥 Заявки') == 1,
        'folder_zakazy': out.count('📦 Заказы') == 1,
        'split_by_payment': out.count('ord[i].paid>0?zak:zay') == 1,
        'old_flat_list_gone': 'Все заказы · нажмите, чтобы открыть' not in out,
        'card_open_kept': out.count('data-go="s1b" data-arg="') >= 1,
        # everything this split must leave intact:
        'routetype_kept': out.count('routetype-v1') == 1,
        'money_kept': out.count('moneyui-v1') == 1 and out.count('function payCard(o)') == 1,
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
