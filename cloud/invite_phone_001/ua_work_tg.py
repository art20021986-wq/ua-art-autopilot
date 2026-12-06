"""Рабочий Telegram UA ART (AUTOSEARCH-006, владелец 29.11: «2. Да», макет 51-AUTOSEARCH6-MOCKUP.png «да»).

Одна ответственность — аккаунт Telegram компании (не бот): боты не могут создавать группы (core.telegram.org/bots/faq),
поэтому группу клиента создаёт этот аккаунт через MTProto (Telethon — тот же, что уже разрешён владельцем для BIG-VIDEO).
- подключение из кабинета: номер -> send_code (код приходит в Telegram аккаунта) -> sign_in кодом и облачным паролем
  (если он установлен). Код вводится только на сайте: пересланный в чат код Telegram блокирует;
- create_group: messages.createChat «Автоподбор авто · UA ART · имя» с менеджерами сайта (по их номерам из managers.db,
  contacts.importContacts), клиентом (по @нику или номеру) и ботом @UA_artcompany_LLC_bot; бот — администратор группы;
  затем аккаунт пишет в группу «/start@бот <код>» — бот привязывает группу к клиенту и оформляет её, как по ссылке
  «📲 Підключити Telegram-групу». Кого Telegram не дал добавить (настройки приватности) — тем ссылка-приглашение.
Сессия аккаунта — строка StringSession в файле 600 на сервере (не в репозитории); api_id/api_hash — telegram_api.txt.
"""
import asyncio
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time

HOME = Path('/home/Carix')
VENDOR = HOME / 'vendor' / 'telethon'  # pip install --target при установке пакета (telethon==1.46.0, pyaes, rsa)
STORE = HOME / 'auction_clients' / 'work_telegram.json'
API_FILE = HOME / 'telegram_api.txt'
BOT = 'UA_artcompany_LLC_bot'
PENDING = 600  # секунд действует отправленный код
TIMEOUT = 60  # секунд на одно действие с Telegram


class WorkError(Exception):
    pass


def _telethon():
    if str(VENDOR) not in sys.path:
        sys.path.insert(0, str(VENDOR))
    import telethon
    return telethon


def _api():
    try:
        lines = [x.strip() for x in API_FILE.read_text(encoding='utf-8').splitlines() if x.strip()]
    except OSError:
        raise WorkError('tg_failed')
    if len(lines) != 2 or not lines[0].isdigit() or not re.fullmatch(r'[0-9a-f]{32}', lines[1]):
        raise WorkError('tg_failed')
    return int(lines[0]), lines[1]


def _load():
    try:
        value = json.loads(STORE.read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(value):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(dir=STORE.parent, prefix='.work-tg-')
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            json.dump(value, handle)
        os.chmod(name, 0o600)
        os.replace(name, STORE)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def status():
    """Для кабинета: подключён ли аккаунт (и его имя), ждёт ли код."""
    value = _load()
    pending = value.get('pending') or {}
    return {'connected': bool(value.get('session')), 'name': value.get('name', ''),
            'pending': bool(pending) and pending.get('until', 0) > time.time(),
            'password': bool(pending.get('password'))}


def connected():
    return bool(_load().get('session'))


def _client(session=''):
    _telethon()
    from telethon import TelegramClient
    from telethon.sessions import StringSession
    api_id, api_hash = _api()
    return TelegramClient(StringSession(session), api_id, api_hash, receive_updates=False)


def _errors():
    from telethon import errors
    return ((errors.PhoneNumberInvalidError, 'tg_phone'), (errors.PhoneNumberBannedError, 'tg_phone'),
            (errors.PhoneCodeInvalidError, 'tg_code'), (errors.PhoneCodeExpiredError, 'tg_expired'),
            (errors.PasswordHashInvalidError, 'tg_password_bad'), (errors.FloodWaitError, 'tg_flood'),
            (errors.RPCError, 'tg_failed'))


def _run(work):
    """Одно действие с Telegram в своём цикле asyncio (веб-приложение синхронное) -> результат или WorkError."""
    async def bounded():
        return await asyncio.wait_for(work(), TIMEOUT)
    try:
        return asyncio.run(bounded())
    except WorkError:
        raise
    except Exception as error:
        for kind, code in _errors():
            if isinstance(error, kind):
                raise WorkError(code)
        raise WorkError('tg_failed')


def _name(user):
    return ' '.join(x for x in (user.first_name, user.last_name) if x) or ('@' + user.username if user.username else '')


def send_code(phone):
    """Шаг 1: код в Telegram рабочего аккаунта; сессия и phone_code_hash ждут шага 2 (PENDING секунд)."""
    import ua_lot_alerts as alerts
    try:
        number = alerts.phone(phone)
    except alerts.AlertError:
        number = None
    if not number:
        raise WorkError('tg_phone')

    async def work():
        client = _client()
        await client.connect()
        try:
            sent = await client.send_code_request(number)
            return client.session.save(), sent.phone_code_hash
        finally:
            await client.disconnect()
    session, code_hash = _run(work)
    value = _load()
    value['pending'] = {'session': session, 'phone': number, 'hash': code_hash, 'until': time.time() + PENDING}
    _save(value)
    return status()


def sign_in(code, password=''):
    """Шаг 2: код (и облачный пароль, если Telegram его просит) -> аккаунт подключён."""
    value = _load()
    pending = value.get('pending') or {}
    if not pending or pending.get('until', 0) <= time.time():
        raise WorkError('tg_expired')
    code, password = re.sub(r'\D', '', str(code or '')), str(password or '')
    if not pending.get('password') and not code:
        raise WorkError('tg_code')

    async def work():
        from telethon.errors import SessionPasswordNeededError
        client = _client(pending['session'])
        await client.connect()
        try:
            need = bool(pending.get('password'))
            if not need:
                try:
                    user = await client.sign_in(pending['phone'], code, phone_code_hash=pending['hash'])
                except SessionPasswordNeededError:
                    need = True
            if need:
                if not password:
                    return client.session.save(), None
                user = await client.sign_in(password=password)
            return client.session.save(), user
        finally:
            await client.disconnect()
    session, user = _run(work)
    if user is None:  # код верный, нужен облачный пароль
        value['pending'] = dict(pending, session=session, password=True)
        _save(value)
        raise WorkError('tg_password')
    _save({'session': session, 'name': _name(user), 'phone': pending['phone'], 'id': user.id})
    return status()


def _managers():
    """Менеджеры сайта (владелец, Олег…): [(имя, телефон)] без заблокированных."""
    import ua_site_managers as managers
    return [(' '.join(x for x in (m.get('name'), m.get('surname')) if x and x != 'UA ART') or m['phone'], m['phone'])
            for m in managers.all_managers() if not m.get('blocked')]


def has_telegram(name, number):
    """INVITE-PHONE-001: есть ли у номера Telegram — рабочий аккаунт сохраняет номер в контакты (так же, как при создании
    группы) -> True/False. Если человек скрыл поиск по номеру в настройках Telegram — False."""
    value = _load()
    if not value.get('session'):
        raise WorkError('tg_off')

    async def work():
        from telethon import functions, types
        client = _client(value['session'])
        await client.connect()
        try:
            if not await client.is_user_authorized():
                raise WorkError('tg_lost')
            result = await client(functions.contacts.ImportContactsRequest([
                types.InputPhoneContact(client_id=0, phone=number, first_name=str(name)[:64], last_name='UA ART')]))
            return bool(result.users)
        finally:
            await client.disconnect()
    try:
        return _run(work)
    except WorkError as error:
        if str(error) == 'tg_lost':
            _save({})
        raise


def create_group(client_row, code, nicks=()):
    """Группа клиента -> {'title', 'invite', 'missing': [кого не удалось добавить]}; затем бот привяжет её по коду.
    CABINET-FIX-001: группа автопокупки владельца — название как он написал и до 5 @ников участников (`nicks`)."""
    import ua_lot_alerts_telegram as text
    value = _load()
    if not value.get('session'):
        raise WorkError('tg_off')
    title = client_row['name'][:128] if nicks else text.title(client_row['name'])
    people = _managers()
    if client_row.get('phone') and not client_row.get('nick'):
        people.append((client_row['name'], client_row['phone']))

    async def work():
        from telethon import errors, functions, types
        client = _client(value['session'])
        await client.connect()
        try:
            if not await client.is_user_authorized():
                raise WorkError('tg_lost')
            me = await client.get_me()
            found, missing = [], []
            if people:
                result = await client(functions.contacts.ImportContactsRequest([
                    types.InputPhoneContact(client_id=i, phone=number, first_name=name[:64], last_name='UA ART')
                    for i, (name, number) in enumerate(people)]))
                by_client = {item.client_id: item.user_id for item in result.imported}
                users = {user.id: user for user in result.users}
                for i, (name, _) in enumerate(people):
                    user = users.get(by_client.get(i))
                    if user is None:
                        missing.append(name)
                    elif user.id != me.id:
                        found.append((name, user))
            for name, handle in ([(client_row['name'], client_row['nick'])] if client_row.get('nick') else []) + [
                    (handle, handle) for handle in nicks]:
                try:
                    found.append((name, await client.get_entity(handle)))
                except (ValueError, TypeError, errors.RPCError):  # ник сменили после «🔎 Перевірити»
                    missing.append(name)
            bot = await client.get_input_entity(BOT)
            made = await client(functions.messages.CreateChatRequest(
                users=[user for _, user in found] + [bot], title=title))
            updates = getattr(made, 'updates', made)
            chat = updates.chats[0]
            refused = {item.user_id for item in getattr(made, 'missing_invitees', [])}
            missing += [name for name, user in found if user.id in refused]
            await client(functions.messages.EditChatAdminRequest(chat.id, bot, True))
            try:  # владелец: «защита от копирования» — в группе нельзя пересылать и сохранять сообщения
                await client(functions.messages.ToggleNoForwardsRequest(types.InputPeerChat(chat.id), True))
            except errors.RPCError:
                pass
            await client.send_message(types.PeerChat(chat.id), '/start@%s %s' % (BOT, code))
            invite = await client(functions.messages.ExportChatInviteRequest(types.InputPeerChat(chat.id), title='UA ART'))
            return {'title': title, 'invite': invite.link, 'missing': missing}
        finally:
            await client.disconnect()
    try:
        return _run(work)
    except WorkError as error:
        if str(error) == 'tg_lost':  # аккаунт вышел из сессии (завершили сеанс в Telegram) — блок подключения снова виден
            _save({})
        raise
