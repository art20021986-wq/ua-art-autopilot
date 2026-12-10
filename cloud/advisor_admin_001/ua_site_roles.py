"""Управляющие в кабинете «🔎 Автопошук для клієнтів» (AUTOSEARCH-008, владелец 29.11, макет 53 «да»).

Владелец: «у нас будет два особых кабинета у Олега и у меня… будем видеть, кто сколько добавляет клиентов… это буду
видеть только я и Олег»; «кто кому выдаёт пароли — чтобы я видел».
Одна ответственность — роль «Управляющий» на сайте и журнал выдачи входов:
- управляющие = менеджеры сайта, чей Telegram (manager_telegram.json) — у людей с полными правами CRM (ua_full_access:
  владелец и управляющий администратор). Сайт базу CRM не открывает: CRM-бот раз в 10 минут записывает их телефоны в
  site_admins.json, сайт его читает;
- журнал «кто кому выдал вход»: кто (имя в Telegram), кому (имя, телефон), когда, что (новый вход / смена пароля).
  Паролей в журнале нет. Файлы 600, у каждого один писатель (журнал — только CRM-бот и установка).

ADVISOR-ADMIN-001 (владелец 10.12): постоянные управляющие по логину (FIXED_ADMINS) — вход без телефона и без Telegram,
которому права как у владельца. Их логины не зависят от site_admins.json, поэтому refresh() их не затирает.
"""
import datetime
import fcntl
import json
import logging
import os
from pathlib import Path
import zoneinfo

log = logging.getLogger(__name__)
FOLDER = Path('/home/Carix/auction_clients')
ADMINS = FOLDER / 'site_admins.json'  # пишет CRM-бот: [телефоны управляющих]
ISSUED = FOLDER / 'manager_issue_log.json'  # пишут CRM-бот и установка: [{by, to, phone, kind, at}]
TELEGRAM = FOLDER / 'manager_telegram.json'  # ua_site_managers_join: телефон -> Telegram id
JOB = 'site-roles-008'
INTERVAL = 600
KEEP = 200  # записей журнала
KYIV = zoneinfo.ZoneInfo('Europe/Kyiv')
# Постоянные управляющие по логину-имени (ADVISOR-ADMIN-001): права как у владельца, не зависят от site_admins.json.
FIXED_ADMINS = ('aleksandr',)


def _json(path, empty):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value, type(empty)) else empty
    except (OSError, ValueError):
        return empty


def _save(path, value):
    temporary = path.with_name('.' + path.name + '.%d.tmp' % os.getpid())
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def _stored():
    return set(_json(ADMINS, []))


def admins():
    return _stored() | set(FIXED_ADMINS)


def is_admin(phone):
    return phone in admins()


def refresh(full_ids=None):
    """Телефоны управляющих по ua_full_access (вызывает CRM-бот) -> их число. Постоянные логины не трогаются."""
    if full_ids is None:
        import ua_full_access
        full_ids = ua_full_access.ids()
    full = {int(i) for i in full_ids}
    phones = sorted(phone for phone, telegram in _json(TELEGRAM, {}).items() if int(telegram) in full)
    if phones != sorted(_stored()):
        FOLDER.mkdir(parents=True, exist_ok=True)
        _save(ADMINS, phones)
    return len(phones)


def issued(by, name, phone, kind, now=None):
    """Запись журнала: `kind` — 'new' (новый вход) или 'password' (смена пароля). Ошибка записи выдачу не мешает."""
    moment = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        with open(FOLDER / '.manager_issue_log.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            entries = _json(ISSUED, [])
            entries.append({'by': str(by or '')[:60], 'to': str(name or '')[:80], 'phone': phone, 'kind': kind,
                             'at': moment.isoformat(timespec='seconds')})
            _save(ISSUED, entries[-KEEP:])
    except OSError as error:
        log.warning('журнал выдачи входов: не записан: %s', error)


def journal(limit=30):
    """Для кабинета: новые сверху, время по Киеву."""
    rows = []
    for entry in reversed(_json(ISSUED, [])[-limit:]):
        try:
            at = datetime.datetime.fromisoformat(entry['at']).astimezone(KYIV).strftime('%d.%m · %H:%M')
        except (KeyError, ValueError):
            at = ''
        rows.append({'by': entry.get('by', ''), 'to': entry.get('to', ''), 'kind': entry.get('kind', ''), 'at': at})
    return rows


async def _job(context):
    try:
        import asyncio
        await asyncio.to_thread(refresh)
    except Exception as error:
        log.warning('управляющие сайта: не обновлено: %s', error)


def register(app):
    if app.job_queue is not None and not app.job_queue.get_jobs_by_name(JOB):
        app.job_queue.run_repeating(_job, interval=INTERVAL, first=20, name=JOB)
