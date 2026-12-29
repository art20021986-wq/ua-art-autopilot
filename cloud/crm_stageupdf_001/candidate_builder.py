"""Build the CRM-STAGEUPDF-001 candidate — the visible half of «дата + фото/видео на каждом этапе» (owner 2026-12-29,
approved Картинка 5). Backend crm_stageupd_001 added a «stage_date» action that upserts any stage's date with no guard.
This page patch (video/logistika_work.html) adds, in the manager/owner stage block (stageBlock):

  • a small reusable date row — sdrow(id,k,val,ed): a <input type=date> prefilled with the stage's current date and a
    «Сохранить дату» button that posts the «stage_date» action for that stage;
  • that date row on every DONE stage (so a past date can be corrected);
  • on every FUTURE stage: the media thumbnails + «➕ Добавить фото / видео» button (stages 2–8) AND the date row —
    so photos/videos and the date can be set ahead of time, while GPS is off.

The current stage already had its date input + «этап выполнен» (stagedatef-v1) and keeps it. Four surgical anchor-based
replacements (marker stageupdf-v1). No other screen/logic/marker changes; the built inline <script> is node --check'd.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: '394b1251162c67adfc05674d1338951e54f7eca749c536d5ff8d26f372e9ed96'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'stageupdf-v1'

_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1',
         'homeproto-v1', 'live-v1', 'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'routetype-v1', 'routeui-v1',
         'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stagegate-v1')

# (1) a reusable date+save row, defined just before stageBlock
_A_OLD = 'function stageBlock(c,editable){'
_A_NEW = ('function sdrow(id,k,val,ed){if(!ed)return \'\';'
          'return \'<label class="sdl" style="display:block;margin:7px 0 3px;font-size:12px;color:#789">'
          '\U0001F4C5 \u0414\u0430\u0442\u0430 <input type="date" class="sdt" '
          'data-sdt="\'+id+\'-\'+k+\'" value="\'+(val||\'\').slice(0,10)+\'" style="font-size:13px;padding:3px 6px;'
          'border:1px solid #cbd5e1;border-radius:6px"></label><span class="sdsave" data-sdsave="\'+id+\'-\'+k+\'" '
          'style="display:inline-block;margin:4px 0;padding:6px 14px;font-size:13px;background:#2e8b57;'
          'border-radius:8px;color:#fff;font-weight:700;cursor:pointer">\u0421\u043e\u0445\u0440\u0430\u043d\u0438\u0442'
          '\u044c \u0434\u0430\u0442\u0443</span>\';}/*stageupdf-v1*/\n'
          'function stageBlock(c,editable){')

# (2) DONE stage: add the editable date row (correct a past date)
_B_OLD = "':'\u270b \u0432\u0440\u0443\u0447\u043d\u0443\u044e')+'</div>'+(k<9?"
_B_NEW = "':'\u270b \u0432\u0440\u0443\u0447\u043d\u0443\u044e')+'</div>'+sdrow(c.id,k,s.done_at,editable)/*stageupdf-v1*/+(k<9?"

# (3) FUTURE stage: add media (2–8) + date row so it can be filled ahead
_C_OLD = ("else h+='<div class=\"st fut\"><div class=\"sn\">'+k+'. '+STG[k-1]+' '+m+'</div></div>';")
_C_NEW = ("else h+='<div class=\"st fut\"><div class=\"sn\">'+k+'. '+STG[k-1]+' '+m+'</div>'+"
          "(editable?((k>=2&&k<=8?'<div class=\"th\">'+thumbs(c.media,k,true)+'</div>'+addBtn(\"container=\"+c.id,k):'')"
          "+sdrow(c.id,k,'',true)):'')+'</div>';/*stageupdf-v1*/")

# (4) click handler: save the date via the «stage_date» action
_D_OLD = ' var rd=el.closest("[data-ready]");if(rd){'
_D_NEW = (' var sv=el.closest("[data-sdsave]");if(sv){var _k=sv.getAttribute("data-sdsave");var _p=_k.split("-");'
          'var _di=document.querySelector(\'[data-sdt="\'+_k+\'"]\');act("stage_date",{id:+_p[0],stage:+_p[1],'
          'at:(_di&&_di.value)?_di.value:null},"\U0001F4C5 \u0414\u0430\u0442\u0430 \u044d\u0442\u0430\u043f\u0430 "+'
          '_p[1]+" \u0441\u043e\u0445\u0440\u0430\u043d\u0435\u043d\u0430");return;}/*stageupdf-v1*/\n'
          ' var rd=el.closest("[data-ready]");if(rd){')

EDITS = ((_A_OLD, _A_NEW), (_B_OLD, _B_NEW), (_C_OLD, _C_NEW), (_D_OLD, _D_NEW))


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
        'mark': out.count('/*stageupdf-v1*/') == 4,
        'sdrow_fn': out.count('function sdrow(id,k,val,ed){') == 1,
        'date_input': out.count('type="date" class="sdt"') == 2,          # existing current-stage one + sdrow's
        'save_btn': out.count('class="sdsave"') == 1 and out.count('[data-sdsave]') == 1,  # markup + handler
        'handler': out.count('act("stage_date",{id:+_p[0],stage:+_p[1]') == 1,
        'stageblock_kept': out.count('function stageBlock(') == 1,
        'addbtn_kept': out.count('function addBtn(') == 1,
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
