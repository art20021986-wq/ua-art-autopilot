"""CRM button «🔑 Доступ к аукционам» (GLOVIS-LOTTE-001, owner 2026-11-29: «форму для заполнения по очереди»).

One job: the owner (or the managing admin, ua_full_access) gives the bot the Glovis and Lotte logins in turn —
Glovis login → Glovis password → Lotte login → Lotte password. Same way as the AI key (ua_ai_key): only a private chat,
the handler runs before every other handler and stops further processing, so the text never reaches the inbox, the CRM
database, the AI parsing or any log; the bot deletes each message at once. The values are written to LOGINS_PATH
(JSON, mode 600 from the first byte, atomic) after every step; never logged; replies show only a masked login and ****.
The wait ends after WAIT_SECONDS or with «Отмена»; nothing else changes.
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
WAIT = 'auction_login_step'           # context.user_data: (step index, started at)
WAIT_SECONDS = 10 * 60
GROUP = -10002                         # before ua_ai_key (-10001) and every other handler
AUCTIONS = (('glovis', 'Glovis'), ('lotte', 'Lotte'))
STEPS = tuple((key, field) for key, _ in AUCTIONS for field in ('login', 'password'))
NAMES = dict(AUCTIONS)

ASK = {'login': 'Пришлите логин %s.', 'password': 'Пришлите пароль %s.'}
INTRO = ('Логины аукционов вводятся по очереди: логин Glovis → пароль Glovis → логин Lotte → пароль Lotte.\n'
         'Каждое сообщение я сразу удаляю; в CRM и журналы оно не попадает.\n\nСейчас: %s')
DONE = 'Готово: Glovis ✅ Lotte ✅'
FAILED = 'Не сохранено: ошибка записи на сервере. Нажмите «%s» ещё раз.' % BUTTON
EMPTY = 'Пусто. %s'
EXPIRED = 'Время ввода вышло. Нажмите «%s» ещё раз.' % BUTTON
CANCELLED = 'Отменено. Сохранено то, что уже введено.'
DENIED = 'Доступ к аукционам вводит только владелец или управляющий администратор.'


def allowed(user_id):
    import ua_full_access
    return user_id in ua_full_access.ids()


def mask(login):
    return login[:2] + '***' if len(login) > 2 else '***'


def ask(step):
    key, field = STEPS[step]
    return ASK[field] % NAMES[key]


def saved_text(step, value):
    key, field = STEPS[step]
    shown = mask(value) if field == 'login' else '****'
    return '%s %s: %s ✅' % ('Логин' if field == 'login' else 'Пароль', NAMES[key], shown)


def load(path=None):
    try:
        value = json.loads(Path(path or LOGINS_PATH).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def store(step, value, path=None):
    """The value of one step, kept with the others; atomic write, mode 600 from the first byte."""
    path = Path(path or LOGINS_PATH)
    key, field = STEPS[step]
    data = load(path)
    entry = data.get(key) if isinstance(data.get(key), dict) else {}
    entry[field] = value
    data[key] = entry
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
    context.user_data[WAIT] = (0, time.monotonic())
    await query.message.reply_text(INTRO % ask(0), reply_markup=_cancel_keyboard())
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
    step, started = wait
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
    try:
        store(step, value)
    except Exception as error:
        log.warning('Доступ аукциона не записан: %s', type(error).__name__)
        context.user_data.pop(WAIT, None)
        await context.bot.send_message(chat_id=chat, text=FAILED)
        raise ApplicationHandlerStop
    reply = saved_text(step, value)
    if step + 1 < len(STEPS):
        context.user_data[WAIT] = (step + 1, time.monotonic())
        await context.bot.send_message(chat_id=chat, text=reply + '\n' + ask(step + 1), reply_markup=_cancel_keyboard())
    else:
        context.user_data.pop(WAIT, None)
        await context.bot.send_message(chat_id=chat, text=reply + '\n' + DONE)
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
