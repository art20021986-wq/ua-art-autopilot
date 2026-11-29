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
"""
import json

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


CHECKS = ''.join('<label class="mr-chk"><input type="checkbox" name="mr-auction" value="%s" checked>%s</label>'
                 % (key, _t(uk, ru, ka)) for key, uk, ru, ka in AUCTIONS)

SECTION = (
    # название раздела (владелец 29.11: «Автопошук для клієнтів»)
    '<section id="mr" hidden><h2>🔎 ' + _t('Автопошук для клієнтів', 'Автопоиск для клиентов', 'ავტოძიება კლიენტებისთვის')
    + '</h2>'
    '<p class="mr-sub">' + _t('Менеджер', 'Менеджер', 'მენეჯერი') + ': <b id="mr-me"></b> · '
    + _t('загальна база клієнтів', 'общая база клиентов', 'კლიენტების საერთო ბაზა') + '</p>'
    # AUTOSEARCH-008: управляющим — карточка «Управляющий» и «👥 Команда» (остальные их не видят)
    '<div id="mr-boss" class="mr-boss" hidden><span class="brand-mark mr-boss-logo" aria-hidden="true">UA</span>'
    '<div class="mr-boss-role">' + _t('Управляющий', 'Управляющий', 'მმართველი') + '</div>'
    '<div class="mr-boss-name" id="mr-boss-name"></div><div class="mr-boss-sub">UA ART COMPANY · '
    + _t('загальна база клієнтів', 'общая база клиентов', 'კლიენტების საერთო ბაზა') + '</div></div>'
    '<div id="mr-team" class="cab-card cab-in" hidden><b>👥 ' + _t('Команда', 'Команда', 'გუნდი') + '</b>'
    '<table class="mr-team-t"><thead><tr><th>' + _t('Менеджер', 'Менеджер', 'მენეჯერი') + '</th><th>'
    + _t('Клієнтів', 'Клиентов', 'კლიენტი') + '</th><th>' + _t('Запитів', 'Запросов', 'მოთხოვნა') + '</th><th>'
    + _t('Груп', 'Групп', 'ჯგუფი') + '</th><th>' + _t('Вхід', 'Вход', 'შესვლა') + '</th></tr></thead>'
    '<tbody id="mr-team-rows"></tbody></table>'
    '<div class="mr-team-h"><b>🔑 ' + _t('Хто кому видав вхід', 'Кто кому выдал вход', 'ვინ ვის მისცა შესვლა') + '</b></div>'
    '<div id="mr-issued" class="mr-issued"></div><div class="mr-only">👁 '
    + _t('Бачать тільки управляючі', 'Видят только управляющие', 'ხედავენ მხოლოდ მმართველები') + '</div></div>'
    # AUTOSEARCH-006: «📱 Робочий Telegram» (форма — пока аккаунт не подключён)
    '<div id="mr-wtg" class="cab-card cab-in" hidden><b>📱 ' + _t('Робочий Telegram', 'Рабочий Telegram', 'სამუშაო Telegram')
    + '</b> <span id="mr-wtg-off">· ' + _t('не підключено', 'не подключено', 'არ არის დაკავშირებული') + '</span>'
    '<p id="mr-wtg-on" class="mr-ok" hidden></p><p id="mr-wtg-auto" class="mr-hint" hidden>' + _t(
        '«Створити клієнта» сам створює групу — ви, Олег, Олександр, клієнт і бот.',
        '«Создать клиента» сам создаёт группу — вы, Олег, Александр, клиент и бот.',
        '«კლიენტის შექმნა» თავად ქმნის ჯგუფს — თქვენ, ოლეგი, ალექსანდრე, კლიენტი და ბოტი.') + '</p>'
    '<div id="mr-wtg-form" class="mr-grid">'
    + _field('Крок 1 · Номер робочого Telegram', 'Шаг 1 · Номер рабочего Telegram', 'ნაბიჯი 1 · სამუშაო Telegram-ის ნომერი',
             '<input id="mr-wtg-phone" type="tel" inputmode="tel" maxlength="20" placeholder="+380…" autocomplete="off">',
             'mr-wide')
    + '<button type="button" id="mr-wtg-send" class="mr-wtg-b">📨 ' + _t('Надіслати код', 'Отправить код', 'კოდის გაგზავნა')
    + '</button>'
    + _field('Крок 2 · Код з Telegram', 'Шаг 2 · Код из Telegram', 'ნაბიჯი 2 · კოდი Telegram-იდან',
             '<input id="mr-wtg-code" inputmode="numeric" maxlength="12" autocomplete="one-time-code">')
    + _field('Хмарний пароль (якщо встановлений)', 'Облачный пароль (если установлен)',
             'ღრუბლოვანი პაროლი (თუ დაყენებულია)', '<input id="mr-wtg-pass" type="password" maxlength="200" '
             'autocomplete="off">')
    + '<button type="button" id="mr-wtg-go" class="mr-wtg-b">✅ ' + _t('Підключити', 'Подключить', 'დაკავშირება')
    + '</button><p class="mr-hint mr-wide">' + _t(
        'Код прийде в Telegram робочого акаунта (чат «Telegram»). Вводьте його тут, на сайті — не пересилайте код у чати.',
        'Код придёт в Telegram рабочего аккаунта (чат «Telegram»). Вводите его здесь, на сайте — не пересылайте код в чаты.',
        'კოდი მოვა სამუშაო ანგარიშის Telegram-ში (ჩატი «Telegram»). შეიყვანეთ აქ, საიტზე — არ გადააგზავნოთ ჩატებში.')
    + '</p><p id="mr-wtg-st" class="mr-st mr-wide" role="status"></p></div></div>'
    '<div class="cab-card cab-in"><b>📊 ' + _t('Статистика', 'Статистика', 'სტატისტიკა') + '</b>'
    '<div id="mr-stats" class="mr-tiles"></div><p id="mr-warn" class="mr-warn"></p></div>'
    '<div class="cab-card cab-in"><b>➕ ' + _t('Новий клієнт і запит', 'Новый клиент и запрос', 'ახალი კლიენტი და მოთხოვნა')
    + '</b><form id="mr-form" class="mr-grid">'
    + _field('Клієнт', 'Клиент', 'კლიენტი', '<select id="mr-client"></select>', 'mr-wide')
    + _field('Ім’я клієнта', 'Имя клиента', 'კლიენტის სახელი', '<input id="mr-name" maxlength="80">', 'mr-wide mr-new-only')
    + _field('Телефон', 'Телефон', 'ტელეფონი',
             '<input id="mr-phone" type="tel" inputmode="tel" maxlength="20" placeholder="+380…" autocomplete="off">',
             'mr-new-only')
    + _field('Telegram @нік', 'Telegram @ник', 'Telegram @ნიკი',
             '<span class="mr-nickrow"><input id="mr-nick" maxlength="33" placeholder="@nick" autocomplete="off">'
             '<button type="button" id="mr-check">🔎 ' + _t('Перевірити', 'Проверить', 'შემოწმება') + '</button></span>'
             '<span id="mr-nick-st" class="mr-st"></span>', 'mr-new-only')
    + '<p class="mr-hint mr-wide mr-new-only">' + _t('Достатньо одного з двох; можна обидва.',
                                                     'Достаточно одного из двух; можно оба.',
                                                     'საკმარისია ერთი; შეიძლება ორივე.') + '</p>'
    + '<div class="mr-wide mr-ai"><b>🤖 ' + _t('ШІ-пошук', 'ИИ-поиск', 'AI-ძიება') + '</b>'
    '<textarea id="mr-wish" maxlength="500" rows="3" placeholder="'
    'Опишіть, що шукає клієнт: «сімейний кросовер до 15 000 $, світлий салон»…"></textarea>'
    '<div class="mr-b"><label class="mr-photo">📷 ' + _t('Фото', 'Фото', 'ფოტო')
    + '<input id="mr-ai-photo" type="file" accept="image/*" hidden></label>'
    '<button type="button" id="mr-ai-go">✨ ' + _t('Заповнити параметри', 'Заполнить параметры', 'პარამეტრების შევსება')
    + '</button></div><p id="mr-ai-st" class="mr-st"></p></div>'
    + '<fieldset class="mr-wide mr-auctions"><legend>' + _t('Аукціони', 'Аукционы', 'აუქციონები') + '</legend>'
    + CHECKS + '</fieldset>'
    + _field('Марка', 'Марка', 'მარკა', '<select id="mr-maker"></select>')
    + _field('Модель', 'Модель', 'მოდელი', '<select id="mr-title"></select>')
    + _field('Рік від', 'Год от', 'წელი დან', '<select id="mr-year-from"></select>')
    + _field('Рік до', 'Год до', 'წელი მდე', '<select id="mr-year-to"></select>')
    + _field('Пробіг до, км', 'Пробег до, км', 'გარბენი მდე, კმ', '<select id="mr-km"></select>')
    + _field('Ціна до, $', 'Цена до, $', 'ფასი მდე, $', '<input id="mr-usd" type="number" inputmode="numeric" min="0">')
    + _field('Паливо', 'Топливо', 'საწვავი', '<select id="mr-fuel"></select>')
    + _field('Колір', 'Цвет', 'ფერი', '<select id="mr-color"></select>')
    + '<button type="submit" id="mr-save">✅ <span id="mr-save-t"></span></button>'
    '<p id="mr-msg" class="mr-msg" role="status"></p><div id="mr-link" class="mr-wide"></div></form></div>'
    '<div class="cab-card cab-in"><b>👥 ' + _t('Клієнти', 'Клиенты', 'კლიენტები') + ' · <span id="mr-count">0</span></b>'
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
         'ჯგუფს სახელს, დააყენებს ლოგოს, მიამაგრებს მისალმებას და გამოგზავნის ავტომობილებს.') + '</p></div>'
    '<div class="cab-card cab-in"><b>' + _t('Запити клієнтів', 'Запросы клиентов', 'კლიენტების მოთხოვნები')
    + '</b><div id="mr-list"></div></div></section>')

STYLE = ('<style id="ua-manager-v5">.mr-sub{margin:0 0 10px;opacity:.85}.mr-grid{display:grid;grid-template-columns:1fr 1fr;'
         'gap:8px 10px;margin-top:8px}.mr-grid label{display:grid;gap:4px;font-size:13px}.mr-grid .mr-wide{grid-column:1/-1}'
         '.mr-grid select,.mr-grid input:not([type=checkbox]){padding:9px 10px;border-radius:10px;border:1px solid #2a3b55;'
         'background:#0B1524;color:#fff;font:inherit;min-width:0}.mr-auctions{border:1px solid #2a3b55;border-radius:10px;'
         'padding:6px 10px 8px;margin:0;display:flex;flex-wrap:wrap;gap:6px 16px}.mr-auctions legend{font-size:13px;'
         'padding:0 4px}.mr-grid .mr-chk{display:flex;align-items:center;gap:6px;font-size:15px}.mr-chk input{width:20px;'
         'height:20px;accent-color:#f2b544}#mr-save{grid-column:1/-1;justify-self:start;padding:11px 18px;border-radius:10px;'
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
         '.mr-tiles{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:10px}.mr-tile{background:#0B1524;'
         'border:1px solid #2a3b55;border-radius:12px;padding:10px}.mr-tile b{display:block;font-size:21px;color:#f2c867}'
         '.mr-tile small{opacity:.75;font-size:12.5px}.mr-warn{margin:10px 0 0;font-size:13.5px;color:#fcd34d}'
         '.mr-warn:empty{display:none}.mr-chips{display:flex;flex-wrap:wrap;gap:6px;margin-top:6px}.mr-chips span{'
         'background:#0B1524;border:1px solid #2a3b55;border-radius:99px;padding:3px 9px;font-size:12.5px}'
         '.mr-filter{margin:10px 0 4px}.mr-nickrow{display:flex;gap:6px;min-width:0}.mr-nickrow input{flex:1 1 0;width:0;min-width:0}'
         '#mr-check,#mr-ai-go,.mr-photo{padding:9px 12px;border-radius:10px;border:1px solid #2a3b55;background:#1c2f4a;'
         'color:#fff;font:inherit;cursor:pointer;white-space:nowrap}.mr-st{display:block;font-size:13px;min-height:1em;margin:0;overflow-wrap:anywhere}'
         '.mr-st.mr-st-ok{color:#86efac;background:none}.mr-st.mr-st-bad{color:#fca5a5;background:none}.mr-ai{background:#0B1524;border:1px solid #c9a24a;'
         'border-radius:12px;padding:10px;display:grid;gap:8px}.mr-ai textarea{padding:9px 10px;border-radius:10px;'
         'border:1px solid #2a3b55;background:#101c2e;color:#fff;font:inherit;resize:vertical}'
         '.mr-b{display:flex;flex-wrap:wrap;gap:8px}#mr-save:disabled{opacity:.45;cursor:default}'
         '.mr-grid>*{min-width:0}.mr-wtg-b{justify-self:start;align-self:end;padding:10px 14px;border-radius:10px;border:0;background:#2aa3e0;color:#fff;font:inherit;font-weight:700;cursor:pointer}.mr-wtg-b:disabled{opacity:.5}#mr-wtg[hidden],#mr-wtg [hidden]{display:none!important}#mr [hidden]{display:none!important}.mr-boss{position:relative;margin:0 0 14px;padding:18px 96px 16px 16px;border-radius:18px;background:linear-gradient(135deg,#0B1524 0%,#14233a 60%,#1a2a44 100%);border:1px solid #c9a24a;box-shadow:0 0 0 1px rgba(242,181,68,.15) inset,0 10px 30px rgba(0,0,0,.35);overflow:hidden}.mr-boss:before{content:"";position:absolute;inset:0 0 auto 0;height:3px;background:linear-gradient(90deg,transparent,#f2b544,#ffe08a,#f2b544,transparent)}.mr-boss-logo{position:absolute;right:18px;top:50%;transform:translateY(-50%) scale(1.35);filter:drop-shadow(0 2px 8px rgba(242,181,68,.35))}.mr-boss-role{font-size:12px;letter-spacing:.22em;text-transform:uppercase;color:#f2c867;font-weight:800}.mr-boss-name{font-size:26px;font-weight:800;color:#fff;margin-top:4px;overflow-wrap:anywhere}.mr-boss-sub{font-size:13px;opacity:.75;margin-top:4px}.mr-team-t{width:100%;border-collapse:collapse;font-size:13.5px;margin-top:10px}.mr-team-t th{color:#f2c867;font-weight:700;text-align:left;padding:6px 4px;border-bottom:1px solid #c9a24a;font-size:12px}.mr-team-t td{padding:8px 4px;border-bottom:1px solid #2a3b55}.mr-team-t td.n{text-align:right;font-variant-numeric:tabular-nums}.mr-team-h{margin-top:14px}.mr-issued{font-size:13.5px;line-height:1.5}.mr-issued div{padding:7px 0;border-bottom:1px solid #2a3b55}.mr-issued small{opacity:.65;display:block}.mr-only{font-size:12px;color:#f2c867;opacity:.85;margin-top:8px}.mr-ai textarea{width:100%;box-sizing:border-box}.mr-grid [hidden]{display:none!important}@media(max-width:520px){.mr-grid{grid-template-columns:1fr}.mr-grid.mr-filter{grid-template-columns:1fr 1fr}}</style>')

# [uk, ru, ka] for the texts the script writes
TEXT = {
    'any': ['Будь-який', 'Любой', 'ნებისმიერი'],
    'new_client': ['➕ Новий клієнт', '➕ Новый клиент', '➕ ახალი კლიენტი'],
    'create': ['Створити клієнта і запит', 'Создать клиента и запрос', 'კლიენტის და მოთხოვნის შექმნა'],
    'add': ['Додати запит клієнту', 'Добавить запрос клиенту', 'მოთხოვნის დამატება'],
    'none': ['Поки немає.', 'Пока нет.', 'ჯერ არ არის.'],
    'added_by': ['додав', 'добавил', 'დაამატა'],
    'reqs': ['запитів', 'запросов', 'მოთხოვნა'],
    'sent': ['надіслано в групу {n}', 'отправлено в группу {n}', 'ჯგუფში გაგზავნილია {n}'],
    'liked': ['👍 клієнту цікаво', '👍 клиенту интересно', '👍 კლიენტს აინტერესებს'],
    'group': ['Telegram-група', 'Telegram-группа', 'Telegram ჯგუფი'],
    'connect': ['📲 Підключити Telegram-групу', '📲 Подключить Telegram-группу', '📲 Telegram ჯგუფის დაკავშირება'],
    'invite': ['Запрошення в групу (для Олега і клієнта):', 'Приглашение в группу (для Олега и клиента):',
               'ჯგუფში მოწვევა (ოლეგისთვის და კლიენტისთვის):'],
    'copy': ['📋 Копіювати', '📋 Копировать', '📋 კოპირება'],
    'copied': ['✅ Скопійовано', '✅ Скопировано', '✅ დაკოპირდა'],
    'from': ['від', 'от', 'დან'], 'to': ['до', 'до', 'მდე'],
    'maker': ['Оберіть марку або модель.', 'Выберите марку или модель.', 'აირჩიეთ მარკა ან მოდელი.'],
    'auctions': ['Оберіть хоча б один аукціон.', 'Выберите хотя бы один аукцион.', 'აირჩიეთ ერთი აუქციონი მაინც.'],
    'name': ['Напишіть ім’я клієнта.', 'Напишите имя клиента.', 'დაწერეთ კლიენტის სახელი.'],
    'client_exists': ['Такий клієнт уже є — оберіть його у списку «Клієнт».',
                      'Такой клиент уже есть — выберите его в списке «Клиент».',
                      'ასეთი კლიენტი უკვე არის — აირჩიეთ სიაში «კლიენტი».'],
    'limit': ['У клієнта вже 10 запитів.', 'У клиента уже 10 запросов.', 'კლიენტს უკვე 10 მოთხოვნა აქვს.'],
    'created': ['✅ Клієнт і запит створені. Тепер підключіть групу клієнта:',
                '✅ Клиент и запрос созданы. Теперь подключите группу клиента:',
                '✅ კლიენტი და მოთხოვნა შეიქმნა. ახლა დააკავშირეთ კლიენტის ჯგუფი:'],
    'saved': ['✅ Запит додано. Бот надішле привітання і авто в групу клієнта.',
              '✅ Запрос добавлен. Бот пришлёт приветствие и авто в группу клиента.',
              '✅ მოთხოვნა დაემატა. ბოტი გაგზავნის მისალმებას და ავტომობილებს კლიენტის ჯგუფში.'],
    'error': ['Не вдалося. Спробуйте ще раз.', 'Не удалось. Попробуйте ещё раз.', 'ვერ მოხერხდა. სცადეთ ისევ.'],
    'contact': ['Вкажіть телефон або @нік клієнта.', 'Укажите телефон или @ник клиента.', 'მიუთითეთ ტელეფონი ან @ნიკი.'],
    'phone': ['Телефон не схожий на номер. Приклад: +380991112233', 'Телефон не похож на номер. Пример: +380991112233',
              'ტელეფონი არასწორია. მაგალითი: +380991112233'],
    'nick': ['Нік Telegram: латиниця, цифри і _, від 5 знаків (@nick).', 'Ник Telegram: латиница, цифры и _, от 5 знаков (@nick).',
             'Telegram ნიკი: ლათინური, ციფრები და _, 5 სიმბოლოდან (@nick).'],
    's_clients': ['клієнтів · {n} з групою', 'клиентов · {n} с группой', 'კლიენტი · {n} ჯგუფით'],
    's_requests': ['активних запитів', 'активных запросов', 'აქტიური მოთხოვნა'],
    's_sent': ['авто надіслано · {n} за 7 днів', 'авто отправлено · {n} за 7 дней', 'ავტო გაგზავნილია · {n} 7 დღეში'],
    's_likes': ['👍 цікаво · {n} за 7 днів', '👍 интересно · {n} за 7 дней', '👍 საინტერესოა · {n} 7 დღეში'],
    's_questions': ['❓ питань · {n} без відповіді', '❓ вопросов · {n} без ответа', '❓ კითხვა · {n} უპასუხოდ'],
    's_top': ['найчастіше шукають · {n} клієнти', 'чаще всего ищут · {n} клиента', 'ყველაზე ხშირად ეძებენ · {n} კლიენტი'],
    'w_group': ['{n} клієнти без Telegram-групи', '{n} клиента без Telegram-группы', '{n} კლიენტი ჯგუფის გარეშე'],
    'w_idle': ['{n} запити без жодного авто 14 днів — розширте параметри',
               '{n} запроса без единого авто 14 дней — расширьте параметры',
               '{n} მოთხოვნა 14 დღე ავტოს გარეშე — გააფართოვეთ პარამეტრები'],
    'c_sent': ['🚗 надіслано {n}', '🚗 отправлено {n}', '🚗 გაგზავნილია {n}'],
    'c_last': ['останнє авто: {n}', 'последнее авто: {n}', 'ბოლო ავტო: {n}'],
    'c_none': ['⏳ підходящих авто ще не було', '⏳ подходящих авто ещё не было', '⏳ შესაფერისი ავტო ჯერ არ ყოფილა'],
    'r_clicked': ['⭐ відгук: перейшов до Google', '⭐ отзыв: перешёл в Google', '⭐ შეფასება: გადავიდა Google-ში'],
    'r_asks': ['⭐ нагадувань про відгук: {n}', '⭐ напоминаний об отзыве: {n}', '⭐ შეხსენება: {n}'],
    'all': ['Усі', 'Все', 'ყველა'], 'g_yes': ['є група', 'есть группа', 'ჯგუფით'],
    'g_no': ['без групи', 'без группы', 'ჯგუფის გარეშე'],
    'st_like': ['👍 є «цікаво»', '👍 есть «интересно»', '👍 აქვს «საინტერესო»'],
    'st_open': ['❓ питання без відповіді', '❓ вопрос без ответа', '❓ უპასუხო კითხვა'],
    'st_idle': ['⏳ без авто 14 днів', '⏳ без авто 14 дней', '⏳ 14 დღე ავტოს გარეშე'],
    'st_new': ['🆕 нові за 7 днів', '🆕 новые за 7 дней', '🆕 ახალი 7 დღეში'],
    'nothing': ['Нічого не знайдено.', 'Ничего не найдено.', 'ვერაფერი მოიძებნა.'],
    'checking': ['Перевіряю…', 'Проверяю…', 'მოწმდება…'],
    'nick_ok': ['✅ Є в Telegram: {n}', '✅ Есть в Telegram: {n}', '✅ არის Telegram-ში: {n}'],
    'nick_no': ['❌ Такого ніка в Telegram немає', '❌ Такого ника в Telegram нет', '❌ ასეთი ნიკი Telegram-ში არ არის'],
    'nick_first': ['Спочатку натисніть «🔎 Перевірити» біля ніка.', 'Сначала нажмите «🔎 Проверить» у ника.',
                   'ჯერ დააჭირეთ «🔎 შემოწმება» ნიკთან.'],
    'nick_missing': ['❌ Такого ніка в Telegram немає — перевірте нік.', '❌ Такого ника в Telegram нет — проверьте ник.',
                     '❌ ასეთი ნიკი Telegram-ში არ არის.'],
    'check_failed': ['Перевірка не вдалася. Спробуйте ще раз.', 'Проверка не удалась. Попробуйте ещё раз.',
                     'შემოწმება ვერ მოხერხდა.'],
    'ai_wait': ['ШІ підбирає параметри… (до хвилини)', 'ИИ подбирает параметры… (до минуты)', 'AI არჩევს… (წუთამდე)'],
    'ai_done': ['✅ Параметри заповнено — перевірте і збережіть.', '✅ Параметры заполнены — проверьте и сохраните.',
                '✅ შევსებულია — შეამოწმეთ და შეინახეთ.'],
    'ai_key': ['ШІ-пошук запрацює, щойно власник надішле ключ у CRM-бот.',
               'ИИ-поиск заработает, как только владелец пришлёт ключ в CRM-бот.',
               'AI-ძიება ჩაირთვება, როცა მფლობელი გაგზავნის გასაღებს.'],
    'ai_limit': ['Ліміт ШІ-пошуку на сьогодні вичерпано.', 'Лимит ИИ-поиска на сегодня исчерпан.', 'დღევანდელი ლიმიტი ამოიწურა.'],
    'ai_photo': ['Фото не підходить: JPG, PNG або WEBP.', 'Фото не подходит: JPG, PNG или WEBP.', 'ფოტო: JPG, PNG ან WEBP.'],
    'ai_empty': ['Напишіть побажання або додайте фото.', 'Напишите пожелание или добавьте фото.', 'დაწერეთ ან დაამატეთ ფოტო.'],
    'ai_failed': ['ШІ не відповів. Спробуйте ще раз.', 'ИИ не ответил. Попробуйте ещё раз.', 'AI-მ არ უპასუხა.'],
    'photo_on': ['📷 фото додано', '📷 фото добавлено', '📷 ფოტო დამატებულია'],
    'wtg_on': ['✅ Підключено: {n}', '✅ Подключено: {n}', '✅ დაკავშირებულია: {n}'],
    'k_new': ['новий вхід', 'новый вход', 'ახალი შესვლა'], 'k_password': ['зміна пароля', 'смена пароля', 'პაროლის შეცვლა'],
    'today': ['сьогодні', 'сегодня', 'დღეს'], 'blocked': ['⛔ заблоковано', '⛔ заблокирован', '⛔ დაბლოკილია'],
    'wtg_wait': ['Зачекайте…', 'Подождите…', 'მოიცადეთ…'],
    'wtg_sent': ['✅ Код надіслано в Telegram робочого акаунта — введіть його в «Крок 2».',
                 '✅ Код отправлен в Telegram рабочего аккаунта — введите его в «Шаг 2».',
                 '✅ კოდი გაიგზავნა სამუშაო ანგარიშის Telegram-ში — შეიყვანეთ «ნაბიჯი 2»-ში.'],
    'tg_phone': ['Номер не підходить. Приклад: +380991112233', 'Номер не подходит. Пример: +380991112233',
                 'ნომერი არასწორია. მაგალითი: +380991112233'],
    'tg_code': ['❌ Невірний код — перевірте і введіть ще раз.', '❌ Неверный код — проверьте и введите ещё раз.',
                '❌ კოდი არასწორია.'],
    'tg_expired': ['Код застарів — натисніть «📨 Надіслати код» ще раз.', 'Код устарел — нажмите «📨 Отправить код» ещё раз.',
                   'კოდი ვადაგასულია — ხელახლა დააჭირეთ «📨 კოდის გაგზავნა».'],
    'tg_password': ['Telegram просить хмарний пароль — введіть його і натисніть «✅ Підключити».',
                    'Telegram просит облачный пароль — введите его и нажмите «✅ Подключить».',
                    'Telegram ითხოვს ღრუბლოვან პაროლს — შეიყვანეთ და დააჭირეთ «✅ დაკავშირება».'],
    'tg_password_bad': ['❌ Невірний хмарний пароль.', '❌ Неверный облачный пароль.', '❌ ღრუბლოვანი პაროლი არასწორია.'],
    'tg_flood': ['Telegram просить зачекати. Спробуйте пізніше.', 'Telegram просит подождать. Попробуйте позже.',
                 'Telegram ითხოვს მოცდას. სცადეთ მოგვიანებით.'],
    'tg_failed': ['Telegram не відповів. Спробуйте ще раз.', 'Telegram не ответил. Попробуйте ещё раз.',
                  'Telegram-მა არ უპასუხა. სცადეთ ისევ.'],
    'made': ['✅ Клієнт, запит і група «{n}» створені. Бот надішле привітання і авто.',
             '✅ Клиент, запрос и группа «{n}» созданы. Бот пришлёт приветствие и авто.',
             '✅ კლიენტი, მოთხოვნა და ჯგუფი «{n}» შეიქმნა. ბოტი გაგზავნის მისალმებას და ავტომობილებს.'],
    'made_missing': ['Telegram не дав додати: {n} — надішліть запрошення:', 'Telegram не дал добавить: {n} — отправьте приглашение:',
                     'Telegram-მა ვერ დაამატა: {n} — გაუგზავნეთ მოწვევა:'],
    'made_failed': ['✅ Клієнт і запит створені. Групу автоматично створити не вдалося — підключіть її кнопкою:',
                    '✅ Клиент и запрос созданы. Группу автоматически создать не удалось — подключите её кнопкой:',
                    '✅ კლიენტი და მოთხოვნა შეიქმნა. ჯგუფი ავტომატურად ვერ შეიქმნა — დააკავშირეთ ღილაკით:'],
    'auction_korea': ['Корея', 'Корея', 'კორეა'], 'auction_japan': ['Японія', 'Япония', 'იაპონია'],
    'auction_usa': ['США', 'США', 'აშშ'],
    'fuel_gasoline': ['бензин', 'бензин', 'ბენზინი'], 'fuel_diesel': ['дизель', 'дизель', 'დიზელი'],
    'fuel_hybrid': ['гібрид', 'гибрид', 'ჰიბრიდი'], 'fuel_electric': ['електро', 'электро', 'ელექტრო'],
    'fuel_lpg': ['газ (LPG)', 'газ (LPG)', 'გაზი (LPG)'], 'fuel_hydrogen': ['водень', 'водород', 'წყალბადი'],
    'color_white': ['білий', 'белый', 'თეთრი'], 'color_black': ['чорний', 'черный', 'შავი'],
    'color_gray': ['сірий', 'серый', 'ნაცრისფერი'], 'color_silver': ['сріблястий', 'серебристый', 'ვერცხლისფერი'],
    'color_blue': ['синій', 'синий', 'ლურჯი'], 'color_red': ['червоний', 'красный', 'წითელი'],
    'color_brown': ['коричневий', 'коричневый', 'ყავისფერი'], 'color_beige': ['бежевий', 'бежевый', 'კრემისფერი'],
    'color_green': ['зелений', 'зеленый', 'მწვანე'], 'color_yellow': ['жовтий', 'желтый', 'ყვითელი'],
    'color_orange': ['помаранчевий', 'оранжевый', 'ნარინჯისფერი'], 'color_other': ['інший', 'другой', 'სხვა'],
}

SCRIPT = (
    '<script id="ua-manager-v5-js">(function(){"use strict";var T=' + json.dumps(TEXT, ensure_ascii=False)
    + ',KMS=[' + ','.join(str(k) for k in KM_STEPS) + '],AUCS=["korea","japan","usa"],st=null,checked={nick:"",ok:false},photo=null,'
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
    'function who(){var isNew=!$("mr-client").value;Array.prototype.forEach.call(document.querySelectorAll('
    '"#mr .mr-new-only"),function(x){x.hidden=!isNew;});$("mr-save-t").textContent=t(isNew?"create":"add");nickGate();}'
    # «🔎 Перевірити»: a new client with a nick is created only after the nick was found in Telegram
    'function norm(x){return String(x||"").trim().replace(/^@/,"").toLowerCase();}'
    'function nickGate(){var v=$("mr-nick").value.trim();$("mr-save").disabled=!$("mr-client").value&&!!v'
    '&&!(checked.ok&&norm(checked.nick)===norm(v));}'
    'function status(id,text,cls){var e=$(id);e.textContent=text;e.className="mr-st"+(cls?" mr-st-"+cls:"");}'
    # post(): an API call that does not replace the cabinet state (check, AI)
    'function post(a,b){return fetch(API+"/"+a,{method:"POST",credentials:"same-origin",headers:{"Content-Type":'
    '"application/json"},body:JSON.stringify(b)}).then(function(r){return r.json().then(function(d){if(!r.ok)throw d;'
    'return d;});});}'
    'function err(e){var k=e&&e.error;return t(T[k]?k:"error");}'
    'function checkNick(){var v=$("mr-nick").value.trim();if(!v)return;status("mr-nick-st",t("checking"));'
    'post("check",{nick:v}).then(function(d){checked={nick:v,ok:d.exists};'
    'status("mr-nick-st",d.exists?t("nick_ok",{n:d.name}):t("nick_no"),d.exists?"ok":"bad");nickGate();})'
    '.catch(function(e){checked={nick:"",ok:false};status("mr-nick-st",err(e),"bad");nickGate();});}'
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
    'pick($("mr-km"),km);$("mr-usd").value=g.usd_max||"";pick($("mr-fuel"),g.fuel);pick($("mr-color"),g.color);}'
    'function askAI(){var text=$("mr-wish").value.trim();if(!text&&!photo){status("mr-ai-st",t("ai_empty"),"bad");return;}'
    '$("mr-ai-go").disabled=true;status("mr-ai-st",t("ai_wait"));post("ai",{text:text,photo:photo}).then(function(d){'
    'fill(d.suggest);status("mr-ai-st",t("ai_done")+(d.suggest.note?" "+d.suggest.note:""),"ok");})'
    '.catch(function(e){status("mr-ai-st",err(e),"bad");}).then(function(){$("mr-ai-go").disabled=!st.ai;});}'
    'function contact(c){return [c.phone,c.nick].filter(Boolean).join(" · ");}'
    'function uniq(a){return a.filter(function(x,i){return x&&a.indexOf(x)===i;}).sort();}'
    'function lists(){var o=st.options,ys=o.years.map(function(y){return [String(y),String(y)];});'
    'opt($("mr-client"),st.clients.map(function(c){return [String(c.id),c.name+" · "+contact(c)];}),t("new_client"));who();'
    'opt($("mr-maker"),Object.keys(o.makers).map(function(k){return [k,k];}));models();'
    'opt($("mr-year-from"),ys);opt($("mr-year-to"),ys);opt($("mr-km"),KMS.map(function(k){return [String(k),n(k)];}));'
    'opt($("mr-fuel"),o.fuels.map(function(f){return [f,cap(t("fuel_"+f))];}));'
    'opt($("mr-color"),o.colors.map(function(c){return [c,cap(t("color_"+c))];}));'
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
    'function tile(big,small){return el("div","mr-tile",null,[el("b",null,String(big)),el("small",null,small)]);}'
    'function stats(){var s=st.stats,box=$("mr-stats"),w=[];box.textContent="";'
    'box.appendChild(tile(s.clients,t("s_clients",{n:s.with_group})));box.appendChild(tile(s.requests,t("s_requests")));'
    'box.appendChild(tile(n(s.sent),t("s_sent",{n:s.sent_week})));box.appendChild(tile(s.likes,t("s_likes",{n:s.likes_week})));'
    'box.appendChild(tile(s.questions,t("s_questions",{n:s.open})));'
    'if(s.top)box.appendChild(tile(s.top[0],t("s_top",{n:s.top[1]})));'
    'if(s.clients-s.with_group)w.push(t("w_group",{n:s.clients-s.with_group}));if(s.idle)w.push(t("w_idle",{n:s.idle}));'
    '$("mr-warn").textContent=w.length?"⚠️ "+w.join(" · "):"";}'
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
    'var chips=el("div","mr-chips",null,[el("span",null,t("c_sent",{n:c.sent}))]);'
    'if(c.likes)chips.appendChild(el("span",null,"👍 "+c.likes));'
    'if(c.questions)chips.appendChild(el("span",null,"❓ "+c.questions+(c.open?" ("+t("st_open")+": "+c.open+")":"")));'
    'chips.appendChild(el("span",null,c.last?t("c_last",{n:day(c.last)}):t("c_none")));'
    'if(c.review==="clicked")chips.appendChild(el("span",null,t("r_clicked")));'
    'else if(c.review)chips.appendChild(el("span",null,t("r_asks",{n:c.review})));'
    'var box=el("div",null,c.name+" · "+contact(c),[el("small",null,(c.added_by?t("added_by")+": "+c.added_by+" · ":"")'
    '+t("reqs")+" "+reqs.length),chips]);if(c.group){box.appendChild(el("div","mr-ok","✅ "+t("group")+": «"+c.group+"»"));'
    'if(c.invite)box.appendChild(invite(c.invite));}else box.appendChild(connectBtn(c.id));'
    'pb.appendChild(el("div","mr-row",null,[box]));});'
    'if(!shown)pb.appendChild(el("div","mr-row",t(st.clients.length?"nothing":"none")));}'
    # «📱 Робочий Telegram»: refreshing only toggles what is shown, the typed number and code stay
    'function wtg(){var w=st.work_tg||{},on=!!w.connected;$("mr-wtg").hidden=false;$("mr-wtg-off").hidden=on;'
    '$("mr-wtg-form").hidden=on;$("mr-wtg-on").hidden=!on;$("mr-wtg-auto").hidden=!on;'
    '$("mr-wtg-on").textContent=on?t("wtg_on",{n:w.name||""}):"";}'
    'function wtgCall(a,b,ok){["mr-wtg-send","mr-wtg-go"].forEach(function(i){$(i).disabled=true;});'
    'status("mr-wtg-st",t("wtg_wait"));post(a,b).then(function(d){st=d;lists();render();status("mr-wtg-st",ok?t(ok):"","ok");})'
    '.catch(function(e){status("mr-wtg-st",err(e),"bad");}).then(function(){["mr-wtg-send","mr-wtg-go"].forEach('
    'function(i){$(i).disabled=false;});});}'
    # AUTOSEARCH-008: the managers' card, «👥 Команда» and the login journal only when the API sends «admin»
    'function boss(){var a=st.admin,on=!!a;$("mr-boss").hidden=!on;$("mr-team").hidden=!on;'
    'document.querySelector("#mr .mr-sub").hidden=on;if(!on)return;'
    '$("mr-boss-name").textContent=st.manager.split(" ").reverse().join(" ");'
    'var today=new Date(),d=("0"+today.getDate()).slice(-2)+"."+("0"+(today.getMonth()+1)).slice(-2),rows=$("mr-team-rows");'
    'rows.textContent="";a.team.forEach(function(m){var tr=document.createElement("tr");'
    '[[m.name+(m.blocked?" · "+t("blocked"):""),""],[n(m.clients),"n"],[n(m.requests),"n"],[n(m.groups),"n"],'
    '[m.login===d?t("today"):m.login,""]].forEach(function(c){tr.appendChild(el("td",c[1],c[0]));});rows.appendChild(tr);});'
    'var box=$("mr-issued");box.textContent="";if(!a.issued.length)box.appendChild(el("div",null,t("none")));'
    'a.issued.forEach(function(x){box.appendChild(el("div",null,(x.by||"—")+" → "+x.to,'
    '[el("small",null,x.at+" · "+t(x.kind==="password"?"k_password":"k_new"))]));});}'
    'function render(){if(!st)return;$("mr").hidden=false;$("mr-me").textContent=st.manager;$("mr-ai-go").disabled=!st.ai;wtg();boss();'
    'if(!st.ai&&!$("mr-ai-st").textContent)status("mr-ai-st",t("ai_key"));'
    '$("mr-count").textContent=st.clients.length;stats();people();'
    'var box=$("mr-list");box.textContent="";if(!st.requests.length)box.appendChild(el("div","mr-row",t("none")));'
    'st.requests.forEach(function(r){var del=el("button","mr-del","🗑");del.type="button";'
    'del.addEventListener("click",function(){call("delete",{id:r.id}).catch(function(){});});'
    'box.appendChild(el("div","mr-row",null,[el("div",null,num(r.id)+" · "+r.client_name+" · "+desc(r.criteria),'
    '[el("small",null,where(r.criteria)+" · "+t("sent",{n:r.sent})),(r.likes||[]).length?el("div","mr-ok",'
    't("liked")+": "+r.likes.join(", ")):null]),del]));});}'
    'function msg(k){$("mr-msg").textContent=k?t(k):"";}'
    'function call(a,b){return fetch(API+"/"+a,{method:"POST",credentials:"same-origin",'
    'headers:{"Content-Type":"application/json"},body:JSON.stringify(b||{})}).then(function(r){'
    'return r.json().then(function(d){if(!r.ok)throw d;st=d;lists();render();return d;});})'
    '.catch(function(e){var k=e&&e.error;msg(T[k]?k:"error");throw e;});}'
    'function load(){return fetch(API,{credentials:"same-origin",cache:"no-store"}).then(function(r){'
    'return r.ok?r.json():null;}).then(function(d){if(d){st=d;lists();render();}}).catch(function(){});}'
    # the shared cabinet refreshes itself while the page is visible; the form fields keep what is being typed
    'function init(){if(!$("mr"))return;load().then(function(){if(!st)return;setInterval(function(){'
    'if(document.visibilityState==="visible")load();},' + str(REFRESH * 1000) + ');document.addEventListener('
    '"visibilitychange",function(){if(document.visibilityState==="visible")load();});});'
    '$("mr-maker").addEventListener("change",models);$("mr-client").addEventListener("change",who);'
    '["mr-f-who","mr-f-group","mr-f-auction","mr-f-maker","mr-f-state"].forEach(function(i){'
    '$(i).addEventListener("change",function(){if(st)people();});});'
    '$("mr-q").addEventListener("input",function(){if(st)people();});'
    '$("mr-wtg-send").addEventListener("click",function(){wtgCall("tgcode",{phone:$("mr-wtg-phone").value},"wtg_sent");});'
    '$("mr-wtg-go").addEventListener("click",function(){wtgCall("tglogin",{code:$("mr-wtg-code").value,'
    'password:$("mr-wtg-pass").value});$("mr-wtg-pass").value="";});'
    '$("mr-check").addEventListener("click",checkNick);$("mr-nick").addEventListener("input",function(){'
    'status("mr-nick-st","");nickGate();});$("mr-ai-go").addEventListener("click",askAI);'
    '$("mr-ai-photo").addEventListener("change",function(e){readPhoto(e.target.files[0]);});'
    '$("mr-form").addEventListener("submit",function(e){e.preventDefault();msg("");$("mr-link").textContent="";'
    'var client=$("mr-client").value,auctions=Array.prototype.filter.call(document.querySelectorAll('
    '"#mr input[name=mr-auction]"),function(x){return x.checked;}).map(function(x){return x.value;}),'
    'v={auctions:auctions,maker:$("mr-maker").value,title:$("mr-title").value,year_from:$("mr-year-from").value,'
    'year_to:$("mr-year-to").value,km_max:$("mr-km").value,usd_max:$("mr-usd").value,fuel:$("mr-fuel").value,'
    'color:$("mr-color").value,wish:$("mr-wish").value.trim()};if(!client){if(!$("mr-name").value.trim()){msg("name");return;}'
    'if(!$("mr-phone").value.trim()&&!$("mr-nick").value.trim()){msg("contact");return;}'
    'if($("mr-save").disabled){msg("nick_first");return;}'
    'v.name=$("mr-name").value;v.phone=$("mr-phone").value;v.nick=$("mr-nick").value;}'
    'else v.contact_id=client;if(!auctions.length){msg("auctions");return;}if(!v.maker&&!v.title){msg("maker");return;}'
    'call(client?"add":"client",v).then(function(d){if(d.made){$("mr-msg").textContent=t("made",{n:d.made.title});'
    'if(d.made.missing.length){$("mr-link").appendChild(el("p","mr-hint",t("made_missing",{n:d.made.missing.join(", ")})));'
    '$("mr-link").appendChild(invite(d.made.invite));}}'
    'else if(d.link){msg(d.made_error?"made_failed":"created");var b=el("a","mr-tg",t("connect"));'
    'b.href=d.link.url;$("mr-link").appendChild(b);}if(d.made||d.link){$("mr-name").value="";$("mr-phone").value="";'
    '$("mr-nick").value="";status("mr-nick-st","");checked={nick:"",ok:false};}'
    '$("mr-wish").value="";photo=null;status("mr-ai-st","");if(d.made||d.link)'
    'return;'
    'else msg("saved");}).catch(function(){});});'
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
