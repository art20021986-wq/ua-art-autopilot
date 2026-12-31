"""Build the CRM-STAGEDATEF-001 candidate — the visible half of the manual stage date on step 5.

Owner 2026-12-29 (step 5, «чтобы я мог менять там что-либо … даты ставить»). The backend (crm_stagedate_001) now lets
stage_done() accept an optional date. This adds a small «📅 Дата этапа» date picker on the CURRENT stage of the stage
block (stageBlock) and makes «✅ Этап N выполнен» send that date; when the owner leaves it empty the server uses now()
exactly as before. Two surgical, anchor-based replacements (marker stagedatef-v1). No other screen/logic/marker changes;
only video/logistika_work.html is rebuilt, and the built page's inline <script> is node --check'd in the tests.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: 'e66c9795939b164011cbf819e46816664858963bd47f9206d931fc6838fec482'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'stagedatef-v1'

_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1',
         'homeproto-v1', 'live-v1', 'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'routetype-v1', 'routeui-v1',
         'sitebtn-v1', 'stageadd-v1', 'stagegate-v1')

# (1) stage block: add a date picker on the current stage, just before the «этап выполнен» button
_A_OLD = 'addBtn("container="+c.id,k)+\n   \'<div class="gb\''
_A_NEW = ('addBtn("container="+c.id,k)+\'<label class="sdl" style="display:block;margin:8px 0 4px;font-size:12px;'
          'color:var(--mut,#789)">📅 Дата этапа <input type="date" class="sdt" data-sdt="\'+c.id+\'-\'+k+\'" '
          'style="font-size:13px;padding:3px 6px;border:1px solid #cbd5e1;border-radius:6px"></label>\'/*stagedatef-v1*/'
          '+\n   \'<div class="gb\'')

# (2) click handler: send the chosen date (or null) with the «stage» action
_B_OLD = ('var n=s.getAttribute("data-n");act("stage",{id:+s.getAttribute("data-stage"),stage:+n},'
          '"✅ Этап "+n+" выполнен — клиентам фото и уведомление");return;}')
_B_NEW = ('var n=s.getAttribute("data-n");var _sd=document.querySelector(\'[data-sdt="\'+s.getAttribute("data-stage")+'
          '\'-\'+n+\'"]\');act("stage",{id:+s.getAttribute("data-stage"),stage:+n,at:(_sd&&_sd.value)?_sd.value:null},'
          '"✅ Этап "+n+" выполнен — клиентам фото и уведомление");return;}/*stagedatef-v1*/')

EDITS = ((_A_OLD, _A_NEW), (_B_OLD, _B_NEW))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*stagedatef-v1*/') == 2,
        'date_input': out.count('type="date" class="sdt"') == 1 and out.count('[data-sdt="') == 1,
        'handler_sends_at': out.count('at:(_sd&&_sd.value)?_sd.value:null') == 1,
        'stageblock_kept': out.count('function stageBlock(') == 1,
        'stage_action_kept': out.count('act("stage",{id:+s.getAttribute("data-stage")') == 1,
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
