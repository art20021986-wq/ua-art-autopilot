"""Build the CRM-CLIENTS-001 candidate: in the owner/manager «Клиенты» screen (S.clients in video/logistika_work.html)
put clients who have paid at the TOP of the common base and highlight them, and make the search box actually work.

Owner 26.12: «В клиентах общей базы все клиенты, первые по списку выделенным цветом кто оплатил, и поиск, чтоб можно
было найти клиентов». The live S.clients groups orders by phone into client cards and shows a dead search placeholder
(a <div class="inp2">). This rebuild:
  • computes each client's paid total (sum of order.paid / order.price),
  • sorts clients so those who paid come first (then by name), and shows a count «оплатили N»,
  • highlights paid clients (class vc.paidc — green left bar + tint) with a «💳 оплатил» pill and «внесено X из Y $»,
  • replaces the dead placeholder with a real <input> that filters the list live by name or phone (cliFind, no CSP),
    with a «Ничего не найдено» line when nothing matches.
Only the one static page video/logistika_work.html changes (S.clients rebuilt + a cliFind helper + one CSS rule).
No server module, no CRM write, no client-record change. Marker clisearch-v1.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = 'video/logistika_work.html'
REPLACED = ()
NEW = ()
SOURCE_SHA256 = {
    TARGET: '216bd4f706f89950168734d1768d632ee328f5dd4d140f95f5382b6bfa960b5e',
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)

MARK = 'clisearch-v1'
_START = 'S.clients=function'   # replace the whole S.clients function block …
_END = 'S.newcli=function'      # … up to (not including) the next screen definition

# CSS: one rule for the paid-client highlight, appended right after the existing input rule.
_CSS_ANCHOR = '.inp2{width:100%;font:inherit}'
_CSS_ADD = _CSS_ANCHOR + '\n.vc.paidc{border-left:4px solid #15803d;background:#eafaf0}'

# New «Клиенты» screen: paid clients first + highlighted, a real search input, and the live filter helper cliFind.
_NEW_CLIENTS = (
    "S.clients=function(){/*clients-live-v1*//*clisearch-v1*/\n"
    " var m={},ord=(B&&B.orders)||[],i,o,k;\n"
    " for(i=0;i<ord.length;i++){o=ord[i];k=o.phone||('#'+o.id);if(!m[k])m[k]={name:o.name,phone:o.phone,cars:[]};m[k].cars.push(o);}\n"
    " var ks=Object.keys(m),j;\n"
    " for(j=0;j<ks.length;j++){var cc=m[ks[j]],pd=0,pr=0,qq;for(qq=0;qq<cc.cars.length;qq++){pd+=cc.cars[qq].paid||0;pr+=cc.cars[qq].price||0;}cc._paid=pd;cc._price=pr;}\n"
    " ks.sort(function(a,b){var pa=m[a]._paid>0?1:0,pb=m[b]._paid>0?1:0;if(pa!==pb)return pb-pa;return (m[a].name||'').localeCompare(m[b].name||'');});\n"
    " var paidn=0;for(j=0;j<ks.length;j++)if(m[ks[j]]._paid>0)paidn++;\n"
    " var h='<div class=\"tl3\">👥 Клиенты</div><div class=\"sub2\">Общая база клиентов · ведут и видят все управляющие · всего '+ks.length+' · оплатили '+paidn+'</div>'+\n"
    "  '<input id=\"clis\" class=\"inp2\" oninput=\"cliFind(this.value)\" placeholder=\"🔎 Поиск по имени или телефону\" autocomplete=\"off\">';\n"
    " if(!ks.length)h+='<div class=\"nb\">Пока нет клиентов и заявок — появятся из заявок логистики автоматически.</div>';\n"
    " h+='<div id=\"clilist\">';\n"
    " for(j=0;j<ks.length;j++){var c=m[ks[j]],last=c.cars[c.cars.length-1],st=last.route_no==null?'новая заявка':(last.container_id!=null?'в пути':'в работе'),q,oo,pct;\n"
    "  var paid=c._paid>0,find=((c.name||'')+' '+(c.phone||'')).toLowerCase();\n"
    "  h+='<div class=\"vc'+(paid?' paidc':'')+'\" data-find=\"'+esc(find)+'\"><div class=\"a\"><span>'+esc(c.name||'—')+'</span>'+(paid?'<i>💳 оплатил</i>':'<i>'+st+'</i>')+'</div>';\n"
    "  h+='<div class=\"b\">🚗 '+c.cars.length+' авто'+(c.phone?' · '+esc(c.phone):'')+(paid?' · внесено '+money(c._paid)+' $'+(c._price?' из '+money(c._price)+' $':''):'')+'</div>';\n"
    "  for(q=0;q<c.cars.length;q++){oo=c.cars[q];pct=oo.price?Math.round(oo.paid/oo.price*100):0;h+='<div class=\"b\">'+esc(oo.car||'—')+(oo.route?' · '+esc(oo.route):'')+' · оплачено '+pct+'%</div>';}\n"
    "  h+='</div>';}\n"
    " h+='</div><div id=\"clinone\" class=\"nb\" style=\"display:none\">Ничего не найдено.</div>';\n"
    " h+='<div class=\"nb\">Сверху — клиенты, которые уже оплатили (выделены зелёным). Общая база — её видят и ведут все управляющие.</div>';\n"
    " return['Клиенты',h];};\n"
)

# Live search filter: hides client cards whose name/phone do not contain the query. No CSP on the site; inline oninput.
_CLIFIND = (
    "function cliFind(v){v=(v||'').trim().toLowerCase();var L=document.getElementById('clilist');if(!L)return;"
    "var cs=L.getElementsByClassName('vc'),k,n=0,hit;for(k=0;k<cs.length;k++){hit=!v||(cs[k].getAttribute('data-find')||'').indexOf(v)>-1;"
    "cs[k].style.display=hit?'':'none';if(hit)n++;}var e=document.getElementById('clinone');if(e)e.style.display=(!v||n)?'none':'';}\n"
)


class CandidateError(ValueError):
    pass


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def page(live):
    """Replace the S.clients block (paid-first + highlight + real search) and add cliFind + the highlight CSS rule."""
    if MARK in live:
        raise CandidateError('ALREADY_PATCHED')
    if live.count(_START) != 1 or live.count(_END) != 1 or live.count(_CSS_ANCHOR) != 1:
        raise CandidateError('ANCHOR_NOT_UNIQUE')
    out = live.replace(_CSS_ANCHOR, _CSS_ADD, 1)
    i = out.index(_START)
    j = out.index(_END)
    if not i < j:
        raise CandidateError('ANCHOR_ORDER')
    out = out[:i] + _NEW_CLIENTS + _CLIFIND + out[j:]
    checks = {
        'mark': out.count(MARK) == 1,
        'clients_live_kept': out.count('clients-live-v1') == 1,
        'search_input': out.count('oninput="cliFind(this.value)"') == 1,
        'clifind': out.count('function cliFind(') == 1,
        'paid_class': out.count('.vc.paidc{') == 1 and "' paidc'" in out,
        'list_wrap': out.count('id="clilist"') == 1,
        'home_kept': out.count('homeproto-v1') == 1,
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
