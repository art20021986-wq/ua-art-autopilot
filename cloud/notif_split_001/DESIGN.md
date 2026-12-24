# NOTIF-SPLIT (notif_split_001) — развести уведомления владельца на 2 Telegram-группы

Задача #10. Владелец (контакт 2, «Боровинський», `PHONE_SHA256=48a6f208…`):
- **логистика** (создана заявка / оплаты / этапы / приём / контейнер / выдача) → **НОВАЯ** группа «Личный кабинет логистика» (`contacts.logistics_group`);
- **автоподбор** (lot alerts, `ua_lot_alerts_bot`) → **СТАРАЯ** группа (`contacts.chat_id`), без изменений.

У всех остальных клиентов `logistics_group IS NULL` → логистика как раньше падает на `chat_id`. Обратимо.

## Два изменения (минимально)
1. **КОД (1 файл, хирургически):** `ua_logistics_web.py` функция `_chat(phone)` — единственная точка выбора группы для всего логистического потока (`_event`→`telegram`→`_chat`, kinds created/paid/paid2/accepted/stage/ready):
   ```
   -     return contact.get('chat_id') if contact else None
   +     return (contact.get('logistics_group') or contact.get('chat_id')) if contact else None
   ```
   `ua_lot_alerts.py` и `ua_lot_alerts_bot.py` НЕ редактируются. Автоподбор — отдельный модуль, не затрагивается.
2. **ДАННЫЕ (alerts.db):** идемпотентный `ALTER TABLE contacts ADD COLUMN logistics_group INTEGER` (у всех NULL; `ua_lot_alerts.contacts()` делает `SELECT *`, поэтому столбец всплывает без правки модуля), затем `UPDATE contacts SET logistics_group=<new chat_id> WHERE id=2` — только контакту 2.

## Получение chat_id новой группы — и ОДНО действие владельца
Как в group_bind: рабочий Telethon-аккаунт `ua_work_tg` перебирает свои диалоги и находит группы, где есть и владелец, и бот. Теперь таких групп ДВЕ (старая + новая) → `pick_new_group` берёт ту, чей botapi chat_id ≠ текущему `chat_id` (старой). Если не ровно одна такая — `SCOPE`, ничего не пишется.

**НО:** рабочий аккаунт видит группу, только если он в ней состоит. Владелец добавил в новую группу ТОЛЬКО бота (2 участника). Поэтому:
- **PREFLIGHT (preview, read-only)** репортит identity рабочего аккаунта (`work_identity`: name + @username) и, если он уже в новой группе — маскированный новый chat_id; если нет — флаг `work_not_in_new_group`.
- **Действие владельца (одно):** добавить рабочий аккаунт в новую группу «Личный кабинет логистика». Точный @username берётся из preflight-репорта (в репозитории он не хранится — это сессия на PA). Координатор даёт владельцу точные шаги для телефона после preflight.
- Инвайт-ссылка НЕ используется (её авто-режим помечает как чувствительные данные) и в репозиторий не кладётся.

## Что уже собрано и проверено (локально, 18/18 тестов)
- `release_constants.py` — task id, PHONE_SHA256, TARGET_MODULE.
- `notif_logic.py` — ядро: resolve контакта по хэшу; idempotent ALTER + set/read/verify logistics_group; `pick_new_group` (дизэмбигуация, SCOPE); `work_identity`; `probe_new_group` (read-only preview); PII-safe (маскированный chat_id).
- `candidate_builder.py` — хирургический транс `_chat` по точному якорю (abort при дрейфе/повторе/неоднозначности).
- `test_notif_logic.py` (12) + `test_candidate.py` (6): миграция идемпотентна; apply_split меняет только контакт 2, автоподбор-chat_id сохранён; split_ok ловит лишнего держателя; обратимость (NULL); дизэмбигуация и SCOPE (в т.ч. «аккаунта нет в новой группе» = total≤1); патченный `_chat` возвращает logistics_group иначе chat_id, оригинал — всегда chat_id.

## Что ОСТАЁТСЯ (контроллеры деплоя — гибрид, зависит от live-фактов; на ревью/preflight координатору)
Пакет гибридный: **1 код-файл (как ge_ua_crm) + запись в alerts.db (как group_bind)**. Нужно адаптировать (НЕ отключая защиту):
- `deployment_transport.py` — взять из `cloud/ge_ua_crm_005/` (durable always-on fallback + `reload_webapp()` POST `webapps/www.uaart.com.ua/reload/`).
- `deployment_backup.py` / `deployment_rollback.py` — бэкап и восстановление ДВУХ целей: `auction_clients/alerts.db` (SQLite backup API + quick_check, как group_bind) И серверного `ua_logistics_web.py` (байт-копия, как ge_ua_crm). Откат восстанавливает оба + `logistics_group=NULL`.
- `deployment_remote.py` — lifecycle: журнал фаз (PAUSE_INTENT→APPLYING→RESUME→FINISHED, бот всегда возобновляется), пауза бота + writer-exclusion, затем: `candidate_builder.build` (сверить before-sha `ua_logistics_web.py`) → заменить файл → `notif_logic.apply_split` на alerts.db (ensure column + set + split_ok) → `reload_webapp()` → verify (after-sha файла; `_chat` патчен; у контакта 2 logistics_group=chat_id; у других NULL; публичные HTML-страницы байт-идентичны; crm.db sha без изменений) → resume. 266084 (start_safe.py) не трогать. Durable транспорт.
- `deployment_controller.py` / `deployment_bootstrap.py` — принимать только эти task id; контракт CRITICAL.
- `make_release.py` — по образцу `group_bind_owner_001/make_release.py`: `preview` (request STANDARD) / `launch <TASK>` (один файл `tasks/launch/AUTO-<TASK>-*.json`) / `install` (request+manifest+GateA+approval-черновик). `manifest: alerts_write=True, backup_required=True, rollback_required=True, site_write=True (один модуль), protected_paths` как у ge_ua_crm (start_safe.py, team_bot.py, db.py, crm.db, ua_lot_alerts.py и пр. — в защищённых, НЕ меняем).

### Подтвердить на PREFLIGHT (не угадано):
1. Точный серверный путь `ua_logistics_web.py` и что `_chat` в ЖИВОМ коде байт-в-байт равен якорю (снимок ge_ua_crm_001 от 14.12 — мог сместиться). `candidate_builder.transform` сам abort'нёт при несовпадении.
2. Нужен ли `reload_webapp()` именно для этого модуля (ua_logistics_web монтируется в webapp как ua_auction_web — почти наверняка да).
3. Identity рабочего аккаунта (@username) и в какой группе он уже состоит.
4. Что замена одного .py-модуля не задевает публичные HTML-страницы (verify это докажет байт-снимком).

## Порядок запуска (координатор; живые операции — автопилот)
1. Смержить prep-PR (код пакета + preview-request) — мерж не триггерит автопилот.
2. `make_release.py launch NOTIFSPLIT-PREFLIGHT-20261224` → preview (read-only): identity рабочего аккаунта + подтверждение якоря/схемы + (если аккаунт в группе) маскированный chat_id. PASS.
3. По репорту — дать владельцу один шаг (добавить рабочий аккаунт в новую группу), дождаться.
4. Повторный preview → `new_group_found=true` + маскированный chat_id → показать владельцу финальную картину → его «да».
5. Записать основание «да» в `make_release.APPROVAL`, `make_release.py install`, смержить install-prep, маркер-пуш → автопилот: backup → замена модуля + set logistics_group → reload → verify → (ошибка → откат).

## Статус сборки (обновлено)
Контроллеры деплоя и make_release ДОБАВЛЕНЫ — пакет полный и инертный (не закоммичен, не запущен):
- deployment_transport.py — PA-транспорт (INBOX/PREFIX=notifsplit, durable spawn always_on→schedule, reload_webapp).
- deployment_bootstrap.py — проверка sha бандла, распаковка, запуск remote.
- deployment_remote.py — ГИБРИД: бэкап alerts.db (SQLite backup API) + байт-копия ua_logistics_web.py; журнал
  PAUSE_INTENT→APPLYING→RESUME→FINISHED (бот всегда возобновляется); install = resolve chat_id (read-only Telegram)
  → write_split(alerts.db, под BEGIN IMMEDIATE) + apply_patch(модуль, сверка before-sha на границе записи) → verify;
  любой сбой после записи → restore обоих. rollback = restore обоих. verify (installed) = модуль==after-sha +
  патч _chat на месте + ровно ОДИН контакт с logistics_group + страницы/crm/защищённые модули байт-в-байт.
- deployment_controller.py — оркестрация preview/backup/install/verify/rollback + reload_webapp после install и
  rollback + public_verify (5 страниц + logistika.html, 200/канонично/непусто).
- deployment_backup.py / deployment_rollback.py — тонкие обёртки.
- make_release.py — manifest {alerts_write:True, site_write:True, backup/rollback_required, crm_write:False,
  CRITICAL}; operations: replace модуля (before/after sha из плана) + noop alerts; APPROVAL='PENDING' (install
  отказывает, пока координатор не впишет основание живого «да»).
- Тесты: test_notif_logic.py (12) + test_candidate.py (6) + test_deployment.py (10) = 28/28 проходят локально.
