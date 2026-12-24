"""Общий срез кабинета управления (CRM-CABFULL-001): плитки CRM на главной + экраны
Клиенты/Новый клиент/Команда/Рекомендации кабинета управления (video/logistika_work.html).

Хирургически и ОБРАТИМО: регистрирует 4 новых экрана в роутере (после `var S={};`) и
добавляет блок плиток-входов на главной (перед секцией «Грузия»). Другие экраны,
/api/logistics, данные и бот не трогаются. inverse() возвращает исходную живую страницу.
Разметка экранов взята из утверждённой кликалки, использует только существующие классы.
"""

TARGET = 'video/logistika_work.html'
TARGETS = (TARGET,)
NEW = ()
DEPENDENCY_SHA256 = {}
MARKER = '<!--crmfull-v1-->'
SCREEN_KEYS = ('clients', 'newcli', 'team', 'ref')

_CLIENTS = '<div class="tl3">👥 Клиенты</div><div class="sub2">Общая база клиентов · ведут и видят все управляющие</div><div class="chips"><span class="on">Все</span><span>В пути</span><span>Заявки</span><span>Новые</span></div><div class="inp2" style="color:#8a6f78">🔎 Поиск клиента по имени или телефону</div><div class="gl2">Клиенты</div><div class="vc"><div class="a"><span>Иван П.</span><i>в пути</i></div><div class="b">🚗 1 авто · Hyundai Sonata 2018 · Поти → Одесса · оплачено 50%</div></div><div class="vc"><div class="a"><span>Олег М.</span><i style="background:#f4b740;color:#1f0610">заявка</i></div><div class="b">🚗 1 авто · Toyota Camry 2021 · оплачено 100%</div></div><div class="vc"><div class="a"><span>Анна С.</span><i style="background:#6b5a60">новая заявка</i></div><div class="b">🚗 1 авто · Kia K5 2020 · Батуми → Одесса · оплачено 0%</div></div><div class="nb">Общую базу видят и ведут все управляющие. «Открыть клиента» — зайти от его лица и видеть кабинет как он.</div>'
_NEWCLI = '<div class="tl3">➕ Новый клиент</div><div class="sub2">Добавить клиента и пригласить в его кабинет</div><div class="sec"><div class="sh">🔗 Пригласить клиента</div><div class="fl">Фамилия</div><div class="inp2" style="color:#8a6f78">Введите фамилию</div><div class="fl">Имя</div><div class="inp2" style="color:#8a6f78">Введите имя</div><div class="fl">Телефон</div><div class="inp2" style="color:#8a6f78">+380 …</div><div class="fl">Telegram — ник или телефон</div><div class="inp2" style="color:#8a6f78">@ник или телефон</div><div class="fl">Язык кабинета</div><div class="chips"><span class="on">Русский</span><span>Українська</span><span>ქართული</span></div><div class="fl">Тип клиента</div><div class="chips"><span class="on">🙋 Розница</span><span>🤝 Опт</span></div><div class="fl">Авто и VIN <span style="font-weight:600;color:#8a6f78">(необязательно — добавит сам клиент)</span></div><div class="inp2" style="color:#8a6f78">Марка, модель, год · VIN</div><div class="gb">🔗 Создать ссылку-приглашение</div><div class="nn">После создания ссылки клиент переходит по ней, подтверждает телефон и получает свой кабинет. Авто и VIN заводит сам клиент, пока заявка не оплачена.</div></div>'
_TEAM = '<div class="tl3">👥 Команда</div><div class="sub2">Управляющие · входы · общий рабочий процесс</div><table class="tbl"><tr><th>Управляющий</th><th>Клиентов</th><th>Запросов</th><th>Вход</th></tr><tr><td>Артём Боровинский</td><td>2</td><td>2</td><td>сегодня</td></tr><tr><td>Олег</td><td>1</td><td>1</td><td>01.12</td></tr><tr><td>Александр</td><td>0</td><td>0</td><td>11.12</td></tr><tr><td>Зина</td><td>0</td><td>0</td><td>17.12</td></tr><tr><td>Оля</td><td>0</td><td>0</td><td>17.12</td></tr></table><div class="gl2">🔑 Кто кому выдал вход</div><div class="sub2" style="line-height:1.7">установка → Олег · 30.11 · новый вход<br>установка → Артём Боровинский · 30.11 · смена пароля</div><div class="note">Убранные сотрудники в списке не показываются, данные сохраняются. Общий рабочий процесс — заходят все управляющие, к любому клиенту и друг к другу.</div>'
_REF = '<div class="tl3">🎁 Рекомендации</div><div class="sub2">Реферальная программа · 100 $ за каждое оплаченное авто</div><div class="sec2"><div class="sh2">Как это работает</div><div style="padding:10px 12px;font-size:13px;line-height:1.6;color:#1f0610">Рекомендуйте нас друзьям и знакомым. За каждое авто под заказ, которое закажет и оплатит приглашённый вами человек, вы получаете 100 $ за одну машину. Поделитесь своей ссылкой — начисление идёт автоматически по каждому заказанному авто.</div></div><div class="big"><div><b>3</b>приглашено</div><div><b>2</b>зарегистрировались</div><div><b>1</b>заказали авто</div><div><b>100 $</b>к выплате</div></div><div class="ad">🔗 Моя реферальная ссылка</div><div class="ad" style="background:linear-gradient(180deg,#1f8f4e,#14532d)">✅ Отметить выплаченным</div>'

SCREENS_ANCHOR = 'var S={};'
SCREENS = (
    "S.clients=function(){return['Клиенты','" + _CLIENTS + "'];};"
    "S.newcli=function(){return['Новый клиент','" + _NEWCLI + "'];};"
    "S.team=function(){return['Команда','" + _TEAM + "'];};"
    "S.ref=function(){return['Рекомендации','" + _REF + "'];};"
)

TILES_ANCHOR = '\'<div class="sec2"><div class="sh2">Грузия'
TILES = (
    "'<div class=\"sec2\"><div class=\"sh2\">CRM \u00b7 управление"
    " <span>клиенты \u00b7 команда</span></div>" + MARKER + "'+"
    "row('','\U0001F465','Клиенты','все клиенты, авто и заявки','','clients')+"
    "row('','\u2795','Новый клиент','пригласить, выдать ссылку','','newcli')+"
    "row('','\U0001F454','Команда','сотрудники и доступы','','team')+"
    "row('','\U0001F381','Рекомендации','реферальная программа','','ref')+"
    "'</div>'+"
)

# Вход «👑 Управление CRM / логистики» (ранее срез C1): баннер в начале главной + стиль.
HERO_CSS = ('.crmhero{display:block;width:100%;text-align:left;'
            'background:linear-gradient(100deg,#7a1f3d,#5e1230);color:#fff;border:0;'
            'border-radius:16px;padding:15px;margin:12px 0 4px;cursor:pointer}'
            '.crmhero .t{font-size:16px;font-weight:800}'
            '.crmhero .d{font-size:12px;opacity:.9;margin-top:4px}')
HERO_CSS_ANCHOR = '</style>'
HERO = ('\'<div class="crmhero" data-go="arch">'
        '<div class="t">\U0001F451 Управление CRM / логистики</div>'
        '<div class="d">UA ART \u00b7 общая база \u00b7 все заявки, доставки и клиенты</div>'
        '</div>\'+')
HERO_HOME_ANCHOR = '\'<div class="sum">'


def targets(root):
    return TARGETS


def is_page(name):
    return name.endswith('.html')


def transform(html):
    if MARKER in html or 'crmhero' in html:
        raise ValueError('CRMFULL_ALREADY_APPLIED')
    if html.count(SCREENS_ANCHOR) != 1:
        raise ValueError('CRMFULL_SCREENS_ANCHOR:%d' % html.count(SCREENS_ANCHOR))
    if html.count(TILES_ANCHOR) != 1:
        raise ValueError('CRMFULL_TILES_ANCHOR:%d' % html.count(TILES_ANCHOR))
    if html.count(HERO_CSS_ANCHOR) != 1:
        raise ValueError('CRMFULL_HERO_CSS_ANCHOR:%d' % html.count(HERO_CSS_ANCHOR))
    if html.count(HERO_HOME_ANCHOR) != 1:
        raise ValueError('CRMFULL_HERO_HOME_ANCHOR:%d' % html.count(HERO_HOME_ANCHOR))
    for key in SCREEN_KEYS:
        if ('S.' + key + '=function') in html:
            raise ValueError('CRMFULL_SCREEN_EXISTS:' + key)
    html = html.replace(SCREENS_ANCHOR, SCREENS_ANCHOR + SCREENS, 1)
    html = html.replace(HERO_CSS_ANCHOR, HERO_CSS + HERO_CSS_ANCHOR, 1)
    html = html.replace(HERO_HOME_ANCHOR, HERO + HERO_HOME_ANCHOR, 1)
    html = html.replace(TILES_ANCHOR, TILES + TILES_ANCHOR, 1)
    return html


def inverse(html):
    return (html.replace(HERO_CSS, '', 1).replace(HERO, '', 1)
                .replace(SCREENS, '', 1).replace(TILES, '', 1))


def build(source, dependencies):
    return {TARGET: transform(source[TARGET].decode('utf-8')).encode('utf-8')}
