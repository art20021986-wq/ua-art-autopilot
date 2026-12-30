"""Build the CRM-ROROSTG-001 candidate — the stage sequence follows the selected route (owner 2026-12-30, approved
Картинки 9 + 10). In the manager/owner stage block (stageBlock), when the route's cars are of type «Ro-Ro», render the
4 approved Ro-Ro stages instead of the 9 container stages, with labels taken from the order's own route pick:

  1. Приём авто · <origin>        (Рустави / Поти / Батуми — the chosen Georgian pickup/port)
  2. Прибытие · <europort>        (Варна / Констанца)
  3. Одесса · растаможка
  4. Выдача · <dest city>         (Одесса / Киев — the client's choice)

Each Ro-Ro stage keeps the same open controls already live: a date row (sdrow → «stage_date») and «➕ Добавить фото /
видео» (addBtn), on every stage, any time. The container route (9 stages, STG/MAND) is unchanged — the branch only adds
a path for Ro-Ro. Stages 1–4 reuse the existing stages/media machinery (the backend already accepts a date and media on
any stage 1–9), so NO backend change. One surgical anchor-based insert (marker roro-stages-v1); built JS is node --check'd.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {TARGET: 'bd83c7d60fa2a919817d1e088f2cc18c8bf763d93f7d989e7e25b04be890d019'}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)
MARK = 'roro-stages-v1'

_KEEP = ('clients-live-v1', 'clisearch-v1', 'crmfull-v1', 'declby-v1', 'deliv2-v1', 'docsui-v1', 'hdr-v1',
         'homeproto-v1', 'live-v1', 'moneyui-v1', 'ordcard-v1', 'photoui-v1', 'routetype-v1', 'routeui-v1',
         'sitebtn-v1', 'stageadd-v1', 'stagedatef-v1', 'stagegate-v1', 'stageupdf-v1')

# Insert a Ro-Ro branch at the very top of stageBlock, before the 9-stage container loop.
_A_OLD = "function stageBlock(c,editable){var cs=cars(c),h='<div class=\"sth\">';"
_A_NEW = (
    "function stageBlock(c,editable){var cs=cars(c),h='<div class=\"sth\">';"
    "if(cs[0]&&cs[0].route_type===\"Ro-Ro\"){var _o=cs[0];"
    "var RR=[\"1. \u041f\u0440\u0438\u0451\u043c \u0430\u0432\u0442\u043e \u00b7 \"+(_o.origin||\"\u0413\u0440\u0443\u0437\u0438\u044f\"),"
    "\"2. \u041f\u0440\u0438\u0431\u044b\u0442\u0438\u0435 \u00b7 \"+(_o.europort||\"\u043f\u043e\u0440\u0442 \u0415\u0421\"),"
    "\"3. \u041e\u0434\u0435\u0441\u0441\u0430 \u00b7 \u0440\u0430\u0441\u0442\u0430\u043c\u043e\u0436\u043a\u0430\","
    "\"4. \u0412\u044b\u0434\u0430\u0447\u0430 \u00b7 \"+(_o.dest?city(_o.dest):\"\u0423\u043a\u0440\u0430\u0438\u043d\u0430\")];"
    "for(var rk=1;rk<=4;rk++){var rs=c.stages.filter(function(x){return x.stage===rk;})[0];"
    "h+='<div class=\"st'+(rs?' done':' cur')+'\"><div class=\"sn\">'+RR[rk-1]+'</div>'+"
    "(rs?'<div class=\"sd\">'+dt(rs.done_at)+'</div>':'')+"
    "(editable?'<div class=\"th\">'+thumbs(c.media,rk,true)+'</div>'+addBtn(\"container=\"+c.id,rk)+sdrow(c.id,rk,rs?rs.done_at:'',true):'')"
    "+'</div>';}return h+'</div>';}/*roro-stages-v1*/"
)

EDITS = ((_A_OLD, _A_NEW),)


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
        'mark': out.count('/*roro-stages-v1*/') == 1,
        'branch': out.count('cs[0].route_type==="Ro-Ro"') == 1,
        'label_priem': out.count('1. \u041f\u0440\u0438\u0451\u043c \u0430\u0432\u0442\u043e \u00b7 ') == 1,
        'label_pribytie': out.count('2. \u041f\u0440\u0438\u0431\u044b\u0442\u0438\u0435 \u00b7 ') == 1,
        'label_odessa': out.count('3. \u041e\u0434\u0435\u0441\u0441\u0430 \u00b7 \u0440\u0430\u0441\u0442\u0430\u043c\u043e\u0436\u043a\u0430') == 1,
        'label_vydacha': out.count('4. \u0412\u044b\u0434\u0430\u0447\u0430 \u00b7 ') == 1,
        'reuses_sdrow': out.count('sdrow(c.id,rk,') == 1,
        'reuses_addbtn': out.count('addBtn("container="+c.id,rk)') == 1,
        'stageblock_kept': out.count('function stageBlock(') == 1,
        'container_loop_kept': out.count('for(var k=1;k<=9;k++)') == 1,   # the 9-stage path is intact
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
