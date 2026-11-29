"""Вход владельца и управляющего в кабинет менеджера сайта (AUTOSEARCH-004, владелец 29.11: «просто сюда мне пришли
одинаковый пароль мне и Олегу», «да» на способ «📱 Отправить мой номер»).

Одна ответственность — завести логин менеджера сайта людям с полными правами CRM (ua_full_access: «Владелец» и
«Управляющий администратор») без ручного ввода: CRM-бот один раз пишет каждому в личку с кнопкой «📱 Отправить мой
номер» (KeyboardButton request_contact — номер приходит прямо от Telegram и только свой), затем спрашивает почту (её
требует логин, как у клиента) и создаёт менеджера (ua_site_managers) с ЛИЧНЫМ паролем, который бот показывает один раз
(владелец 29.11: «пусть будет у каждого пароль разный»; общего пароля больше нет). Пароли не хранятся нигде открыто —
только соль и scrypt-хэш (как у всех логинов сайта); телефоны — только на сервере.
Новый менеджер: человек с полными правами присылает боту контакт (📎 → «Контакт») → «✅ Создать» → почта → логин с
личным паролем, который бот показывает создавшему (переслать человеку). Telegram id каждого менеджера (из контакта) —
в manager_telegram.json: рабочий аккаунт добавляет их в группы клиентов.
personal(): личный пароль сразу (новый вход или замена пароля) — для установки AUTOSEARCH-007 (владелец и Александр).
Отметка «приглашение отправлено» — /home/Carix/auction_clients/manager_invites.json, чтобы перезапуски бота не повторяли.
"""
import html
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
NO_EMAIL = '—@—'  # почту менеджер, заведённый при установке, не указывал
TEXT = {
    'invite': ('🔑 <b>Вход в «🔎 Автопошук для клієнтів» на сайте</b>\nКлиенты, запросы и группы Telegram ведутся на сайте. '
               'Нажмите кнопку ниже — бот получит ваш номер (это ваш логин) и спросит почту.'),
    'button': '📱 Отправить мой номер',
    'email': 'Номер получен. Напишите вашу почту (например, name@gmail.com):',
    'bad_email': 'Почта должна содержать «@». Напишите ещё раз:',
    'done': ('✅ Вход готов.\nЛогин: {phone}\nПароль: <code>{password}</code>\nПароль показан один раз — сохраните его.\n'
             'Вход: {site} → «Вхід для клієнтів» → «Мій кабінет» → «🔎 Автопошук для клієнтів».'),
    'exists': '✅ У вас уже есть вход на сайт. Логин: {phone}',
    'taken': 'Этот номер уже занят на сайте клиентом. Напишите Claude — разберётся.',
    'other': 'Создать вход менеджера на сайте для {name} ({phone})?',
    'other_email': 'Напишите почту {name} (например, name@gmail.com):',
    'other_done': ('✅ Вход для {name} готов.\nЛогин: {phone}\nПароль: <code>{password}</code>\nПароль показан один раз. '
                   'Перешлите ему логин, пароль и ссылку: {site} → «Вхід для клієнтів» → «Мій кабінет» → '
                   '«🔎 Автопошук для клієнтів».'),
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


def personal(phone, name, surname, telegram_id=None, by='установка'):
    """Личный пароль менеджеру сайта сейчас: нет входа — создать, есть — заменить пароль -> пароль (показать один раз)."""
    number = managers.phone(phone)
    new = managers.get(number) is None
    if new:  # a number that is also an auction client's (the company number) gets a manager login too (AUTOSEARCH-008):
        # the password decides the cabinet — the client's opens the client's, this one the manager's
        import ua_auction_clients as clients
        _, password = clients.create(surname or name, name or surname, number, NO_EMAIL, CITY, 0, managers.DB)
    else:
        password = managers.reset_password(number)
    remember_telegram(number, telegram_id)
    import ua_site_roles
    ua_site_roles.issued(by, ' '.join(x for x in (name, surname) if x and x != 'UA ART'), number,
                         'new' if new else 'password')
    return password


def create(user_id, phone, first_name, last_name, email, telegram_id=None, done=None, by=''):
    """Менеджер сайта с личным паролем -> текст ответа. `user_id` — кто создал (CRM), `telegram_id` — сам менеджер."""
    try:
        number = managers.phone(phone)
    except managers.ManagerError:
        return TEXT['taken']
    if managers.get(number) is not None:
        return TEXT['exists'].format(phone=number)
    try:
        _, password = managers.create(last_name or first_name, first_name or last_name, number, email, CITY, user_id)
    except managers.ManagerError as error:
        return TEXT['taken'] if str(error) == 'phone_exists' else 'Ошибка: %s' % error
    remember_telegram(number, telegram_id)
    import ua_site_roles  # AUTOSEARCH-008: «кто кому выдал вход» в кабинете управляющих
    ua_site_roles.issued(by, ' '.join(x for x in (first_name, last_name) if x), number, 'new')
    return (done or TEXT['done']).format(phone=number, site=SITE, name=html.escape(first_name or last_name),
                                         password=password)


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
                                     email, draft.get('telegram'), TEXT['other_done'] if draft.get('other') else None,
                                     update.effective_user.first_name or '')
    await update.effective_message.reply_text(answer, parse_mode='HTML')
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
