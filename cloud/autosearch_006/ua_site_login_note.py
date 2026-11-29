"""«Кто зашёл» в кабинет менеджера сайта (AUTOSEARCH-006, владелец 29.11: «В Телеграме ты будешь мне писать, кто зашел
на менеджер сайт… автоматом», макет 51-AUTOSEARCH6-MOCKUP.png «да»).

Одна ответственность — уведомление о входе менеджера сайта:
- сайт (ua_auction_web, верный вход менеджера) только отмечает время входа: record() -> manager_logins.json;
- CRM-бот раз в минуту присылает людям с полными правами (ua_full_access: владелец и управляющий — как все его
  уведомления) «🔑 Вход в «🔎 Автопошук для клієнтів»» с именем и временем (по Киеву, как всё в ботах); на человека — не
  чаще раза в час; о своём входе — нет (Telegram id менеджера — manager_telegram.json из ua_site_managers_join).
Отметки бота — manager_login_notes.json (у каждого файла один писатель). Только стандартная библиотека и бот.
"""
import datetime
import fcntl
import json
import logging
import os
from pathlib import Path
import time
import zoneinfo

log = logging.getLogger(__name__)
FOLDER = Path('/home/Carix/auction_clients')
LOGINS = FOLDER / 'manager_logins.json'  # пишет сайт: телефон -> {name, at}
NOTES = FOLDER / 'manager_login_notes.json'  # пишет CRM-бот: телефон -> {seen, sent}
TELEGRAM = FOLDER / 'manager_telegram.json'  # телефон менеджера -> Telegram id (ua_site_managers_join)
HOUR = 3600
INTERVAL = 60
JOB = 'site-login-note-006'
KYIV = zoneinfo.ZoneInfo('Europe/Kyiv')
TITLE = '🔑 Вход в «🔎 Автопошук для клієнтів»'


def _json(path):
    try:
        value = json.loads(path.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(path, value):
    temporary = path.with_name('.' + path.name + '.%d.tmp' % os.getpid())
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def record(user, now=None):
    """Верный вход менеджера сайта (вызывает сайт); ошибка записи вход не мешает."""
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        with open(FOLDER / '.manager_logins.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            value = _json(LOGINS)
            value[user['phone']] = {'name': user.get('name') or user.get('surname') or '', 'at': now or time.time()}
            _save(LOGINS, value)
    except OSError as error:
        log.warning('вход менеджера: отметка не записана: %s', error)


def due(now=None):
    """Входы, о которых пора написать: [(телефон, имя, время)]; отметки бота обновляются."""
    now = now or time.time()
    logins, notes, result = _json(LOGINS), _json(NOTES), []
    for phone, login in sorted(logins.items()):
        note = notes.get(phone) or {}
        at = float(login.get('at') or 0)
        if at <= float(note.get('seen') or 0):
            continue
        note['seen'] = at
        if at - float(note.get('sent') or 0) >= HOUR and now - at < HOUR:
            note['sent'] = at
            result.append((phone, login.get('name') or phone, at))
        notes[phone] = note
    if logins:
        _save(NOTES, notes)
    return result


def text(name, at, now=None):
    moment = datetime.datetime.fromtimestamp(at, KYIV)
    today = datetime.datetime.fromtimestamp(now or time.time(), KYIV).date()
    when = moment.strftime('сегодня %H:%M') if moment.date() == today else moment.strftime('%d.%m %H:%M')
    return '%s\n%s · %s' % (TITLE, name, when)


def recipients(phone):
    """Люди с полными правами, кроме самого вошедшего."""
    import ua_full_access
    own = _json(TELEGRAM).get(phone)
    return [i for i in ua_full_access.ids() if i != own]


async def job(context):
    from telegram.error import TelegramError
    try:
        for phone, name, at in due():
            for chat in recipients(phone):
                try:
                    await context.bot.send_message(chat, text(name, at))
                except TelegramError as error:
                    log.warning('вход менеджера: уведомление не отправлено: %s', error)
    except Exception as error:
        log.warning('вход менеджера: проверка не прошла: %s', error)


def register(app):
    if app.job_queue is not None and not app.job_queue.get_jobs_by_name(JOB):
        app.job_queue.run_repeating(job, interval=INTERVAL, first=30, name=JOB)
