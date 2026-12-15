"""Сборка рабочего стола владельца и менеджера logistika_work.html (GE-UA-CRM-001).

Вид — как кликабельный макет cloud/ge_ua_route_001/proto/kabinet_vladelca.html (замечания владельца 1–7, 11.12):
стили берутся оттуда без изменений, данные — с /api/logistics/board. Запуск из папки пакета: python3 work_page.py
"""
from pathlib import Path
import re

HERE = Path(__file__).parent
PROTO = HERE.parent / 'ge_ua_route_001' / 'proto' / 'kabinet_vladelca.html'
EXTRA = '''
.ld{text-align:center;color:#4a2a34;padding:30px 10px;font-size:14px}
.th b{position:relative;background-size:cover;background-position:center}
.th b .x{position:absolute;top:-6px;right:-6px;width:20px;height:20px;border-radius:50%;
 background:#b91c1c;color:#fff;font-size:12px;line-height:20px;text-align:center;font-style:normal}
.gb.off{pointer-events:none}.pc.sel{box-shadow:0 0 0 2px #5e1230}
.inp2{width:100%;font:inherit}.inp2:focus{outline:2px solid #f4b740}
.rm{float:right;font-size:12px;color:#b91c1c;font-weight:800;cursor:pointer}
.dl{display:flex;gap:6px;margin-top:8px}.dl input{flex:1;font:inherit;font-size:14px;border:1px solid #c9b3ba;border-radius:10px;padding:8px;background:#fff}
.view{position:fixed;inset:0;background:rgba(0,0,0,.92);display:none;align-items:center;justify-content:center;z-index:20}
.view.on{display:flex}.view img,.view video{max-width:100%;max-height:100%}
.view button{position:absolute;top:10px;right:12px;font-size:28px;color:#fff;background:none;border:0}
.pay2{display:flex;gap:6px;margin-top:8px}.pay2 .chips{margin:0}
.cxl{position:relative;z-index:1}
.ntw{background:#fff;border:2px solid #5e1230;border-radius:16px;padding:10px 12px;margin:0 0 12px}
.ntw .nh{display:flex;align-items:center;justify-content:space-between;font-weight:800;font-size:16px;color:#2a1018}
.ntw .nh i{font-style:normal;background:#5e1230;color:#fff;border-radius:10px;font-size:12px;padding:3px 9px}
.ntw .ne{border-left:4px solid #5e1230;background:#faf6f2;border-radius:10px;padding:7px 9px;margin-top:8px;font-size:14px;font-weight:600;color:#2a1018;cursor:pointer}
.ntw .ne small{display:block;color:#6b5a60;font-weight:400;margin-top:3px}
.ntw .na{display:block;text-align:center;border:2px solid #5e1230;border-radius:12px;padding:8px;margin-top:9px;font-weight:800;color:#5e1230;cursor:pointer}
'''

JS = r'''
(function(){
"use strict";
var API="/api/logistics/",B=null,hist=[],cur="home",arg=null,sel={},upTarget=null,payPart={};
var STG=["Приняли авто","Загрузка в контейнер, Поти","Поти → Батуми","Паром Батуми → Варна","Варна: выгрузка, погрузка на контейнеровоз","Варна → Одесса","Таможня, Одесса","Выгрузка на спецплощадке","Раскрытие контейнера"];
var MAND={1:"фото + видео",2:"фото + видео",4:"фото",5:"фото + видео",7:"фото + видео",8:"фото + видео",9:"фото + видео"};
var NEED={1:[1,1],2:[1,1],4:[1,0],5:[1,1],7:[1,1],8:[1,1],9:[1,1]};
var SLOTS=["спереди","сзади","слева","справа","салон"];
var MON=["янв","фев","мар","апр","мая","июн","июл","авг","сен","окт","ноя","дек"];
var DAYS=["Воскресенье","Понедельник","Вторник","Среда","Четверг","Пятница","Суббота"];
var ERR={media:"Сначала обязательные фото и видео.",state:"Это действие сейчас недоступно — обновите экран.",payment:"Эта оплата уже подтверждена.",
 gps:"Проверьте номер GPS: цифры и буквы.",not_ready:"Не все машины готовы.",seats:"В контейнере 1–5 машин.",queue:"Машины — только из очереди.",
 file:"Этот файл не подходит: нужны фото (JPG, PNG, HEIC) или видео (MP4, MOV) — до 15 МБ фото и 60 МБ видео.",staff:"Нет доступа.",login:"Войдите заново."};
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,function(c){return{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function money(n){return String(n).replace(/\B(?=(\d{3})+(?!\d))/g," ");}
function dt(iso,y){if(!iso)return"";var d=new Date(iso);return d.getDate()+" "+MON[d.getMonth()]+(y?" "+d.getFullYear():"")+", "+("0"+d.getHours()).slice(-2)+":"+("0"+d.getMinutes()).slice(-2);}
function dd(iso){if(!iso)return"";var d=new Date(iso);return("0"+d.getDate()).slice(-2)+"."+("0"+(d.getMonth()+1)).slice(-2);}
function days(a,b){return Math.max(0,Math.round(((b?new Date(b):new Date())-new Date(a))/864e5));}
function rl(o){return o.route||"";}
function cl(n){return "№ "+("00"+n).slice(-3);}
function city(d){return d==="kyiv"?"Киев":"Одесса";}
function toast(t,bad){var e=document.getElementById("toast");e.textContent=t;e.style.background=bad?"#b91c1c":"#14532d";e.style.display="block";clearTimeout(e._t);e._t=setTimeout(function(){e.style.display="none";},3500);}
function get(p){return fetch(API+p,{credentials:"same-origin",cache:"no-store"}).then(function(r){return r.json().then(function(j){j._s=r.status;return j;});});}
function post(p,b){return fetch(API+p,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/json"},body:JSON.stringify(b)}).then(function(r){return r.json().then(function(j){j._s=r.status;return j;});});}
function act(p,b,ok){return post(p,b).then(function(r){if(r._s!==200){toast(ERR[r.error]||"Не получилось. Попробуйте ещё раз.",1);return;}if(ok)toast(ok);return load().then(function(){return r;});}).catch(function(){toast("Нет связи. Попробуйте ещё раз.",1);});}
function O(id){return B.orders.filter(function(o){return o.id===id;})[0];}
function C(id){return B.containers.filter(function(c){return c.id===id;})[0];}
function cars(c){return B.orders.filter(function(o){return o.container_id===c.id;});}
function have(list,stage){var k={};list.forEach(function(m){if(m.stage===stage)k[m.kind]=1;});return k;}
function ok(list,stage){var n=NEED[stage],h=have(list,stage);return !n||((!n[0]||h.photo)&&(!n[1]||h.video));}
/* 🔔 уведомления владельца — из тех же данных: заявки, оплаты, приём, контейнер, этапы, выдача (только информация) */
function events(){var e=[];B.orders.forEach(function(o){var w=esc(o.name)+' · '+esc(o.car);
  e.push({at:o.created_at,t:'📝 Новая заявка · '+w,s:1,go:'s1'});
  (o.payments||[]).forEach(function(p){e.push({at:p.confirmed_at,t:'💳 Оплата '+money(p.amount)+' $ подтверждена · '+w+(o.route?' · '+o.route:''),s:2,go:'s2'});});
  if(o.accepted_at)e.push({at:o.accepted_at,t:'🚗 Авто принято · '+w+' · '+rl(o),s:3,go:'s3'});
  if(o.ready_at)e.push({at:o.ready_at,t:'✅ Готово к выдаче · '+w+' · '+city(o.dest),s:6,go:'s6'});});
 B.containers.forEach(function(c){e.push({at:c.formed_at,t:'📦 Контейнер '+cl(c.id)+' сформирован · '+cars(c).length+' авто',s:4,go:'s5'});
  (c.stages||[]).forEach(function(x){e.push({at:x.done_at,t:'⛴ '+cl(c.id)+' — этап '+x.stage+' «'+STG[x.stage-1]+'» пройден'+(x.via==='gps'?' · 📡 GPS':''),s:x.stage<9?5:6,go:x.stage<8?'s5':'s6'});});
  if(c.closed_at)e.push({at:c.closed_at,t:'🔒 Маршрут '+cl(c.id)+' закрыт',s:6,go:'arch'});});
 return e.filter(function(x){return x.at;}).sort(function(a,b){return a.at<b.at?1:-1;});}
function ev(x){return '<div class="ne" data-go="'+x.go+'">'+x.t+'<small>'+dt(x.at)+' · шаг '+x.s+'</small></div>';}
function bell(){var e=events();if(!e.length)return '<div class="ntw"><div class="nh">🔔 Уведомления</div><div class="ne" style="cursor:default">Пока событий нет.</div></div>';
 return '<div class="ntw"><div class="nh">🔔 Уведомления <i>'+e.length+'</i></div>'+e.slice(0,2).map(ev).join("")+(e.length>2?'<div class="na" data-go="nt">Все уведомления ›</div>':'')+'</div>';}
function pct(o){return Math.round(100*o.paid/o.price);}
function title(n,t,s){return '<div class="tl3">'+(n?'<span class="num" style="display:inline-flex;width:32px;height:32px;font-size:17px;vertical-align:middle;margin-right:6px">'+n+'</span>':'')+t+'</div>'+(s?'<div class="sub2">'+s+'</div>':'');}
function chip(n,t){return '<div class="stp"><b>'+n+'</b>ШАГ '+n+' · '+t+'</div>';}
function TD(t){return t?'<div class="todo">'+t+'</div>':'';}
function I(t){return t?'<div class="inf">'+t+'</div>':'';}
function row(n,ic,t,sm,badge,go,red){return '<div class="it2'+(red?" red":"")+'" data-go="'+go+'"><div class="ic2">'+(n?'<div class="nn2">'+n+'</div>':'')+ic+'</div><div class="tx2"><b>'+t+'</b><small>'+sm+'</small></div>'+badge+'<div class="ar2">›</div></div>';}
function item(n,t,sm,b,go,a){return '<div class="vc" data-go="'+go+'"'+(a!=null?' data-arg="'+a+'"':'')+' style="display:flex;align-items:center;gap:9px"><div class="num" style="flex:none">'+n+'</div><div style="flex:1"><div class="a"><span>'+t+'</span></div><div class="b">'+sm+'</div></div><span class="'+(b==="заявка"?"inf":"todo")+'">'+b+'</span><span class="ar2">›</span></div>';}
function thumbs(list,stage,del){return list.filter(function(m){return m.stage===stage;}).map(function(m){
 return '<b class="'+(m.kind==="video"?"v":"")+'" data-m="'+m.id+'" data-k="'+m.kind+'"'+(m.kind==="photo"?' style="background-image:url('+API+'media/'+m.id+')"':'')+'>'+(m.kind==="video"?'<em>▶</em>':'<em>&nbsp;</em>')+esc(m.label||(m.kind==="video"?"видео":"фото"))+(del?'<i class="x" data-del="'+m.id+'">✕</i>':'')+'</b>';}).join("");}
function slots(list,stage,q){var used={};list.forEach(function(m){if(m.stage===stage)used[m.label]=1;});
 return SLOTS.filter(function(l){return!used[l];}).map(function(l){return '<b class="e" data-up="'+q+'&stage='+stage+'&label='+encodeURIComponent(l)+'"><em>＋</em>'+l+'</b>';}).join("")+
  (have(list,stage).video?'':'<b class="e" data-up="'+q+'&stage='+stage+'&label=видео" data-v="1"><em>＋</em>видео</b>');}
function addBtn(q,stage){return '<div class="ad" data-up="'+q+'&stage='+stage+'">➕ Добавить фото / видео</div>';}

/* ── экраны ── */
var S={};
S.home=function(){var t=B.todo,today=new Date(),inway=B.containers.filter(function(c){return!c.closed_at&&c.stage<8;}).length,
 total=t.payments.length+t.accept.length+(t.form.length?1:0)+t.gps.length+t.transit.length+t.open.length;
 return ['Главная','<div class="tb"><div><div class="hi" style="margin:0">Мой кабинет</div><div class="dt">'+DAYS[today.getDay()]+', '+today.getDate()+' '+MON[today.getMonth()]+'</div></div></div>'+
 '<div class="sum"><div class="r" data-go="todo"><b>'+total+'</b>дел на сегодня</div><div data-go="zo"><b>'+(t.applications.length+t.payments.length)+'</b>заявки и оплаты</div><div data-go="s5"><b>'+inway+'</b>маршрутов в пути</div><div data-go="s6"><b>'+t.open.length+'</b>к раскрытию</div></div>'+bell()+
 '<div class="sec2"><div class="sh2">Грузия · до отправки <span>шаги 1–4</span></div>'+
  row(1,'📝','Заявки',t.applications.length?t.applications.length+' · ждут оплаты':'новых нет',I(t.applications.length||""),'s1')+
  row(2,'💳','Оплаты','1-я и 2-я половина · подтвердить',TD(t.payments.length?'подтвердить · '+t.payments.length:''),'s2')+
  row(3,'🚗','Оформление авто','фото, видео → «Авто принято»',TD(t.accept.length?'принять · '+t.accept.length:''),'s3')+
  row(4,'📦','Формирование контейнера','очередь · места 1–5 · «Сформировать»',TD(t.form.length?'сформировать · '+t.form.length+' в очереди':''),'s4')+'</div>'+
 '<div class="sec2"><div class="sh2 b">В пути <span>GPS · шаг 5</span></div>'+
  row('','📡','GPS',t.gps.length?'маршрут '+t.gps.map(cl).join(', ')+' — нужен номер GPS':'все маршруты с GPS',TD(t.gps.length?'ввести номер · '+t.gps.length:''),'gps',t.gps.length>0)+
  row(5,'🗺','Контейнеры в пути',inway+' маршрут(ов) · этапы, фото и видео',TD(t.transit.length?'этапы · '+t.transit.length:''),'s5')+'</div>'+
 '<div class="sec2"><div class="sh2 g">Украина · раскрытие контейнера <span>шаг 6</span></div>'+
  row(6,'📭','Раскрытие контейнера','фото по каждой машине → к выдаче / в Киев',TD(t.open.length?'раскрыть · '+t.open.length:''),'s6')+'</div>'+
 '<div class="sec2"><div class="sh2 m">Архив и статистика <span>смотреть</span></div>'+
  row('','📚','Мультимодальные маршруты','все маршруты · машины · история · сроки','','arch')+row('','📊','Статистика','за период: закрытые, в пути, всего','','stat')+'</div>'+
 '<div class="nb">Красная метка — что сделать и сколько раз.</div>'];};
S.nt=function(){return ['Уведомления',title('','🔔 Уведомления','Только информация · нажмите — откроется нужный шаг')+events().slice(0,100).map(ev).join("")];};
S.todo=function(){var t=B.todo,h=title('','⚡ Дела на сегодня','По порядку шагов · нажмите — откроется нужный экран');
 if(t.payments.length)h+='<div class="gl2">2 · Оплаты</div>'+t.payments.map(function(i){var o=O(i);return item(2,esc(o.name)+' · '+esc(o.car),o.paid?'2-я половина · '+money(o.price-o.paid)+' $':'заявка · '+esc(o.origin)+' → '+city(o.dest),'подтвердить','s2b',i);}).join("");
 if(t.accept.length)h+='<div class="gl2">3 · Оформление авто</div>'+t.accept.map(function(i){var o=O(i);return item(3,esc(o.car)+' · '+rl(o),'ждёт приёма','принять','s3b',i);}).join("");
 if(t.form.length)h+='<div class="gl2">4 · Формирование контейнера</div>'+item(4,'Очередь · '+t.form.length+' авто','места 1–5','сформировать','s4');
 if(t.gps.length)h+='<div class="gl2">📡 GPS</div>'+t.gps.map(function(i){return item('📡','Маршрут '+cl(i),'нужен номер GPS','ввести номер','gpsb',i);}).join("");
 if(t.transit.length)h+='<div class="gl2">5 · В пути</div>'+t.transit.map(function(i){var c=C(i);return item(5,'Маршрут '+cl(i),'следующий этап '+(c.stage+1)+' · '+STG[c.stage],'этап '+(c.stage+1),'s5b',i);}).join("");
 if(t.open.length)h+='<div class="gl2">6 · Раскрытие</div>'+t.open.map(function(i){return item(6,'Маршрут '+cl(i),'раскрыть, фото по каждой машине','раскрыть','s6b',i);}).join("");
 if(h.indexOf('class="vc"')<0)h+='<div class="nb">Дел нет.</div>';
 return ['Дела на сегодня',h];};
S.zo=function(){return['Заявки и оплаты',S.s1()[1]+S.s2()[1]];};
S.s1=function(){var list=B.orders.filter(function(o){return o.route_no==null;});
 return['1 · Заявки',title(1,'📝 Заявки · '+list.length,'Заявка — ещё не заказ: номер маршрута — после оплаты')+(list.length?list.map(function(o){
  return '<div class="zc" data-go="s1b" data-arg="'+o.id+'"><div class="a"><span>'+esc(o.car)+'</span><i>ждёт оплаты</i></div><div class="b">'+esc(o.name)+' · '+esc(o.origin)+' → '+city(o.dest)+'<br>VIN '+esc(o.vin)+' · '+dt(o.created_at)+'</div></div>';}).join(""):'<div class="nb">Новых заявок нет.</div>')];};
S.s1b=function(id){var o=O(id);if(!o)return S.s1();
 return['1 · Заявка',chip(1,'ЗАЯВКИ')+'<div class="tl3">'+esc(o.car)+'</div><div class="sub2">Заявка · '+dt(o.created_at)+' · номер маршрута — после оплаты</div>'+
 [['Клиент',esc(o.name)],['VIN',esc(o.vin)],['Откуда',esc(o.origin)],['Куда',city(o.dest)+' · '+money(o.price)+' $'],['Комментарий',esc(o.note||'—')]].map(function(r){return '<div class="kv"><span>'+r[0]+'</span><b>'+r[1]+'</b></div>';}).join("")+
 '<div class="nx" data-go="s2b" data-arg="'+o.id+'">➡ Оплата — в шаге <b>2 · «💳 Оплаты»</b>. Нажмите.</div>'];};
function payCard(o){var part=o.paid?"second":(payPart[o.id]||"half"),amount=part==="second"?o.price-o.paid:part==="full"?o.price:o.price/2;
 var tag=part==="second"?"2-я половина":part==="full"?"100 %":"1-я половина · 50 %";
 return '<div class="pc"><div class="a"><span>'+esc(o.name)+' · '+money(amount)+' $</span><span class="tag">'+tag+'</span></div><div class="b">'+esc(o.car)+(o.route?' · '+o.route:'')+' · '+esc(o.origin)+' → '+city(o.dest)+(o.paid?'<br>было '+money(o.paid)+' из '+money(o.price)+' $':'')+'</div>'+
 (o.paid?'':'<div class="chips"><span data-part="half" data-id="'+o.id+'"'+(part==="half"?' class="on"':'')+'>50 % · '+money(o.price/2)+' $</span><span data-part="full" data-id="'+o.id+'"'+(part==="full"?' class="on"':'')+'>100 % · '+money(o.price)+' $</span></div>')+
 '<div class="gb" data-pay="'+o.id+'" data-part="'+part+'">✅ Подтвердить</div></div>';}
S.s2=function(){var list=B.todo.payments.map(O);
 return['2 · Оплаты',title(2,'💳 Оплаты · '+list.length,'Подтвердите — дата и время ставятся сами, клиенту уходит уведомление')+(list.length?list.map(payCard).join(""):'<div class="nb">Оплат на подтверждение нет.</div>')];};
S.s2b=function(id){var o=O(id);if(!o)return S.s2();
 if(!o.payments.length)return['2 · Оплаты',chip(2,'ОПЛАТЫ')+'<div class="tl3">'+esc(o.car)+'</div><div class="sub2">'+esc(o.name)+' · '+esc(o.origin)+' → '+city(o.dest)+'</div>'+payCard(o)];
 var p=o.payments,last=p[p.length-1];
 return['2 · Оплата подтверждена',chip(2,'ОПЛАТЫ')+'<div class="tl3">'+esc(o.car)+'</div><div class="sub2">'+esc(o.name)+' · '+esc(o.origin)+' → '+city(o.dest)+'</div>'+
 '<div class="okb">✅ <b>Оплата подтверждена</b><br>💳 Оплачено: <b>'+money(o.paid)+' $ из '+money(o.price)+' $ · '+pct(o)+' %</b><br>'+p.map(function(x){return '✅ '+(x.part==="second"?"2-я половина":"Подтверждено")+' '+money(x.amount)+' $: <b>'+dt(x.confirmed_at,1)+'</b>';}).join("<br>")+
 '<br>🔒 Номер маршрута: <b>'+o.route+'</b> — сам, по порядку оплаты<br>🔔 Клиенту — в кабинет и Telegram</div>'+
 (o.paid<o.price?payCard(o):'')+(o.accepted_at?'':'<div class="nx" data-go="s3b" data-arg="'+o.id+'">➡ Следующий шаг — <b>3 · «🚗 Оформление авто»</b>.</div>')+'<div class="nb">Дата и время подтверждения ставятся сами и видны всегда.</div>'];};
S.s3=function(){var w=B.todo.accept.map(O),done=B.orders.filter(function(o){return o.accepted_at&&o.container_id==null;});
 return['3 · Оформление авто',title(3,'🚗 Оформление авто','Этап 1 · после оплаты, по очереди оплаты')+(w.length?w.map(function(o){var h=have(o.media,1);
  return '<div class="vc" data-go="s3b" data-arg="'+o.id+'"><div class="a"><span>'+esc(o.car)+' · '+o.route+'</span><i style="background:#f4b740;color:#1f0610">ждёт приёма</i></div><div class="b">'+esc(o.origin)+' · оплачено '+pct(o)+' %</div><div class="c">'+(h.photo?"✓":"○")+' фото · '+(h.video?"✓":"○")+' видео</div></div>';}).join(""):'<div class="nb">Все оплаченные машины приняты.</div>')+
 (done.length?'<div class="gl2">Приняты · ждут контейнера</div>'+done.map(function(o){return '<div class="vc dim"><div class="a"><span>'+esc(o.car)+' · '+o.route+'</span><i>✓ принято</i></div><div class="b">'+dt(o.accepted_at)+' → шаг 4</div></div>';}).join(""):'')];};
S.s3b=function(id){var o=O(id);if(!o)return S.s3();var q="order="+o.id,good=ok(o.media,1);
 return['3 · Оформление машины',chip(3,'ОФОРМЛЕНИЕ АВТО')+'<div class="tl3">'+esc(o.car)+'</div><div class="sub2">🔒 '+o.route+' · '+esc(o.origin)+' → '+city(o.dest)+' · оплачено '+pct(o)+' %</div>'+
 '<div class="fl">Фото со всех сторон и видео <span class="mand">обязательно</span></div><div class="th">'+thumbs(o.media,1,!o.accepted_at)+(o.accepted_at?'':slots(o.media,1,q))+'</div>'+
 (o.accepted_at?'<div class="okl">✓ Авто принято · '+dt(o.accepted_at)+'</div>':addBtn(q,1)+'<div class="gb'+(good?'" data-acc="'+o.id+'"':' off"')+'>✅ Авто принято'+(good?'':' · сначала фото и видео')+'</div>')];};
S.s4=function(){var q=B.orders.filter(function(o){return o.accepted_at&&o.container_id==null;}).sort(function(a,b){return a.route_no-b.route_no;});
 var out=sel.out||{},inn=q.filter(function(o){return!out[o.id];}).slice(0,B.seats),rest=q.filter(function(o){return out[o.id];});
 return['4 · Формирование контейнера',title(4,'📦 Формирование контейнера','Очередь по оплате · места 1–'+B.seats)+(q.length?
  '<div class="pc"><div class="a"><span>Контейнер · '+inn.length+' из '+B.seats+'</span><span class="tag">ждёт</span></div>'+inn.map(function(o,k){return '<div class="b">'+(k+1)+'. '+esc(o.car)+' · '+o.route+' <span class="rm" data-out="'+o.id+'">✕ убрать</span></div>';}).join("")+
  '<div class="cls" data-form="'+inn.map(function(o){return o.id;}).join(",")+'">🔓 Сформировать</div></div>'+
  (rest.length?'<div class="gl2">Убраны из этого контейнера · остаются в очереди</div>'+rest.map(function(o){return '<div class="vc dim"><div class="a"><span>'+esc(o.car)+' · '+o.route+'</span><i class="rm" data-in="'+o.id+'">↩ вернуть</i></div></div>';}).join(""):'')+
  '<div class="nb">✕ убрать — например, нет документов; на освободившееся место встаёт следующая машина по очереди.</div>':'<div class="nb">Очередь пуста: машины появятся после «Авто принято».</div>')];};
S.s4b=function(id){return['4 · Сформирован',chip(4,'ФОРМИРОВАНИЕ')+'<div class="okb">🔒 <b>Мультимодальный маршрут '+cl(id)+' сформирован</b><br>Состав принят · изменить нельзя</div><div class="nx red" data-go="gpsb" data-arg="'+id+'">📡 Нужен номер GPS для маршрута '+cl(id)+' — нажмите.</div>'];};
S.gps=function(){var list=B.containers.filter(function(c){return!c.closed_at;});
 return['GPS',title('','📡 GPS','Сформированные маршруты · номер GPS → «Прикрепить». Проверка — раз в час.')+(list.length?list.map(function(c){var n=cars(c).length;
  return c.gps?'<div class="pc" data-go="gpsb" data-arg="'+c.id+'"><div class="a"><span>Маршрут '+cl(c.id)+'</span><span class="okk">✓ GPS</span></div><div class="b">GPS '+esc(c.gps)+' · '+n+' авто · этап '+c.stage+' из 9</div></div>':
  '<div class="pc red" data-go="gpsb" data-arg="'+c.id+'"><div class="a"><span>Маршрут '+cl(c.id)+'</span><span class="todo">нужен номер</span></div><div class="b">'+n+' авто · этап '+c.stage+' из 9</div></div>';}).join(""):'<div class="nb">Сформированных маршрутов нет.</div>')];};
S.gpsb=function(id){var c=C(id);if(!c)return S.gps();var cs=cars(c);
 return['GPS · маршрут '+cl(id),'<div class="tl3">📡 Маршрут '+cl(id)+'</div><div class="sub2">'+cs.length+' авто: '+cs.map(rl).join(', ')+'</div>'+
 (c.gps?'<div class="okb">✓ <b>GPS '+esc(c.gps)+' прикреплён</b> · '+dt(c.gps_at)+'<br>Проверка геолокации — раз в час: прошёл точку этапа — этап отмечается сам, клиентам — уведомление (подключим, когда будет платформа GPS).</div>':'')+
 '<div class="fl">Номер GPS в системе слежения</div><input class="inp2" id="gpsn" inputmode="text" maxlength="40" value="'+esc(c.gps)+'"><div class="gb" data-gps="'+c.id+'">📎 Прикрепить</div>'];};
S.s5=function(){var list=B.containers.filter(function(c){return!c.closed_at&&c.stage<8;});
 return['5 · Контейнеры в пути',title(5,'🗺 Контейнеры в пути · '+list.length,'Нажмите маршрут — этапы, фото и видео')+(list.length?list.map(function(c){var n=c.stage+1;
  return '<div class="pc" data-go="s5b" data-arg="'+c.id+'"><div class="a"><span>Маршрут '+cl(c.id)+' · '+cars(c).length+' авто</span>'+(ok(c.media,n)?'<span class="todo">этап '+n+'</span>':'<span class="todo">фото и видео</span>')+'</div><div class="b">Этап '+c.stage+' из 9 пройден · следующий: '+STG[n-1]+'<br>'+(c.gps?'📡 GPS ✓':'📡 нужен номер GPS')+'</div></div>';}).join(""):'<div class="nb">В пути маршрутов нет.</div>')];};
function stageBlock(c,editable){var cs=cars(c),h='<div class="sth">';
 for(var k=1;k<=9;k++){var m=MAND[k]&&k>1&&k<9?'<span class="mand">'+MAND[k]+'</span>':'',s=c.stages.filter(function(x){return x.stage===k;})[0];
  if(k===1){var t=cs.map(function(o){return o.accepted_at;}).sort().pop();h+='<div class="st done"><div class="sn">1. '+STG[0]+'</div><div class="sd">'+(t?dt(t):'')+' · ✋ вручную · фото — у каждой машины</div></div>';continue;}
  if(s)h+='<div class="st done"><div class="sn">'+k+'. '+STG[k-1]+'</div><div class="sd">'+dt(s.done_at)+' · '+(s.via==="gps"?'<span class="via">📡 по GPS</span>':'✋ вручную')+'</div>'+(k<9?'<div class="th">'+thumbs(c.media,k,editable)+'</div>':'')+'</div>';
  else if(k===c.stage+1&&k<=8&&editable){var good=ok(c.media,k);h+='<div class="st cur"><div class="sn">'+k+'. '+STG[k-1]+' · сейчас '+m+'</div><div class="th">'+thumbs(c.media,k,true)+'</div>'+addBtn("container="+c.id,k)+
   '<div class="gb'+(good?'" data-stage="'+c.id+'" data-n="'+k+'"':' off"')+'>✅ Этап '+k+' выполнен'+(good?'':' · сначала фото и видео')+'</div></div>';}
  else h+='<div class="st fut"><div class="sn">'+k+'. '+STG[k-1]+' '+m+'</div></div>';}
 return h+'</div>';}
S.s5b=function(id){var c=C(id);if(!c)return S.s5();var cs=cars(c);
 return['5 · Маршрут '+cl(id),chip(5,'В ПУТИ')+'<div class="tl3">Маршрут '+cl(id)+'</div><div class="sub2">'+cs.length+' авто: '+cs.map(rl).join(', ')+' · '+(c.gps?'GPS ✓':'<b style="color:#b91c1c">нужен GPS</b>')+'</div>'+stageBlock(c,true)+
 (c.stage>=8?'<div class="nx" data-go="s6b" data-arg="'+c.id+'">➡ Следующий шаг — <b>6 · «📭 Раскрытие контейнера»</b>.</div>':'')];};
S.s6=function(){var list=B.containers.filter(function(c){return!c.closed_at&&c.stage>=8;}),soon=B.containers.filter(function(c){return!c.closed_at&&c.stage<8;});
 return['6 · Раскрытие контейнера',title(6,'📭 Раскрытие контейнера','Контейнеров может быть несколько')+list.map(function(c){var cs=cars(c),r=cs.filter(function(o){return o.ready_at;}).length;
  return '<div class="pc" data-go="s6b" data-arg="'+c.id+'"><div class="a"><span>Маршрут '+cl(c.id)+' · '+cs.length+' авто</span><span class="todo">'+(r?'готово '+r+' из '+cs.length:'раскрыть')+'</span></div><div class="b">Одесса, спецплощадка · выгружен '+dt((c.stages.filter(function(s){return s.stage===8;})[0]||{}).done_at)+'</div></div>';}).join("")+
 soon.map(function(c){return '<div class="pc dim"><div class="a"><span>Маршрут '+cl(c.id)+' · '+cars(c).length+' авто</span><span class="inf">в пути</span></div><div class="b">этап '+c.stage+' из 9</div></div>';}).join("")+(list.length||soon.length?'':'<div class="nb">Маршрутов нет.</div>')];};
S.s6b=function(id){var c=C(id);if(!c)return S.s6();var cs=cars(c),all=cs.every(function(o){return o.ready_at;});
 return['6 · Маршрут '+cl(id),chip(6,'РАСКРЫТИЕ КОНТЕЙНЕРА')+'<div class="tl3">Маршрут '+cl(id)+'</div><div class="sub2">Раскрыли · по каждой машине фото и видео → клиенту</div>'+cs.map(function(o){var q="order="+o.id,good=ok(o.media,9),lbl=o.dest==="kyiv"?"🚚 Готово к отправке в Киев":"✅ Готово к выдаче";
  return '<div class="pc"><div class="a"><span>'+esc(o.car)+' · '+o.route+'</span><span class="inf">'+city(o.dest)+'</span></div><div class="th">'+thumbs(o.media,9,!o.ready_at)+(o.ready_at?'':slots(o.media,9,q))+'</div>'+
  (o.ready_at?'<div class="okl">✓ '+(o.dest==="kyiv"?"готово к отправке в Киев":"готово к выдаче")+' · '+dt(o.ready_at)+' · клиенту ушло</div>':addBtn(q,9)+'<div class="gb'+(good?'" data-ready="'+o.id+'"':' off"')+'>'+lbl+(good?'':' · сначала фото')+'</div>')+'</div>';}).join("")+
 (c.closed_at?'<div class="okl">🔒 Маршрут закрыт · '+dt(c.closed_at)+'</div>':'<div class="gb'+(all?'" data-close="'+c.id+'"':' off"')+'>🔒 Закрыть маршрут '+cl(id)+(all?'':' · когда все '+cs.length+' готовы')+'</div>')];};
S.arch=function(){var f=sel.af||"all",list=B.containers.filter(function(c){return f==="all"||(f==="closed"?c.closed_at:!c.closed_at);});
 var n={all:B.containers.length,closed:B.containers.filter(function(c){return c.closed_at;}).length};
 return['Мультимодальные маршруты',title('','📚 Мультимодальные маршруты','Все маршруты с № 001 · история и сроки')+
 '<div class="chips"><span data-af="all"'+(f==="all"?' class="on"':'')+'>Все · '+n.all+'</span><span data-af="closed"'+(f==="closed"?' class="on"':'')+'>Закрытые · '+n.closed+'</span><span data-af="open"'+(f==="open"?' class="on"':'')+'>Не закрытые · '+(n.all-n.closed)+'</span></div>'+
 list.slice().reverse().map(function(c){var cs=cars(c),s=c.closed_at?"закрыт":c.stage>=8?"раскрытие":c.stage>=2?"в пути":"сформирован";
  return '<div class="pc" data-go="archb" data-arg="'+c.id+'"><div class="a"><span>Маршрут '+cl(c.id)+' · '+cs.length+' авто</span><span class="'+(c.closed_at?"okk":"inf")+'">'+s+'</span></div><div class="b">'+dd(c.formed_at)+(c.closed_at?' → '+dd(c.closed_at):'')+' · ⏱ '+days(c.formed_at,c.closed_at)+' дн.<br>'+cs.map(rl).join(', ')+'</div></div>';}).join("")+(list.length?'':'<div class="nb">Маршрутов пока нет.</div>')];};
S.archb=function(id){var c=C(id);if(!c)return S.arch();var cs=cars(c),prev=c.formed_at;
 var rows=c.stages.map(function(s){var r='<tr><td>'+s.stage+'. '+STG[s.stage-1]+'</td><td>'+dd(s.done_at)+'</td><td>'+days(prev,s.done_at)+'</td><td>'+(s.via==="gps"?"📡":"✋")+'</td></tr>';prev=s.done_at;return r;}).join("");
 return['Маршрут '+cl(id),'<div class="tl3">📚 Маршрут '+cl(id)+'</div><div class="sub2">'+(c.closed_at?'Закрыт · ':'')+dd(c.formed_at)+(c.closed_at?' → '+dd(c.closed_at):'')+' · ⏱ '+days(c.formed_at,c.closed_at)+' дн. (план 13–19)'+(c.gps?' · GPS '+esc(c.gps):'')+'</div>'+
 '<div class="gl2">Машины</div>'+cs.map(function(o){return '<div class="vc" data-go="archc" data-arg="'+o.id+'"><div class="a"><span>'+esc(o.car)+' · '+o.route+'</span><i>'+(o.ready_at?'✓ готово':'в пути')+'</i></div><div class="b">'+esc(o.name)+' · '+city(o.dest)+' · оплачено '+pct(o)+' %</div></div>';}).join("")+
 '<div class="gl2">Сроки по этапам</div><table class="tbl"><tr><th>Этап</th><th>дата</th><th>дней</th><th></th></tr>'+rows+'</table><div class="gl2">Фото и видео по этапам</div>'+stageBlock(c,false)];};
S.archc=function(id){var o=O(id);if(!o)return S.arch();var c=o.container_id?C(o.container_id):null;
 return[o.route+' · история','<div class="tl3">'+esc(o.car)+' · '+o.route+'</div><div class="sub2">'+(c?'Маршрут '+cl(c.id)+' · ':'')+esc(o.name)+' · '+esc(o.origin)+' → '+city(o.dest)+'<br>VIN '+esc(o.vin)+'</div>'+
 '<div class="okb">'+o.payments.map(function(x){return '✅ '+money(x.amount)+' $ подтверждено: <b>'+dt(x.confirmed_at,1)+'</b>';}).join("<br>")+'</div>'+
 '<div class="gl2">1. Приняли авто'+(o.accepted_at?' · '+dt(o.accepted_at):'')+'</div><div class="th">'+thumbs(o.media,1,false)+'</div>'+
 '<div class="gl2">9. Раскрытие контейнера'+(o.ready_at?' · '+dt(o.ready_at):'')+'</div><div class="th">'+thumbs(o.media,9,false)+'</div>'];};
S.stat=function(){var p=sel.p||period("month");
 return['Статистика',title('','📊 Статистика','Мультимодальные маршруты за период')+'<div class="chips"><span data-per="month"'+(sel.pk!=="own"?' class="on"':'')+'>Этот месяц</span><span data-per="own"'+(sel.pk==="own"?' class="on"':'')+'>Свой период</span></div>'+
 (sel.pk==="own"?'<div class="dl"><input type="date" id="pf" value="'+p[0]+'"><input type="date" id="pt" value="'+p[1]+'"></div><div class="ad" data-stat="1">Показать</div>':'')+
 '<div id="statbox"><div class="ld">…</div></div>'];};
function period(k){var d=new Date(),y=d.getFullYear(),m=("0"+(d.getMonth()+1)).slice(-2);return[y+"-"+m+"-01",d.toISOString().slice(0,10)];}
function loadStat(){var p=sel.p||period("month");get("stats?from="+p[0]+"&to="+p[1]).then(function(s){var b=document.getElementById("statbox");if(!b)return;
 b.innerHTML='<div class="big"><div><b>'+s.total+'</b>мультимодальных маршрутов всего</div><div><b>'+s.closed+'</b>маршрутов закрыто</div><div><b>'+s.open+'</b>не закрыто: в пути, раскрытие, формируется</div><div><b>'+s.cars+'</b>машин во всех маршрутах</div><div><b>'+(s.avg_days==null?'—':String(s.avg_days).replace(".",","))+'</b>дней в среднем от формирования до закрытия</div></div>'+
 '<div class="gl2">Отчёт · '+dd(p[0])+' – '+dd(p[1])+'</div><table class="tbl"><tr><th>Маршрут</th><th>машин</th><th>статус</th><th>дней</th></tr>'+s.routes.map(function(r){return '<tr><td>'+cl(r.id)+'</td><td>'+r.cars+'</td><td>'+(r.closed_at?"закрыт":r.stage>=8?"раскрытие":r.stage>=2?"в пути":"сформирован")+'</td><td>'+(r.days==null?"—":r.days)+'</td></tr>';}).join("")+'</table>';});}

/* ── показ ── */
function draw(){var f=S[cur]||S.home,r=f(arg);document.getElementById("bt").textContent=r[0];document.getElementById("back").textContent=hist.length?"‹ Назад":"‹ Мой кабинет";document.getElementById("main").innerHTML=r[1];if(cur==="stat")loadStat();}
function go(s,a,back){if(!back)hist.push([cur,arg]);cur=s;arg=a==null?null:+a;draw();scrollTo(0,0);}
function load(){return get("board").then(function(b){if(b._s!==200){document.getElementById("main").innerHTML='<div class="ld">'+(b._s===401?'Войдите в «Мой кабинет» на сайте как менеджер — и откройте эту страницу снова.<br><br><a href="/video/kabinet.html">Войти ›</a>':'Нет доступа: страница только для владельца и менеджеров.')+'</div>';return;}B=b;draw();});}
document.addEventListener("click",function(e){var el=e.target;
 var x=el.closest("[data-del]");if(x){e.stopPropagation();if(confirm("Убрать это фото / видео?"))act("media_delete",{id:+x.getAttribute("data-del")},"Убрано");return;}
 var m=el.closest("[data-m]");if(m){var id=m.getAttribute("data-m");document.getElementById("vbox").innerHTML=m.getAttribute("data-k")==="video"?'<video src="'+API+'media/'+id+'" controls autoplay playsinline></video>':'<img src="'+API+'media/'+id+'" alt="">';document.getElementById("view").className="view on";return;}
 if(el.closest("#view")){document.getElementById("view").className="view";document.getElementById("vbox").innerHTML="";return;}
 var u=el.closest("[data-up]");if(u){upTarget=u.getAttribute("data-up");var inp=document.getElementById("file");inp.multiple=!/label=/.test(upTarget);inp.accept=u.hasAttribute("data-v")?"video/*":"image/*,video/*";inp.value="";inp.click();return;}
 var t=el.closest("[data-part]");if(t&&!t.hasAttribute("data-pay")){payPart[+t.getAttribute("data-id")]=t.getAttribute("data-part");draw();return;}
 var p=el.closest("[data-pay]");if(p){var oid=+p.getAttribute("data-pay");act("pay",{id:oid,part:p.getAttribute("data-part")},"✅ Оплата подтверждена — клиенту уведомление").then(function(r){if(r)go("s2b",oid);});return;}
 var a=el.closest("[data-acc]");if(a){act("accept",{id:+a.getAttribute("data-acc")},"✅ Авто принято — клиенту фото, машина в очереди на контейнер");return;}
 var o=el.closest("[data-out]");if(o){sel.out=sel.out||{};sel.out[o.getAttribute("data-out")]=1;draw();return;}
 var i=el.closest("[data-in]");if(i){delete(sel.out||{})[i.getAttribute("data-in")];draw();return;}
 var fm=el.closest("[data-form]");if(fm){var ids=fm.getAttribute("data-form").split(",").filter(Boolean).map(Number);if(!ids.length)return;if(!confirm("Сформировать маршрут из "+ids.length+" авто? Состав потом изменить нельзя."))return;
  act("form",{ids:ids}).then(function(r){if(r){sel.out={};go("s4b",r.container);}});return;}
 var g=el.closest("[data-gps]");if(g){act("gps",{id:+g.getAttribute("data-gps"),number:document.getElementById("gpsn").value},"📎 GPS прикреплён");return;}
 var s=el.closest("[data-stage]");if(s){var n=s.getAttribute("data-n");act("stage",{id:+s.getAttribute("data-stage"),stage:+n},"✅ Этап "+n+" выполнен — клиентам фото и уведомление");return;}
 var rd=el.closest("[data-ready]");if(rd){act("ready",{id:+rd.getAttribute("data-ready")},"Готово — клиенту фото и уведомление");return;}
 var c=el.closest("[data-close]");if(c){if(confirm("Закрыть маршрут?"))act("close",{id:+c.getAttribute("data-close")},"🔒 Маршрут закрыт");return;}
 var af=el.closest("[data-af]");if(af){sel.af=af.getAttribute("data-af");draw();return;}
 var pr=el.closest("[data-per]");if(pr){sel.pk=pr.getAttribute("data-per");if(sel.pk==="month")sel.p=null;draw();return;}
 if(el.closest("[data-stat]")){sel.p=[document.getElementById("pf").value,document.getElementById("pt").value];draw();return;}
 var gg=el.closest("[data-go]");if(gg){go(gg.getAttribute("data-go"),gg.getAttribute("data-arg"));return;}
 if(el.closest("#back")){var h=hist.pop();if(h){cur=h[0];arg=h[1];draw();}else location.href="/video/kabinet.html";return;}
 if(el.closest("#homeb")){hist=[];cur="home";arg=null;draw();}
});
function shrink(file){return new Promise(function(res){if(!/^image\/(jpeg|png|webp)$/.test(file.type)||!window.createImageBitmap)return res(file);
 createImageBitmap(file).then(function(img){var k=Math.min(1,1920/Math.max(img.width,img.height)),cv=document.createElement("canvas");cv.width=Math.round(img.width*k);cv.height=Math.round(img.height*k);
  cv.getContext("2d").drawImage(img,0,0,cv.width,cv.height);cv.toBlob(function(b){res(b&&b.size<file.size?b:file);},"image/jpeg",.85);}).catch(function(){res(file);});});}
document.getElementById("file").addEventListener("change",function(){var files=[].slice.call(this.files||[]),q=upTarget,done=0,bad=0;if(!files.length)return;toast("Загружаю "+files.length+"…");
 files.reduce(function(chain,f){return chain.then(function(){return shrink(f).then(function(b){var lab=/label=/.test(q)?"":"&label="+(f.type.indexOf("video")===0?"видео":"фото");
  return fetch(API+"upload?"+q+lab,{method:"POST",credentials:"same-origin",headers:{"Content-Type":"application/octet-stream"},body:b}).then(function(r){if(r.ok)done++;else bad++;});}).catch(function(){bad++;});});},Promise.resolve())
 .then(function(){load();toast(bad?"Загружено "+done+", не подошло "+bad+" — нужны фото или видео до 60 МБ":"📤 Загружено: "+done,bad>0);});});
load();
})();
'''

PAGE = '''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>Кабинет владельца · Грузия → Украина</title>
<!-- GE-UA-CRM-001 (владелец 14.12): рабочий стол владельца и менеджера — как кликабельный макет (замечания 1–7, 11.12).
     Собрано work_page.py; данные — /api/logistics/board, только для менеджеров сайта. -->
<style>%s%s</style></head><body>
<div class="bar"><button type="button" id="back">‹ Назад</button><b id="bt">Главная</b><button type="button" id="homeb">🏠</button></div>
<div class="scr on"><div class="ph cxp"><div class="cxt"><div class="wm">КАБИНЕТ ВЛАДЕЛЬЦА<small>ГРУЗИЯ → УКРАИНА</small></div></div>
<div id="main"><div class="ld">…</div></div></div></div>
<input type="file" id="file" hidden>
<div class="toast" id="toast"></div>
<div class="view" id="view"><button type="button">×</button><div id="vbox"></div></div>
<script>%s</script></body></html>
'''


def css():
    text = re.search(r'<style>(.*?)</style>', PROTO.read_text(encoding='utf-8'), re.S).group(1)
    return text


def build():
    page = PAGE % (css(), EXTRA, JS)
    (HERE / 'logistika_work.html').write_text(page, encoding='utf-8')
    return len(page)


if __name__ == '__main__':
    print(build())
