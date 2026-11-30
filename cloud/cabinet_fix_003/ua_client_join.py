"""Клиент по приглашению входит через Google (CABINET-FIX-001 этап 3, картинки 3 и 4).

Одна ответственность — собрать клиента после проверенного входа Google: вход сайта (clients.db; пароль случайный, никому
не выдаётся — входит он только через Google), привязка Google (ua_client_invite), «Скільки автопідборів можна»
(ua_client_future), клиент в общей базе (ua_lot_alerts, без запроса) и его группа «Ім'я · Автоподбор UA ART»
(рабочий аккаунт, если подключён; иначе управляющие подключают её ссылкой из «🗂 Клієнти та групи»).
Повторный вход — login(): только по привязанному аккаунту Google.
"""
import ua_auction_clients as store
import ua_client_invite as invites
import ua_google_id as google
import ua_lot_alerts as alerts

CITY = '—'  # город не спрашиваем (владелец: фамилия, имя, телефон, Telegram)


def join(code, token):
    """Код приглашения и ID-токен Google -> (клиент, {'group': …}). Ошибки — InviteError/GoogleError."""
    identity = google.verify(token)
    invite = invites.get(code)
    if invite is None:
        raise invites.InviteError('invite')
    try:
        store.create(invite['surname'], invite['name'], invite['phone'], identity['email'], CITY, 0)
    except store.ClientError as error:
        if str(error) != 'phone_exists':
            raise invites.InviteError('client_' + str(error)) from None
    client = store.get(invite['phone'])
    if client is None or client['blocked']:
        raise invites.InviteError('blocked')
    invites.use(code, 'google', identity['subject'], identity['email'])
    import ua_client_future as future
    future.save(invite['phone'], dict(future.get(invite['phone']) or {}, search_limit=invite['search_limit']),
                'запрошення')
    contact = alerts.add_contact(invite['created_by'], '%s %s' % (invite['name'], invite['surname']), invite['phone'],
                                 invite['nick'])
    return client, group(contact)


def group(contact_id):
    """Группа клиента рабочим аккаунтом; не подключён или не вышло — {'made': False} (подключат управляющие)."""
    import ua_work_tg as work
    row = alerts.contact(contact_id)
    if row['chat_id'] or not work.connected():
        return {'made': bool(row['chat_id'])}
    try:
        made = work.create_group(row, alerts.link_code(contact_id))
    except work.WorkError:
        return {'made': False}
    return {'made': True, 'invite': made['invite']}


def login(token):
    """Повторный вход клиента через Google -> клиент или None (аккаунт не привязан или вход закрыт)."""
    identity = google.verify(token)
    phone = invites.phone_of('google', identity['subject'])
    client = store.get(phone) if phone else None
    return client if client and not client['blocked'] else None
