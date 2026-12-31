"""Build the CRM-BONUS-001 candidate from the installed owner/manager CRM page.

Owner request 2026-12-29 (approved mockup «Картинка 2»): add a «🎁 Бонусы» screen for the managers Зина and Оля. Bonus is
12.5 $ per delivered car, credited in the month the car got «Разрешение к выдаче» (o.ready_at), counted over ALL cars.
The screen shows the current month total, a per-month bar chart, and a next-month forecast from cars still in work
(o.accepted_at set, o.ready_at not). Pure front-end: computed from B.orders already on the page — no server, no new data,
no CRM write. Two surgical anchor-based edits of video/logistika_work.html (marker /*bonusui-v1*/): add the S.bonus screen
and a «Бонусы» row to the home menu (crmfull-v1). The stage gate (stagegate-v1), two folders (deliv2-v1), route-type
(routetype-v1), money (moneyui-v1), documents (docsui-v1), route editor and the CRM shell stay.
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
MARK = 'bonusui-v1'

_ROW_OLD = "row('','📊','Статистика','клиенты · запросы · авто','','stat')+'</div>'"
_ROW_NEW = "row('','📊','Статистика','клиенты · запросы · авто','','stat')+row('','💰','Бонусы','Зина и Оля · 12,5 $ за авто · прогноз','','bonus')+'</div>'"
_HOME_ANCHOR = 'S.home=function(){var t=B.todo,pend=t.payments.map(O).filter(Boolean),evs=events();/*homeproto-v1*/'
_HOME_NEW = 'S.bonus=function(){/*bonusui-v1*/var RATE=12.5,ord=(B&&B.orders)||[],now=new Date(),cm=now.getMonth(),cy=now.getFullYear(),i,o,d,key;var bym={};for(i=0;i<ord.length;i++){o=ord[i];if(o.ready_at){d=new Date(o.ready_at);key=d.getFullYear()+\'-\'+d.getMonth();(bym[key]=bym[key]||[]).push(o);}}var curKey=cy+\'-\'+cm,curList=bym[curKey]||[],curN=curList.length,curSum=curN*RATE;var prog=0;for(i=0;i<ord.length;i++){o=ord[i];if(o.accepted_at&&!o.ready_at)prog++;}var fcSum=prog*RATE;var ms=[],k,dd,ky;for(k=3;k>=0;k--){dd=new Date(cy,cm-k,1);ky=dd.getFullYear()+\'-\'+dd.getMonth();ms.push({l:MON[dd.getMonth()],n:(bym[ky]||[]).length});}var maxn=prog;for(k=0;k<ms.length;k++){if(ms[k].n>maxn)maxn=ms[k].n;}if(maxn<1)maxn=1;function fmt(n){return money(n%1?n.toFixed(1).replace(\'.\',\',\'):n);}var bch=\'<div style="display:flex;align-items:flex-end;gap:10px;height:130px;padding:6px 4px 0">\';for(k=0;k<ms.length;k++){var hp=Math.round(ms[k].n/maxn*100),gr=(k===ms.length-1);bch+=\'<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%"><div style="font-size:12px;font-weight:800;margin-bottom:4px">\'+ms[k].n+\'</div><div style="width:100%;border-radius:7px 7px 0 0;background:\'+(gr?\'#166b3a\':\'#8a2650\')+\';height:\'+hp+\'%"></div><div style="font-size:11px;color:#7d6a5b;margin-top:5px;text-align:center">\'+ms[k].l+\'<br>\'+fmt(ms[k].n*RATE)+\' $</div></div>\';}var fhp=Math.round(prog/maxn*100);bch+=\'<div style="flex:1;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;height:100%"><div style="font-size:12px;font-weight:800;margin-bottom:4px">~\'+prog+\'</div><div style="width:100%;border-radius:7px 7px 0 0;height:\'+fhp+\'%;background:repeating-linear-gradient(45deg,#c9a23a,#c9a23a 6px,#d9b65a 6px,#d9b65a 12px)"></div><div style="font-size:11px;color:#7d6a5b;margin-top:5px;text-align:center">\'+MON[(cm+1)%12]+\'<br>прогноз</div></div></div>\';var list=curList.length?curList.map(function(o){return \'<div style="display:flex;justify-content:space-between;font-size:14px;padding:5px 0;border-top:1px dashed #ecdfce"><span>\'+esc(o.car||\'—\')+(rl(o)?\' · \'+esc(rl(o)):\'\')+\'</span><b>\'+fmt(RATE)+\' $</b></div>\';}).join(\'\'):\'<div class="nb" style="margin:0">В этом месяце пока нет выданных авто.</div>\';var h=\'<div class="tl3">🎁 Бонусы</div><div class="sub2">Зина и Оля · 12,5 $ за каждое выданное авто · каждому · считается по всем авто</div>\'+\'<div style="background:#fff;border:1px solid #ece3d7;border-radius:14px;padding:14px;margin-top:12px"><div class="sub2">Этот месяц · \'+MON[cm]+\'</div><div style="font-family:Georgia,serif;font-size:32px;font-weight:800;color:#166b3a;line-height:1.1">\'+fmt(curSum)+\' $</div>\'+\'<div style="display:flex;justify-content:space-between;font-size:14px;padding:5px 0;border-top:1px dashed #ecdfce"><span style="color:#7d6a5b">Выдано машин за \'+MON[cm]+\'</span><b>\'+curN+\'</b></div>\'+\'<div style="display:flex;justify-content:space-between;font-size:14px;padding:5px 0;border-top:1px dashed #ecdfce"><span style="color:#7d6a5b">Бонус за машину</span><b>× 12,5 $</b></div>\'+\'<div style="display:flex;justify-content:space-between;font-size:14px;padding:5px 0;border-top:1px dashed #ecdfce"><span style="color:#7d6a5b">Зачислено за \'+MON[cm]+\'</span><b style="color:#166b3a">\'+fmt(curSum)+\' $</b></div>\'+\'<div class="nb">Бонус за машину зачисляется в тот месяц, когда по ней пришло «✅ Разрешение к выдаче». Итог за месяц фиксируется по его окончании.</div></div>\'+\'<div style="font-weight:800;font-size:14px;margin:16px 2px 8px">📊 Выдано машин по месяцам</div>\'+bch+\'<div style="background:#fff;border:1px dashed #c9a23a;border-radius:14px;padding:14px;margin-top:12px"><div class="sub2">Прогноз бонусов · \'+MON[(cm+1)%12]+\' <span style="display:inline-block;background:#eaf5ee;color:#166b3a;font-size:11px;font-weight:800;border-radius:7px;padding:2px 7px">ориентир</span></div><div style="font-family:Georgia,serif;font-size:24px;font-weight:800;color:#9a7a1e">≈ \'+fmt(fcSum)+\' $</div>\'+\'<div style="display:flex;justify-content:space-between;font-size:14px;padding:5px 0;border-top:1px dashed #ecdfce"><span style="color:#7d6a5b">Сейчас в работе (в пути / оформление)</span><b>≈ \'+prog+\' авто</b></div>\'+\'<div style="display:flex;justify-content:space-between;font-size:14px;padding:5px 0;border-top:1px dashed #ecdfce"><span style="color:#7d6a5b">Ожидается к зачислению</span><b>≈ \'+fmt(fcSum)+\' $</b></div>\'+\'<div class="nb" style="margin-top:8px">Прогноз считается по машинам, которые уже в пути и на оформлении — чтобы заранее видеть примерную сумму бонусов следующего месяца.</div></div>\'+\'<div style="font-weight:800;font-size:14px;margin:16px 2px 8px">🚗 Выданные в \'+MON[cm]+\'</div><div style="background:#fff;border:1px solid #ece3d7;border-radius:14px;padding:14px;margin-top:12px;margin-top:0">\'+list+(curList.length?\'<div style="display:flex;justify-content:space-between;font-size:14px;padding:5px 0;border-top:1px dashed #ecdfce;border-top:2px solid #e3d7c6"><span style="font-weight:800">Итого \'+MON[cm]+\'</span><b style="color:#166b3a">\'+fmt(curSum)+\' $</b></div>\':\'\')+\'</div>\';return[\'Бонусы\',h];};\nS.home=function(){var t=B.todo,pend=t.payments.map(O).filter(Boolean),evs=events();/*homeproto-v1*/'

EDITS = (
    (_ROW_OLD, _ROW_NEW),
    (_HOME_ANCHOR, _HOME_NEW),
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """The owner/manager CRM page with a «🎁 Бонусы» screen and a home-menu row added."""
    if MARK in live:
        raise ValueError('ALREADY_PATCHED')
    out = live
    for old, new in EDITS:
        n = out.count(old)
        if n != 1:
            raise ValueError('ANCHOR_NOT_UNIQUE:' + str(n))
        out = out.replace(old, new, 1)
    checks = {
        'mark': out.count('/*bonusui-v1*/') == 1,
        'screen_added': out.count('S.bonus=function()') == 1,
        'menu_row_added': out.count("'Бонусы','Зина и Оля · 12,5 $ за авто · прогноз','','bonus'") == 1,
        'rate_shown': out.count('Бонус за машину</span>') == 1,
        'forecast': out.count('Прогноз бонусов') == 1,
        'ready_at_based': out.count('if(o.ready_at)') >= 1,
        'stagegate_kept': out.count('stagegate-v1') == 1,
        'deliv2_kept': out.count('deliv2-v1') == 1,
        'routetype_kept': out.count('routetype-v1') == 1,
        'home_kept': out.count('homeproto-v1') == 1,
        'crmfull_kept': out.count('crmfull-v1') == 1,
        'money_kept': out.count('moneyui-v1') == 1 and out.count('function payCard(o)') == 1,
        'docsui_kept': out.count('docsui-v1') == 1,
        'routeui_kept': out.count('routeui-v1') == 1,
        'sitebtn_kept': out.count('sitebtn-v1') == 1,
        'clients_live_kept': out.count('clients-live-v1') == 1,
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
