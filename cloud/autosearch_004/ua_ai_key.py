"""The owner sends the Claude (Anthropic) API key for «🤖 ИИ-пошук» to the CRM bot in one message (AUTOSEARCH-004, owner
2026-11-29: «чтобы работало мне все сразу»). Same way as the Telegram key (ua_telegram_key, TELEGRAM-KEY-BOT 19.11).

Message: the key alone, «sk-ant-…». Only a person with full CRM rights (ua_full_access: owner, managing admin), only a
private chat. The handler runs before every other handler (group KEY_GROUP, earlier than ua_telegram_key) and stops
further processing, so the message never reaches the inbox, the CRM database, the AI parsing or any log; the bot
deletes the message at once. The key is written to KEY_PATH (mode 600 from the first byte); never logged; the reply
shows only its last 4 characters.
"""
import logging
import os
from pathlib import Path
import re
import tempfile

log = logging.getLogger(__name__)

KEY_PATH = Path('/home/Carix/anthropic_api.txt')
KEY_GROUP = -10001
KEY = re.compile(r'\s*(sk-ant-[A-Za-z0-9_-]{20,200})\s*')
ATTEMPT = re.compile(r'\s*sk-ant-\S*\s*')  # anything that starts like a key is handled here, even if mistyped
SAVED = 'Ключ ИИ сохранён ✅ (…%s) «🤖 ИИ-пошук» на сайте работает.'  # only the last 4 characters
WRONG = 'Формат не тот: ключ начинается с sk-ant- и пишется одним словом.'
FAILED = 'Ключ не сохранён: ошибка записи на сервере.'


def is_full(user_id):
    import ua_full_access
    return user_id in ua_full_access.ids()


def write_key(value, path=None):
    """Atomic write, mode 600 from the first byte."""
    path = Path(path or KEY_PATH)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix='.anthropic-api-')
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            handle.write(value + '\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


async def on_message(update, context):
    from telegram.ext import ApplicationHandlerStop
    message = update.effective_message
    text = getattr(message, 'text', None)
    if not text or not ATTEMPT.fullmatch(text):
        return
    if getattr(update.effective_chat, 'type', '') != 'private' or not is_full(update.effective_user.id):
        return
    match = KEY.fullmatch(text)
    try:
        await message.delete()
    except Exception as error:
        log.warning('Сообщение с ключом ИИ не удалено: %s', type(error).__name__)
    if not match:
        reply = WRONG
    else:
        try:
            write_key(match.group(1))
            reply = SAVED % match.group(1)[-4:]
        except Exception as error:
            log.warning('Ключ ИИ не записан: %s', type(error).__name__)
            reply = FAILED
    await context.bot.send_message(chat_id=update.effective_chat.id, text=reply)
    raise ApplicationHandlerStop


def register(app):
    from telegram.ext import MessageHandler, filters
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, on_message),
                    group=KEY_GROUP)
