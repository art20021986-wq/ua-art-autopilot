"""Кабинет менеджера на сайте (AUTOSEARCH-004, владелец 29.11): ответы /api/auction/alerts* для вошедшего логина.

ua_auction_web проверяет вход, Origin и JSON и передаёт сюда (action, данные, вошедший логин):
  GET  alerts          -> только менеджеру сайта: общая база клиентов (кто добавил, телефон, ник, группа Telegram,
                          ссылка-приглашение, отправлено авто, 👍, вопросы), запросы, «📊 Статистика», списки для формы
  POST alerts/client   {name, phone, nick, auctions, условия} -> новый клиент и его первый запрос одним действием
  POST alerts/add      {contact_id, auctions, условия}    -> ещё один запрос клиенту (до 10)
  POST alerts/delete   {id}                               -> удалить запрос
  POST alerts/group    {id}                               -> ссылка «📲 Підключити Telegram-групу» (одноразовый код)
  POST alerts/check    {nick}                             -> «🔎 Перевірити»: есть ли в Telegram аккаунт с этим ником
  POST alerts/ai       {text, photo}                      -> «🤖 ИИ-пошук»: параметры запроса по пожеланию/фото
  GET  alerts/ref      -> REFERRAL-001: клиенту — его приглашения друзей и заработок ($100 за первое авто друга)
  POST alerts/ref_invite {surname, name, phone, nick} -> пригласить друга: ссылка-приглашение на 7 дней
  POST alerts/ref_paid {id} -> REFERRAL-001: владелец отметил «$100 виплачено» по другу
  POST alerts/seen     {lot, title}                       -> вошедший клиент открыл лот на korea.html (учёт просмотров)
  POST alerts/tgcode   {phone}                            -> «📱 Робочий Telegram»: код в Telegram рабочего аккаунта
  POST alerts/tglogin  {code, password}                   -> «✅ Підключити» рабочий аккаунт (AUTOSEARCH-006)
Рабочий аккаунт подключён — «Створити клієнта» сам создаёт группу клиента (ua_work_tg); не вышло — как раньше, ссылка
«📲 Підключити Telegram-групу».
Управляющим (ua_site_roles: владелец и управляющий CRM) — ещё «👥 Команда» и «🔑 кто кому выдал вход» (AUTOSEARCH-008);
остальные менеджеры этого не получают.
Управляющим ещё — список клиентов с логином; POST alerts/mirror {phone} — кабинет клиента тем же ответом, что видит
клиент; POST alerts/future {phone, future} — «Ваш майбутній автомобіль» (CABINET-MIRROR-001).
CABINET-FIX-001 (владелец 30.11, картинка 1): «📊 Статистика» и «📱 Робочий Telegram» в кабинете больше нет; поиски,
выбор авто и группы по ссылке — только владельцу (Олег — без автопоиска, и от лица владельца тоже: права — по
настоящему входу, acting_by); управляющим — «👥 Люди» (сотрудники и клиенты, вход от лица) и журнал входов от лица.
«Як бачить клієнт» (alerts/mirror) заменён входом от лица (ua_auction_web «as»); alerts/future — управляющему,
вошедшему от лица клиента.
Этап 2 (владелец 30.11, картинка 2): «🔎 Автопідбір» — автопокупка владельца: POST alerts/buy {group, nicks, условия}
— группа с названием и до 5 @ников, сама создаётся рабочим аккаунтом (не подключён — ссылка «📲 Підключити»); ещё авто в
ту же группу — alerts/add. Олег от лица владельца ведёт её тоже («Да, Олег тоже, да, может»), сам по себе — нет. Прежняя
форма «➕ Новий клієнт і запит» убрана (клиентов приглашают на этапе 3).
Этап 3 (владелец 30.11, картинки 3, 4): «➕ Новий клієнт» у управляющих (владелец и Олег) — POST alerts/invite
{surname, name, phone, nick, kind: wholesale|retail, search_limit} -> ссылка kabinet.html?i=<код> на 7 дней; клиент
входит через Google (ua_auction_web «google»). В «🗂 Клієнти та групи» — опт/роздріб и кто ещё не вошёл.
Клиента с ником создаём только если ник есть в Telegram (владелец 29.11: «чтобы мы с воздухом группу не создали»).
INVITE-PHONE-001 (владелец 06.12): нет ника — в поле Telegram можно вставить номер (с пробелами, как скопирован); без
ника номер проверяется в Telegram рабочим аккаунтом до выдачи ссылки («tg_missing» — номера нет в Telegram).
Владелец 29.11: «объедини… в одну систему, чтобы и он входил под ключом одним, и я входил под ключом одним» — все
менеджеры сайта (ua_site_managers) видят и ведут всех клиентов. Только стандартная библиотека.
"""
import unicodedata

import ua_lot_ai as ai
import ua_lot_alerts as alerts
import ua_lot_sources as sources
import ua_tg_nick as nicks
import ua_site_roles as roles
import ua_work_tg as work

REVIEW = 'https://g.page/r/CWGxIufFnrBdEBM/review'  # отзывы UA ART в Google (как CRM-REVIEW-LINK-001)

GET = ('alerts', 'alerts/ref')
POST = ('alerts/invite', 'alerts/client_edit', 'alerts/buy', 'alerts/add', 'alerts/delete', 'alerts/group', 'alerts/check', 'alerts/ai', 'alerts/seen',
        'alerts/tgcode', 'alerts/tglogin', 'alerts/future', 'alerts/my_add', 'alerts/my_edit', 'alerts/my_delete',
        'alerts/my_notifications', 'alerts/my_seen', 'alerts/ref_invite', 'alerts/ref_paid')
# CABINET-FIX-001: только владельцу (и не от чужого лица): поиски, выбор авто, группы, рабочий аккаунт
OWNER_ONLY = ('alerts/ref_paid', 'alerts/buy', 'alerts/add', 'alerts/delete', 'alerts/group', 'alerts/check', 'alerts/ai',
              'alerts/tgcode', 'alerts/tglogin')
BOT = 'UA_artcompany_LLC_bot'
# права бота в группе клиента (core.telegram.org/api/links: startgroup … &admin=): название и фото, закреп, приглашения
RIGHTS = 'change_info+pin_messages+invite_users'


def group_link(code):
    return 'https://t.me/%s?startgroup=%s&admin=%s' % (BOT, code, RIGHTS)


def options(lots):
    """Списки для формы по опубликованным лотам: марки с моделями, годы, топливо, цвета."""
    makers = {}
    for lot in lots:
        if lot['maker'] and lot['title']:
            makers.setdefault(lot['maker'], set()).add(lot['title'])
    return {'makers': {maker: sorted(titles) for maker, titles in sorted(makers.items())},
            'years': sorted({lot['year'] for lot in lots if lot['year']}),
            'fuels': [f for f in alerts.FUELS if any(lot['fuel'] == f for lot in lots)],
            'colors': [c for c in alerts.COLORS if any(lot['color'] == c for lot in lots)],
            'auctions': [a for a in alerts.AUCTIONS if any(lot['country'] == a for lot in lots)]}


def _names():
    import ua_site_managers as managers
    return {m['phone']: m['name'] for m in managers.all_managers()}


SITE = 'https://www.uaart.com.ua'


def _invite(data, user):
    """«➕ Новий клієнт»: приглашение (только управляющим; Олег — да) -> ссылка."""
    import ua_client_invite as invites
    actor = user.get('acting_by') or user
    if not roles.is_admin(actor['phone']):
        return '403 Forbidden', {'error': 'admin'}
    nick, number = str(data.get('nick') or '').strip(), alerts.phone(data.get('phone'))
    bare = ''.join(ch for ch in nick if unicodedata.category(ch) != 'Cf').strip()
    if bare[:1].isdigit() or bare[:1] == '+':  # INVITE-PHONE-001: в поле Telegram — номер телефона
        try:
            tg_phone = alerts.phone(nick)
        except alerts.AlertError:
            raise alerts.AlertError('nick') from None
        if number and tg_phone != number:
            raise alerts.AlertError('tg_other')
        number, nick = tg_phone, ''
    if not number:
        raise alerts.AlertError('phone')
    if nick and not nicks.check(nick)['exists']:
        raise alerts.AlertError('nick_missing')
    if not nick and not work.has_telegram('%s %s' % (data.get('name') or '', data.get('surname') or ''), number):
        raise alerts.AlertError('tg_missing')  # владелец 06.12: без ника Telegram проверяется по номеру до ссылки
    value = dict(data, phone=number, nick=alerts.nick(nick) or '')
    try:
        code = invites.create(value, user['phone'])
    except invites.InviteError as error:
        return '400 Bad Request', {'error': str(error)}
    return '200 OK', _state(user, {'invite': {'url': SITE + '/video/kabinet.html?i=' + code, 'days': invites.CODE_DAYS}})


def _client_edit(data, user):
    """Макет 83: Опт/Роздріб и «Скільки автопідборів можна» клиента — управляющим (владелец и Олег)."""
    import ua_auction_clients as store
    import ua_client_future as future
    import ua_client_invite as invites
    actor = user.get('acting_by') or user
    if not roles.is_admin(actor['phone']):
        return '403 Forbidden', {'error': 'admin'}
    try:
        client = store.get(str(data.get('phone') or ''))
    except store.ClientError:
        client = None
    target = user if user.get('role') != 'manager' else None  # «✏ Змінити» из кабинета клиента
    if client is None and target is None:
        return '404 Not Found', {'error': 'client'}
    phone, who = (client or target)['phone'], '%s %s' % (actor['name'], actor['surname'])
    try:
        if data.get('kind'):
            invites.set_kind(phone, data['kind'], who)
        if data.get('search_limit') not in (None, ''):
            future.save(phone, dict(future.get(phone) or {}, search_limit=data['search_limit']), who)
    except (invites.InviteError, future.FutureError) as error:
        return '400 Bad Request', {'error': str(error)}
    if target is not None:
        import ua_auction_web as site
        return '200 OK', dict(site._cabinet(target), kind=invites.kinds().get(phone, ''))
    return '200 OK', _state(user)


def autosearch(user):
    """Автоподбор и выбор авто: кабинет владельца — он сам или управляющий от его лица (Олег сам по себе — нет)."""
    actor = user.get('acting_by') or user
    return roles.is_owner(user['phone']) and roles.is_admin(actor['phone'])


def _state(user, extra=None):
    import ua_cab_people as cab
    names = _names()
    people = alerts.contacts()
    counts, liked = alerts.posted_counts(), alerts.likes()
    stats = alerts.cabinet_stats()
    every = alerts.requests()
    by_client = {}
    for request in every:
        by_client.setdefault(request['contact_id'], []).append(request)
    empty = {'sent': 0, 'last': '', 'likes': 0, 'questions': 0, 'open': 0}
    clients = []
    for c in [c for c in people if not alerts.is_purchase(c)]:
        numbers = stats['clients'].get(c['id'], empty)
        clients.append({'id': c['id'], 'name': c['name'], 'phone': c['phone'] or '', 'nick': c['nick'] or '',
                        'added_by': names.get(c['manager_phone'], ''), 'created': c['created_at'][:10],
                        'group': c['chat_title'] if c['chat_id'] else '', 'invite': c['invite_link'] if c['chat_id'] else '',
                        'review': 'clicked' if c['review_clicked_at'] else c['review_asks'],
                        **numbers})
    idle = set(stats['idle_requests'])
    import ua_client_invite as invites
    kinds = invites.kinds()
    import ua_client_future as future
    for row in clients:
        row['kind'] = kinds.get(row['phone'], '')
        row['limit'] = future.search_limit(row['phone']) if row['phone'] else 0
    value = {'manager': cab.full_name(user), 'role': roles.label(user['phone']), 'clients': clients,
             'autosearch': autosearch(user)}
    if value['autosearch']:  # форма и запросы — только владельцу
        value['work_tg'] = work.status()  # блок подключения рабочего Telegram — пока не подключён (владелец 30.11: «ок»)
        value.update(limit=alerts.MAX_REQUESTS, ai=ai.available(), options=options(sources.lots()),
                     requests=[{'id': r['id'], 'contact': c['id'], 'client_name': c['name'], 'criteria': r['criteria'],
                                'sent': counts.get(r['id'], 0), 'likes': liked.get(r['id'], []), 'idle': r['id'] in idle}
                               for c in people for r in by_client.get(c['id'], [])],
                     groups=[{'id': c['id'], 'title': c['name'], 'members': alerts.members(c['id']),
                              'group': c['chat_title'] if c['chat_id'] else '',
                              'invite': c['invite_link'] if c['chat_id'] else '',
                              'cars': [r['id'] for r in by_client.get(c['id'], [])]}
                             for c in people if alerts.is_purchase(c)])
    if value['autosearch']:  # REFERRAL-001 этап 2: «🎁 Рекомендації» — только владельцу (деньги)
        import ua_referrals as referrals
        value['referrals'] = referrals.owner_summary()
    if roles.is_admin(user['phone']):  # AUTOSEARCH-008: только владельцу и управляющему
        value['admin'] = {'team': _team(people, every), 'issued': roles.journal(), 'invites': invites.pending(),
                          'staff': cab.staff(hide={user['phone'], (user.get('acting_by') or user)['phone']}),
                          'people': cab.clients(own=(user.get('acting_by') or user)['phone']),  # SELF-CLIENT-001
                          'act_as': cab.journal()}
    value.update(extra or {})
    return value


def _team(people, every):
    """«👥 Команда» для управляющих: по каждому менеджеру сайта — клиенты, запросы, группы, последний вход."""
    import datetime
    import ua_site_login_note as note
    import ua_site_managers as managers
    logins = note._json(note.LOGINS)
    rows = []
    for m in managers.all_managers():
        mine = [c for c in people if c['manager_phone'] == m['phone']]
        at = (logins.get(m['phone']) or {}).get('at')
        rows.append({'name': ' '.join(x for x in (m['name'], m['surname']) if x and x != 'UA ART'),
                     'clients': len(mine), 'groups': sum(1 for c in mine if c['chat_id']),
                     'requests': sum(1 for r in every if r.get('manager_phone') == m['phone']),
                     'login': datetime.datetime.fromtimestamp(at, note.KYIV).strftime('%d.%m') if at else '',
                     'blocked': bool(m.get('blocked'))})
    return sorted(rows, key=lambda r: (-r['clients'], r['name']))


def _limit(contact_id):
    """CABINET-MIRROR-001: сколько поисков авто можно клиенту — управляющие задают каждому (1–10)."""
    import ua_client_future as future
    client = alerts.contact(contact_id)
    if client and client['phone'] and len(alerts.requests(contact_id=client['id'])) >= future.search_limit(client['phone']):
        raise alerts.AlertError('limit')


def _future(data, user):
    """«✏ Авто клієнта»: управляющий, вошедший от лица клиента, сохраняет его будущее авто; ответ — кабинет клиента."""
    import ua_auction_web as site
    import ua_client_future as future
    actor = user.get('acting_by')
    if user.get('role') == 'manager' or not actor or not roles.is_admin(actor['phone']):
        return '403 Forbidden', {'error': 'admin'}
    try:
        future.save(user['phone'], data.get('future') or {}, '%s %s' % (actor['name'], actor['surname']))
    except future.FutureError as error:
        return '400 Bad Request', {'error': 'future_' + str(error)}
    return '200 OK', site._cabinet(user)


def _mine(action, data, user):
    """CLIENT-SEARCH-001 (владелец 01.12, макет 91 «да»); CABINET-SEARCH-V2 (владелец 11.12): клиент сам создаёт,
    редагує и удаляет свои поиски в пределах числа, которое ему разрешили управляющие; запрос — в его группе, у
    менеджера, который его добавил. При редактировании id и история «надіслано» сохраняются. Ответ — его кабинет."""
    import ua_auction_web as site
    if user.get('role') == 'manager':
        return '403 Forbidden', {'error': 'client'}
    contact = alerts.contact_of(user['phone'])
    if contact is None:
        return '400 Bad Request', {'error': 'no_group'}
    if action == 'alerts/my_add':
        _limit(contact['id'])
        alerts.add_request(contact['manager_phone'], contact['id'], data)
    else:
        own = {r['id'] for r in alerts.requests(contact_id=contact['id'])}
        if int(data['id']) not in own:
            return '403 Forbidden', {'error': 'request'}
        if action == 'alerts/my_edit':
            alerts.update_request(int(data['id']), data)
        else:
            alerts.delete_request(int(data['id']))
    return '200 OK', site._cabinet(user)


def _my_notify(action, data, user):
    """CABINET-NOTIFICATIONS-001 (владелец 14.12): графа «Сповіщення» в кабинете клиента.
    my_notifications — лента авто (те же, что в Telegram-группе) + метка прочтения для счётчика «нові»;
    my_seen — клиент открыл графу, лента помечается прочитанной. Клиент опознаётся по вошедшему логину."""
    if user.get('role') == 'manager':
        return '403 Forbidden', {'error': 'client'}
    contact = alerts.contact_of(user['phone'])
    if contact is None:
        return '400 Bad Request', {'error': 'no_group'}
    if action == 'alerts/my_seen':
        alerts.mark_notify_seen(contact['id'])
    return '200 OK', {'notifications': alerts.notifications(contact['id']),
                      'seen_at': alerts.notify_seen_at(contact['id'])}


def _referral(action, data, user):
    """REFERRAL-001 (макет 93 «да»): «🎁 Запросіть друга» — у клиента; ответ — только его приглашения и заработок."""
    import ua_client_invite as invites
    import ua_referrals as referrals
    if user.get('role') == 'manager':
        return '403 Forbidden', {'error': 'client'}
    extra = {}
    if action == 'alerts/ref_invite':
        try:
            code = referrals.invite(user['phone'], data)
        except (referrals.ReferralError, invites.InviteError) as error:
            return '400 Bad Request', {'error': 'ref_' + str(error)}
        extra['invite'] = {'url': SITE + '/video/kabinet.html?i=' + code, 'days': invites.CODE_DAYS}
    return '200 OK', dict(referrals.of_client(user['phone']), **extra)


def cab_name(user):
    import ua_cab_people as cab
    return cab.full_name(user)


def review_redirect(token):
    """GET /api/auction/r/<токен> из просьбы об отзыве: отметить переход и отправить на отзывы Google (без входа)."""
    alerts.review_clicked(token)
    return '302 Found', {}, [('Location', REVIEW)]


def handle(action, data, user):
    """(статус, тело) для вошедшего логина; всё, кроме учёта просмотров, — только менеджеру сайта."""
    try:
        if action == 'alerts/seen':
            alerts.record_view(user['phone'], data['lot'], data.get('title', ''))
            return '200 OK', {'ok': True}
        if action == 'alerts/future':  # CABINET-FIX-001: от лица клиента
            return _future(data, user)
        if action in ('alerts/ref', 'alerts/ref_invite'):  # REFERRAL-001: приглашения друзей — у клиента
            return _referral(action, data, user)
        if action in ('alerts/my_add', 'alerts/my_edit', 'alerts/my_delete'):  # CLIENT-SEARCH-001/-V2: поиски клиента — им самим
            return _mine(action, data, user)
        if action in ('alerts/my_notifications', 'alerts/my_seen'):  # CABINET-NOTIFICATIONS-001: графа «Сповіщення» клиента
            return _my_notify(action, data, user)
        if action == 'alerts/client_edit' and user.get('role') != 'manager':  # «✏ Змінити» в кабинете клиента
            return _client_edit(data, user)
        if user.get('role') != 'manager':
            return '403 Forbidden', {'error': 'manager'}
        if action == 'alerts/invite':
            return _invite(data, user)
        if action == 'alerts/client_edit':
            return _client_edit(data, user)
        if action in OWNER_ONLY and not autosearch(user):  # CABINET-FIX-001: Олег авто не выбирает
            return '403 Forbidden', {'error': 'owner'}
        me, extra = user['phone'], {}
        if action == 'alerts/check':
            return '200 OK', nicks.check(data.get('nick'))
        if action == 'alerts/ai':
            makers = options(sources.lots())['makers']
            return '200 OK', {'suggest': ai.suggest(me, data.get('text'), data.get('photo'), makers)}
        if action == 'alerts/buy':  # CABINET-FIX-001: группа автопокупки владельца
            handles = [str(x or '').strip() for x in data.get('nicks') or [] if str(x or '').strip()]
            missing = [h for h in handles if not nicks.check(h)['exists']]
            if missing:
                return '400 Bad Request', {'error': 'nick_missing', 'nicks': missing}
            client, _ = alerts.add_group(me, data.get('group'), handles, data)
            code = alerts.link_code(client)
            if work.connected():  # группу создаёт рабочий аккаунт, бот привяжет её по коду
                try:
                    extra['made'] = work.create_group(alerts.contact(client), code, alerts.members(client))
                except work.WorkError as error:
                    extra['made_error'] = str(error)
            if 'made' not in extra:
                extra['link'] = {'id': client, 'url': group_link(code)}
        elif action == 'alerts/ref_paid':  # REFERRAL-001: «✅ Позначити виплаченим»
            import ua_referrals as referrals
            referrals.mark_paid(int(data['id']), cab_name(user))
        elif action == 'alerts/tgcode':
            work.send_code(data.get('phone'))
        elif action == 'alerts/tglogin':
            work.sign_in(data.get('code'), data.get('password'))
        elif action == 'alerts/add':
            _limit(data['contact_id'])
            alerts.add_request(me, data['contact_id'], data)
        elif action == 'alerts/delete':
            alerts.delete_request(data['id'])
        elif action == 'alerts/group':
            extra['link'] = {'id': int(data['id']), 'url': group_link(alerts.link_code(data['id']))}
        return '200 OK', _state(user, extra)
    except (alerts.AlertError, ai.AIError, nicks.CheckError, work.WorkError) as error:
        return '400 Bad Request', {'error': str(error)}
    except (KeyError, TypeError, ValueError):
        return '400 Bad Request', {'error': 'request'}
