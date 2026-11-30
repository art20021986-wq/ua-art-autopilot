"""LOGINS-001 (owner 2026-11-30 «да»: «Олег — управляющий, новые пароли мне и Олегу одним сообщением»; «какие-то почты»
— не нужно). Three exact edits of the live ua_site_managers_join.py (= cloud/autosearch_008 copy, hash 9f3ffecd):
1) the invite «📱 Отправить мой номер» goes once more (new mark 'v2:<id>') to every full-access person whose Telegram has
   no site login yet (the owner's is mapped — he is skipped);
2) a person who sends his own number gets the login at once, without an email question;
3) the owners get a copy of that login (owner: «Олега и мне»). Any other text is refused."""
NAME = 'ua_site_managers_join.py'
EDITS = (
    ("""               'Нажмите кнопку ниже — бот получит ваш номер (это ваш логин) и спросит почту.'),""",
     """               'Нажмите кнопку ниже — бот получит ваш номер (это ваш логин) и сразу выдаст вход.'),"""),
    ("""    value[str(user_id)] = True
""",
     """    value['v2:%d' % int(user_id)] = True  # LOGINS-001: the invite once more, without the email question
"""),
    ("""    for user_id in _full():
        if str(user_id) in _invited() or _has_login(user_id):
            continue
""",
     """    mapped = {int(v) for v in _json(TELEGRAM).values()}  # LOGINS-001: a Telegram with a site login is not invited
    for user_id in _full():
        if 'v2:%d' % int(user_id) in _invited() or _has_login(user_id) or int(user_id) in mapped:
            continue
"""),
    ("""    context.user_data[WAIT] = draft
    from telegram import ReplyKeyboardRemove
    await update.effective_message.reply_text(TEXT['email'], reply_markup=ReplyKeyboardRemove())
    raise ApplicationHandlerStop
""",
     """    import asyncio  # LOGINS-001: own number -> the login at once, no email; a copy to the owners
    from telegram import ReplyKeyboardRemove
    answer = await asyncio.to_thread(create, user.id, draft['phone'], draft['first'], draft['last'], NO_EMAIL,
                                     draft['telegram'], None, user.first_name or '')
    await update.effective_message.reply_text(answer, parse_mode='HTML', reply_markup=ReplyKeyboardRemove())
    await _copy_to_owners(context, user.id, ' '.join(x for x in (draft['first'], draft['last']) if x), answer)
    raise ApplicationHandlerStop


async def _copy_to_owners(context, user_id, name, answer):
    from telegram.error import TelegramError
    try:
        import db
        owners = [int(i) for i in db.staff_ids_by_role(db.ROLE_OWNER)]
    except Exception as error:
        log.warning('вход менеджера: владельцы не прочитаны: %s', error)
        return
    for chat in owners:
        if chat == user_id:
            continue
        try:
            await context.bot.send_message(chat, '📋 <b>Копия: вход %s</b>\\n\\n%s' % (html.escape(name), answer),
                                           parse_mode='HTML')
        except TelegramError as error:
            log.warning('вход менеджера: копия владельцу не отправлена: %s', error)
"""),
)


def build(source):
    text = source.decode('utf-8')
    for old, new in EDITS:
        if text.count(old) != 1:
            raise ValueError('EDIT_TARGET:' + NAME)
        text = text.replace(old, new)
    return text.encode('utf-8')
