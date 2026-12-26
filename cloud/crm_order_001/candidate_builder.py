"""Build the CRM-ORDER-001 candidate (owner Вариант 2, step 1 — frontend only): turn the per-order screen S.s1b in
video/logistika_work.html into ONE unified «Карточка заказа» that matches the approved prototype's single order screen,
reusing the data and actions the live CRM already has. No server module, CRM write, money-model or DB change — that is
the later coordinated backend step. Marker ordcard-v1.

The live order was split across steps (s1b заявка, s2b оплата, s3b оформление, s5b этапы контейнера, s6b раскрытие).
Every entry point already opens S.s1b, so rebuilding S.s1b assembles the whole car's journey on one screen:
  • header + key-value (client, phone, VIN, откуда/куда, маршрут, комментарий),
  • 💳 Оплата — payment history (o.payments) + the existing payCard confirm (owner-only stays, 50/100 unchanged here),
  • 🚗 Оформление авто — stage-1 photos/video + «Авто принято» (existing action),
  • 📍 Маршрут и этапы — the car's container stageBlock (existing per-stage photo/«Этап выполнен» actions),
  • 📭 Раскрытие · выдача — stage-9 photos + «Готово» (existing action) when the container is far enough,
  • 📄 Документы заказа — placeholder (the document store is the next backend step).
All action hooks (data-pay/-acc/-stage/-ready/-up) are reused verbatim, so every existing action keeps working.
Only the single static page video/logistika_work.html changes (S.s1b rebuilt). The editable cost, free-form payments
with history and the route editor are the following backend stages (store/DB + /api/logistics), coordinated separately.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: '4eeee19facb6987fbc2bf7ca197910618f21b96e2674958afa89cd9b3291aa7e',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)

MARK = 'ordcard-v1'
_START = 'S.s1b=function'      # replace the whole S.s1b block …
_END = 'function payCard'      # … up to (not including) the payCard helper that follows it

_HD = '<div class="fl" style="margin-top:14px;font-size:14px;font-weight:800">'

_NEW_S1B = (
    "S.s1b=function(id){var o=O(id);if(!o)return S.deliveries();/*ordcard-v1*/\n"
    " var c=o.container_id?C(o.container_id):null,q=\"order=\"+o.id,good1=ok(o.media,1);\n"
    " var h=chip(1,'ЗАКАЗ')+'<div class=\"tl3\">'+esc(o.car)+'</div><div class=\"sub2\">'+esc(o.name)+' · '+(o.route?esc(o.route)+' · ':'')+esc(o.origin)+' → '+city(o.dest)+' · оплачено '+pct(o)+' %</div>';\n"
    " h+=[['Клиент',esc(o.name)],['Телефон',esc(o.phone||'—')],['VIN',esc(o.vin||'—')],['Откуда',esc(o.origin||'—')],['Куда',city(o.dest)],['Маршрут',esc(o.route||'—')],['Комментарий',esc(o.note||'—')]].map(function(r){return '<div class=\"kv\"><span>'+r[0]+'</span><b>'+r[1]+'</b></div>';}).join('');\n"
    " h+='" + _HD + "💳 Оплата</div>';\n"
    " if(o.payments&&o.payments.length)h+='<div class=\"okb\">'+o.payments.map(function(x){return '✅ '+money(x.amount)+' $ подтверждено: <b>'+dt(x.confirmed_at,1)+'</b>';}).join('<br>')+'</div>';\n"
    " h+=payCard(o);\n"
    " h+='" + _HD + "🚗 Оформление авто</div>';\n"
    " h+='<div class=\"fl\">Фото со всех сторон и видео <span class=\"mand\">обязательно</span></div><div class=\"th\">'+thumbs(o.media,1,!o.accepted_at)+(o.accepted_at?'':slots(o.media,1,q))+'</div>'+(o.accepted_at?'<div class=\"okl\">✓ Авто принято · '+dt(o.accepted_at)+'</div>':addBtn(q,1)+'<div class=\"gb'+(good1?'\" data-acc=\"'+o.id+'\"':' off\"')+'>✅ Авто принято'+(good1?'':' · сначала фото и видео')+'</div>');\n"
    " h+='" + _HD + "📍 Маршрут и этапы</div>';\n"
    " if(c)h+=stageBlock(c,true); else h+='<div class=\"nb\">Авто ещё не в контейнере — этапы появятся после формирования контейнера.</div>';\n"
    " if(c&&c.stage>=8){var good9=ok(o.media,9),lbl=o.dest===\"kyiv\"?\"🚚 Готово к отправке в Киев\":\"✅ Готово к выдаче\";\n"
    "  h+='" + _HD + "📭 Раскрытие · выдача</div><div class=\"th\">'+thumbs(o.media,9,!o.ready_at)+(o.ready_at?'':slots(o.media,9,q))+'</div>'+(o.ready_at?'<div class=\"okl\">✓ '+(o.dest===\"kyiv\"?\"готово к отправке в Киев\":\"готово к выдаче\")+' · '+dt(o.ready_at)+'</div>':addBtn(q,9)+'<div class=\"gb'+(good9?'\" data-ready=\"'+o.id+'\"':' off\"')+'>'+lbl+(good9?'':' · сначала фото')+'</div>');}\n"
    " h+='" + _HD + "📄 Документы заказа</div><div class=\"nb\">Договор и инвойс — добавим на следующем этапе.</div>';\n"
    " return['Заказ',h];};\n"
)


class CandidateError(ValueError):
    pass


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """Replace the whole S.s1b block with the unified order card. Idempotent, anchored by index."""
    if MARK in live:
        raise CandidateError('ALREADY_PATCHED')
    if live.count(_START) != 1 or live.count(_END) != 1:
        raise CandidateError('ANCHOR_NOT_UNIQUE')
    i = live.index(_START)
    j = live.index(_END)
    if not i < j:
        raise CandidateError('ANCHOR_ORDER')
    out = live[:i] + _NEW_S1B + live[j:]
    checks = {
        'mark': out.count(MARK) == 1,
        's1b_once': out.count('S.s1b=function') == 1,
        'paycard_kept': out.count('function payCard') == 1,
        'stageblock_reused': 'stageBlock(c,true)' in out,
        'pay_action_kept': 'data-pay="' in out,
        'docs_section': out.count('📄 Документы заказа') == 1,
        'home_kept': out.count('homeproto-v1') == 1,
        'clients_kept': out.count('clisearch-v1') == 1,
        'deliveries_kept': out.count('S.deliveries=function') == 1,
        'hdr_kept': out.count('hdr-v1') == 1,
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
