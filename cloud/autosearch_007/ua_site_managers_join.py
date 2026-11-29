"""Вход владельца и управляющего в кабинет менеджера сайта (AUTOSEARCH-004, владелец 29.11: «просто сюда мне пришли
одинаковый пароль мне и Олегу», «да» на способ «📱 Отправить мой номер»).

Одна ответственность — завести логин менеджера сайта людям с полными правами CRM (ua_full_access: «Владелец» и
«Управляющий администратор») без ручного ввода: CRM-бот один раз пишет каждому в личку с кнопкой «📱 Отправить мой
номер» (KeyboardButton request_contact — номер приходит прямо от Telegram и только свой), затем спрашивает почту (её
требует логин, как у клиента) и создаёт менеджера (ua_site_managers) с общим паролем, который владелец получил в чате
Claude. Пароль в коде не хранится — только соль и scrypt-хэш (как у всех логинов сайта); телефоны — только на сервере.
Новый менеджер (владелец 29.11: «Александру тоже вход, как Олегу»): человек с полными правами присылает боту контакт
(📎 → «Контакт») → «✅ Создать» → почта → логин менеджера с тем же общим паролем. Telegram id каждого менеджера
(из контакта) — в manager_telegram.json: позже рабочий аккаунт добавит их в группы клиентов.
Менеджер без CRM (AUTOSEARCH-005, владелец 29.11: «Александр… просто должен заходить и делать свои дела… в бот CRM его
вносить не нужно»): входит на сайт своим номером и общим паролем; вход заводится сам при первом верном вводе. В коде нет
номера — только HMAC-SHA256(ключ = общий пароль, номер): без пароля номер из него не получить (репозиторий открытый).
Отметка «приглашение отправлено» — /home/Carix/auction_clients/manager_invites.json, чтобы перезапуски бота не повторяли.
"""
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path

import ua_site_managers as managers

log = logging.getLogger(__name__)
GROUP = -9050  # своя группа обработчиков: текст и контакт без черновика проходят дальше без изменений
WAIT = 'site_manager_join'
INVITES = Path('/home/Carix/auction_clients/manager_invites.json')
TELEGRAM = Path('/home/Carix/auction_clients/manager_telegram.json')  # телефон менеджера -> Telegram id
SITE = 'https://www.uaart.com.ua/video/kabinet.html'
CITY = 'Киев'
# общий пароль владельца и управляющего (сгенерирован 29.11, передан владельцу в чате): соль и scrypt-хэш
SALT = bytes.fromhex('2394c6519a157e4d4c390d16a91eb6e3')
PASSWORD_HASH = bytes.fromhex('88fff655a1fe01b7786d3600298e1a067910dea0783fefe589595ce89d58b90d')
# менеджеры сайта без CRM: HMAC-SHA256(общий пароль, номер +380…) -> имя (владелец 29.11)
PREAPPROVED = {'8fc6acecef1addace342f850319f51ffe36ee543817fe3824570188291a6cfad': 'Александр',
               # AUTOSEARCH-007 (владелец 29.11: «Давай, как ты сделал»): вход владельца без CRM-бота
               '3262b1735270f46424830e662e336bb368440f432caddd6d5a718738b280e4be': 'Артём'}
NO_SURNAME, NO_EMAIL = 'UA ART', '—@—'  # фамилию и почту такой менеджер не указывал
TEXT = {
    'invite': ('🔑 <b>Вход в «🔎 Автопошук для клієнтів» на сайте</b>\nКлиенты, запросы и группы Telegram ведутся на сайте. '
               'Нажмите кнопку ниже — бот получит ваш номер (это ваш логин) и спросит почту.'),
    'button': '📱 Отправить мой номер',
    'email': 'Номер получен. Напишите вашу почту (например, name@gmail.com):',
    'bad_email': 'Почта должна содержать «@». Напишите ещё раз:',
    'done': ('✅ Вход готов.\nЛогин: {phone}\nПароль — тот, что прислал Claude в чате.\n'
             'Вход: {site} → «Вхід для клієнтів» → «Мій кабінет» → «🔎 Автопошук для клієнтів».'),
    'exists': '✅ У вас уже есть вход на сайт. Логин: {phone}',
    'taken': 'Этот номер уже занят на сайте клиентом. Напишите Claude — разберётся.',
    'other': 'Создать вход менеджера на сайте для {name} ({phone})?',
    'other_email': 'Напишите почту {name} (например, name@gmail.com):',
    'other_done': ('✅ Вход для {name} готов.\nЛогин: {phone}\nПароль — общий, тот, что прислал Claude. Перешлите ему '
                   'пароль и ссылку: {site} → «Вхід для клієнтів» → «Мій кабінет» → «🔎 Автопошук для клієнтів».'),
    'no_telegram': 'У этого контакта нет Telegram — вход всё равно можно создать.',
    'cancelled': 'Отменено.',
}


def _invited():
    return _json(INVITES)


def _mark(user_id):
    value = _invited()
    value[str(user_id)] = True
    _save(INVITES, value)


def _full():
    import ua_full_access
    return ua_full_access.ids()


def _json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _save(path, value):
    temporary = path.with_suffix('.tmp')
    temporary.write_text(json.dumps(value), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, path)


def remember_telegram(phone, telegram_id):
    """Telegram id менеджера (для групп клиентов); без id — ничего."""
    if telegram_id:
        value = _json(TELEGRAM)
        value[phone] = int(telegram_id)
        _save(TELEGRAM, value)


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


def preapproved(phone, password):
    """Первый вход менеджера без CRM: верный общий пароль и номер из PREAPPROVED -> запись менеджера (создаётся один раз),
    иначе None. Записи с общим паролем — как у владельца и управляющего."""
    try:
        number = managers.phone(phone)
    except managers.ManagerError:
        return None
    secret = str(password).encode('utf-8')
    if not hmac.compare_digest(hashlib.scrypt(secret, salt=SALT, n=2 ** 14, r=8, p=1, dklen=32), PASSWORD_HASH):
        return None
    name = PREAPPROVED.get(hmac.new(secret, number.encode('utf-8'), hashlib.sha256).hexdigest())
    if name is None or managers.get(number) is not None:
        return None
    try:
        managers.create(NO_SURNAME, name, number, NO_EMAIL, CITY, 0)
    except managers.ManagerError:
        return None  # номер занят клиентом
    managers.set_password_hash(number, SALT, PASSWORD_HASH)
    log.info('вход менеджера без CRM заведён')
    return managers.verify(number, password)


def create(user_id, phone, first_name, last_name, email, telegram_id=None, done=None):
    """Менеджер сайта с общим паролем -> текст ответа. `user_id` — кто создал (CRM), `telegram_id` — сам менеджер."""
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
    remember_telegram(number, telegram_id)
    return (done or TEXT['done']).format(phone=number, site=SITE, name=first_name or last_name)


async def contact(update, context):
    from telegram.ext import ApplicationHandlerStop
    user, card = update.effective_user, update.effective_message.contact
    if user is None or user.id not in _full():
        return
    draft = {'phone': card.phone_number, 'first': card.first_name or '', 'last': card.last_name or '',
             'telegram': card.user_id}
    if card.user_id != user.id:  # контакт другого человека: новый менеджер — после «✅ Создать»
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        context.user_data[WAIT] = dict(draft, other=True, confirmed=False)
        name = ' '.join(x for x in (draft['first'], draft['last']) if x) or draft['phone']
        note = '' if card.user_id else '\n' + TEXT['no_telegram']
        await update.effective_message.reply_text(TEXT['other'].format(name=name, phone=draft['phone']) + note,
                                                  reply_markup=InlineKeyboardMarkup([[
                                                      InlineKeyboardButton('✅ Создать', callback_data='smj:ok'),
                                                      InlineKeyboardButton('✖ Отмена', callback_data='smj:no')]]))
        raise ApplicationHandlerStop
    context.user_data[WAIT] = draft
    from telegram import ReplyKeyboardRemove
    await update.effective_message.reply_text(TEXT['email'], reply_markup=ReplyKeyboardRemove())
    raise ApplicationHandlerStop


async def text(update, context):
    """Почта после номера; без черновика сообщение идёт дальше."""
    import asyncio
    from telegram.ext import ApplicationHandlerStop
    draft = context.user_data.get(WAIT)
    if not isinstance(draft, dict) or (draft.get('other') and not draft.get('confirmed')):
        return
    email = ' '.join((update.effective_message.text or '').split())
    if '@' not in email or len(email) > 120:
        await update.effective_message.reply_text(TEXT['bad_email'])
        raise ApplicationHandlerStop
    context.user_data.pop(WAIT, None)
    answer = await asyncio.to_thread(create, update.effective_user.id, draft['phone'], draft['first'], draft['last'],
                                     email, draft.get('telegram'), TEXT['other_done'] if draft.get('other') else None)
    await update.effective_message.reply_text(answer)
    raise ApplicationHandlerStop


async def button(update, context):
    """«✅ Создать» / «✖ Отмена» под контактом нового менеджера."""
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    draft = context.user_data.get(WAIT)
    if update.effective_user is None or update.effective_user.id not in _full():
        await query.answer('Недостаточно прав', show_alert=True)
        raise ApplicationHandlerStop
    await query.answer()
    if query.data == 'smj:ok' and isinstance(draft, dict) and draft.get('other'):
        draft['confirmed'] = True
        name = draft['first'] or draft['last'] or draft['phone']
        await query.message.reply_text(TEXT['other_email'].format(name=name))
    else:
        context.user_data.pop(WAIT, None)
        await query.message.reply_text(TEXT['cancelled'])
    raise ApplicationHandlerStop


def register(app):
    from telegram.ext import CallbackQueryHandler, MessageHandler, filters
    app.add_handler(MessageHandler(filters.CONTACT & filters.ChatType.PRIVATE, contact), group=GROUP)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.ChatType.PRIVATE, text), group=GROUP)
    app.add_handler(CallbackQueryHandler(button, pattern=r'^smj:(ok|no)$'), group=GROUP)
    if app.job_queue is not None:
        app.job_queue.run_once(invite, when=90, name='site-manager-join-004')
