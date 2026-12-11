# Собирает кликабельный прототип кабинета владельца из утверждённых картинок stepN.html
import re, json, html as H
D='..'
def panel(n,i):
    s=open(n if isinstance(n,str) else f'{D}/step{n}.html').read()
    head=re.search(r'<head>(.*?)</head>',s,re.S).group(1)
    body=re.search(r'<div class="wrap">(.*)</div></body>',s,re.S).group(1)
    ps=['<div><div class="cap">'+p for p in body.split('<div><div class="cap">')[1:]]
    p=re.sub(r'<div class="cap">.*?</div>','',ps[i],count=1,flags=re.S)
    p=re.sub(r'<div class="pt[^"]*"[^>]*>[^<]*</div>','',p).replace('<div class="sum">','<div class="sum" style="cursor:pointer">')  # убрать жёлтые подсказки
    p=p.replace(' hl2','')
    js='''<script>document.addEventListener('click',function(e){var el=e.target.closest('.it2,.row,.vc,.pc,.zc,.bk,.ed,.ad,.gb,.bell,.gr4>div,.cls,.two>div,.dn,.go2,.go3,.ok2,.add2,.t,.cn,.ac,.tl2,.sum>div');if(el)parent.go(el.className,el.textContent.replace(/\\s+/g,' ').trim());});</script>'''
    css='<style>body{padding:12px!important;width:auto!important;background:#f5f0ea}.wrap{display:block!important}.ph{width:auto!important;max-width:520px}*{cursor:pointer}</style>'
    return f'<!doctype html><html lang="ru"><head>{head}{css}</head><body><div class="wrap">{p}</div>{js}</body></html>'
S={'home':(48,0,'Главная'),'todo':('screens.html',0,'Сделать сегодня'),'zo':('screens.html',1,'Заявки и оплаты'),'bell':(41,1,'Уведомления'),
 's1':(42,0,'1 · Заявки'),'s1b':(42,1,'1 · Заявка'),
 's2':(35,0,'2 · Оплаты'),'s2b':(35,1,'2 · Оплата подтверждена'),
 's3':(47,1,'3 · Оформление авто'),'s3b':(47,2,'3 · Оформление машины'),'s3c':(46,1,'3 · Добавить фото'),'s3d':(46,2,'3 · Фото загружены'),
 's4':(34,0,'4 · Формирование контейнера'),'s4b':(33,2,'4 · Контейнер сформирован'),
 's5':(34,1,'5 · Контейнеры в пути'),'s5b':(40,1,'5 · Контейнер № 001'),
 's6':(49,0,'6 · Выдача авто'),'s6b':(49,1,'6 · Машина'),'s6c':(49,2,'6 · Выдать'),
 'a1':(44,1,'Архив · Этапы и фото'),'a2':(44,2,'Архив · Машина'),'a3':(44,3,'Архив · Правка этапа')}
R=[('home','bell','bell'),('home','сделать сегодня','todo'),('home','заявки и оплаты','zo'),('home','контейнера в пути','s5'),('home','к выдаче','s6'),('todo','Петренко','s2'),('todo','Коваль','s2'),('todo','Hyundai','s3b'),('todo','№ 003','s4'),('todo','№ 001','s5b'),('todo','Toyota','s6b'),('zo','Nissan','s1b'),('zo','Subaru','s1'),('zo','Петренко','s2'),('zo','Коваль','s2'),('home','Заявки','s1'),('home','Оплаты','s2'),('home','Оформление','s3'),('home','Формирование','s4'),
 ('home','Контейнеры в пути','s5'),('home','Выдача','s6'),('home','Этапы и фото','a1'),
 ('s1','Nissan','s1b'),('s2','Подтвердить','s2b'),('s3','Hyundai','s3b'),('s3b','Добавить','s3c'),('s3c','Загрузить','s3d'),
 ('s4','Сформировать','s4b'),('s5','№ 001','s5b'),('s6','Toyota','s6b'),('s6b','Подтвердить','s6c'),
 ('a1','Toyota','a2'),('a2','Изменить','a3'),('a3','Готово','a2')]
T=[('s3d','Авто принято','✅ Авто принято — клиенту ушло уведомление, машина ушла в шаг 4'),
 ('s5b','выполнен','✅ Этап выполнен — всем клиентам контейнера ушло уведомление'),
 ('s6c','Авто выдано','🚗 Авто выдано — клиенту ушло уведомление'),('s6c','Закрыть','🔒 Контейнер закрыт — ушёл в «База контейнеров»'),
 ('s4b','Расформировать','🔓 Контейнер расформирован — состав снова можно менять')]
frames=''.join(f'<iframe id="f_{k}" data-t="{H.escape(t)}" srcdoc="{H.escape(panel(n,i))}"></iframe>' for k,(n,i,t) in S.items())
page=f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Кабинет владельца · кликабельный макет</title><style>
body{{margin:0;background:#f5f0ea;font-family:Inter,"Segoe UI",Arial,sans-serif;color:#1f0610}}
.bar{{position:sticky;top:0;z-index:5;display:flex;gap:8px;align-items:center;padding:10px 12px;background:#5e1230;color:#fff}}
.bar b{{flex:1;font-size:15px}}.bar button{{font:inherit;font-weight:800;font-size:13px;border:0;border-radius:10px;padding:7px 11px;background:#f4b740;color:#1f0610}}
iframe{{display:none;border:0;width:100%;max-width:520px;margin:0 auto}}iframe.on{{display:block}}
.toast{{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);max-width:90%;background:#14532d;color:#fff;font-weight:700;font-size:14px;border-radius:14px;padding:12px 16px;display:none;z-index:9;text-align:center}}
.note{{font-size:12px;text-align:center;color:#4a2a34;padding:6px}}
</style></head><body>
<div class="bar"><button onclick="back()">‹ Назад</button><b id="where">Главная</b><button onclick="show('home',1)">🏠</button></div>
<div class="note">Макет: нажимайте на разделы и кнопки. На сайт и в CRM ничего не пишется.</div>
{frames}<div class="toast" id="toast"></div>
<script>
var R={json.dumps(R,ensure_ascii=False)},T={json.dumps(T,ensure_ascii=False)},cur='home',hist=[];
function fit(f){{try{{f.style.height=f.contentDocument.documentElement.scrollHeight+'px'}}catch(e){{}}}}
function show(k,reset,np){{if(reset)hist=[];else if(!np&&cur!==k)hist.push(cur);document.querySelectorAll('iframe').forEach(function(f){{f.classList.remove('on')}});
var f=document.getElementById('f_'+k);f.classList.add('on');fit(f);cur=k;document.getElementById('where').textContent=f.dataset.t;window.scrollTo(0,0)}}
function back(){{if(hist.length)show(hist.pop(),0,1)}}
function toast(t){{var e=document.getElementById('toast');e.textContent=t;e.style.display='block';clearTimeout(window._t);window._t=setTimeout(function(){{e.style.display='none'}},2600)}}
function go(cls,txt){{if(/(^| )bk( |$)/.test(cls)){{back();return}}
for(var i=0;i<R.length;i++){{var r=R[i];if(r[0]===cur&&(r[1]==='bell'?/bell/.test(cls):txt.indexOf(r[1])>=0)){{show(r[2]);return}}}}
for(var j=0;j<T.length;j++){{var t=T[j];if(t[0]===cur&&txt.indexOf(t[1])>=0){{toast(t[2]);return}}}}
toast('Этот экран ещё не нарисован')}}
window.addEventListener('load',function(){{document.querySelectorAll('iframe').forEach(fit);show('home',1)}});
</script></body></html>'''
open('kabinet_vladelca.html','w').write(page)
print('ok',len(page))
