# -*- coding: utf-8 -*-
"""Build the CRM-DESTSTAGE candidate — video/logistika_work.html only (owner замечание 02.01).

Убрать лишний этап «Растаможка · Одесса» из карточки заказа (функция roroOrderBlock). Растаможка проходит НА таможенном
терминале — а это и есть пункт назначения (terminal_odesa / terminal_vinnytsia), поэтому отдельный этап «Растаможка ·
Одесса» дублирует назначение. Для простого «Одесса» назначения он раньше был финалом — теперь финалом везде становится
само назначение (city(o.dest)), показанное как этап. Ключи этапов сохраняются: Погрузка=2, Выезд из порта=3,
назначение=5 (push), так что ранее проставленные даты на ключе 5 не теряются.

Одна хирургическая замена (маркер destfix-v1) на ТЕКУЩЕЙ живой странице (sha 4f863fef, post paynotif-v1):

  roroOrderBlock(o,editable) — массив этапов заказа RR. Было:
    RR=[[2,Погрузка],[3,europort·Выезд из порта],[4,"Растаможка · Одесса"]]; if(city!=="Одесса") RR.push([5,city]);
  Стало:
    RR=[[2,Погрузка],[3,europort·Выезд из порта]]; RR.push([5,city(o.dest)]);
  → этап «Растаможка · Одесса» удалён; назначение теперь финальный этап для ВСЕХ маршрутов (включая простой «Одесса»).

Чисто фронт, только показ этапов. Бэкенд/склад/БД/деньги не трогаются. Контейнерный вид stageBlock («Одесса · растаможка»)
НЕ трогаем — владелец указал на карточку заказа. Собранный inline-JS проверяется node --check.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
# the CURRENT installed live page (post paynotif-v1); verified byte-identical to the live PA file this session.
SOURCE_SHA256 = {TARGET: '4f863fef49c64c885201ac17788907de788b5d51a68f61f285bf530197356bf9'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'destfix-v1'

# markers that must survive unchanged (everything already live, incl. paynotif-v1)
_KEEP = ('clients-live-v1', 'clisearch-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1',
         'moneyui-v1', 'ordcard-v1', 'paynotif-v1', 'photoui-v1', 'roro-order-v1', 'roro-stages-v1', 'roroundo-v1',
         'routetype-v1', 'routeui-v1', 'saybtn-v1', 'saybtn-v2', 'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1',
         'stageopen-v1', 'stageupdf-v1', 'rorodest-front-v1')

# EDIT — drop the hardcoded «Растаможка · Одесса» stage; the destination city/terminal becomes the final stage for all
_OLD = ('RR=[[2,"Погрузка на паром · "+(o.origin||"Грузия")],[3,(o.europort||"порт ЕС")+" · Выезд из порта, '
        'доставка в Одессу"],[4,"Растаможка · Одесса"]];if(city(o.dest)!=="Одесса")RR.push([5,city(o.dest)]);')
_NEW = ('RR=[[2,"Погрузка на паром · "+(o.origin||"Грузия")],[3,(o.europort||"порт ЕС")+" · Выезд из порта, '
        'доставка в Одессу"]];RR.push([5,city(o.dest)]);/*destfix-v1*/')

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
        'mark1': out.count('/*destfix-v1*/') == 1,
        # the redundant customs stage is gone from the order card
        'rastamozhka_stage_gone': out.count('"Растаможка · Одесса"') == 0,
        'rastamozhka_label_gone': out.count('Растаможка · Одесса') == 0,
        # destination is now the final stage for every route (unconditional push)
        'dest_push_unconditional': out.count(']];RR.push([5,city(o.dest)]);/*destfix-v1*/') == 1,
        'old_conditional_gone': out.count('if(city(o.dest)!=="Одесса")RR.push') == 0,
        # the order-card function and its stage render loop are intact
        'roro_block_kept': out.count('function roroOrderBlock(') == 1,
        'stage_loop_kept': out.count('for(var i=0;i<RR.length;i++)') == 1,
        # the container view's own растаможка line is untouched (different string, left as-is)
        'stageblock_untouched': out.count('Одесса · растаможка') == live.count('Одесса · растаможка'),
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
