# CABINET-NOTIFICATIONS-001 — уведомления о машинах в личном кабинете

Задача владельца (14.12): лот-алерты автоподбора должны приходить клиенту не только в
Telegram-группу, но и в личный кабинет — в графе «Уведомления» («Сповіщення»).

## Стадия
МАКЕТ у владельца на утверждении (14.12). На сайт/в CRM ничего не ставилось.
Фото-макет: `cloud/photos/cabinet-notifications-1.png` (размещение графы в кабинете) и
`-2.png` (карточка авто крупно). Прототип вёрстки: `mock1.html` / `mock2.html` /
`mock_common.css` (рендер Playwright, 390px). Прототип — не production-код.

## Что переиспользуем (принцип 4/5 — не дублировать)
- Доставка лотов уже есть: `ua_lot_alerts_bot.py` (job `ua-lot-alerts-004`) → `deliver()`
  шлёт карточку авто в Telegram-группу и вызывает `alerts.record_posted(request_id, lot_ids)`.
- Формат карточки — `ua_lot_alerts_telegram.caption()/buttons()`: фото, 🚗 модель+год,
  🇰🇷 страна·аукцион·день торгов, пробег/топливо/АКПП, 💵 старт ≈ $, ссылка на сайт.
- В кабинете уже есть стиль лот-карточек (`.cs-lot`) и сворачиваемые секции (`.csx-new`,
  `cabinet_search.py`) — графа «Сповіщення» строится из них, новый дизайн не придумываем.

## План установки (после «Да» владельца; владение — за координатором)
1. Запись уведомления в per-client ленту: там же, где `record_posted` (переиспользовать),
   + веб-эндпоинт в `ua_lot_alerts_web.py` отдаёт ленту клиенту кабинета (файлы
   `ua_lot_alerts*.py` — владелец 51 / делегировано).
2. Слой графы «Сповіщення» в `video/kabinet.html` — передать сессии «Личный кабинет»
   (session_012KEXaaRHoKmBhGti8q55kb), владеющей актуальным слоем кабинета.
3. Стиль кабинета 1:1 (навигация навы `#0B1524/#0f1c30/#13233a`, золото `#f2b544`,
   приглушённый `#9fb0c8`, зелёная цена `#4ade80`). Кнопок сверх задачи не добавлять.

## Деплой-пакет (часть A, собран — держим наготове, НЕ запускаем сами)
Харнесс по образцу CABINET-SEARCH-V2 (web-reload + bot-pause для этих же файлов), минус HTML, плюс bot-файл:
- candidate_builder.py — замена 3 файлов, hash-gate (SOURCE_SHA256 = CABINET-SEARCH-V2 для alerts/web, UA-TEXTS-001 для bot; подтверждается на preview через INPUT_HASH).
- deployment_remote.py — prepare/backup/lifecycle/restore/storage (generic) + SMOKE: доказывает в /tmp, что авто в ленте
  возвращается alerts/my_notifications теми же полями, что в Telegram, дубли игнорируются, seen гасит счётчик, no_group.
- deployment_controller.py — публичная проверка (backend-only: EXPECTED без kabinet.html, ABSENT={}) + web-reload с
  INTAKE_PATH /api/auction/alerts/my_notifications (404 до установки → 401 login после; discriminator install/rollback).
- deployment_transport/rollback/backup/bootstrap — generic; release_constants.py — имена задач.
- make_release.py — пишет request/launch; health_checks = podbor/katalog/korea; операции production/cabnotify/.
- Тесты: test_deployment.py (33) + test_notifications.py (6) — 39/39 PASS локально.

Preview-request уже сгенерирован: tasks/requests/CABNOTIFY-PREFLIGHT-20261214.json (STANDARD, read-only; file_sha256
deps зафиксированы — пакет больше не трогать). LAUNCH-маркер генерируется в момент слота (живёт 110 мин):
  python3 cloud/cabinet_notifications_001/make_release.py launch CABNOTIFY-PREFLIGHT-20261214   # preview
После preview → install-набор (gate/manifest/approval/launch): make_release.py install.
Запуск только по слоту координатора (очередь CRM → A → B); сам не запускаю.

## Токены стиля (из живого кабинета)
Фон `#0B1524`, карточки `#0f1c30`/`#13233a`, границы `#2a3b55`, текст `#fff`/`#9fb0c8`,
акцент-золото `#f2b544` (текст-золото `#f2c867`), цена-зелёная `#4ade80`. Радиусы 16/14/11px.
Язык кабинета — украинский (uk) + RU/KA.
