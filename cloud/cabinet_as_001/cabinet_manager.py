"""«🔎 Автопошук для клієнтів» — кабинет менеджера сайта в «Мій кабінет» (AUTOSEARCH-004, владелец 29.11, макеты 51-AUTOSEARCH4-MOCKUP.png и
51-AUTOSEARCH4-GROUP.png, «да»). Используется только при сборке пакета; на сервер ставится готовая страница.

cabinet(page): под «Мої ставки» — раздел, который видит только менеджер сайта (GET /api/auction/alerts отвечает 200):
«➕ Новий клієнт і запит» — одна форма: клиент (новый: ім’я, телефон або @нік Telegram; или уже есть), «Аукціони:
Корея · Японія · США», марка, модель, рік від/до, пробіг до, ціна до $, паливо, колір, «✅ Створити»; затем
«📲 Підключити Telegram-групу» (ссылка t.me/<бот>?startgroup=…). У ника «🔎 Перевірити» (есть ли такой в Telegram;
создать клиента с ником — только после «✅»). «🤖 ШІ-пошук» (владелец: «ИИ пошук»): пожелание словами и/или фото →
«✨ Заповнити параметри» (Claude подбирает марку, модель, годы, цену…; менеджер проверяет и сохраняет). «📊 Статистика» вверху (макет 51-AUTOSEARCH4-STATS.png,
«да»): клиенты и группы, запросы, авто отправлено (за 7 дней), 👍, вопросы без ответа, что ищут чаще, подсказки.
«👥 Клієнти» — общая база с фильтрами (поиск, хто додав, група, аукціон, марка, стан): кто добавил, телефон и ник,
цифры (отправлено, 👍, вопросы, последнее авто), группа Telegram и приглашение («📋 Копіювати») или кнопка подключения.
«Запити клієнтів» с «🗑». Общий кабинет видят все менеджеры сразу (владелец 29.11: «второй должен онлайн видеть
все вводные»): раз в REFRESH секунд, пока страница открыта, кабинет сам подтягивает свежие данные (поля формы не трогает). Клиент аукциона
раздела не видит. Свой стиль и свой скрипт (ua-manager-v4); остальная страница не меняется; каждое место — ровно один раз.
AUTOSEARCH-006 (макет 51-AUTOSEARCH6-MOCKUP.png, «да»): вверху блок «📱 Робочий Telegram» — виден всем менеджерам, пока
рабочий аккаунт не подключён: номер → «📨 Надіслати код» → код з Telegram + хмарний пароль → «✅ Підключити»; потом —
строка «✅ Підключено: …». С подключённым аккаунтом «Створити клієнта» сам создаёт группу (кому не удалось — приглашение).
AUTOSEARCH-008 (макет 53-MANAGER-CABINET-MOCKUP.png, «да»): управляющим (владелец и Олег, GET отдаёт «admin») —
золотая карточка «Управляющий · имя» с логотипом сайта вместо строки «Менеджер: …», «👥 Команда» (по менеджерам: клієнтів,
запитів, груп, вхід) и «🔑 Хто кому видав вхід»; остальные менеджеры этого не видят. Свой стиль и скрипт — ua-manager-v5.
CLIENT-SEARCH-001 (владелец 01.12, макет 91 и палитра 61 «да»), ua-manager-v10: «Колір» — палитра (palette.py):
«Усі кольори / крім… / тільки обрані», 12 цветов, «⭐ Ходові кольори».
CABINET-FIX-001 (владелец 30.11, картинка 1 / макет 75 «да»), ua-manager-v6: сверху разделы «👥 Люди · 🔎 Автопідбір ·
🗂 Клієнти та групи». «👥 Люди» — сотрудники (подпись «👑 Владелец» / «Управляющий») и клиенты с «Відкрити →» (вход от лица,
POST /api/auction/as), журнал входов от лица, «👥 Команда» и «🔑 Хто кому видав вхід». «🔎 Автопідбір» (форма и запросы) —
только владельцу. «🗂 Клієнти та групи» — общая база клиентов с группами. «📱 Робочий Telegram» и «📊 Статистика» убраны.
«➕ Новий клієнт» (приглашение клиента) — следующим этапом, кнопки до него нет.
"""
import json

import palette

BIDS = '<div id="cab-bids"></div>'
HEAD_END = '</head>'
BODY_END = '</body>'
REFRESH = 15  # секунд: общий кабинет обновляется сам
KM_STEPS = (30000, 50000, 75000, 100000, 150000, 200000, 250000, 300000)
AUCTIONS = (('korea', 'Корея', 'Корея', 'კორეა'), ('japan', 'Японія', 'Япония', 'იაპონია'), ('usa', 'США', 'США', 'აშშ'))


def _t(uk, ru, ka):
    return '<span data-uk="%s" data-ru="%s" data-ka="%s">%s</span>' % (uk, ru, ka, uk)


def _field(uk, ru, ka, control, cls=''):
    return '<label%s>' % (' class="%s"' % cls if cls else '') + _t(uk, ru, ka) + control + '</label>'



SECTION = (
    # название раздела (владелец 29.11: «Автопошук для клієнтів»)
    '<section id="mr" hidden>'
    '<p class="mr-sub">' + _t('Менеджер', 'Менеджер', 'მენეჯერი') + ': <b id="mr-me"></b> · '
    + _t('загальна база клієнтів', 'общая база клиентов', 'კლიენტების საერთო ბაზა') + '</p>'
    # AUTOSEARCH-008: управляющим — карточка «Управляющий» и «👥 Команда» (остальные их не видят)
    '<div id="mr-boss" class="mr-boss" hidden><span class="brand-mark mr-boss-logo" aria-hidden="true">UA</span>'
    '<div class="mr-boss-role" id="mr-boss-role"></div>'
    '<div class="mr-boss-name" id="mr-boss-name"></div><div class="mr-boss-sub">UA ART COMPANY · '
    + _t('загальна база клієнтів', 'общая база клиентов', 'კლიენტების საერთო ბაზა') + '</div></div>'
    # CABINET-FIX-001: разделы сверху (картинка 1); «🔎 Автопідбір» — только владельцу, «👥 Люди» — управляющим
    '<nav class="mr-nav" id="mr-nav"><button type="button" data-tab="people" hidden>👥 ' + _t('Люди', 'Люди', 'ხალხი')
    + '</button><button type="button" data-tab="new" hidden>➕ ' + _t('Новий клієнт', 'Новый клиент', 'ახალი კლიენტი')
    + '</button><button type="button" data-tab="auto" hidden>🔎 ' + _t('Автопідбір', 'Автоподбор', 'ავტოშერჩევა')
    + '</button><button type="button" data-tab="clients">🗂 ' + _t('Клієнти та групи', 'Клиенты и группы',
                                                                     'კლიენტები და ჯგუფები') + '</button></nav>'
    '<div data-panel="people" hidden><div class="cab-card cab-in"><div id="mr-ppl"></div></div>'
    '<div class="cab-card cab-in"><b>👁 ' + _t('Журнал входів від імені', 'Журнал входов от лица', 'სხვის სახელით შესვლები')
    + '</b><div id="mr-asj" class="mr-issued"></div><p class="mr-hint">' + _t(
        'Управляючі можуть зайти до будь-кого — і один до одного.', 'Управляющие могут зайти к любому — и друг к другу.',
        'მმართველებს შეუძლიათ ნებისმიერთან შესვლა.') + '</p></div>'
    '<div id="mr-team" class="cab-card cab-in" hidden><b>👥 ' + _t('Команда', 'Команда', 'გუნდი') + '</b>'
    '<table class="mr-team-t"><thead><tr><th>' + _t('Менеджер', 'Менеджер', 'მენეჯერი') + '</th><th>'
    + _t('Клієнтів', 'Клиентов', 'კლიენტი') + '</th><th>' + _t('Запитів', 'Запросов', 'მოთხოვნა') + '</th><th>'
    + _t('Груп', 'Групп', 'ჯგუფი') + '</th><th>' + _t('Вхід', 'Вход', 'შესვლა') + '</th></tr></thead>'
    '<tbody id="mr-team-rows"></tbody></table>'
    '<div class="mr-team-h"><b>🔑 ' + _t('Хто кому видав вхід', 'Кто кому выдал вход', 'ვინ ვის მისცა შესვლა') + '</b></div>'
    '<div id="mr-issued" class="mr-issued"></div><div class="mr-only">👁 '
    + _t('Бачать тільки управляючі', 'Видят только управляющие', 'ხედავენ მხოლოდ მმართველები') + '</div></div>'
    # CABINET-FIX-001 этап 3 (картинка 3): «➕ Новий клієнт» — владелец и Олег; ссылка на 7 дней, вход клиента через Google
    '</div><div data-panel="new" hidden><div class="cab-card cab-in"><b>🔗 ' + _t('Запросити клієнта', 'Пригласить клиента',
                                                                                 'კლიენტის მოწვევა') + '</b>'
    '<form id="mr-inv" class="mr-grid">'
    + _field('Прізвище', 'Фамилия', 'გვარი', '<input id="mr-i-surname" maxlength="60" autocomplete="off">')
    + _field('Ім’я', 'Имя', 'სახელი', '<input id="mr-i-name" maxlength="60" autocomplete="off">')
    + _field('Телефон', 'Телефон', 'ტელეფონი', '<input id="mr-i-phone" type="tel" inputmode="tel" maxlength="20" '
             'placeholder="+380…" autocomplete="off">')
    + _field('Telegram @нік', 'Telegram @ник', 'Telegram @ნიკი', '<input id="mr-i-nick" maxlength="33" placeholder="@nick" '
             'autocomplete="off">')
    + '<div class="mr-wide"><span class="mr-lbl">' + _t('Клієнт', 'Клиент', 'კლიენტი') + '</span><div class="mr-ctys">'
    # владелец 01.12: слева «Роздріб» — выбран сразу (рекомендация), справа «Опт»
    '<button type="button" class="mr-cty on" data-k="retail">🙋 ' + _t('Роздріб', 'Розница', 'საცალო') + '</button>'
    '<button type="button" class="mr-cty" data-k="wholesale">🤝 ' + _t('Опт', 'Опт', 'საბითუმო') + '</button></div></div>'
    + _field('Скільки автопідборів можна', 'Сколько автоподборов можно', 'რამდენი ავტოშერჩევა',
             '<select id="mr-i-limit">' + ''.join('<option value="%d"%s>%d%s</option>' % (
                 i, ' selected' if i == 1 else '', i, ' (рекомендовано)' if i == 1 else '') for i in range(1, 11))
             + '</select>', 'mr-wide')
    + '<button type="submit" id="mr-i-go">🔗 ' + _t('Створити посилання', 'Создать ссылку', 'ბმულის შექმნა') + '</button>'
    '<p id="mr-i-msg" class="mr-msg mr-wide" role="status"></p><div id="mr-i-link" class="mr-wide"></div></form></div>'
    '<div class="cab-card cab-in"><b>⏳ ' + _t('Ще не увійшли', 'Ещё не вошли', 'ჯერ არ შესულან') + '</b>'
    '<div id="mr-i-wait"></div></div>'
    '</div><div data-panel="auto" hidden>'
    # владелец 30.11: подключение рабочего Telegram (создаёт чат) — только ему и только пока не подключён
    '<div id="mr-wtg" class="cab-card cab-in" hidden><b>📱 ' + _t('Робочий Telegram для чату', 'Рабочий Telegram для чата',
                                                              'სამუშაო Telegram') + '</b><div class="mr-grid">'
    + _field('Номер робочого Telegram', 'Номер рабочего Telegram', 'სამუშაო Telegram-ის ნომერი',
             '<input id="mr-w-phone" type="tel" inputmode="tel" maxlength="20" placeholder="+380…" autocomplete="off">',
             'mr-wide')
    + '<button type="button" id="mr-w-send" class="mr-tg">📨 ' + _t('Надіслати код', 'Отправить код', 'კოდის გაგზავნა')
    + '</button>'
    + _field('Код з Telegram', 'Код из Telegram', 'კოდი Telegram-იდან',
             '<input id="mr-w-code" inputmode="numeric" maxlength="12" autocomplete="one-time-code">')
    + _field('Хмарний пароль (якщо є)', 'Облачный пароль (если есть)', 'ღრუბლოვანი პაროლი',
             '<input id="mr-w-pass" type="password" maxlength="200" autocomplete="off">')
    + '<button type="button" id="mr-w-go" class="mr-tg">✅ ' + _t('Підключити', 'Подключить', 'დაკავშირება') + '</button>'
    '<p id="mr-w-st" class="mr-st mr-wide" role="status"></p></div></div>'
    # CABINET-FIX-001 этап 2 (картинка 2): автопокупка владельца — группа с названием и до 5 @ников, авто в неё
    '<div class="cab-card cab-in"><b id="mr-form-h">➕ ' + _t('Новий автопідбір', 'Новый автоподбор', 'ახალი ავტოშერჩევა')
    + '</b><form id="mr-form" class="mr-grid">'
    + _field('Назва групи', 'Название группы', 'ჯგუფის სახელი',
             '<input id="mr-gtitle" maxlength="120" placeholder="Автоподбор UA ART · Kia K5">', 'mr-wide mr-new-only')
    + '<div class="mr-wide mr-new-only"><span class="mr-lbl">' + _t('Учасники групи — до 6 Telegram @ніків',
                                                                    'Участники группы — до 6 Telegram @ников',
                                                                    'ჯგუფის წევრები — 6-მდე Telegram @ნიკი')
    + '</span><div class="mr-nicks">' + ''.join(
        '<input id="mr-n%d" maxlength="33" placeholder="@nick" autocomplete="off">' % i for i in range(1, 7))
    + '</div><span id="mr-nick-st" class="mr-st"></span></div>'
    '<p id="mr-addto" class="mr-ok mr-wide" hidden></p>'
    + '<div class="mr-wide mr-ai"><b>🤖 ' + _t('ШІ-пошук', 'ИИ-поиск', 'AI-ძიება') + '</b>'
    '<textarea id="mr-wish" maxlength="500" rows="3" placeholder="'
    'Опишіть авто: «сімейний кросовер до 15 000 $, світлий салон»…"></textarea>'
    '<div class="mr-b"><label class="mr-photo">📷 ' + _t('Фото', 'Фото', 'ფოტო')
    + '<input id="mr-ai-photo" type="file" accept="image/*" hidden></label>'
    '<button type="button" id="mr-ai-go">✨ ' + _t('Заповнити параметри', 'Заполнить параметры', 'პარამეტრების შევსება')
    + '</button></div><p id="mr-ai-st" class="mr-st"></p></div>'
    + '<div class="mr-wide"><span class="mr-lbl">' + _t('Країни (можна кілька)', 'Страны (можно несколько)',
                                                        'ქვეყნები (რამდენიმე)') + '</span><div class="mr-ctys">'
    + ''.join('<button type="button" class="mr-cty" data-c="%s">%s</button>' % (key, label) for key, label in (
        ('all', '🌍 ' + _t('Усі країни', 'Все страны', 'ყველა ქვეყანა')), ('korea', '🇰🇷 ' + _t('Корея', 'Корея', 'კორეა')),
        ('japan', '🇯🇵 ' + _t('Японія', 'Япония', 'იაპონია')), ('usa', '🇺🇸 ' + _t('Америка', 'Америка', 'ამერიკა'))))
    + '</div></div>'
    + _field('Марка', 'Марка', 'მარკა', '<select id="mr-maker"></select>')
    + _field('Модель', 'Модель', 'მოდელი', '<select id="mr-title"></select>')
    + _field('Рік від', 'Год от', 'წელი დან', '<select id="mr-year-from"></select>')
    + _field('Рік до', 'Год до', 'წელი მდე', '<select id="mr-year-to"></select>')
    + _field('Пробіг до, км', 'Пробег до, км', 'გარბენი მდე, კმ', '<select id="mr-km"></select>')
    + _field('Ціна до, $', 'Цена до, $', 'ფასი მდე, $', '<input id="mr-usd" type="number" inputmode="numeric" min="0">')
    + _field('Паливо', 'Топливо', 'საწვავი', '<select id="mr-fuel"></select>')
    + '<div class="mr-wide"><span class="mr-lbl">' + _t('Колір', 'Цвет', 'ფერი') + '</span><div id="mr-color"></div></div>'
    + '<div id="mr-grades" class="mr-wide"></div>'
    + '<button type="submit" id="mr-save">✅ <span id="mr-save-t"></span></button>'
    '<p id="mr-msg" class="mr-msg" role="status"></p><div id="mr-link" class="mr-wide"></div></form></div>'
    '<div class="cab-card cab-in"><div class="mr-gh"><b>' + _t('Ваші автопідбори', 'Ваши автоподборы', 'თქვენი ავტოშერჩევები')
    + '</b></div>'
    '<div id="mr-list"></div></div></div><div data-panel="clients">'
    '<div class="cab-card cab-in"><b>🗂 ' + _t('Клієнти та групи', 'Клиенты и группы', 'კლიენტები და ჯგუფები') + ' · <span id="mr-count">0</span></b>'
    '<div class="mr-grid mr-filter">'
    + _field('Пошук', 'Поиск', 'ძიება', '<input id="mr-q" type="search" placeholder="ім’я, телефон, @нік">', 'mr-wide')
    + _field('Хто додав', 'Кто добавил', 'ვინ დაამატა', '<select id="mr-f-who"></select>')
    + _field('Група', 'Группа', 'ჯგუფი', '<select id="mr-f-group"></select>')
    + _field('Аукціон', 'Аукцион', 'აუქციონი', '<select id="mr-f-auction"></select>')
    + _field('Марка', 'Марка', 'მარკა', '<select id="mr-f-maker"></select>')
    + _field('Стан', 'Состояние', 'სტატუსი', '<select id="mr-f-state"></select>', 'mr-wide')
    + '</div><div id="mr-people"></div><p class="mr-hint">'
    + _t('Як підключити групу: «📲 Підключити Telegram-групу» → оберіть групу клієнта → «Додати». Бот сам дасть групі '
         'назву і логотип, закріпить привітання і надішле авто.',
         'Как подключить группу: «📲 Підключити Telegram-групу» → выберите группу клиента → «Добавить». Бот сам даст '
         'группе название и логотип, закрепит приветствие и пришлёт авто.',
         'ჯგუფის დაკავშირება: «📲 Підключити Telegram-групу» → აირჩიეთ კლიენტის ჯგუფი → «დამატება». ბოტი თავად დაარქმევს '
         'ჯგუფს სახელს, დააყენებს ლოგოს, მიამაგრებს მისალმებას და გამოგზავნის ავტომობილებს.') + '</p></div></div></section>')

STYLE = ('<style id="ua-manager-v11">' + palette.CSS + '.mr-sub{margin:0 0 10px;opacity:.85}.mr-grid{display:grid;grid-template-columns:1fr 1fr;'
         'gap:8px 10px;margin-top:8px}.mr-grid label{display:grid;gap:4px;font-size:13px}.mr-grid .mr-wide{grid-column:1/-1}'
         '.mr-grid select,.mr-grid input:not([type=checkbox]){padding:9px 10px;border-radius:10px;border:1px solid #2a3b55;'
         'background:#0B1524;color:#fff;font:inherit;min-width:0}.mr-auctions{border:1px solid #2a3b55;border-radius:10px;'
         'padding:6px 10px 8px;margin:0;display:flex;flex-wrap:wrap;gap:6px 16px}.mr-auctions legend{font-size:13px;'
         'padding:0 4px}.mr-grid .mr-chk{display:flex;align-items:center;gap:6px;font-size:15px}.mr-chk input{width:20px;'
         'height:20px;accent-color:#f2b544}#mr-save,#mr-i-go{grid-column:1/-1;justify-self:start;padding:11px 18px;border-radius:10px;'
         'border:0;background:#f2b544;color:#0B1524;font-weight:800;font-size:15px;cursor:pointer}.mr-msg{grid-column:1/-1;'
         'margin:0;min-height:1em;color:#fcd34d}.mr-row{display:flex;justify-content:space-between;align-items:flex-start;'
         'gap:10px;padding:10px 0;border-top:1px solid #2a3b55}.mr-row small{display:block;opacity:.7;margin-top:2px}'
         '.mr-del{padding:7px 12px;border-radius:10px;border:1px solid #2a3b55;background:transparent;color:#fff;'
         'cursor:pointer}.mr-tg{display:inline-block;margin-top:7px;padding:9px 13px;border-radius:10px;background:#2aa3e0;'
         'color:#fff!important;font-weight:700;text-decoration:none;border:0;font:inherit;cursor:pointer}.mr-ok{color:#86efac;'
         'font-weight:700;font-size:13.5px;margin-top:5px}.mr-inv{display:flex;gap:8px;align-items:center;flex-wrap:wrap;'
         'margin-top:6px;font-size:13px}.mr-inv a{color:#9fd3ff;word-break:break-all}.mr-copy{padding:6px 10px;'
         'border-radius:9px;border:1px solid #2a3b55;background:transparent;color:#fff;cursor:pointer}.mr-hint{opacity:.7;'
         'font-size:13px;margin:8px 0 0}#mr-link .mr-tg{font-size:16px;padding:12px 16px}'
         '.mr-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}.mr-chips span{'
         'background:#0B1524;border:1px solid #2a3b55;border-radius:99px;padding:3px 9px;font-size:12.5px}'
         '.mr-filter{margin:10px 0 4px}.mr-nickrow{display:flex;gap:6px;min-width:0}.mr-nickrow input{flex:1 1 0;width:0;min-width:0}'
         '#mr-check,#mr-ai-go,.mr-photo{padding:9px 12px;border-radius:10px;border:1px solid #2a3b55;background:#1c2f4a;'
         'color:#fff;font:inherit;cursor:pointer;white-space:nowrap}.mr-st{display:block;font-size:13px;min-height:1em;margin:0;overflow-wrap:anywhere}'
         '.mr-st.mr-st-ok{color:#86efac;background:none}.mr-st.mr-st-bad{color:#fca5a5;background:none}.mr-ai{background:#0B1524;border:1px solid #c9a24a;'
         'border-radius:12px;padding:10px;display:grid;gap:8px}.mr-ai textarea{padding:9px 10px;border-radius:10px;'
         'border:1px solid #2a3b55;background:#101c2e;color:#fff;font:inherit;resize:vertical}'
         '.mr-b{display:flex;flex-wrap:wrap;gap:8px}#mr-save:disabled{opacity:.45;cursor:default}'
         '.mr-grid>*{min-width:0}#mr [hidden]{display:none!important}.mr-boss{position:relative;margin:0 0 14px;padding:18px 96px 16px 16px;border-radius:18px;background:linear-gradient(135deg,#0B1524 0%,#14233a 60%,#1a2a44 100%);border:1px solid #c9a24a;box-shadow:0 0 0 1px rgba(242,181,68,.15) inset,0 10px 30px rgba(0,0,0,.35);overflow:hidden}.mr-boss:before{content:"";position:absolute;inset:0 0 auto 0;height:3px;background:linear-gradient(90deg,transparent,#f2b544,#ffe08a,#f2b544,transparent)}.mr-boss-logo{position:absolute;right:18px;top:50%;transform:translateY(-50%) scale(1.35);filter:drop-shadow(0 2px 8px rgba(242,181,68,.35))}.mr-boss-role{font-size:12px;letter-spacing:.22em;text-transform:uppercase;color:#f2c867;font-weight:800}.mr-boss-name{font-size:26px;font-weight:800;color:#fff;margin-top:4px;overflow-wrap:anywhere}.mr-boss-sub{font-size:13px;opacity:.75;margin-top:4px}.mr-team-t{width:100%;border-collapse:collapse;font-size:13.5px;margin-top:10px}.mr-team-t th{color:#f2c867;font-weight:700;text-align:left;padding:6px 4px;border-bottom:1px solid #c9a24a;font-size:12px}.mr-team-t td{padding:8px 4px;border-bottom:1px solid #2a3b55}.mr-team-t td.n{text-align:right;font-variant-numeric:tabular-nums}.mr-team-h{margin-top:14px}.mr-issued{font-size:13.5px;line-height:1.5}.mr-issued div{padding:7px 0;border-bottom:1px solid #2a3b55}.mr-issued small{opacity:.65;display:block}.mr-only{font-size:12px;color:#f2c867;opacity:.85;margin-top:8px}.mr-ai textarea{width:100%;box-sizing:border-box}.mr-grid [hidden]{display:none!important}@media(max-width:520px){.mr-grid{grid-template-columns:1fr}.mr-grid.mr-filter{grid-template-columns:1fr 1fr}}'
         'html.mr-staff #cab-search,html.mr-staff #cab-future,html.mr-staff #cab-cars,html.mr-staff #cab-bids,'
         'html.mr-staff h2:has(+#cab-cars),html.mr-staff h2:has(+#cab-bids){display:none!important}.mr-lbl{display:block;font-size:13px;margin:6px 0 5px;opacity:.85}.mr-nicks{display:grid;grid-template-columns:1fr 1fr;gap:6px}'
         '.mr-nicks input{padding:9px 10px;border-radius:10px;border:1px solid #2a3b55;background:#0B1524;color:#fff;font:inherit;min-width:0}'
         '.mr-ctys,.mr-grow{display:flex;flex-wrap:wrap;gap:6px}.mr-cty{padding:8px 12px;border-radius:12px;border:1px solid #2a3b55;'
         'background:#13233a;color:#fff;font:inherit;cursor:pointer}#mr .mr-cty.on,#mr .mr-g.on{border:2px solid #f2b544;background:#3a3016;color:#f2c867}'
         '.mr-g{min-width:48px;padding:6px 8px;border-radius:10px;border:1px solid #2a3b55;background:#13233a;color:#fff;font:inherit;'
         'cursor:pointer;text-align:center}.mr-g b{display:block;font-size:15px}.mr-g small{display:block;font-size:10.5px;opacity:.8}'
         '.mr-gt{font-weight:800;margin:12px 0 2px}.mr-gh{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}'
         '.mr-grp{border-top:1px solid #2a3b55;padding:10px 0;display:grid;gap:6px}.mr-grp>b{font-size:16px}'
         '.mr-ctl{display:flex;flex-wrap:wrap;align-items:center;gap:8px;margin-top:8px}.mr-lim{min-width:28px;text-align:center;'
         'color:#f2c867;font-size:16px}#mr-wtg[hidden]{display:none!important}.mr-nav{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 14px}.mr-nav button{padding:9px 14px;border-radius:99px;border:1px solid #2a3b55;background:#13233a;color:#fff;font:inherit;font-size:15px;cursor:pointer}.mr-nav button.on{border:2px solid #f2b544;background:#3a3016;color:#f2c867;font-weight:700}.mr-ph{font-size:12px;letter-spacing:.14em;text-transform:uppercase;color:#9fb0c8;font-weight:800;padding:10px 0 6px;border-bottom:1px solid #2a3b55}.mr-pr{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:11px 0;border-bottom:1px solid #2a3b55}.mr-pr:last-child{border-bottom:0}.mr-pr b{display:block;font-size:16px}.mr-pr small{opacity:.75}.mr-open{background:none;border:0;color:#f2c867;font:inherit;font-weight:800;font-size:15px;cursor:pointer;white-space:nowrap}'
         # CABINET-AS-001 (владелец 11.12): «✏ Авто та блоки» у клиента в «Люди» — правка без входа в кабинет
         '.mr-pr-act{display:flex;align-items:center;gap:6px;flex-wrap:wrap;justify-content:flex-end}'
         '.mr-ed2{background:none;border:0;color:#f2c867;font:inherit;font-size:18px;cursor:pointer;padding:0 4px;line-height:1}'
         '.mr-fed button[type=submit]{grid-column:1/-1;justify-self:start;padding:11px 18px;border-radius:10px;border:0;'
         'background:#f2b544;color:#0B1524;font-weight:800;font-size:15px;cursor:pointer}.mr-fed .mr-del{grid-column:1/-1;justify-self:start}'
         '.mr-fed-h{grid-column:1/-1;font-size:16px}.mr-fed .mr-st{grid-column:1/-1}'
         '.mr-fblocks{grid-column:1/-1;border:1px solid #2a3b55;border-radius:12px;padding:8px 10px;margin:0}'
         '.mr-fblocks legend{color:#f2c867;font-weight:800;padding:0 4px}.mr-fblocks label{display:flex;gap:8px;align-items:center;'
         'font-size:14px;padding:3px 0}.mr-fblocks input{width:18px;height:18px;accent-color:#f2b544;flex:none}</style>')

# CABINET-FIX-001 (картинки 77, 78): отметки оценки по странам — [код, [uk, ru, ka]]
GRADES = {
    'korea': {'first': [['A', ['без аварій', 'без аварий', 'უავარიო']],
                        ['B', ['рихтув. зовн.', 'рихтовка внешн.', 'გარე']],
                        ['C', ['міняли / каркас', 'меняли / каркас', 'კარკასი']],
                        ['D', ['другоряд. каркас', 'второстеп. каркас', 'მეორად.']],
                        ['E', ['основний каркас', 'основной каркас', 'ძირითადი']],
                        ['F', ['тотал', 'тотал', 'ტოტალი']]],
              'second': [['A', ['без ремонту', 'без ремонта', 'უშეკეთოდ']], ['B', ['1–3 деталі', '1–3 детали', '1–3']],
                         ['C', ['4–6', '4–6', '4–6']], ['D', ['7–9', '7–9', '7–9']], ['F', ['10+', '10+', '10+']]]},
    'japan': [['6', ['як нова', 'как новая', 'ახალივით']], ['5', ['відмінний', 'отличный', 'შესანიშნავი']],
              ['4.5', ['дуже добрий', 'очень хороший', 'ძალიან კარგი']], ['4', ['добрий', 'хороший', 'კარგი']],
              ['3.5', ['середній', 'средний', 'საშუალო']], ['3', ['поганий', 'плохой', 'ცუდი']],
              ['R', ['після аварії', 'после аварии', 'ავარიის შემდეგ']]],
    'usa': [['minor', ['дрібні вм’ятини, подряпини', 'мелкие вмятины, царапины', 'მცირე']], ['hail', ['град', 'град', 'სეტყვა']],
            ['front', ['перед', 'перед', 'წინა']], ['rear', ['зад', 'зад', 'უკანა']], ['side', ['бік', 'бок', 'გვერდი']],
            ['mechanical', ['механіка', 'механика', 'მექანიკა']], ['water', ['вода, затоплення', 'вода, затопление', 'წყალი']],
            ['fire', ['вогонь', 'огонь', 'ცეცხლი']]],
}

# [uk, ru, ka] for the texts the script writes
TEXT = {
    'w_sent': ['✅ Код надіслано в Telegram робочого акаунта.', '✅ Код отправлен в Telegram рабочего аккаунта.', '✅ კოდი გაიგზავნა.'],
    'w_wait': ['Зачекайте…', 'Подождите…', 'მოიცადეთ…'], 'limit_n': ['автопідбори', 'автоподборы', 'ავტოშერჩევა'],
    'tg_phone': ['Номер не підходить. Приклад: +380991112233', 'Номер не подходит. Пример: +380991112233', 'ნომერი არასწორია.'],
    'tg_code': ['❌ Невірний код.', '❌ Неверный код.', '❌ კოდი არასწორია.'],
    'tg_expired': ['Код застарів — надішліть ще раз.', 'Код устарел — отправьте ещё раз.', 'კოდი ვადაგასულია.'],
    'tg_password': ['Потрібен хмарний пароль.', 'Нужен облачный пароль.', 'საჭიროა პაროლი.'],
    'tg_password_bad': ['❌ Невірний хмарний пароль.', '❌ Неверный облачный пароль.', '❌ პაროლი არასწორია.'],
    'tg_flood': ['Telegram просить зачекати. Спробуйте пізніше.', 'Telegram просит подождать. Попробуйте позже.', 'მოიცადეთ.'],
    'tg_failed': ['Telegram не відповів. Спробуйте ще раз.', 'Telegram не ответил. Попробуйте ещё раз.', 'Telegram-მა არ უპასუხა.'],
    'kind_wholesale': ['опт', 'опт', 'საბითუმო'], 'kind_retail': ['роздріб', 'розница', 'საცალო'],
    'i_kind': ['Оберіть: Опт або Роздріб.', 'Выберите: Опт или Розница.', 'აირჩიეთ: საბითუმო ან საცალო.'],
    'i_ready': ['Перешліть клієнту в Telegram або Viber. Посилання діє {n} днів.',
                'Перешлите клиенту в Telegram или Viber. Ссылка действует {n} дней.', 'ბმული მოქმედებს {n} დღე.'],
    'i_until': ['до {n}', 'до {n}', '{n}-მდე'],
    'surname': ['Вкажіть прізвище.', 'Укажите фамилию.', 'მიუთითეთ გვარი.'],
    'phone': ['Телефон не схожий на номер. Приклад: +380991112233', 'Телефон не похож на номер. Пример: +380991112233',
              'ტელეფონი არასწორია.'],
    'nick': ['Нік Telegram: латиниця, цифри і _, від 5 знаків (@ivan_petrenko).',
             'Ник Telegram: латиница, цифры и _, от 5 знаков (@ivan_petrenko).', 'Telegram ნიკი არასწორია.'],
    'kind': ['Оберіть: Опт або Роздріб.', 'Выберите: Опт или Розница.', 'აირჩიეთ.'],
    'new_buy': ['Новий автопідбір', 'Новый автоподбор', 'ახალი ავტოშერჩევა'],
    'create_g': ['Створити автопідбір', 'Создать автоподбор', 'ავტოშერჩევის შექმნა'],
    'add_car': ['Додати ще авто в цю групу', 'Добавить ещё авто в эту группу', 'კიდევ ავტო ამ ჯგუფში'],
    'adding': ['Авто додається в групу «{n}»', 'Авто добавляется в группу «{n}»', 'ავტო ემატება ჯგუფს «{n}»'],
    'made_g': ['✅ Автопідбір і група «{n}» створені.', '✅ Автоподбор и группа «{n}» созданы.', '✅ შეიქმნა «{n}».'],
    'created_g': ['✅ Автопідбір створено. Підключіть групу:', '✅ Автоподбор создан. Подключите группу:', '✅ შეიქმნა. დააკავშირეთ ჯგუფი:'],
    'made_failed_g': ['✅ Автопідбір створено, але групу автоматично створити не вдалося. Підключіть її:', '✅ Автоподбор создан, но группу автоматически создать не удалось. Подключите её:', '✅ შეიქმნა, ჯგუფი ვერ შეიქმნა. დააკავშირეთ:'],
    'nick_missing_g': ['Немає в Telegram: {n}', 'Нет в Telegram: {n}', 'Telegram-ში არ არის: {n}'],
    'g_korea': ['Корея', 'Корея', 'კორეა'],
    'g_japan': ['Японія', 'Япония', 'იაპონია'],
    'g_usa': ['Америка', 'Америка', 'ამერიკა'],
    'g_first': ['1-ша літера · аварії', '1-я буква · аварии', '1-ლი ასო · ავარიები'],
    'g_second': ['2-га літера · кузов зараз', '2-я буква · кузов сейчас', '2-ე ასო · ძარა'],
    'g_korea_note': ['Усі аукціони Кореї, і Lotte. Glovis і K-Car ШІ переводить у ці літери.', 'Все аукционы Кореи, и Lotte. Glovis и K-Car ИИ переводит в эти буквы.', 'კორეის ყველა აუქციონი.'],
    'g_runs': ['🚗 тільки на ходу (Run & Drive)', '🚗 только на ходу (Run & Drive)', '🚗 მხოლოდ სვლაზე'],
    'g_damage': ['Основне пошкодження', 'Основное повреждение', 'ძირითადი დაზიანება'],
    'open': ['Відкрити →', 'Открыть →', 'გახსნა →'],
    'p_staff': ['Співробітники', 'Сотрудники', 'თანამშრომლები'],
    'p_clients': ['Клієнти', 'Клиенты', 'კლიენტები'],
    'p_group': ['група ✅', 'группа ✅', 'ჯგუფი ✅'],
    'p_nogroup': ['без групи', 'без группы', 'ჯგუფის გარეშე'],
    'any': ['Будь-який', 'Любой', 'ნებისმიერი'],
    'add': ['Додати запит клієнту', 'Добавить запрос клиенту', 'მოთხოვნის დამატება'],
    'none': ['Поки немає.', 'Пока нет.', 'ჯერ არ არის.'],
    'added_by': ['додав', 'добавил', 'დაამატა'],
    'reqs': ['запитів', 'запросов', 'მოთხოვნა'],
    'sent': ['надіслано в групу {n}', 'отправлено в группу {n}', 'ჯგუფში გაგზავნილია {n}'],
    'group': ['Telegram-група', 'Telegram-группа', 'Telegram ჯგუფი'],
    'connect': ['📲 Підключити Telegram-групу', '📲 Подключить Telegram-группу', '📲 Telegram ჯგუფის დაკავშირება'],
    'invite': ['Запрошення в групу (для Олега і клієнта):', 'Приглашение в группу (для Олега и клиента):', 'ჯგუფში მოწვევა (ოლეგისთვის და კლიენტისთვის):'],
    'copy': ['📋 Копіювати', '📋 Копировать', '📋 კოპირება'],
    'copied': ['✅ Скопійовано', '✅ Скопировано', '✅ დაკოპირდა'],
    'from': ['від', 'от', 'დან'],
    'to': ['до', 'до', 'მდე'],
    'maker': ['Оберіть марку або модель.', 'Выберите марку или модель.', 'აირჩიეთ მარკა ან მოდელი.'],
    'auctions': ['Оберіть хоча б один аукціон.', 'Выберите хотя бы один аукцион.', 'აირჩიეთ ერთი აუქციონი მაინც.'],
    'name': ['Напишіть ім’я клієнта.', 'Напишите имя клиента.', 'დაწერეთ კლიენტის სახელი.'],
    'limit': ['У клієнта вже 10 запитів.', 'У клиента уже 10 запросов.', 'კლიენტს უკვე 10 მოთხოვნა აქვს.'],
    'saved': ['✅ Запит додано. Бот надішле привітання і авто в групу клієнта.', '✅ Запрос добавлен. Бот пришлёт приветствие и авто в группу клиента.', '✅ მოთხოვნა დაემატა. ბოტი გაგზავნის მისალმებას და ავტომობილებს კლიენტის ჯგუფში.'],
    'error': ['Не вдалося. Спробуйте ще раз.', 'Не удалось. Попробуйте ещё раз.', 'ვერ მოხერხდა. სცადეთ ისევ.'],
    'nick': ['Нік Telegram: латиниця, цифри і _, від 5 знаків (@nick).', 'Ник Telegram: латиница, цифры и _, от 5 знаков (@nick).', 'Telegram ნიკი: ლათინური, ციფრები და _, 5 სიმბოლოდან (@nick).'],
    'c_sent': ['🚗 надіслано {n}', '🚗 отправлено {n}', '🚗 გაგზავნილია {n}'],
    'c_last': ['останнє авто: {n}', 'последнее авто: {n}', 'ბოლო ავტო: {n}'],
    'c_none': ['⏳ підходящих авто ще не було', '⏳ подходящих авто ещё не было', '⏳ შესაფერისი ავტო ჯერ არ ყოფილა'],
    'r_clicked': ['⭐ відгук: перейшов до Google', '⭐ отзыв: перешёл в Google', '⭐ შეფასება: გადავიდა Google-ში'],
    'r_asks': ['⭐ нагадувань про відгук: {n}', '⭐ напоминаний об отзыве: {n}', '⭐ შეხსენება: {n}'],
    'all': ['Усі', 'Все', 'ყველა'],
    'g_yes': ['є група', 'есть группа', 'ჯგუფით'],
    'g_no': ['без групи', 'без группы', 'ჯგუფის გარეშე'],
    'st_like': ['👍 є «цікаво»', '👍 есть «интересно»', '👍 აქვს «საინტერესო»'],
    'st_open': ['❓ питання без відповіді', '❓ вопрос без ответа', '❓ უპასუხო კითხვა'],
    'st_idle': ['⏳ без авто 14 днів', '⏳ без авто 14 дней', '⏳ 14 დღე ავტოს გარეშე'],
    'st_new': ['🆕 нові за 7 днів', '🆕 новые за 7 дней', '🆕 ახალი 7 დღეში'],
    'nothing': ['Нічого не знайдено.', 'Ничего не найдено.', 'ვერაფერი მოიძებნა.'],
    'nick_missing': ['❌ Такого ніка в Telegram немає — перевірте нік.', '❌ Такого ника в Telegram нет — проверьте ник.', '❌ ასეთი ნიკი Telegram-ში არ არის.'],
    'check_failed': ['Перевірка не вдалася. Спробуйте ще раз.', 'Проверка не удалась. Попробуйте ещё раз.', 'შემოწმება ვერ მოხერხდა.'],
    'ai_wait': ['ШІ підбирає параметри… (до хвилини)', 'ИИ подбирает параметры… (до минуты)', 'AI არჩევს… (წუთამდე)'],
    'ai_done': ['✅ Параметри заповнено — перевірте і збережіть.', '✅ Параметры заполнены — проверьте и сохраните.', '✅ შევსებულია — შეამოწმეთ და შეინახეთ.'],
    'ai_key': ['ШІ-пошук запрацює, щойно власник надішле ключ у CRM-бот.', 'ИИ-поиск заработает, как только владелец пришлёт ключ в CRM-бот.', 'AI-ძიება ჩაირთვება, როცა მფლობელი გაგზავნის გასაღებს.'],
    'ai_limit': ['Ліміт ШІ-пошуку на сьогодні вичерпано.', 'Лимит ИИ-поиска на сегодня исчерпан.', 'დღევანდელი ლიმიტი ამოიწურა.'],
    'ai_photo': ['Фото не підходить: JPG, PNG або WEBP.', 'Фото не подходит: JPG, PNG или WEBP.', 'ფოტო: JPG, PNG ან WEBP.'],
    'ai_empty': ['Напишіть побажання або додайте фото.', 'Напишите пожелание или добавьте фото.', 'დაწერეთ ან დაამატეთ ფოტო.'],
    'ai_failed': ['ШІ не відповів. Спробуйте ще раз.', 'ИИ не ответил. Попробуйте ещё раз.', 'AI-მ არ უპასუხა.'],
    'photo_on': ['📷 фото додано', '📷 фото добавлено', '📷 ფოტო დამატებულია'],
    'k_new': ['новий вхід', 'новый вход', 'ახალი შესვლა'],
    'k_password': ['зміна пароля', 'смена пароля', 'პაროლის შეცვლა'],
    'today': ['сьогодні', 'сегодня', 'დღეს'],
    'blocked': ['⛔ заблоковано', '⛔ заблокирован', '⛔ დაბლოკილია'],
    'made_missing': ['Telegram не дав додати: {n} — надішліть запрошення:', 'Telegram не дал добавить: {n} — отправьте приглашение:', 'Telegram-მა ვერ დაამატა: {n} — გაუგზავნეთ მოწვევა:'],
    'auction_korea': ['Корея', 'Корея', 'კორეა'],
    'auction_japan': ['Японія', 'Япония', 'იაპონია'],
    'auction_usa': ['США', 'США', 'აშშ'],
    'fuel_gasoline': ['бензин', 'бензин', 'ბენზინი'],
    'fuel_diesel': ['дизель', 'дизель', 'დიზელი'],
    'fuel_hybrid': ['гібрид', 'гибрид', 'ჰიბრიდი'],
    'fuel_electric': ['електро', 'электро', 'ელექტრო'],
    'fuel_lpg': ['газ (LPG)', 'газ (LPG)', 'გაზი (LPG)'],
    'fuel_hydrogen': ['водень', 'водород', 'წყალბადი'],
    'color_white': ['білий', 'белый', 'თეთრი'],
    'color_black': ['чорний', 'черный', 'შავი'],
    'color_gray': ['сірий', 'серый', 'ნაცრისფერი'],
    'color_silver': ['сріблястий', 'серебристый', 'ვერცხლისფერი'],
    'color_blue': ['синій', 'синий', 'ლურჯი'],
    'color_red': ['червоний', 'красный', 'წითელი'],
    'color_brown': ['коричневий', 'коричневый', 'ყავისფერი'],
    'color_beige': ['бежевий', 'бежевый', 'კრემისფერი'],
    'color_green': ['зелений', 'зеленый', 'მწვანე'],
    'color_yellow': ['жовтий', 'желтый', 'ყვითელი'],
    'color_orange': ['помаранчевий', 'оранжевый', 'ნარინჯისფერი'],
    'color_other': ['інший', 'другой', 'სხვა'],
    'members': ['Не більше 6 @ніків.', 'Не больше 6 @ников.', 'არაუმეტეს 6 @ნიკისა.'],
    'grades': ['Оцінка обрана неправильно.', 'Оценка выбрана неправильно.', 'შეფასება არასწორია.'],
    # CABINET-AS-001 (владелец 11.12): правка будущего авто и блоков клиента прямо в «Люди», без входа в кабинет
    'edit_car': ['✏ Авто та блоки', '✏ Авто и блоки', '✏ ავტო და ბლოკები'],
    'f_title': ['Модель', 'Модель', 'მოდელი'], 'f_year': ['Рік', 'Год', 'წელი'], 'f_km': ['Пробіг, км', 'Пробег, км', 'გარბენი'],
    'f_fuel': ['Паливо', 'Топливо', 'საწვავი'], 'f_auction': ['Аукціон', 'Аукцион', 'აუქციონი'], 'f_lot': ['Лот', 'Лот', 'ლოტი'],
    'f_photo': ['Фото (посилання https://…)', 'Фото (ссылка https://…)', 'ფოტო (https://…)'],
    'f_price_usd': ['Ціна під ключ, $', 'Цена под ключ, $', 'ფასი, $'],
    'f_contract_date': ['Дата договору', 'Дата договора', 'ხელშეკრულების თარიღი'],
    'f_purchase_date': ['Дата купівлі', 'Дата покупки', 'შეძენის თარიღი'],
    'blocks': ['🧩 Блоки клієнта', '🧩 Блоки клиента', '🧩 კლიენტის ბლოკები'],
    'blocks_note': ['Галочка — клієнт бачить блок.', 'Галочка — клиент видит блок.', 'მონიშნული — კლიენტი ხედავს.'],
    'b_search': ['Автопошук авто', 'Автопоиск авто', 'ავტო ძიება'],
    'b_future': ['Ваш майбутній автомобіль', 'Ваш будущий автомобиль', 'მომავალი ავტომობილი'],
    'b_path': ['Шлях вашого авто', 'Путь вашего авто', 'ავტომობილის გზა'],
    'b_cars': ['Мої авто', 'Мои авто', 'ჩემი ავტომობილები'],
    'b_bids': ['Мої ставки', 'Мои ставки', 'ჩემი ფსონები'],
    'fed_save': ['💾 Зберегти', '💾 Сохранить', '💾 შენახვა'],
    'fed_saved': ['✅ Збережено', '✅ Сохранено', '✅ შენახულია'],
    'fed_saving': ['Зберігаю…', 'Сохраняю…', 'ვინახავ…'],
    'fed_close': ['Закрити', 'Закрыть', 'დახურვა'],
}

SCRIPT = (
    '<script id="ua-manager-v11-js">(function(){"use strict";'+palette.JS+'var T=' + json.dumps(TEXT, ensure_ascii=False)
    + ',KMS=[' + ','.join(str(k) for k in KM_STEPS) + '],AUCS=["korea","japan","usa"],pal=null,st=null,photo=null,cs=[],addTo=0,gs=null,GR=' + json.dumps(GRADES, ensure_ascii=False) + ','
    'EFIELDS=["title","year","km","fuel","auction","lot","photo","price_usd","contract_date","purchase_date"],'
    'EBLOCKS=["search","future","path","cars","bids"],fed=null,'
    'API="/api/auction/alerts";'
    'function $(i){return document.getElementById(i);}'
    'function L(){var l=document.documentElement.lang||"uk";return l==="ru"?1:l==="ka"?2:0;}'
    'function t(k,v){var s=T[k][L()];for(var x in v||{})s=s.replace("{"+x+"}",v[x]);return s;}'
    'function n(x){return Number(x||0).toLocaleString("uk-UA");}'
    'function cap(w){return w.charAt(0).toUpperCase()+w.slice(1);}'
    # el(tag, class, text, children): data always goes in as text, never as HTML
    'function el(tag,cls,text,kids){var e=document.createElement(tag);if(cls)e.className=cls;'
    'if(text!=null)e.textContent=text;(kids||[]).forEach(function(k){if(k)e.appendChild(k);});return e;}'
    'function opt(sel,items,first){var keep=sel.value;sel.textContent="";(first===null?[]:[["",first||t("any")]])'
    '.concat(items).forEach(function(v){var o=document.createElement("option");o.value=v[0];o.textContent=v[1];'
    'sel.appendChild(o);});sel.value=keep;if(sel.selectedIndex<0)sel.selectedIndex=0;}'
    'function models(){var m=$("mr-maker").value,all=st.options.makers,list=[];'
    'Object.keys(all).forEach(function(k){if(!m||k===m)all[k].forEach(function(x){'
    'list.push([x,m&&x.indexOf(m+" ")===0?x.slice(m.length+1):x]);});});opt($("mr-title"),list);}'
    'function status(id,text,cls){var e=$(id);e.textContent=text;e.className="mr-st"+(cls?" mr-st-"+cls:"");}'
    # post(): an API call that does not replace the cabinet state (check, AI)
    'function post(a,b){return fetch(API+"/"+a,{method:"POST",credentials:"same-origin",headers:{"Content-Type":'
    '"application/json"},body:JSON.stringify(b)}).then(function(r){return r.json().then(function(d){if(!r.ok)throw d;'
    'return d;});});}'
    'function err(e){var k=e&&e.error;return t(T[k]?k:"error");}'
    # «🤖 ШІ-пошук»: the photo is reduced in the browser (longest side 1024 px, JPEG), then Claude fills the form
    'function readPhoto(file){if(!file)return;var img=new Image(),url=URL.createObjectURL(file);img.onload=function(){'
    'var k=Math.min(1,1024/Math.max(img.width,img.height)),c=document.createElement("canvas");'
    'c.width=Math.round(img.width*k);c.height=Math.round(img.height*k);c.getContext("2d").drawImage(img,0,0,c.width,c.height);'
    'photo=c.toDataURL("image/jpeg",0.8);URL.revokeObjectURL(url);status("mr-ai-st",t("photo_on"),"ok");};'
    'img.onerror=function(){photo=null;status("mr-ai-st",t("ai_photo"),"bad");};img.src=url;}'
    'function pick(sel,value){var v=String(value||"");if(!v||v==="0"){sel.value="";return;}sel.value=v;'
    'if(sel.value!==v)sel.value="";}'
    'function fill(g){pick($("mr-maker"),g.maker);models();pick($("mr-title"),g.title);pick($("mr-year-from"),g.year_from);'
    'pick($("mr-year-to"),g.year_to);var km=g.km_max?KMS.filter(function(k){return k>=g.km_max;})[0]||KMS[KMS.length-1]:"";'
    'pick($("mr-km"),km);$("mr-usd").value=g.usd_max||"";pick($("mr-fuel"),g.fuel);if(pal)pal.set(g.color_mode||(g.color?"only":"all"),g.colors||(g.color?[g.color]:[]));}'
    'function askAI(){var text=$("mr-wish").value.trim();if(!text&&!photo){status("mr-ai-st",t("ai_empty"),"bad");return;}'
    '$("mr-ai-go").disabled=true;status("mr-ai-st",t("ai_wait"));post("ai",{text:text,photo:photo}).then(function(d){'
    'fill(d.suggest);status("mr-ai-st",t("ai_done")+(d.suggest.note?" "+d.suggest.note:""),"ok");})'
    '.catch(function(e){status("mr-ai-st",err(e),"bad");}).then(function(){$("mr-ai-go").disabled=!st.ai;});}'
    'function contact(c){return [c.phone,c.nick].filter(Boolean).join(" · ");}'
    'function uniq(a){return a.filter(function(x,i){return x&&a.indexOf(x)===i;}).sort();}'
    'function lists(){var o=st.options,ys=o.years.map(function(y){return [String(y),String(y)];});'
    'opt($("mr-maker"),Object.keys(o.makers).map(function(k){return [k,k];}));models();'
    'opt($("mr-year-from"),ys);opt($("mr-year-to"),ys);opt($("mr-km"),KMS.map(function(k){return [String(k),n(k)];}));'
    'opt($("mr-fuel"),o.fuels.map(function(f){return [f,cap(t("fuel_"+f))];}));'
    'if(!pal)pal=uaPalette($("mr-color"),L);'
    # the client filters: who added, group, auction, maker (from the requests), state
    'opt($("mr-f-who"),uniq(st.clients.map(function(c){return c.added_by;})).map(function(x){return [x,x];}),t("all"));'
    'opt($("mr-f-group"),[["yes",t("g_yes")],["no",t("g_no")]],t("all"));'
    'opt($("mr-f-auction"),AUCS.map(function(a){return [a,t("auction_"+a)];}),t("all"));'
    'opt($("mr-f-maker"),uniq(st.requests.map(function(r){return r.criteria.maker||r.criteria.title.split(" ")[0];}))'
    '.map(function(x){return [x,x];}),t("all"));'
    'opt($("mr-f-state"),[["like",t("st_like")],["open",t("st_open")],["idle",t("st_idle")],["new",t("st_new")]],t("all"));}'
    'function desc(c){var p=[c.title||c.maker];if(c.year_from&&c.year_to)p.push(c.year_from===c.year_to?c.year_from:'
    'c.year_from+"–"+c.year_to);else if(c.year_from)p.push(t("from")+" "+c.year_from);else if(c.year_to)'
    'p.push(t("to")+" "+c.year_to);if(c.km_max)p.push(t("to")+" "+n(c.km_max)+" км");'
    'if(c.usd_max)p.push(t("to")+" "+n(c.usd_max)+" $");if(c.fuel)p.push(t("fuel_"+c.fuel));'
    'if(c.color)p.push(t("color_"+c.color));return p.join(" · ");}'
    'function where(c){return (c.auctions||[]).map(function(a){return t("auction_"+a);}).join(" · ");}'
    'function num(i){return "№"+("00"+i).slice(-3);}'
    'function day(s){return s?s.slice(8,10)+"."+s.slice(5,7):"";}'
    'function connectBtn(id){var b=el("button","mr-tg",t("connect"));b.type="button";b.addEventListener("click",'
    'function(){call("group",{id:id}).then(function(d){if(d.link)location.href=d.link.url;}).catch(function(){});});'
    'return b;}'
    'function invite(url){var a=el("a",null,url),c=el("button","mr-copy",t("copy"));a.href=url;a.target="_blank";'
    'a.rel="noopener";c.type="button";c.addEventListener("click",function(){if(navigator.clipboard)'
    'navigator.clipboard.writeText(url).then(function(){c.textContent=t("copied");}).catch(function(){});});'
    'return el("div","mr-inv",null,[el("span",null,t("invite")),a,c]);}'
    # a client passes the filters: text in name/phone/nick, who added, group, an auction or maker in his requests, state
    'function passes(c,reqs){var q=$("mr-q").value.trim().toLowerCase(),f=function(i){return $(i).value;},'
    'week=new Date(Date.now()-7*864e5).toISOString().slice(0,10);'
    'if(q&&(c.name+" "+c.phone+" "+c.nick).toLowerCase().indexOf(q)<0)return false;'
    'if(f("mr-f-who")&&c.added_by!==f("mr-f-who"))return false;'
    'if(f("mr-f-group")&&(f("mr-f-group")==="yes")!==!!c.group)return false;'
    'if(f("mr-f-auction")&&!reqs.some(function(r){return r.criteria.auctions.indexOf(f("mr-f-auction"))>=0;}))return false;'
    'if(f("mr-f-maker")&&!reqs.some(function(r){return (r.criteria.maker||r.criteria.title.split(" ")[0])===f("mr-f-maker");}))'
    'return false;var s=f("mr-f-state");if(s==="like"&&!c.likes)return false;if(s==="open"&&!c.open)return false;'
    'if(s==="idle"&&!reqs.some(function(r){return r.idle;}))return false;if(s==="new"&&c.created<week)return false;'
    'return true;}'
    'function people(){var pb=$("mr-people"),by={},shown=0;pb.textContent="";'
    'st.requests.forEach(function(r){(by[r.contact]=by[r.contact]||[]).push(r);});'
    'st.clients.forEach(function(c){var reqs=by[c.id]||[];if(!passes(c,reqs))return;shown++;'
    'var chips=el("div","mr-chips",null,[c.kind?el("span",null,t("kind_"+c.kind)):null,el("span",null,t("c_sent",{n:c.sent}))]);'
    'if(c.likes)chips.appendChild(el("span",null,"👍 "+c.likes));'
    'if(c.questions)chips.appendChild(el("span",null,"❓ "+c.questions+(c.open?" ("+t("st_open")+": "+c.open+")":"")));'
    'chips.appendChild(el("span",null,c.last?t("c_last",{n:day(c.last)}):t("c_none")));'
    'if(c.review==="clicked")chips.appendChild(el("span",null,t("r_clicked")));'
    'else if(c.review)chips.appendChild(el("span",null,t("r_asks",{n:c.review})));'
    'var box=el("div",null,c.name+" · "+contact(c),[el("small",null,(c.added_by?t("added_by")+": "+c.added_by+" · ":"")'
    '+t("reqs")+" "+reqs.length),chips]);if(c.group){box.appendChild(el("div","mr-ok","✅ "+t("group")+": «"+c.group+"»"));'
    'if(c.invite)box.appendChild(invite(c.invite));}else box.appendChild(connectBtn(c.id));'
    'if(c.phone&&st.admin)box.appendChild(controls(c));'
    'pb.appendChild(el("div","mr-row",null,[box]));});'
    'if(!shown)pb.appendChild(el("div","mr-row",t(st.clients.length?"nothing":"none")));}'
    # CABINET-FIX-001: «👥 Люди» (вход от лица), журнал входов от лица, разделы сверху; не владельцу формы и запросов нет
    'function fix(d){d.requests=d.requests||[];d.options=d.options||{makers:{},years:[],fuels:[],colors:[],auctions:[]};'
    'return d;}'
    'function openAs(phone){fetch("/api/auction/as",{method:"POST",credentials:"same-origin",headers:{"Content-Type":'
    '"application/json"},body:JSON.stringify({phone:phone})}).then(function(r){if(r.ok){location.hash="";location.reload();}})'
    '.catch(function(){});}'
    'function prow(name,sub){var b=el("button","mr-open",t("open"));b.type="button";return el("div","mr-pr",null,'
    '[el("div",null,null,[el("b",null,name),el("small",null,sub)]),b]);}'
    'function ppl(a){var box=$("mr-ppl");box.textContent="";box.appendChild(el("div","mr-ph",t("p_staff")));'
    'a.staff.forEach(function(p){var r=prow(p.name,p.role);r.lastChild.addEventListener("click",function(){openAs(p.phone);});'
    'box.appendChild(r);});box.appendChild(el("div","mr-ph",t("p_clients")));if(!a.people.length)box.appendChild('
    'el("div","mr-pr",t("none")));a.people.forEach(function(p){var open=el("button","mr-open",t("open"));open.type="button";'
    'open.addEventListener("click",function(){openAs(p.phone);});var ed=el("button","mr-ed2","✏");ed.type="button";'
    'ed.title=t("edit_car");ed.addEventListener("click",function(){editClient(p);});var sub=p.blocked?t("blocked"):p.group?'
    't("p_group"):t("p_nogroup");box.appendChild(el("div","mr-pr",null,[el("div",null,null,[el("b",null,p.name),'
    'el("small",null,sub)]),el("div","mr-pr-act",null,[ed,open])]));});'
    'var j=$("mr-asj");j.textContent="";if(!a.act_as.length)j.appendChild(el("div",null,t("none")));'
    'a.act_as.forEach(function(x){j.appendChild(el("div",null,x.by+" → "+x.to,[el("small",null,x.at)]));});}'
    # CABINET-AS-001: «✏ Авто та блоки» клиента — правка будущего авто и видимых блоков прямо в «Люди», без входа в кабинет
    'function clientForm(){if($("mrf"))return $("mrf");var panel=document.querySelector(\'#mr [data-panel="people"]\');'
    'if(!panel)return null;var card=el("div","cab-card cab-in");card.id="mrf";card.hidden=true;'
    'var form=el("form","mr-grid mr-fed");form.addEventListener("submit",saveClient);'
    'var h=el("b","mr-fed-h","");h.id="mrf-h";form.appendChild(h);'
    'EFIELDS.forEach(function(k){var i=el("input");i.id="mrf-"+k;'
    'i.type=/date/.test(k)?"date":/year|km|price/.test(k)?"number":k==="photo"?"url":"text";'
    'form.appendChild(el("label",null,t("f_"+k),[i]));});'
    'var fs=el("fieldset","mr-fblocks",null,[el("legend",null,t("blocks"))]);EBLOCKS.forEach(function(k){var c=el("input");'
    'c.type="checkbox";c.id="mrf-b-"+k;c.checked=true;fs.appendChild(el("label",null,null,[c,el("span",null,t("b_"+k))]));});'
    'fs.appendChild(el("small","mr-hint",t("blocks_note")));form.appendChild(fs);'
    'var b=el("button",null,t("fed_save"));b.type="submit";form.appendChild(b);'
    'var close=el("button","mr-del",t("fed_close"));close.type="button";close.addEventListener("click",function(){card.hidden=true;});'
    'form.appendChild(close);var st2=el("p","mr-st");st2.id="mrf-st";form.appendChild(st2);card.appendChild(form);'
    'panel.insertBefore(card,panel.firstChild);return card;}'
    'function fillClient(p){if(!clientForm())return;var f=p.future||{};$("mrf-h").textContent="✏ "+t("edit_car")+" · "+p.name;'
    'EFIELDS.forEach(function(k){var i=$("mrf-"+k);if(i)i.value=f[k]==null?"":f[k];});'
    'EBLOCKS.forEach(function(k){var c=$("mrf-b-"+k);if(c)c.checked=(f.hidden||[]).indexOf(k)<0;});status("mrf-st","");}'
    'function editClient(p){fed=p;fillClient(p);var card=$("mrf");if(!card)return;card.hidden=false;'
    'if(card.scrollIntoView)card.scrollIntoView({behavior:"smooth"});}'
    'function saveClient(e){e.preventDefault();if(!fed)return;'
    'var f={hidden:EBLOCKS.filter(function(k){return!$("mrf-b-"+k).checked;})};'
    'EFIELDS.forEach(function(k){f[k]=$("mrf-"+k).value;});status("mrf-st",t("fed_saving"));'
    'post("future",{phone:fed.phone,future:f}).then(function(d){st=fix(d);lists();render();status("mrf-st",t("fed_saved"),"ok");})'
    '.catch(function(e){status("mrf-st",err(e),"bad");});}'
    'var tab="";function tabs(){var nav=$("mr-nav"),ok={people:!!st.admin,"new":!!st.admin,auto:!!st.autosearch,clients:true};'
    'if(!ok[tab])tab=st.admin?"people":"clients";Array.prototype.forEach.call(nav.querySelectorAll("button"),function(b){'
    'var k=b.getAttribute("data-tab");b.hidden=!ok[k];b.classList.toggle("on",k===tab);});'
    'Array.prototype.forEach.call(document.querySelectorAll("#mr [data-panel]"),function(p){'
    'p.hidden=p.getAttribute("data-panel")!==tab;});}'
    # CABINET-FIX-001 этап 2: страны сверху, отметки оценки по выбранным странам, группы автопокупки
    'function country(c){if(c==="all")cs=cs.length===3?[]:AUCS.slice();else{var i=cs.indexOf(c);if(i<0)cs.push(c);'
    'else cs.splice(i,1);}cs=AUCS.filter(function(a){return cs.indexOf(a)>=0;});draw();}'
    'function grade(k){var p=k.split(":");if(p[0]==="usa"&&p[1]==="runs"){gs.usa.runs=!gs.usa.runs;draw();return;}'
    'var list=p[0]==="japan"?gs.japan:gs[p[0]][p[1]],i=list.indexOf(p[2]);if(i<0)list.push(p[2]);else list.splice(i,1);draw();}'
    'function chosen(){var g={};if(cs.indexOf("korea")>=0&&(gs.korea.first.length||gs.korea.second.length))'
    'g.korea={first:gs.korea.first.slice(),second:gs.korea.second.slice()};if(cs.indexOf("japan")>=0&&gs.japan.length)'
    'g.japan=gs.japan.slice();if(cs.indexOf("usa")>=0&&(gs.usa.runs||gs.usa.damage.length))'
    'g.usa={runs:gs.usa.runs,damage:gs.usa.damage.slice()};return g;}'
    'function tog(k,on,big,small){var b=el("button","mr-g"+(on?" on":""),null,[el("b",null,big),small?el("small",null,small)'
    ':null]);b.type="button";b.setAttribute("data-g",k);return b;}'
    'function row(key,list,on){var r=el("div","mr-grow");list.forEach(function(x){r.appendChild(tog(key+x[0],'
    'on.indexOf(x[0])>=0,x[1]&&key.indexOf("usa")===0?x[1][L()]:x[0],key.indexOf("usa")===0?null:x[1][L()]));});return r;}'
    'function draw(){if(!gs)return;Array.prototype.forEach.call(document.querySelectorAll("#mr .mr-cty[data-c]"),function(b){'
    'var c=b.getAttribute("data-c");b.classList.toggle("on",c==="all"?cs.length===3:cs.indexOf(c)>=0);});'
    'var box=$("mr-grades");box.textContent="";if(cs.indexOf("korea")>=0){box.appendChild(el("div","mr-gt","🇰🇷 "+t("g_korea")));'
    '["first","second"].forEach(function(r){box.appendChild(el("div","mr-lbl",t("g_"+r)));'
    'box.appendChild(row("korea:"+r+":",GR.korea[r],gs.korea[r]));});box.appendChild(el("p","mr-hint",t("g_korea_note")));}'
    'if(cs.indexOf("japan")>=0){box.appendChild(el("div","mr-gt","🇯🇵 "+t("g_japan")));'
    'box.appendChild(row("japan::",GR.japan,gs.japan));}'
    'if(cs.indexOf("usa")>=0){box.appendChild(el("div","mr-gt","🇺🇸 "+t("g_usa")));var r=el("div","mr-grow");'
    'r.appendChild(tog("usa:runs:1",gs.usa.runs,t("g_runs")));box.appendChild(r);box.appendChild(el("div","mr-lbl",t("g_damage")));'
    'box.appendChild(row("usa:damage:",GR.usa,gs.usa.damage));}}'
    'function target(id,title,quiet){addTo=id;Array.prototype.forEach.call(document.querySelectorAll("#mr .mr-new-only"),'
    'function(x){x.hidden=!!id;});$("mr-addto").hidden=!id;$("mr-addto").textContent=id?t("adding",{n:title}):"";'
    '$("mr-save-t").textContent=t(id?"add_car":"create_g");$("mr-form-h").textContent="➕ "+t(id?"add_car":"new_buy");'
    'if(id&&!quiet&&$("mr-form").scrollIntoView)$("mr-form").scrollIntoView({behavior:"smooth"});}'
    'function resetForm(){gs={korea:{first:[],second:[]},japan:[],usa:{runs:false,damage:[]}};cs=AUCS.slice();target(0);'
    'draw();}'
    'function groups(){var box=$("mr-list"),gl=st.groups||[],by={};box.textContent="";'
    'if(!gl.length)box.appendChild(el("div","mr-row",t("none")));'
    'st.requests.forEach(function(r){(by[r.contact]=by[r.contact]||[]).push(r);});gl.forEach(function(g){'
    'var kids=[el("b",null,g.title)];kids.push(g.group?el("div","mr-ok","✅ "+t("group")+": «"+g.group+"»"):connectBtn(g.id));'
    'if(g.invite)kids.push(invite(g.invite));if(g.members.length)kids.push(el("small",null,g.members.join(", ")));'
    '(by[g.id]||[]).forEach(function(r){var del=el("button","mr-del","🗑");del.type="button";del.addEventListener("click",'
    'function(){call("delete",{id:r.id}).catch(function(){});});kids.push(el("div","mr-row",null,[el("div",null,'
    'desc(r.criteria),[el("small",null,where(r.criteria)+" · "+t("sent",{n:r.sent}))]),del]));});'
    'var add=el("button","mr-open","➕ "+t("add_car"));add.type="button";add.addEventListener("click",function(){'
    'target(g.id,g.title);});kids.push(add);box.appendChild(el("div","mr-grp",null,kids));});}'
    # CABINET-FIX-001 этап 3: «➕ Новий клієнт» — приглашение по ссылке
    'var kind="retail";function kinds(){Array.prototype.forEach.call(document.querySelectorAll("#mr-inv [data-k]"),function(b){'
    'b.classList.toggle("on",b.getAttribute("data-k")===kind);});}'
    'function waiting(){var box=$("mr-i-wait"),list=(st.admin&&st.admin.invites)||[];box.textContent="";'
    'if(!list.length)box.appendChild(el("div","mr-row",t("none")));list.forEach(function(x){box.appendChild(el("div","mr-row",'
    'null,[el("div",null,x.name+" "+x.surname+" · "+x.phone,[el("small",null,t("kind_"+x.kind)+" · "'
    '+t("i_until",{n:day(x.until)}))])]));});}'
    'function inviteForm(){$("mr-inv").addEventListener("click",function(e){var b=e.target.closest("button[data-k]");'
    'if(!b)return;kind=b.getAttribute("data-k");kinds();});$("mr-inv").addEventListener("submit",function(e){'
    'e.preventDefault();var m=$("mr-i-msg");m.textContent="";$("mr-i-link").textContent="";if(!kind){m.textContent=t("i_kind");'
    'return;}call("invite",{surname:$("mr-i-surname").value,name:$("mr-i-name").value,phone:$("mr-i-phone").value,'
    'nick:$("mr-i-nick").value,kind:kind,search_limit:$("mr-i-limit").value}).then(function(d){'
    '$("mr-i-link").appendChild(invite(d.invite.url));m.textContent=t("i_ready",{n:d.invite.days});'
    '["mr-i-surname","mr-i-name","mr-i-phone","mr-i-nick"].forEach(function(i){$(i).value="";});'
    '$("mr-i-limit").value="1";kind="retail";kinds();}).catch(function(e){var k=e&&e.error;m.textContent=t(T[k]?k:"error");});});}'
    # владелец 30.11 (макет 83, вариант 1): опт/роздріб и «− N +» автопідборів прямо в списке; рабочий Telegram
    'function edit(c,body){body.phone=c.phone;call("client_edit",body).catch(function(){});}'
    'function controls(c){var seg=el("div","mr-ctys");["retail","wholesale"].forEach(function(k){var b=el("button",'
    '"mr-cty"+(c.kind===k?" on":""),(k==="wholesale"?"🤝 ":"🙋 ")+t("kind_"+k));b.type="button";b.addEventListener("click",'
    'function(){edit(c,{kind:k});});seg.appendChild(b);});var minus=el("button","mr-g","−"),plus=el("button","mr-g","+");'
    'minus.type=plus.type="button";minus.disabled=c.limit<=1;plus.disabled=c.limit>=10;minus.addEventListener("click",'
    'function(){edit(c,{search_limit:c.limit-1});});plus.addEventListener("click",function(){edit(c,{search_limit:c.limit+1});});'
    'return el("div","mr-ctl",null,[seg,el("div","mr-ctys",null,[minus,el("b","mr-lim",String(c.limit)),plus]),'
    'el("small",null,t("limit_n"))]);}'
    'function wtg(){var w=st.work_tg;$("mr-wtg").hidden=!st.autosearch||!w||!!w.connected;}'
    'function wtgCall(a,b,ok){["mr-w-send","mr-w-go"].forEach(function(i){$(i).disabled=true;});'
    'status("mr-w-st",t("w_wait"));post(a,b).then(function(d){st=fix(d);lists();render();status("mr-w-st",ok?t(ok):"","ok");})'
    '.catch(function(e){status("mr-w-st",err(e),"bad");}).then(function(){["mr-w-send","mr-w-go"].forEach('
    'function(i){$(i).disabled=false;});});}'
    # AUTOSEARCH-008: the managers' card, «👥 Команда» and the login journal only when the API sends «admin»
    'function boss(){var a=st.admin,on=!!a;$("mr-boss").hidden=!on;$("mr-team").hidden=!on;'
    'document.querySelector("#mr .mr-sub").hidden=on;if(!on)return;'
    '$("mr-boss-name").textContent=st.manager;$("mr-boss-role").textContent=st.role;ppl(a);'
    'var today=new Date(),d=("0"+today.getDate()).slice(-2)+"."+("0"+(today.getMonth()+1)).slice(-2),rows=$("mr-team-rows");'
    'rows.textContent="";a.team.forEach(function(m){var tr=document.createElement("tr");'
    '[[m.name+(m.blocked?" · "+t("blocked"):""),""],[n(m.clients),"n"],[n(m.requests),"n"],[n(m.groups),"n"],'
    '[m.login===d?t("today"):m.login,""]].forEach(function(c){tr.appendChild(el("td",c[1],c[0]));});rows.appendChild(tr);});'
    'var box=$("mr-issued");box.textContent="";if(!a.issued.length)box.appendChild(el("div",null,t("none")));'
    'a.issued.forEach(function(x){box.appendChild(el("div",null,(x.by||"—")+" → "+x.to,'
    '[el("small",null,x.at+" · "+t(x.kind==="password"?"k_password":"k_new"))]));});}'
    'function render(){if(!st)return;document.documentElement.classList.add("mr-staff");$("mr").hidden=false;$("mr-me").textContent=st.manager;$("mr-ai-go").disabled=!st.ai;boss();tabs();'
    'if(!st.ai&&!$("mr-ai-st").textContent)status("mr-ai-st",t("ai_key"));'
    '$("mr-count").textContent=st.clients.length;people();'
    'wtg();groups();if((st.groups||[]).length&&!addTo)target(st.groups[0].id,st.groups[0].title,true);draw();waiting();}'
    'function msg(k){$("mr-msg").textContent=k?t(k):"";}'
    'function call(a,b){return fetch(API+"/"+a,{method:"POST",credentials:"same-origin",'
    'headers:{"Content-Type":"application/json"},body:JSON.stringify(b||{})}).then(function(r){'
    'return r.json().then(function(d){if(!r.ok)throw d;st=fix(d);lists();render();return d;});})'
    '.catch(function(e){var k=e&&e.error;msg(T[k]?k:"error");throw e;});}'
    'function load(){return fetch(API,{credentials:"same-origin",cache:"no-store"}).then(function(r){'
    'return r.ok?r.json():null;}).then(function(d){if(d){st=fix(d);lists();render();}}).catch(function(){});}'
    # the shared cabinet refreshes itself while the page is visible; the form fields keep what is being typed
    'function init(){if(!$("mr"))return;load().then(function(){if(!st)return;setInterval(function(){'
    'if(document.visibilityState==="visible")load();},' + str(REFRESH * 1000) + ');document.addEventListener('
    '"visibilitychange",function(){if(document.visibilityState==="visible")load();});});'
    '$("mr-maker").addEventListener("change",models);'
    '["mr-f-who","mr-f-group","mr-f-auction","mr-f-maker","mr-f-state"].forEach(function(i){'
    '$(i).addEventListener("change",function(){if(st)people();});});'
    '$("mr-q").addEventListener("input",function(){if(st)people();});'
    '$("mr-nav").addEventListener("click",function(e){var b=e.target.closest("button");if(!b||!st)return;'
    'tab=b.getAttribute("data-tab");tabs();});'
    '$("mr-ai-go").addEventListener("click",askAI);'
    '$("mr-form").addEventListener("click",function(e){var b=e.target.closest("button[data-c],button[data-g]");if(!b)return;'
    'if(b.hasAttribute("data-c"))country(b.getAttribute("data-c"));else grade(b.getAttribute("data-g"));});'
    'resetForm();inviteForm();'
    '$("mr-w-send").addEventListener("click",function(){wtgCall("tgcode",{phone:$("mr-w-phone").value},"w_sent");});'
    '$("mr-w-go").addEventListener("click",function(){wtgCall("tglogin",{code:$("mr-w-code").value,'
    'password:$("mr-w-pass").value});$("mr-w-pass").value="";});'
    '$("mr-ai-photo").addEventListener("change",function(e){readPhoto(e.target.files[0]);});'
    '$("mr-form").addEventListener("submit",function(e){e.preventDefault();msg("");$("mr-link").textContent="";'
    'var v={auctions:cs.slice(),maker:$("mr-maker").value,title:$("mr-title").value,year_from:$("mr-year-from").value,'
    'year_to:$("mr-year-to").value,km_max:$("mr-km").value,usd_max:$("mr-usd").value,fuel:$("mr-fuel").value,'
    'color:"",color_mode:pal.get().color_mode,colors:pal.get().colors,wish:$("mr-wish").value.trim(),grades:chosen()};'
    'if(!v.auctions.length){msg("auctions");return;}if(!v.maker&&!v.title){msg("maker");return;}'
    'if(addTo)v.contact_id=addTo;else{v.group=$("mr-gtitle").value.trim();if(!v.group){msg("name");return;}'
    'v.nicks=[1,2,3,4,5,6].map(function(i){return $("mr-n"+i).value.trim();}).filter(Boolean);}'
    'call(addTo?"add":"buy",v).then(function(d){'
    'if(d.made){$("mr-msg").textContent=t("made_g",{n:d.made.title});if(d.made.missing.length)$("mr-link").appendChild('
    'el("p","mr-hint",t("made_missing",{n:d.made.missing.join(", ")})));$("mr-link").appendChild(invite(d.made.invite));}'
    'else if(d.link){msg(d.made_error?"made_failed_g":"created_g");var b=el("a","mr-tg",t("connect"));b.href=d.link.url;'
    '$("mr-link").appendChild(b);}else msg("saved");$("mr-wish").value="";photo=null;status("mr-ai-st","");'
    'if(!addTo){$("mr-gtitle").value="";[1,2,3,4,5,6].forEach(function(i){$("mr-n"+i).value="";});}})'
    '.catch(function(e){if(e&&e.nicks)status("mr-nick-st",t("nick_missing_g",{n:e.nicks.join(", ")}),"bad");});});'
    'if(window.MutationObserver)new MutationObserver(function(){if(st){lists();render();}})'
    '.observe(document.documentElement,{attributes:true,attributeFilter:["lang"]});}'
    'if(document.readyState==="loading")document.addEventListener("DOMContentLoaded",init);else init();'
    '})();</script>')


def _once(page, mark, code):
    if page.count(mark) != 1:
        raise ValueError(code)


def cabinet(page):
    """«Мій кабінет» (without any earlier manager section) with the site manager's section after «Мої ставки»."""
    for mark in (BIDS, HEAD_END, BODY_END):
        _once(page, mark, 'CABINET_PAGE_UNEXPECTED')
    if 'id="ua-manager-v' in page:
        raise ValueError('CABINET_ALREADY_HAS_MANAGER')
    return (page.replace(BIDS, BIDS + SECTION).replace(HEAD_END, STYLE + HEAD_END)
            .replace(BODY_END, SCRIPT + BODY_END))
