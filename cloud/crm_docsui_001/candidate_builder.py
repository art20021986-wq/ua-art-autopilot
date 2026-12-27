"""Build the CRM-DOCSUI-001 candidate from the installed owner/manager CRM page.

Stage 4 FRONTEND (owner 2026-12-27 «Делай экран документов»): replace the «📄 Документы заказа» placeholder in the order
card (s1b) of video/logistika_work.html with the real documents screen, matching the approved prototype: a list of the
order's documents (each: 📄 filename, date·size, a download link, and a ✕ remove), and a «📎 Прикрепить документ» button
that uploads any file. The button POSTs the backend endpoint upload_doc (save_document) with order + filename; the list
reads o.docs from the board; download is a plain link to doc/<id> (served as an attachment); remove POSTs doc_delete.
All of these backend endpoints are added by the CRM-DOCS backend patch, which goes live first. Reuses the page's own
re-render model (data-* + draw()/load()) and existing classes (.ad, .x, .nb) — no new CSS, no client record changes.
Only the single static page is rebuilt.

Six surgical, anchor-based injections (marker /*docsui-v1*/ makes the change detectable):
  1. the documents section inside S.s1b, replacing the placeholder;
  2. docList(o) + kb() render helpers, right after addBtn();
  3. a dedicated hidden <input id="docfile"> next to the media file input;
  4. a docTarget state variable next to upTarget;
  5. the click handlers (attach + remove), right before the [data-up] handler;
  6. the #docfile change handler (the actual upload_doc POST), right before the final load() bootstrap.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: 'ccef3abea2a01f65d98ec6a849cba8af707465c347b219ce1213cc5cdae0b5ff',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'docsui-v1'

# 1) The documents section inside S.s1b, replacing the placeholder «...добавим на следующем этапе.».
_ANCHOR_DOCS = ('h+=\'<div class="fl" style="margin-top:14px;font-size:14px;font-weight:800">📄 Документы заказа</div>'
                '<div class="nb">Договор и инвойс — добавим на следующем этапе.</div>\';')
_DOCS = ('h+=\'<div class="fl" style="margin-top:14px;font-size:14px;font-weight:800">📄 Документы заказа</div>\';'
         'h+=docList(o);'
         'h+=\'<div class="ad" data-docup="\'+o.id+\'">📎 Прикрепить документ</div>\';')

# 2) Render helpers, right after addBtn(). docList renders o.docs (download link + date/size + remove); kb formats size.
_ANCHOR_HELPERS = ("function addBtn(q,stage){return '<div class=\"ad\" data-up=\"'+q+'&stage='+stage+'\">"
                   "➕ Добавить фото / видео</div>';}")
_HELPERS = (
    _ANCHOR_HELPERS
    + '\nfunction docList(o){var d=o.docs||[];if(!d.length)return \'<div class="nb">Документов пока нет. Можно прикрепить договор, инвойс или любой файл.</div>\';/*docsui-v1*/'
    + '\n return d.map(function(x){return \'<div style="display:flex;align-items:center;gap:8px;padding:8px 0;border-bottom:1px solid var(--line,#eee)">\''
    + '+\'<a href="\'+API+\'doc/\'+x.id+\'" target="_blank" rel="noopener" style="flex:1;font-weight:700;color:#0a58ca;text-decoration:none">📄 \'+esc(x.filename)+\'</a>\''
    + '+\'<span style="font-size:12px;color:var(--mut)">\'+dt(x.at)+\' · \'+kb(x.size)+\'</span>\''
    + '+\'<i class="x" data-docdel="\'+x.id+\'" style="cursor:pointer">✕</i></div>\';}).join("");}'
    + '\nfunction kb(n){n=+n||0;return n<1024?n+\' Б\':n<1048576?(n/1024).toFixed(0)+\' КБ\':(n/1048576).toFixed(1)+\' МБ\';}'
)

# 3) A dedicated hidden file input for documents (separate from the media #file input).
_ANCHOR_FILE = '<input type="file" id="file" hidden>'
_FILE = '<input type="file" id="file" hidden><input type="file" id="docfile" hidden>'

# 4) docTarget state (the order a document is being attached to), next to upTarget.
_ANCHOR_UP = 'upTarget=null,payPart={};'
_UP = 'upTarget=null,docTarget=null,payPart={};'

# 5) Click handlers (attach opens the doc input; remove POSTs doc_delete), right before the [data-up] handler.
_ANCHOR_CLICK = ' var u=el.closest("[data-up]");'
_CLICK = (
    ' var dd=el.closest("[data-docdel]");if(dd){e.stopPropagation();if(confirm("Убрать этот документ?"))act("doc_delete",{id:+dd.getAttribute("data-docdel")},"Документ убран");return;}'
    ' var du=el.closest("[data-docup]");if(du){docTarget=du.getAttribute("data-docup");var dinp=document.getElementById("docfile");dinp.value="";dinp.click();return;}'
    + _ANCHOR_CLICK
)

# 6) The #docfile change handler — the actual upload_doc POST (any file up to 25 MB), right before the final bootstrap.
_ANCHOR_END = 'load();\n})();'
_END = (
    'document.getElementById("docfile").addEventListener("change",function(){var f=(this.files||[])[0];if(!f)return;'
    'if(f.size>25*1024*1024){toast("Файл больше 25 МБ — так не получится",1);return;}'
    'toast("Загружаю документ…");'
    'fetch(API+"upload_doc?order="+docTarget+"&name="+encodeURIComponent(f.name),{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/octet-stream"},body:f})'
    '.then(function(r){if(r.ok){load();toast("📎 Документ прикреплён");}else toast("Не получилось загрузить документ",1);}).catch(function(){toast("Нет связи. Попробуйте ещё раз.",1);});});'
    '\nload();\n})();'
)

EDITS = (
    (_ANCHOR_DOCS, _DOCS),
    (_ANCHOR_HELPERS, _HELPERS),
    (_ANCHOR_FILE, _FILE),
    (_ANCHOR_UP, _UP),
    (_ANCHOR_CLICK, _CLICK),
    (_ANCHOR_END, _END),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The owner/manager CRM order card (s1b) with the documents screen added, matching the approved prototype."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:%d:%s' % (n, old[:28]))
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*docsui-v1*/') == 1,
        'docs_section': out.count('h+=docList(o);') == 1 and out.count('data-docup="') == 1,
        'helpers': out.count('function docList(o)') == 1 and out.count('function kb(') == 1,
        'placeholder_gone': 'добавим на следующем этапе' not in out,
        'doc_input': out.count('id="docfile"') == 1 and out.count('getElementById("docfile")') == 2,
        'target_var': out.count('docTarget=null') == 1,
        'click_handlers': out.count('[data-docdel]') >= 1 and out.count('[data-docup]') >= 1,
        'upload_handler': out.count('upload_doc?order=') == 1 and out.count("doc_delete") == 1,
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
