"""Выбор цвета авто (владелец 29.11, макет 61 «да»; CLIENT-SEARCH-001, макет 91 «да») — одна палитра для формы
управляющих и формы клиента. Используется только при сборке страницы.

«Усі кольори» / «Усі кольори, крім…» / «Тільки обрані кольори»; 12 кружков цветов фильтра korea.html
(ua_lot_alerts.COLORS); «⭐ Ходові кольори одним натиском» — «Тільки обрані»: білий, чорний, сірий, сріблястий; строка
«Шукаємо: …». На сервер уходит {color_mode: all|except|only, colors: [...]} (ua_lot_alerts.criteria).
JS: uaPalette(box, lang) -> {get(): {color_mode, colors}, set(mode, colors), text(): строка «Шукаємо», onchange}.
"""
import json

COLORS = (('white', '#ffffff'), ('black', '#111111'), ('gray', '#6b7280'), ('silver', '#c0c6cf'), ('blue', '#2563eb'),
          ('red', '#dc2626'), ('brown', '#7c4a2d'), ('beige', '#d9c3a0'), ('green', '#16a34a'), ('yellow', '#facc15'),
          ('orange', '#f97316'), ('other', 'linear-gradient(135deg,#a855f7,#06b6d4)'))
POPULAR = ('white', 'black', 'gray', 'silver')
# [uk, ru, ka]
WORDS = {
    'all': ['Усі кольори', 'Все цвета', 'ყველა ფერი'],
    'except': ['Усі кольори, крім…', 'Все цвета, кроме…', 'ყველა ფერი, გარდა…'],
    'only': ['Тільки обрані кольори', 'Только выбранные цвета', 'მხოლოდ არჩეული ფერები'],
    'hint_except': ['Позначте нелюбимі кольори — скільки завгодно:', 'Отметьте нелюбимые цвета — сколько угодно:',
                    'მონიშნეთ არასასურველი ფერები:'],
    'hint_only': ['Позначте потрібні кольори:', 'Отметьте нужные цвета:', 'მონიშნეთ სასურველი ფერები:'],
    'popular': ['⭐ Ходові кольори одним натиском: білий, чорний, сірий, сріблястий',
                '⭐ Ходовые цвета одним нажатием: белый, черный, серый, серебристый', '⭐ პოპულარული ფერები'],
    'white': ['Білий', 'Белый', 'თეთრი'], 'black': ['Чорний', 'Черный', 'შავი'], 'gray': ['Сірий', 'Серый', 'ნაცრისფერი'],
    'silver': ['Сріблястий', 'Серебристый', 'ვერცხლისფერი'], 'blue': ['Синій', 'Синий', 'ლურჯი'],
    'red': ['Червоний', 'Красный', 'წითელი'], 'brown': ['Коричневий', 'Коричневый', 'ყავისფერი'],
    'beige': ['Бежевий', 'Бежевый', 'ბეჟი'], 'green': ['Зелений', 'Зеленый', 'მწვანე'], 'yellow': ['Жовтий', 'Желтый', 'ყვითელი'],
    'orange': ['Помаранчевий', 'Оранжевый', 'ნარინჯისფერი'], 'other': ['Інший', 'Другой', 'სხვა'],
    's_all': ['усі кольори', 'все цвета', 'ყველა ფერი'], 's_except': ['усі кольори, крім', 'все цвета, кроме', 'ყველა, გარდა'],
    's_only': ['тільки', 'только', 'მხოლოდ'], 'and': ['та', 'и', 'და'], 'or': ['або', 'или', 'ან'],
}
# «крім червоного та жовтого» — родительный падеж (как в ua_lot_alerts.GENITIVE) [uk, ru, ka]
GENITIVE = {'white': ['білого', 'белого', 'თეთრი'], 'black': ['чорного', 'черного', 'შავი'], 'gray': ['сірого', 'серого', 'ნაცრისფერი'],
            'silver': ['сріблястого', 'серебристого', 'ვერცხლისფერი'], 'blue': ['синього', 'синего', 'ლურჯი'],
            'red': ['червоного', 'красного', 'წითელი'], 'brown': ['коричневого', 'коричневого', 'ყავისფერი'],
            'beige': ['бежевого', 'бежевого', 'ბეჟი'], 'green': ['зеленого', 'зеленого', 'მწვანე'],
            'yellow': ['жовтого', 'желтого', 'ყვითელი'], 'orange': ['помаранчевого', 'оранжевого', 'ნარინჯისფერი'],
            'other': ['іншого кольору', 'другого цвета', 'სხვა']}

CSS = ('.uap-modes{display:grid;gap:6px;margin:4px 0 8px}.uap-modes button,.uap-c,.uap-pop{border:1px solid #2a3b55;'
       'border-radius:11px;background:#13233a;color:#fff;font:inherit;cursor:pointer;padding:9px 10px;text-align:left}'
       '.uap-modes button.on{border:2px solid #f2b544;background:#3a3016;color:#f2c867;font-weight:700}'
       '.uap-hint{font-size:12.5px;color:#9fb0c8;margin:2px 2px 6px}.uap-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:6px}'
       '.uap-c{text-align:center;padding:8px 3px;font-size:12.5px;position:relative;min-width:0;overflow-wrap:anywhere}'
       '.uap-c i{display:block;width:20px;height:20px;border-radius:50%;margin:0 auto 4px;border:1px solid #555}'
       '.uap-c.x{border:2px solid #ef4444;background:#2a1414;color:#fca5a5}.uap-c.ok{border:2px solid #f2b544;background:#3a3016;color:#f2c867}'
       '.uap-pop{display:block;width:100%;margin-top:8px;text-align:center;font-weight:700}')

JS = ('function uaPalette(box,lang){var W=' + json.dumps(WORDS, ensure_ascii=False) + ',C=' + json.dumps(COLORS)
      + ',P=' + json.dumps(POPULAR) + ',G=' + json.dumps(GENITIVE, ensure_ascii=False) + ',mode="all",list=[],api={onchange:null};'
      'function w(k){return W[k][lang()];}'
      'function mk(tag,cls,text){var e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e;}'
      'function draw(){box.textContent="";var m=mk("div","uap-modes");["all","except","only"].forEach(function(k){'
      'var b=mk("button",k===mode?"on":"",(k===mode?"◉ ":"○ ")+w(k));b.type="button";b.addEventListener("click",function(){'
      'if(mode!==k){mode=k;list=[];draw();}});m.appendChild(b);});box.appendChild(m);if(mode!=="all"){'
      'box.appendChild(mk("div","uap-hint",w("hint_"+mode)));var g=mk("div","uap-grid");C.forEach(function(c){'
      'var on=list.indexOf(c[0])>=0,b=mk("button","uap-c"+(on?(mode==="except"?" x":" ok"):""));b.type="button";'
      'var i=mk("i");i.style.background=c[1];b.appendChild(i);b.appendChild(document.createTextNode(w(c[0])+(on&&mode==="except"?" ✕":"")));'
      'b.addEventListener("click",function(){var j=list.indexOf(c[0]);if(j<0)list.push(c[0]);else list.splice(j,1);draw();});'
      'g.appendChild(b);});box.appendChild(g);}var p=mk("button","uap-pop",w("popular"));p.type="button";'
      'p.addEventListener("click",function(){mode="only";list=P.slice();draw();});box.appendChild(p);'
      'if(api.onchange)api.onchange();}'
      'api.get=function(){var l=C.map(function(c){return c[0];}).filter(function(k){return list.indexOf(k)>=0;});'
      'return l.length&&mode!=="all"?{color_mode:mode,colors:l}:{color_mode:"all",colors:[]};};'
      'api.set=function(m,l){mode=m||"all";list=(l||[]).slice();draw();};'
      'api.text=function(){var g=api.get();if(g.color_mode==="all")return w("s_all");'
      'var x=g.colors.map(function(k){return g.color_mode==="except"?G[k][lang()]:w(k).toLowerCase();}),'
      'last=x.pop();return w("s_"+g.color_mode)+" "+(x.length?x.join(", ")+" "+w(g.color_mode==="except"?"and":"or")+" ":"")+last;};'
      'draw();return api;}')
