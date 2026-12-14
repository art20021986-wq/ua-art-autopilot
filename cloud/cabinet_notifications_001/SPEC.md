# CABINET-NOTIFICATIONS-001 — тех-план (владелец одобрил макет 14.12 «Да, пусть будет»)

Графа «Сповіщення» в личном кабинете клиента: те же авто-уведомления, что бот шлёт в
Telegram-группу, показываются и в кабинете. Переиспользуем существующий конвейер — новой
логики подбора нет.

## Два независимых куска (разное владение файлами — см. file_owners.md п.10)

### A. Запись уведомления (сторона доставки) — файлы `ua_lot_alerts*.py`
Там, где уже есть запись об отправленном лоте, добавить запись в ленту кабинета.
- `ua_lot_alerts.py`: новая таблица `notifications` в той же `alerts.db`
  (contact_id, lot_key, title, year, country, house, day, mileage_km, fuel, transmission,
  start_usd, photo, url, created_at). + функции:
  - `record_notification(contact_id, lot, db=None)` — upsert по (contact_id, lot_key), не дублировать;
  - `notifications(contact_id, limit=30, db=None)` — список, новые сверху;
  - `notifications_seen(contact_id, ts, db=None)` / чтение `seen_at` — для счётчика «нові».
- `ua_lot_alerts_bot.py` → `deliver()`: в цикле по `new[:SHOWN]`, рядом с
  `alerts.record_posted(request['id'], [lot['key']])`, вызвать
  `alerts.record_notification(client['id'], lot)`. Один и тот же момент — тот же лот,
  что ушёл в Telegram. Для группы автопокупки владельца (purchase) — не писать (её нет в кабинете).

### B. Показ в кабинете — файл `video/kabinet.html` (сессия «Личный кабинет»)
Читает ленту через ДВА клиентских эндпоинта из части A (чтобы НЕ трогать `ua_auction_web.py`):
- `POST /api/auction/alerts/my_notifications` → `{notifications:[...], seen_at:"ISO|''"}`
  (клиент опознаётся по вошедшему логину, как `my_add`). Поля карточки см. контракт ниже.
- `POST /api/auction/alerts/my_seen` → `{notifications:[...], seen_at:"<now>"}` — вызвать, когда
  клиент открыл графу; счётчик «нові» = элементы с `created_at > seen_at`.
- `video/kabinet.html`: слой `ua-cab-notify-v1` поверх клиентского блока — сворачиваемая секция
  `.csx-new` «🔔 Сповіщення» со счётчиком «N нові» (`.badge`), внутри — карточки авто,
  строятся переиспользованием стиля `.cs-lot` (фото/модель·рік/пробіг/старт $) + строка
  «страна·аукціон·торги» и кнопка «🔎 Детальніше на сайті» (`url`). Размещение — над
  «Ваші запити на пошук». Язык uk (+RU/KA через `L()`), как весь кабинет.

### Контракт ленты (поля карточки — те же, что в Telegram, ua_lot_alerts_telegram.caption)
`key, title, year(int|null), country("korea"|"japan"|"usa"), house(str), day("YYYY-MM-DD"|""),`
`mileage_km(int), fuel(code|""), transmission("AT"|"CVT"|"MT"|""), start_usd(int|0|null),`
`photo(url|""), url(str), created_at("ISO UTC")`. country→FLAGS, day→«чт 18.12», fuel→alerts.WORDS,
start_usd 0/None→«ціна уточнюється», transmission AT/CVT→«АКПП».

## Стиль (1:1 с кабинетом)
Фон `#0B1524`/`#0f1c30`/`#13233a`, границы `#2a3b55`, текст `#fff`/`#9fb0c8`, золото `#f2b544`
(`#f2c867`), цена-зелёная `#4ade80`, радиусы 16/14/11. Вид утверждён: cloud/photos/cabinet-notifications-1.png, -2.png.

## Принципы
Только задача: новая графа + показ уже существующих уведомлений. Лишних кнопок/разделов нет
(принцип 1). Без новых зависимостей (4), маленькие локальные правки (5), старого не ломаем
(join/mirror/manager/ref/cab-search слои целы). Тесты: record/notifications/seen + сборка слоя.

## Установка
Через автопилот из main, по слоту координатора, по одной записи на сайт/в CRM. A и B можно одним
пакетом (одна установка), либо A отдаёт владелец `ua_lot_alerts*`, B — сессия «Личный кабинет»
(владеет актуальным слоем kabinet.html). Владение и слот назначает координатор.
