"""Build the CRM-HOME-001 candidate: rebuild the owner-cabinet HOME screen to match the approved prototype
(crm_proto_001 home_owner) one-to-one, and add the unified «Доставки и заявки» screen the prototype links to.

Owner 26.12: the live CRM must be the approved prototype one-to-one (it is the approved full CRM). The live home
was a conveyor dashboard (todo counters + Грузия/В пути/Украина step rows). The prototype home_owner is: a login
line, a hero «👑 Управление CRM / логистики» → «Доставки и заявки», a «💳 Оплаты на подтверждение (подтверждает
только владелец)» queue, a «🔔 Уведомления» block with «Все уведомления ›», a 6-item menu (Клиенты · Доставки и
заявки · Новый клиент · Команда · Рекомендации · Статистика) and a foot note. This rebuild renders exactly that,
wired to the real board data (B.todo.payments, events(), B.orders), reusing the live page's own classes/helpers.
It also adds S.deliveries — the unified order list (prototype `deliveries`) → each order opens S.s1b.

The step screens (s1…s6, gps, arch, stat, todo, zo) are untouched and still reachable from the order detail and the
menu; only the HOME renderer is replaced and S.deliveries is appended. Marker /*homeproto-v1*/. Only the one static
page video/logistika_work.html is rebuilt — no server module, no CRM write, no client record changes.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: '096948b853ab39c741edb6a1398ca36cf617906fa3e58aea2a1f9aee6cb6a90c',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)

MARK = 'homeproto-v1'
_START = 'S.home=function()'   # replace the whole S.home function block …
_END = 'S.nt=function'         # … up to (not including) the next screen definition

# New HOME screen — the prototype home_owner, wired to real data, using the live page's own classes/helpers.
_NEW_HOME = (
    "S.home=function(){var t=B.todo,pend=t.payments.map(O).filter(Boolean),evs=events();/*homeproto-v1*/\n"
    " return ['Главная','<div style=\"background:#13233a;border:1px solid #2a3b55;border-radius:10px;padding:9px 12px;font-size:12px;color:#9fb2cc;margin-bottom:12px\">🔐 Отдельный вход управляющего по логину · заходят все управляющие</div>'+\n"
    " '<div class=\"crmhero\" data-go=\"deliveries\"><div class=\"t\">👑 Управление CRM / логистики</div><div class=\"d\">UA ART COMPANY · общая база клиентов · все заявки, доставки и клиенты</div></div>'+\n"
    " '<div class=\"sec2\"><div class=\"sh2\">💳 Оплаты на подтверждение <span>подтверждает только владелец</span></div>'+\n"
    "  (pend.length?pend.map(function(o){return '<div class=\"it2\" data-go=\"s2b\" data-arg=\"'+o.id+'\"><div class=\"tx2\"><b>'+esc(o.name)+' · внёс '+money(o.paid)+' $ из '+money(o.price)+' $ · '+pct(o)+'%</b><small>'+esc(o.car)+(o.route?' · '+o.route:'')+'</small></div><span class=\"chip\" style=\"background:linear-gradient(90deg,#c9a24a,#f2c867);color:#0B1524\">Подтвердить ›</span></div>';}).join(''):'<div class=\"nb\" style=\"margin:0\">Очередь пуста — новых оплат на подтверждение нет.</div>')+\n"
    "  '<div class=\"note\">Управляющие заявляют о получении денег и видят эту очередь, но подтвердить оплату может только владелец. После подтверждения клиенту уходит уведомление о зачислении средств.</div></div>'+\n"
    " '<div class=\"ntw\"><div class=\"nh\">🔔 Уведомления'+(evs.length?' <i>'+evs.length+'</i>':'')+'</div>'+(evs.length?evs.slice(0,3).map(ev).join(''):'<div class=\"ne\" style=\"cursor:default\">Пока событий нет.</div>')+(evs.length?'<div class=\"na\" data-go=\"nt\">Все уведомления ›</div>':'')+'</div>'+\n"
    " '<div class=\"sec2\"><div class=\"sh2\">CRM · управление <span>клиенты · команда</span></div><!--crmfull-v1-->'+\n"
    "  row('','👥','Клиенты','общая база, поиск, карточка','','clients')+\n"
    "  row('','📦','Доставки и заявки','заказы: редактировать, маршрут, этап, фото, документы','','deliveries')+\n"
    "  row('','➕','Новый клиент','добавить клиента и запрос','','newcli')+\n"
    "  row('','👔','Команда','управляющие, входы','','team')+\n"
    "  row('','🎁','Рекомендации','реферальные клиенты · 100 $ за авто','','ref')+\n"
    "  row('','📊','Статистика','клиенты · запросы · авто','','stat')+'</div>'+\n"
    " '<div class=\"nb\">Общий рабочий процесс — заходят и видят все управляющие · отдельный вход (не личный кабинет клиента).</div>'];};\n"
)

# New screen «Доставки и заявки» — the prototype `deliveries` unified order list → each opens S.s1b.
_NEW_DELIVERIES = (
    "S.deliveries=function(){var ord=(B&&B.orders)||[];\n"
    " return ['Доставки и заявки','<div class=\"tl3\">📦 Доставки и заявки</div><div class=\"sub2\">Все заказы · нажмите, чтобы открыть</div>'+\n"
    "  (ord.length?ord.map(function(o){var st=o.ready_at?'готово к выдаче':(o.accepted_at?'в пути':(o.paid>=o.price?'оплачено 100% · заявка':(o.paid?'оплачено '+pct(o)+'% · заявка':'новая заявка')));\n"
    "   return '<div class=\"zc\" data-go=\"s1b\" data-arg=\"'+o.id+'\"><div class=\"a\"><span>'+esc(o.car)+'</span></div><div class=\"b\">Клиент: '+esc(o.name)+' · VIN '+esc(o.vin||'—')+' · '+esc(o.origin||'')+' → '+city(o.dest)+'</div><span class=\"chip\">'+st+'</span></div>';}).join(''):'<div class=\"nb\" style=\"margin:0\">Заказов пока нет.</div>')+\n"
    "  '<div class=\"nb\">Заявку здесь не создают — создаёт только клиент в своём кабинете.</div>'];};\n"
)


class CandidateError(ValueError):
    pass


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """Replace the whole S.home block with the prototype home + append S.deliveries. Idempotent, anchored by index."""
    if MARK in live:
        raise CandidateError('ALREADY_PATCHED')
    if live.count(_START) != 1 or live.count(_END) != 1:
        raise CandidateError('ANCHOR_NOT_UNIQUE:%d:%d' % (live.count(_START), live.count(_END)))
    i = live.index(_START)
    j = live.index(_END)
    if not i < j:
        raise CandidateError('ANCHOR_ORDER')
    out = live[:i] + _NEW_HOME + _NEW_DELIVERIES + live[j:]
    checks = {
        'mark': out.count(MARK) == 1,
        'deliveries_screen': out.count('S.deliveries=function') == 1,
        'hero_to_deliveries': out.count('data-go="deliveries"') == 1,          # hero literal
        'menu_to_deliveries': "'','deliveries')" in out,                        # menu row call
        'old_hero_gone': 'data-go="arch"><div class="t">👑' not in out,
        'crmfull_kept': out.count('<!--crmfull-v1-->') == 1,
        'clients_live_kept': out.count('clients-live-v1') >= 1,
    }
    if not all(checks.values()):
        raise CandidateError('PATCH_FAILED:' + ','.join(k for k, v in checks.items() if not v))
    return out


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise CandidateError('INPUT_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    candidate[TARGET] = page(source[TARGET].decode('utf-8')).encode('utf-8')
    return candidate
