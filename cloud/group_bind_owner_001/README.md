# OWNER-GROUP-BIND (group_bind_owner_001)

Точечная **DATA-only** привязка ОДНОЙ существующей Telegram-группы владельца к его ОДНОМУ CRM-контакту
(его собственная тестовая запись «Боровинський», `+380992222002`) в живой `alerts.db` — оформлена прод-путём:
бэкап → пауза бота + writer-exclusion → привязка → verify → возобновление бота, с полным откатом.

Логику привязки дал Виталик (`cloud/group_autocreate_001/creator.py` — тот же путь, что `/start link_group`);
здесь она обёрнута моим проверенным CRITICAL-фреймворком (как в CABINET-SEARCH-V2).

## Что делает (и чего НЕ делает)
- Резолв контакта **строго по хэшу** телефона `PHONE_SHA256` (норма = `ua_auction_clients.phone`). Если найдено
  **не ровно одно** — `ROLLED_BACK('SCOPE')`, не пишется ничего. Чужих контактов не трогает.
- Резолв группы: рабочий аккаунт (…7740) через `ua_work_tg` проходит диалоги; группа, где одновременно он, бот
  `@UA_artcompany_LLC_bot` и контакт. Если таких групп **не ровно одна** — `ROLLED_BACK('SCOPE')`.
- Привязка (реверсивно, сначала БД, потом сайд-эффекты): `link_code` → `link_group` (атомарно, BEGIN IMMEDIATE) →
  `set_group` (title «Имя Прізвище · UA ART») → verify (ровно одна строка с этим `chat_id`, код погашен) →
  read-only lock группы → welcome (Bot API) + `mark_welcomed`.
- `ua_lot_alerts` (модуль сессии 51) — только import+вызов, не редактируется.
- Сайт/страницы и `crm.db` (авто) **не меняются** — это доказывается байт-снимком страниц и sha `crm.db`
  до/после всей паузы, и публичной health-проверкой.

## Бэкап / откат
- backup: полная копия `/home/Carix/auction_clients/alerts.db` (SQLite backup API + quick_check).
- rollback / любая ошибка: восстановить копию `alerts.db` + `alerts.unlink_group(chat_id)` → `ROLLED_BACK`.
- Журнал фаз (`PAUSE_INTENT → APPLYING → RESUME → FINISHED`) — транзакция всегда закрыта, бот всегда возобновляется
  (иначе сторож → HALT).
- Политика отката (координатор, вариант «а»): откат — ТОЛЬКО при ошибке backup / bind / verify. `lock` и `welcome` —
  best-effort пост-шаги после успешного verify; их транзиентный сбой НЕ откатывает привязку. В receipt ВСЕГДА есть
  `lock_applied` / `welcome_sent` (bool) — чтобы видеть, нужен ли рантайм-дошёл (бот дошлёт welcome сам, lock
  переприменяется). Оба false при FINISHED — координатор решает по дошёлу отдельно.

## Фазы (как в моём фреймворке)
- **preview** (STANDARD): на копии `alerts.db` резолвит ровно один контакт и прогоняет полную реверсивную привязку
  с синтетическим `chat_id` на выброс (ничего живого не пишет); read-only проба группы (не фатально, если рабочий
  аккаунт выключен); замер хранилища.
- **install** (CRITICAL): backup → пауза бота → live-привязка → verify → возобновление; при ошибке — откат.
- **verify / rollback**: как выше.

## Порядок запуска под слот (делает координатор; я PR не мержу)
1. Смержить этот PR (prep: код пакета + preview-request). Мерж prep НЕ триггерит автопилот.
2. Маркер-пуш ровно одним файлом `tasks/launch/AUTO-GRPBINDOWNER-PREFLIGHT-20261220-*.json`
   (`make_release.py launch GRPBINDOWNER-PREFLIGHT-20261220`) → preview. Дождаться PASS + `deployment_preview.json`
   (с `storage_probe`, свежесть < 15 мин до install).
3. Записать основание живого «да» владельца в `make_release.APPROVAL` (governance rule 28: сила — от мержа
   координатора), затем `make_release.py install` → request+manifest+GateA+approval(ЧЕРНОВИК)+маркер.
4. Смержить install-prep, затем маркер-пуш ровно одним файлом → autopilot: backup → install → verify, с авто-откатом.

## Governance
`owner_authorized` ставится в ЧЕРНОВИКЕ approval; силу он получает ТОЛЬКО когда координатор МЕРЖИТ PR под свободный
слот (у него проверенное живое «да» владельца «подключить его группу + автоматическая связка» + «слот чист»).
`make_release` не соберёт install, пока `APPROVAL == 'PENDING'` — это ожидаемо.

Тесты: `python3 -m pytest cloud/group_bind_owner_001/ -q` (27 тестов). Контракт:
`validate_execution` (STANDARD+CRITICAL), `validate_manifest`, `validate_gate_a` — все PASS.
