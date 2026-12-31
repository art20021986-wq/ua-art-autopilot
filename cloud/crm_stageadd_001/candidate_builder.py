"""Build the CRM-STAGEADD-001 candidate from the installed owner/manager CRM page.

Owner request 2026-12-29 (срочно, «в первую очередь»): «чтобы я мог менять фотографии, добавлять на всех видах этапов,
которые нужны». Today the stage block (stageBlock) shows the «➕ Добавить фото / видео» button only on the CURRENT
stage; on already-passed (done) stages you can only delete a photo (✕), not add one. The live server (add_media) already
accepts media for ANY stage 1–9 — the limit is purely in the page. This surfaces the same add button on every done
container stage (2–8), so photos/videos can be added (and, together with the existing ✕, effectively replaced) on all
stages that need them. One surgical anchor-based replacement (marker stageadd-v1). No server/data/logic change; every
other screen, block and marker stays. Only video/logistika_work.html is rebuilt.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: 'd124a952cbdc0775bd37115fcd0636a4649caacfe5944115b4cf95843515f1f2'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'stageadd-v1'

# markers already live on the page — all must survive the patch unchanged
_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1',
         'homeproto-v1', 'live-v1', 'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'routetype-v1', 'routeui-v1',
         'sitebtn-v1', 'stagegate-v1')

_ANCHOR = '''+(k<9?'<div class="th">'+thumbs(c.media,k,editable)+'</div>':'')+'</div>';'''
_NEW = ('''+(k<9?'<div class="th">'+thumbs(c.media,k,editable)+'</div>'''
        '''+(editable?addBtn("container="+c.id,k):'')/*stageadd-v1*/:'')+'</div>';''')

EDITS = (
    (_ANCHOR, _NEW),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """Show the «➕ Добавить фото / видео» button on done container stages, not only the current one."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*stageadd-v1*/') == 1,
        'add_on_done': out.count('''+(editable?addBtn("container="+c.id,k):'')''') == 1,
        'addbtn_fn_kept': out.count('function addBtn(') == 1,
        'stageblock_kept': out.count('function stageBlock(') == 1,
        'current_add_kept': out.count('addBtn("container="+c.id,k)') == 2,  # current stage + new done-stage
        'delete_kept': out.count('data-del="') >= 1,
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
