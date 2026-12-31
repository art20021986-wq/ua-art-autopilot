"""Build the CRM-PHOTOUI-001 candidate from the installed owner/manager CRM page.

Owner request 2026-12-29 (поток правок, «фото в Оформлении авто: иконки больше»): the photo/video thumbnails in the
order card are small (66×44) and their action icons hard to tap on a phone — the delete ✕ is only 15×15 and the video
▶ marker is 15px. Enlarge, CSS-only, so they are comfortable to tap: thumbnail 66×44 → 88×58, delete ✕ 15×15 → 24×24
(font 10 → 15), video/▶ marker 15 → 22px. Three surgical anchor-based CSS replacements (marker /*photoui-v1*/). No
markup/logic/data/server change. Every other screen, block and marker stays. Only video/logistika_work.html is rebuilt.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: '859878805b6e9881fe57cb3f625c56aa670514fa30b602af2b193e1ceb5ebeed'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'photoui-v1'

# markers already live on the page — all must survive the patch unchanged
_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1', 'homeproto-v1', 'live-v1',
         'moneyui-v1', 'ordcard-v1', 'routetype-v1', 'routeui-v1', 'sitebtn-v1', 'stagegate-v1')

_A_THUMB = '.th b{width:66px;height:44px;border-radius:8px;background:linear-gradient(160deg,#8a9bb0,#3f4d60);color:#fff;font-size:9px;'
_N_THUMB = '.th b{width:88px;height:58px;border-radius:8px;background:linear-gradient(160deg,#8a9bb0,#3f4d60);color:#fff;font-size:10px;/*photoui-v1*/'

_A_EM = '.th b em{font-style:normal;font-size:15px}'
_N_EM = '.th b em{font-style:normal;font-size:22px}'

_A_X = '.th b .x{position:absolute;top:2px;right:3px;font-size:10px;background:rgba(0,0,0,.55);border-radius:50%;width:15px;height:15px;'
_N_X = '.th b .x{position:absolute;top:3px;right:3px;font-size:15px;background:rgba(0,0,0,.6);border-radius:50%;width:24px;height:24px;'

EDITS = (
    (_A_THUMB, _N_THUMB),
    (_A_EM, _N_EM),
    (_A_X, _N_X),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """Enlarge photo thumbnails and their action icons (CSS only)."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d' % n)
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*photoui-v1*/') == 1,
        'thumb_bigger': out.count('.th b{width:88px;height:58px;') == 1 and out.count('width:66px;height:44px;') == 0,
        'em_bigger': out.count('.th b em{font-style:normal;font-size:22px}') == 1,
        'x_bigger': out.count('width:24px;height:24px;') >= 1 and '.th b .x{position:absolute;top:2px;right:3px;font-size:10px;' not in out,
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
