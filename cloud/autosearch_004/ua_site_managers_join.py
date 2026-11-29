"""Вход владельца и управляющего в кабинет менеджера сайта (AUTOSEARCH-004, владелец 29.11: «просто сюда мне пришли
одинаковый пароль мне и Олегу», «да» на способ «📱 Отправить мой номер»).

Одна ответственность — завести логин менеджера сайта людям с полными правами CRM (ua_full_access: «Владелец» и
«Управляющий администратор») без ручного ввода: CRM-бот один раз пишет каждому в личку с кнопкой «📱 Отправить мой
номер» (KeyboardButton request_contact — номер приходит прямо от Telegram и только свой), затем спрашивает почту (её
требует логин, как у клиента) и создаёт менеджера (ua_site_managers) с общим паролем, который владелец получил в чате
Claude. Пароль в коде не хранится — только соль и scrypt-хэш (как у всех логинов сайта); телефоны — только на сервере.
Отметка «приглашение отправлено» — /home/Carix/auction_clients/manager_invites.json, чтобы перезапуски бота не повторяли.
"""
import json
import logging
import os
from pathlib import Path

import ua_site_managers as managers

log = logging.getLogger(__name__)
GROUP = -9050  # своя группа обработчиков: текст и контакт без черновика проходят дальше без изменений
WAIT = 'site_manager_join'
INVITES = Path('/home/Carix/auction_clients/manager_invites.json')
SITE = 'https://www.uaart.com.ua/video/kabinet.html'
CITY = 'Киев'
# общий пароль владельца и управляющего (сгенерирован 29.11, передан владельцу в чате): соль и scrypt-хэш
SALT = bytes.fromhex('2394c6519a157e4d4c390d16a91eb6e3')
PASSWORD_HASH = bytes.fromhex('88fff655a1fe01b7786d3600298e1a067910dea0783fefe589595ce89d58b90d')
TEXT = {
    'invite': ('🔑 <b>Вход в кабинет менеджера на сайте</b>\nКлиенты, запросы и группы Telegram ведутся на сайте. '
               'Нажмите кнопку ниже — бот получит ваш номер (это ваш логин) и спросит почту.'),
    'button': '📱 Отправить мой номер',
    'own': 'Нужен ваш собственный номер — нажмите кнопку «📱 Отправить мой номер».',
    'email': 'Номер получен. Напишите вашу почту (например, name@gmail.com):',
    'bad_email': 'Почта должна содержать «@». Напишите ещё раз:',
    'done': ('✅ Вход готов.\nЛогин: {phone}\nПароль — тот, что прислал Claude в чате.\n'
             'Вход: {site} → «Вхід для клієнтів» → «Мій кабінет».'),
    'exists': '✅ У вас уже есть вход на сайт. Логин: {phone}',
    'taken': 'Этот номер уже занят на сайте клиентом. Напишите Claude — разберётся.',
}


def _invited():
    try:
        return json.loads(INVITES.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _mark(user_id):
    value = _invited()
    value[str(user_id)] = True
    temporary = INVITES.with_suffix('.tmp')
    temporary.write_text(json.dumps(value), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, INVITES)


def _full():
    import ua_full_access
    return ua_full_access.ids()


def _has_login(user_id):
    return any(m['created_by'] == user_id for m in managers.all_managers())


def _keyboard():
    from telegram import KeyboardButton, ReplyKeyboardMarkup
    return ReplyKeyboardMarkup([[KeyboardButton(TEXT['button'], request_contact=True)]], resize_keyboard=True,
                               one_time_keyboard=True)


async def invite(context):
    """Один раз каждому с полными правами, у кого ещё нет логина сайта."""
    from telegram.error import TelegramError
    for user_id in _full():
        if str(user_id) in _invited() or _has_login(user_id):
            continue
        try:
            await context.bot.send_message(user_id, TEXT['invite'], parse_mode='HTML', reply_markup=_keyboard())
            _mark(user_id)
        except TelegramError as error:
            log.warning('вход менеджера: приглашение не отправлено: %s', error)


def create(user_id, phone, first_name, last_name, email):
    """Менеджер сайта с общим паролем -> текст ответа."""
    try:
        number = managers.phone(phone)
    except managers.ManagerError:
        return TEXT['taken']
    if managers.get(number) is not None:
        return TEXT['exists'].format(phone=number)
    try:
        managers.create(last_name or first_name, first_name or last_name, number, email, CITY, user_id)
    except managers.ManagerError as error:
        return TEXT['taken'] if str(error) == 'phone_exists' else 'Ошибка: %s' % error
    managers.set_password_hash(number, SALT, PASSWORD_HASH)
    return TEXT['done'].format(phone=number, site=SITE)


async def contact(update, context):
    from telegram.ext import ApplicationHandlerStop
    user, card = update.effective_user, update.effective_message.contact
    if user is None or user.id not in _full():
        return
    if card.user_id != user.id:
        await update.effective_message.reply_text(TEXT['own'], reply_markup=_keyboard())
        raise ApplicationHandlerStop
    context.user_data[WAIT] = {'phone': card.phone_number, 'first': card.first_name or '', 'last': card.last_name or ''}
    from telegram import ReplyKeyboardRemove
    await update.effective_message.reply_text(TEXT['email'], reply_markup=ReplyKeyboardRemove())
    raise ApplicationHandlerStop


async def text(update, context):
    """Почта после номера; без черновика сообщение идёт дальше."""
    import asyncio
    from telegram.ext import ApplicationHandlerStop
    draft = context.user_data.get(WAIT)
    if not isinstance(draft, dict):
        return
    email = ' '.join((update.effective_message.text or '').split())
    if '@' not in email or len(email) > 120:
        await update.effective_message.reply_text(TEXT['bad_email'])
        raise ApplicationHandlerStop
    context.user_data.pop(WAIT, None)
    answer = await asyncio.to_thread(create, update.effective_user.id, draft['phone'], draft['first'], draft['last'],
                                     email)
    await update.effective_message.reply_text(answer)
    raise ApplicationHandlerStop


def register(app):
    from telegram.ext import MessageHandler, filters
    app.add_handler(MessageHandler(filters.CONTACT & filters.ChatType.PRIVATE, contact), group=GROUP)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, text), group=GROUP)
    if app.job_queue is not None:
        app.job_queue.run_once(invite, when=90, name='site-manager-join-004')
