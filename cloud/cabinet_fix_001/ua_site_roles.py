"""Управляющие в кабинете «🔎 Автопошук для клієнтів» (AUTOSEARCH-008, владелец 29.11, макет 53 «да»).

Владелец: «у нас будет два особых кабинета у Олега и у меня… будем видеть, кто сколько добавляет клиентов… это буду
видеть только я и Олег»; «кто кому выдаёт пароли — чтобы я видел».
Одна ответственность — роль «Управляющий» на сайте и журнал выдачи входов:
- управляющие = менеджеры сайта, чей Telegram (manager_telegram.json) — у людей с полными правами CRM (ua_full_access:
  владелец и управляющий администратор). Сайт базу CRM не открывает: CRM-бот раз в 10 минут записывает их телефоны в
  site_admins.json, сайт его читает;
- журнал «кто кому выдал вход»: кто (имя в Telegram), кому (имя, телефон), когда, что (новый вход / смена пароля).
  Паролей в журнале нет. Файлы 600, у каждого один писатель (журнал — только CRM-бот и установка).
CABINET-FIX-001 (владелец 30.11): подписи ровно «👑 Владелец» (CRM-роль владельца) и «Управляющий» (управляющий
администратор CRM) — бот пишет ещё site_owners.json, сайт по нему отличает владельца.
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
OWNERS = FOLDER / 'site_owners.json'  # пишет CRM-бот: [телефоны владельцев] (CABINET-FIX-001)
ISSUED = FOLDER / 'manager_issue_log.json'  # пишут CRM-бот и установка: [{by, to, phone, kind, at}]
TELEGRAM = FOLDER / 'manager_telegram.json'  # ua_site_managers_join: телефон -> Telegram id
JOB = 'site-roles-008'
INTERVAL = 600
KEEP = 200  # записей журнала
KYIV = zoneinfo.ZoneInfo('Europe/Kyiv')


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


def admins():
    return set(_json(ADMINS, []))


def is_admin(phone):
    return phone in admins()


def is_owner(phone):
    """Владелец (CRM-роль владельца) — он же управляющий; только ему автоподбор и выбор авто."""
    return phone in set(_json(OWNERS, [])) and is_admin(phone)


def label(phone):
    """Подпись роли на сайте: «👑 Владелец», «Управляющий» или «Менеджер»."""
    return '👑 Владелец' if is_owner(phone) else 'Управляющий' if is_admin(phone) else 'Менеджер'


def _owner_ids():
    """Telegram id владельцев CRM; CRM не читается — None (файл владельцев не трогаем)."""
    try:
        import db
        return db.staff_ids_by_role(db.ROLE_OWNER)
    except Exception as error:
        log.warning('владельцы CRM: не прочитаны: %s', error)
        return None


def refresh(full_ids=None, owner_ids=None):
    """Телефоны управляющих по ua_full_access и владельцев по CRM-роли (вызывает CRM-бот) -> число управляющих."""
    if full_ids is None:
        import ua_full_access
        full_ids = ua_full_access.ids()
    full = {int(i) for i in full_ids}
    owner_ids = _owner_ids() if owner_ids is None else owner_ids
    mapped = _json(TELEGRAM, {}).items()
    phones = sorted(phone for phone, telegram in mapped if int(telegram) in full)
    owners = None if owner_ids is None else sorted(
        phone for phone, telegram in mapped if int(telegram) in {int(i) for i in owner_ids} and phone in phones)
    FOLDER.mkdir(parents=True, exist_ok=True)
    if phones != sorted(admins()):
        _save(ADMINS, phones)
    if owners is not None and owners != sorted(_json(OWNERS, [])):
        _save(OWNERS, owners)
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
