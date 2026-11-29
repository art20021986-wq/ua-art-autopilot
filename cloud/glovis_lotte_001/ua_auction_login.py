"""CRM button «🔑 Доступ к аукционам» (GLOVIS-LOTTE-001, owner 2026-11-29: «Введите логин — ввёл, введите пароль — ввёл,
всё, дальше автоматом»).

One job: the owner (or the managing admin, ua_full_access) gives the bot an auction account: «Введите логин» → «Введите
пароль» → done. No auction name is asked: the collector tries each saved account on the auctions and finds where it
works. A second account: the same button again. Same way as the AI key (ua_ai_key): only a private chat, the handler
runs before every other handler and stops further processing, so the text never reaches the inbox, the CRM database, the
AI parsing or any log; the bot deletes each message at once. The pair is written to LOGINS_PATH (JSON {"accounts":
[{"login", "password"}]}, mode 600 from the first byte, atomic; the same login again replaces its password); never
logged; replies show only a masked login. The wait ends after WAIT_SECONDS or with «Отмена»; nothing else changes.
"""
import json
import logging
import os
from pathlib import Path
import tempfile
import time

log = logging.getLogger(__name__)

LOGINS_PATH = Path('/home/Carix/auction_logins.json')
BUTTON = '🔑 Доступ к аукционам'
START, CANCEL = 'auction_login', 'auction_login_cancel'
OWNER_MENU_MARK = 'staff_list'      # «👥 Сотрудники»: the owner's main menu
WAIT = 'auction_login_step'           # context.user_data: (step index, started at, login typed at step 0)
WAIT_SECONDS = 10 * 60
GROUP = -10002                         # before ua_ai_key (-10001) and every other handler
STEPS = ('login', 'password')
ASKS = ('Введите логин.', 'Введите пароль.')
DONE = 'Готово ✅ Логин %s сохранён. Дальше всё автоматически.'
FAILED = 'Не сохранено: ошибка записи на сервере. Нажмите «%s» ещё раз.' % BUTTON
EMPTY = 'Пусто. %s'
EXPIRED = 'Время ввода вышло. Нажмите «%s» ещё раз.' % BUTTON
CANCELLED = 'Отменено.'
DENIED = 'Доступ к аукционам вводит только владелец или управляющий администратор.'


def allowed(user_id):
    import ua_full_access
    return user_id in ua_full_access.ids()


def mask(login):
    return login[:2] + '***' if len(login) > 2 else '***'


def ask(step):
    return ASKS[step]


def load(path=None):
    try:
        value = json.loads(Path(path or LOGINS_PATH).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {'accounts': []}
    if not isinstance(value, dict) or not isinstance(value.get('accounts'), list):
        return {'accounts': []}
    return value


def store(login, password, path=None):
    """One account kept with the others (the same login replaces its password); atomic, mode 600 from the first byte."""
    path = Path(path or LOGINS_PATH)
    data = load(path)
    data['accounts'] = [a for a in data['accounts'] if isinstance(a, dict) and a.get('login') != login]
    data['accounts'].append({'login': login, 'password': password})
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix='.auction-logins-')
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            json.dump(data, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def with_button(original, menu):
    """The main menu with the button in the owner's menu (original: the role's menu before the CRM filter, «👥 Сотрудники»
    marks it, as for «💲 Цены Корея»); the button itself checks ua_full_access again."""
    try:
        marks = [getattr(b, 'callback_data', None) for row in original.inline_keyboard for b in row]
        shown = [getattr(b, 'callback_data', None) for row in menu.inline_keyboard for b in row]
        if OWNER_MENU_MARK in marks and START not in shown:
            from telegram import InlineKeyboardButton, InlineKeyboardMarkup
            return InlineKeyboardMarkup(list(menu.inline_keyboard) + [[InlineKeyboardButton(BUTTON, callback_data=START)]])
    except Exception:
        log.exception('auction login: menu button skipped')
    return menu


def _cancel_keyboard():
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton('Отмена', callback_data=CANCEL)]])


async def start(update, context):
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    await query.answer()
    if getattr(query.message.chat, 'type', '') != 'private' or not allowed(query.from_user.id):
        await query.message.reply_text(DENIED)
        raise ApplicationHandlerStop
    context.user_data[WAIT] = (0, time.monotonic(), '')
    await query.message.reply_text(ask(0), reply_markup=_cancel_keyboard())
    raise ApplicationHandlerStop


async def receive(update, context):
    """The next text after the button is the answer of the current step; without an open form nothing happens."""
    from telegram.ext import ApplicationHandlerStop
    wait = context.user_data.get(WAIT)
    if not wait or getattr(update.effective_chat, 'type', '') != 'private':
        return
    message = update.effective_message
    text = getattr(message, 'text', None)
    if text is None or not allowed(update.effective_user.id):
        return
    step, started, login = wait
    try:
        await message.delete()
    except Exception as error:
        log.warning('Сообщение с доступом аукциона не удалено: %s', type(error).__name__)
    chat = update.effective_chat.id
    if time.monotonic() - started > WAIT_SECONDS:
        context.user_data.pop(WAIT, None)
        await context.bot.send_message(chat_id=chat, text=EXPIRED)
        raise ApplicationHandlerStop
    value = text.strip()
    if not value or '\n' in value:
        await context.bot.send_message(chat_id=chat, text=EMPTY % ask(step), reply_markup=_cancel_keyboard())
        raise ApplicationHandlerStop
    if step == 0:
        context.user_data[WAIT] = (1, time.monotonic(), value)
        await context.bot.send_message(chat_id=chat, text=ask(1), reply_markup=_cancel_keyboard())
        raise ApplicationHandlerStop
    context.user_data.pop(WAIT, None)
    try:
        store(login, value)
    except Exception as error:
        log.warning('Доступ аукциона не записан: %s', type(error).__name__)
        await context.bot.send_message(chat_id=chat, text=FAILED)
        raise ApplicationHandlerStop
    await context.bot.send_message(chat_id=chat, text=DONE % mask(login))
    raise ApplicationHandlerStop


async def cancel(update, context):
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    await query.answer()
    context.user_data.pop(WAIT, None)
    await query.message.reply_text(CANCELLED)
    raise ApplicationHandlerStop


def register(app):
    from telegram.ext import CallbackQueryHandler, MessageHandler, filters
    app.add_handler(MessageHandler(filters.TEXT & filters.ChatType.PRIVATE, receive), group=GROUP)
    app.add_handler(CallbackQueryHandler(start, pattern='^%s$' % START), group=GROUP)
    app.add_handler(CallbackQueryHandler(cancel, pattern='^%s$' % CANCEL), group=GROUP)
