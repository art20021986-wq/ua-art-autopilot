"""Срез: живой экран «Клиенты» в кабинете управления (CRM-CABCLI-001).

Хирургически и ОБРАТИМО заменяет статический (демо) экран S.clients на живой,
который строит список клиентов из уже загруженных данных board (B.orders):
имя, телефон, количество авто, маршрут и % оплаты по каждому авто, статус.
Бэкенд, /api/logistics, другие экраны, плитки и данные не трогаются.
Предусловие: на странице уже стоит объединённый кабинет (<!--crmfull-v1-->).
inverse() возвращает прежний демо-экран «Клиенты» 1-в-1.
"""

TARGET = 'video/logistika_work.html'
TARGETS = (TARGET,)
NEW = ()
DEPENDENCY_SHA256 = {}
MARKER = '/*clients-live-v1*/'

# Точные установленные байты демо-экрана «Клиенты» (из CRM-CABFULL-001) — якорь.
_CLIENTS = '<div class="tl3">👥 Клиенты</div><div class="sub2">Общая база клиентов · ведут и видят все управляющие</div><div class="chips"><span class="on">Все</span><span>В пути</span><span>Заявки</span><span>Новые</span></div><div class="inp2" style="color:#8a6f78">🔎 Поиск клиента по имени или телефону</div><div class="gl2">Клиенты</div><div class="vc"><div class="a"><span>Иван П.</span><i>в пути</i></div><div class="b">🚗 1 авто · Hyundai Sonata 2018 · Поти → Одесса · оплачено 50%</div></div><div class="vc"><div class="a"><span>Олег М.</span><i style="background:#f4b740;color:#1f0610">заявка</i></div><div class="b">🚗 1 авто · Toyota Camry 2021 · оплачено 100%</div></div><div class="vc"><div class="a"><span>Анна С.</span><i style="background:#6b5a60">новая заявка</i></div><div class="b">🚗 1 авто · Kia K5 2020 · Батуми → Одесса · оплачено 0%</div></div><div class="nb">Общую базу видят и ведут все управляющие. «Открыть клиента» — зайти от его лица и видеть кабинет как он.</div>'

OLD = "S.clients=function(){return['Клиенты','" + _CLIENTS + "'];};"

# Живой экран: группирует B.orders по телефону и рисует реальных клиентов.
NEW_FN = (
    "S.clients=function(){" + MARKER +
    "var m={},ord=(B&&B.orders)||[],i,o,k;"
    "for(i=0;i<ord.length;i++){o=ord[i];k=o.phone||('#'+o.id);"
    "if(!m[k])m[k]={name:o.name,phone:o.phone,cars:[]};m[k].cars.push(o);}"
    "var ks=Object.keys(m),j,h='<div class=\"tl3\">👥 Клиенты</div>"
    "<div class=\"sub2\">Общая база клиентов · ведут и видят все управляющие · всего '+ks.length+'</div>'"
    "+'<div class=\"inp2\" style=\"color:#8a6f78\">🔎 Поиск по имени или телефону</div>';"
    "if(!ks.length)h+='<div class=\"nb\">Пока нет клиентов и заявок — появятся из заявок логистики автоматически.</div>';"
    "for(j=0;j<ks.length;j++){var c=m[ks[j]],last=c.cars[c.cars.length-1],"
    "st=last.route_no==null?'новая заявка':(last.container_id!=null?'в пути':'в работе'),q,oo,pct;"
    "h+='<div class=\"vc\"><div class=\"a\"><span>'+esc(c.name||'—')+'</span><i>'+st+'</i></div>';"
    "h+='<div class=\"b\">🚗 '+c.cars.length+' авто'+(c.phone?' · '+esc(c.phone):'')+'</div>';"
    "for(q=0;q<c.cars.length;q++){oo=c.cars[q];pct=oo.price?Math.round(oo.paid/oo.price*100):0;"
    "h+='<div class=\"b\">'+esc(oo.car||'—')+(oo.route?' · '+esc(oo.route):'')+' · оплачено '+pct+'%</div>';}"
    "h+='</div>';}"
    "h+='<div class=\"nb\">Общая база — её видят и ведут все управляющие. Данные берутся из заявок логистики.</div>';"
    "return['Клиенты',h];};"
)


def targets(root):
    return TARGETS


def is_page(name):
    return name.endswith('.html')


def transform(html):
    if MARKER in html:
        raise ValueError('CABCLI_ALREADY_APPLIED')
    if '<!--crmfull-v1-->' not in html:
        raise ValueError('CABCLI_PREREQ_MISSING')
    if html.count(OLD) != 1:
        raise ValueError('CABCLI_ANCHOR:%d' % html.count(OLD))
    return html.replace(OLD, NEW_FN, 1)


def inverse(html):
    return html.replace(NEW_FN, OLD, 1)


def build(source, dependencies):
    return {TARGET: transform(source[TARGET].decode('utf-8')).encode('utf-8')}
