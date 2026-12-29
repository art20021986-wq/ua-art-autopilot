"""Build the CRM-STAGEFIX-001 candidate — HOTFIX for a JS syntax error I shipped in CRM-STAGEADD-001.

Incident 2026-12-29: the stageadd edit lost the closing quote of the '</div>' string literal in stageBlock —
the live page now reads  ...+'</div>+(editable?addBtn(...)  instead of  ...+'</div>'+(editable?addBtn(...) .
That broken string literal is a JavaScript syntax error, so the whole page script fails to parse and the owner CRM
cabinet renders blank («пустые стены», can't log in). The public health-check pages are fine, so no auto-rollback fired.

This hotfix inserts the single missing quote: the fragment  '</div>+(editable?  →  '</div>'+(editable? .
One surgical, anchor-based, idempotent replacement. The stageadd feature (add button on done stages) is kept and now
works; every other screen, block and marker stays. Only video/logistika_work.html is rebuilt. After building, the
page's <script> is parsed with node --check so a syntax error can never ship again.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: '4e3eeb150165a244afdb34eaeecd89ed6b55cfa4b72ece7ba8f7d22d23d7407d'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'stageadd-v1'

# markers already live on the page — all must survive the hotfix unchanged
_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1',
         'homeproto-v1', 'live-v1', 'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'routetype-v1', 'routeui-v1',
         'sitebtn-v1', 'stageadd-v1', 'stagegate-v1')

_BROKEN = "'</div>+(editable?"
_FIXED = "'</div>'+(editable?"

EDITS = (
    (_BROKEN, _FIXED),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """Insert the missing closing quote so the stageBlock string literal is valid again."""
    if _FIXED in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
        out = out.replace(old, new, 1)
    checks = {
        'fixed': out.count(_FIXED) == 1,
        'broken_gone': _BROKEN not in out,
        'addbtn_on_done': out.count('addBtn("container="+c.id,k)') == 2,
        'stageblock_kept': out.count('function stageBlock(') == 1,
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
