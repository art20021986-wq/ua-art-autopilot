"""Группы клиентов в клиентском боте @UA_artcompany_LLC_bot (AUTOSEARCH-004, владелец 29.11).

Одна ответственность — Telegram-часть автопоиска (Bot API, python-telegram-bot, который бот уже использует):
- менеджер жмёт в кабинете «📲 Підключити Telegram-групу» = t.me/<бот>?startgroup=<код>&admin=<права>
  (core.telegram.org/api/links): Telegram добавляет бота в выбранную группу администратором, бот получает
  «/start@бот <код>» и привязывает группу к клиенту; затем сам ставит название, фото-логотип, описание, создаёт
  ссылку-приглашение (для Олега и клиента — видна в кабинете), закрепляет приветствие и присылает подходящие авто;
- раз в 10 минут: приветствие новых запросов и каждый новый подходящий лот один раз (не больше SHOWN за раз на запрос,
  пауза между сообщениями — предел Telegram 20 сообщений в минуту в группу);
- бота убрали из группы — группа отвязана; группа стала супергруппой — новый chat_id; «💬 Спросить менеджера» —
  бот отвечает в группе, менеджеры видят вопрос (вопрос учитывается; ответ — следующее сообщение в группе
  другого человека, бот-администратор видит сообщения группы); «👍 Интересно» — отметка видна в кабинете и в группе;
- ночью (22:00–08:00 по Киеву) плановая проверка ничего не присылает — авто придут утром;
- после 15 авто (редкий запрос — раз в 30 дней, если пришло хотя бы 3 авто) — просьба об отзыве с кнопкой «⭐ Оставить отзыв в Google», пока клиент по ней не перейдёт.
BID-CHAT-001 (владелец 01.12, макеты 87/88): в группу автопокупки владельца — только Корея и только с «Ціна до»,
карточкой для ставки (ua_bid_chat).
CLIENT-SEARCH-001 (владелец 01.12, макет 91 «да»): клиент сам создал поиск в кабинете — раз в минуту бот присылает
приветствие и подходящие авто его группе сразу (не ждёт 10 минут); подходящих нет — «⏳ Очікуйте…» с кнопкой
«✏️ Змінити критерії пошуку» (кабинет).
Записи — ua_lot_alerts, лоты — ua_lot_sources, тексты — ua_lot_alerts_telegram. Сбой пишется в журнал и повторяется
в следующий раз; ничего больше бот не меняет.
"""
import asyncio
import hashlib
import json
import logging
import time
from pathlib import Path

import ua_bid_chat as bids
import ua_lot_alerts as alerts
import ua_lot_alerts_telegram as text
import ua_lot_sources as sources

log = logging.getLogger(__name__)
JOB = 'ua-lot-alerts-004'
FRESH_JOB, FRESH = 'ua-lot-alerts-fresh-001', 60  # новые поиски — в течение минуты
INTERVAL = 10 * 60
SHOWN = 10  # новых авто на запрос за один раз; остальные — в следующий раз
PAUSE = 3.5  # секунд между сообщениями в одну группу (≤ 20 в минуту)
START = r'^/start(@\w+)? \S'
ANSWERS = -9051  # своя группа обработчиков: любое сообщение группы проходит дальше без изменений
PHOTO = Path(__file__).resolve().with_name('ua_lot_alerts_photo.jpg')  # логотип UA ART 640×640 — фото группы
# WAIT-REPEAT-001 (владелец 09.12): «поки не знайдено» повторять раз в 7 дней, пока авто не найдено.
WAIT_REPEAT = 7 * 24 * 60 * 60
WAIT_STATE = Path(__file__).resolve().with_name('ua_lot_alerts_wait.json')  # request_id -> время последнего показа (UTC)
# Точечные настройки по клиенту. Ключ — SHA-256 телефона (одностороннее, сам телефон не храним). Пока только Виталик.
_VITALIK_PHONE_SHA256 = '94a00c6e25f3beecbf1c34cf1a044a9efdf939a23aca3de65a24ff1ee2a0747f'
# GREET-VOCATIVE-001 (владелец 09.12): имя в звательном в приветствии (владелец утвердил «Віталію»); остальным — номинатив.
GREET_OVERRIDE = {_VITALIK_PHONE_SHA256: 'Віталію'}
# BRAND-SKIP-001 (владелец 09.12): группу, которую команда оформила сама (имя/фото/описание/состав), при привязке НЕ
# трогаем — пропускаем косметику brand(). Привязка и welcome при этом работают как обычно.
BRAND_SKIP = frozenset({_VITALIK_PHONE_SHA256})
_running = asyncio.Lock()


def _phone_sha(client):
    phone = client.get('phone')
    return hashlib.sha256(str(phone).encode()).hexdigest() if phone else ''


def _greet(client):
    """Имя для приветствия: точечное переопределение по SHA-256 телефона, иначе первое слово имени из карточки."""
    override = GREET_OVERRIDE.get(_phone_sha(client))
    if override:
        return override
    return (str(client.get('name') or '').split() or [''])[0]


def _wait_state():
    """request_id -> время последнего «поки не знайдено» (UTC, эпоха). Лежит рядом с ботом, переживает перезапуск."""
    try:
        return json.loads(WAIT_STATE.read_text(encoding='utf-8'))
    except Exception:
        return {}


def _wait_save(state):
    try:
        tmp = WAIT_STATE.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(state), encoding='utf-8')
        tmp.replace(WAIT_STATE)
    except Exception as error:
        log.warning('автопоиск: ожидание не сохранено: %s', error)


def _wait_seed():
    """Первый запуск (файла ещё нет): уже приветствованные запросы считаем «только что напомненными», чтобы при
    деплое не ушла разом пачка «поки не знайдено». Первое напоминание — через 7 дней. Новые запросы (ещё без
    приветствия) сюда не попадают — им первое «поки не знайдено» уходит как и раньше, вместе с приветствием."""
    if WAIT_STATE.exists():
        return
    try:
        now, state = time.time(), {}
        for client in alerts.linked():
            if alerts.is_purchase(client):
                continue
            for request in alerts.requests(contact_id=client['id']):
                if request['welcomed']:
                    state[str(request['id'])] = now
        _wait_save(state)
    except Exception as error:
        log.warning('автопоиск: начальное состояние ожидания не создано: %s', error)


def _markup(lot, request_id):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, url=url) if url else
                                  InlineKeyboardButton(label, callback_data=data) for label, url, data in row]
                                 for row in text.buttons(lot, request_id)])


async def _try(call, what):
    """Оформление группы: без прав администратора — пропустить (группа всё равно работает)."""
    from telegram.error import TelegramError
    try:
        return await call
    except TelegramError as error:
        log.info('автопоиск: %s не вышло: %s', what, error)
        return None


async def brand(bot, client):
    """Название, фото-логотип, описание и ссылка-приглашение группы клиента.
    BRAND-SKIP-001 (владелец 09.12): группу, которую команда оформила сама, не переоформляем — привязка и welcome идут
    как обычно, но косметику (название/фото/описание/инвайт) пропускаем, чтобы её имя/вид/состав остались как есть."""
    if _phone_sha(client) in BRAND_SKIP:
        return
    chat = client['chat_id']
    name = client['name'][:128] if alerts.is_purchase(client) else text.title(client['name'])  # CABINET-FIX-001
    if await _try(bot.set_chat_title(chat, name), 'название'):
        alerts.set_group(client['id'], title=name)
    if PHOTO.is_file():
        await _try(bot.set_chat_photo(chat, PHOTO.read_bytes()), 'фото')
    await _try(bot.set_chat_description(chat, text.DESCRIPTION), 'описание')
    link = await _try(bot.create_chat_invite_link(chat, name='UA ART'), 'приглашение')
    if link:
        alerts.set_group(client['id'], invite_link=link.invite_link)


async def _greeted(bot, chat):
    """Группе уже пришло приветствие при создании (hello закреплено) — GROUP-HELLO-001."""
    try:
        return (await bot.get_chat(chat)).pinned_message is not None
    except Exception:  # не узнали — приветствие целиком, как раньше
        return False


async def hello(bot, client):
    """GROUP-HELLO-001 (владелец 06.12): группа создана по входу клиента, запросов ещё нет — приветствие картинки 71,
    закреплено; дальше клиент задаёт поиск в кабинете."""
    if alerts.is_purchase(client) or alerts.requests(contact_id=client['id']):
        return False
    message = await bot.send_message(client['chat_id'], text.hello(_greet(client)), parse_mode='HTML',
                                     disable_web_page_preview=True)
    await _try(bot.pin_chat_message(client['chat_id'], message.message_id, disable_notification=True), 'закреп')
    return True


async def deliver(bot, client, lots, sleep=asyncio.sleep):
    """Приветствия и новые подходящие авто в группу одного клиента; -> сколько сообщений отправлено."""
    chat, sent = client['chat_id'], 0
    purchase = alerts.is_purchase(client)
    own = alerts.requests(contact_id=client['id'])
    first = own[0]['id'] if own else None
    now, wait, wait_changed = time.time(), _wait_state(), False
    for request in own:
        rule = request['criteria']
        if not request['welcomed']:
            greeted = request['id'] == first and not purchase and await _greeted(bot, chat)
            message = await bot.send_message(chat, text.welcome(_greet(client), rule, request['id'] == first,
                                                                alerts.is_purchase(client), greeted),
                                             parse_mode='HTML', disable_web_page_preview=True)
            if request['id'] == first:
                await _try(bot.pin_chat_message(chat, message.message_id, disable_notification=True), 'закреп')
            alerts.mark_welcomed(request['id'])
            sent += 1
            await sleep(PAUSE)
        found = [lot for lot in lots if alerts.matches(rule, lot) and (not purchase or bids.eligible(rule, lot))]
        fresh = set(alerts.unposted(request['id'], [lot['key'] for lot in found]))
        new = [lot for lot in found if lot['key'] in fresh]
        if new and not request['welcomed']:
            await bot.send_message(chat, text.found(len(new)), parse_mode='HTML')
            await sleep(PAUSE)
        rid = str(request['id'])  # WAIT-REPEAT-001: «поки не знайдено» — первый раз и далее раз в 7 дней, пока не найдено
        if purchase:
            pass
        elif found:
            if rid in wait:  # авто найдено — напоминания прекращаем
                del wait[rid]
                wait_changed = True
        elif now - wait.get(rid, 0) >= WAIT_REPEAT:  # ещё не присылали или прошло ≥ 7 дней
            from telegram import InlineKeyboardButton, InlineKeyboardMarkup
            await bot.send_message(chat, text.WAIT, reply_markup=InlineKeyboardMarkup(
                [[InlineKeyboardButton(text.CHANGE_BUTTON, url=text.CHANGE_URL)]]))
            wait[rid] = now
            wait_changed = True
            sent += 1
            await sleep(PAUSE)
        for lot in new[:SHOWN]:
            if purchase:
                await bids.send_card(bot, chat, request, lot)
            else:
                await _send_lot(bot, chat, lot, request['id'])
                alerts.record_notification(client['id'], lot)  # CABINET-NOTIFICATIONS-001: то же авто — в графу «Сповіщення» кабинета
            alerts.record_posted(request['id'], [lot['key']])
            sent += 1
            await sleep(PAUSE)
    if wait_changed:
        _wait_save(wait)
    total = 0 if alerts.is_purchase(client) else alerts.review_due(client['id'])  # автопокупке отзыв не нужен
    if total:
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        token = alerts.review_asked(client['id'], total)
        await bot.send_message(chat, text.review(client['name'], total), parse_mode='HTML', reply_markup=
                               InlineKeyboardMarkup([[InlineKeyboardButton(text.REVIEW_BUTTON, url=text.REVIEW_URL % token)]]))
        sent += 1
    return sent


async def _send_lot(bot, chat, lot, request_id):
    from telegram.error import BadRequest
    if lot['photo']:
        try:
            await bot.send_photo(chat, lot['photo'], caption=text.caption(lot), parse_mode='HTML',
                                 reply_markup=_markup(lot, request_id))
            return
        except BadRequest as error:  # фото не скачалось у Telegram — то же без фото
            log.info('автопоиск: фото лота %s: %s', lot['key'], error)
    await bot.send_message(chat, text.caption(lot), parse_mode='HTML', reply_markup=_markup(lot, request_id),
                           disable_web_page_preview=True)


async def _deliver_safe(bot, client, lots):
    from telegram.error import ChatMigrated, Forbidden
    try:
        return await deliver(bot, client, lots)
    except ChatMigrated as error:
        alerts.move_group(client['chat_id'], error.new_chat_id)  # продолжим в следующий раз в новой супергруппе
    except Forbidden:
        alerts.unlink_group(client['chat_id'])  # бота убрали из группы
    return 0


async def check(bot, now=None):
    """Один проход по всем подключённым группам; ночью по Киеву — ничего."""
    if text.quiet(now):
        return 0
    async with _running:
        _wait_seed()  # WAIT-REPEAT-001: при первом запуске мягко засеять состояние — без массовой рассылки при деплое
        lots, sent = sources.lots(), 0
        for client in alerts.linked():
            sent += await _deliver_safe(bot, client, lots)
        return sent


async def fresh(bot, now=None):
    """Группы с новыми (ещё без приветствия) поисками — сразу; ночью по Киеву — утром, как всё."""
    if text.quiet(now):
        return 0
    waiting = [c for c in alerts.linked() if any(not r['welcomed'] for r in alerts.requests(contact_id=c['id']))]
    if not waiting:
        return 0
    async with _running:
        _wait_seed()  # WAIT-REPEAT-001: засеять до доставки, чтобы уже-приветствованным без авто не ушёл WAIT разом
        lots, sent = sources.lots(), 0
        for client in waiting:
            sent += await _deliver_safe(bot, client, lots)
        return sent


async def _fresh_job(context):
    try:
        await fresh(context.bot)
    except Exception as error:
        log.warning('автопоиск: новые поиски не отправлены: %s', error)


async def start_link(update, context):
    """«/start@бот <код>» в группе (ссылка из кабинета): привязать группу, оформить, прислать приветствие и авто."""
    from telegram.ext import ApplicationHandlerStop
    chat = update.effective_chat
    code = context.args[0] if context.args else ''
    try:
        client = alerts.link_group(code, chat.id, chat.title or '')
        if client is None:
            await update.effective_message.reply_text(text.TEXT['bad_code'])
        else:
            log.info('автопоиск: группа подключена к клиенту %d', client['id'])
            await brand(context.bot, client)
            await _try(hello(context.bot, alerts.contact(client['id'])), 'приветствие')
            async with _running:
                await _deliver_safe(context.bot, alerts.contact(client['id']), sources.lots())
    except ApplicationHandlerStop:
        raise
    except Exception as error:
        log.warning('автопоиск: привязка группы не выполнена: %s', error)
    raise ApplicationHandlerStop


async def member(update, context):
    """Бота удалили из группы — отвязать её."""
    state = update.my_chat_member.new_chat_member.status
    if state in ('left', 'kicked'):
        alerts.unlink_group(update.effective_chat.id)


async def ask(update, context):
    """«💬 Спросить менеджера» под авто: вопрос виден менеджерам в группе ответом на это авто."""
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    alerts.ask(query.message.chat.id, query.from_user.id)
    await query.answer('Менеджер ответит в группе')
    await query.message.reply_text(text.ask(query.from_user.first_name))
    raise ApplicationHandlerStop


async def like(update, context):
    """«👍 Интересно» под авто: отметка в кабинете и короткий ответ в группе (один раз на авто)."""
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    request_id, lot_id = query.data[len(text.LIKE):].split(':', 1)
    title = ((query.message.caption or query.message.text or '').splitlines() or [''])[0].lstrip('🚗 ').strip()
    new = alerts.record_like(int(request_id), lot_id, title)
    await query.answer('Спасибо! Менеджер увидит' if new else 'Уже отмечено')
    if new:
        await query.message.reply_text(text.like(query.from_user.first_name, title), parse_mode='HTML')
    raise ApplicationHandlerStop


async def answered(update, context):
    """Сообщение человека в группе клиента: вопросы других людей в ней — с ответом."""
    user = update.effective_user
    if user is not None and not user.is_bot:
        alerts.answer(update.effective_chat.id, user.id)


async def _job(context):
    try:
        sent = await check(context.bot)
        if sent:
            log.info('автопоиск: отправлено сообщений %d', sent)
    except Exception as error:
        log.warning('автопоиск: проверка не прошла: %s', error)


# UA-HANDLERDIAG (временная read-only диагностика: почему групповой /start не доходит до start_link; поведение бота
# не меняет — ничего не глотает, пропускает дальше). Пишет живую раскладку app.handlers и, на групповой /start, порядок
# хендлеров, чьи check_update истинны на РЕАЛЬНОМ апдейте. PII-safe: только типы/callback-имена/группы, без текста.
_HANDLERDIAG_PATH = '/home/Carix/ua_handler_diag.json'


def _handlerdiag_snapshot(app):
    out = {}
    for group in sorted(app.handlers):
        out[str(group)] = []
        for handler in app.handlers[group]:
            cb = getattr(handler, 'callback', None)
            out[str(group)].append({'type': type(handler).__name__,
                                     'cb': (getattr(cb, '__module__', '?') + '.' + getattr(cb, '__qualname__', '?'))
                                     if cb else None})
    return out


def _handlerdiag_write(payload):
    import json as _json
    try:
        with open(_HANDLERDIAG_PATH, 'w', encoding='utf-8') as handle:
            _json.dump(payload, handle, ensure_ascii=False)
    except Exception as error:
        log.warning('handlerdiag: %s', error)


async def _handlerdiag_startup(context):
    _handlerdiag_write({'when': 'startup', 'handlers': _handlerdiag_snapshot(context.application)})


async def _handlerdiag_trace(update, context):
    try:
        message = getattr(update, 'effective_message', None)
        chat = getattr(update, 'effective_chat', None)
        words = (getattr(message, 'text', '') or '') if message else ''
        if not words.startswith('/start') or chat is None or getattr(chat, 'type', '') == 'private':
            return
        app = context.application
        order = []
        for group in sorted(app.handlers):
            for handler in app.handlers[group]:
                try:
                    matched = bool(handler.check_update(update))
                except Exception as error:
                    matched = 'ERR:' + type(error).__name__
                if matched:
                    cb = getattr(handler, 'callback', None)
                    order.append({'group': group, 'type': type(handler).__name__,
                                  'cb': (getattr(cb, '__module__', '?') + '.' + getattr(cb, '__qualname__', '?'))
                                  if cb else None})
        _handlerdiag_write({'when': 'trace', 'chat_type': getattr(chat, 'type', None),
                            'has_command_entity': any(type(e).__name__ == 'MessageEntityBotCommand'
                                                      for e in (getattr(message, 'entities', None) or [])),
                            'arg_count': max(0, len(words.split()) - 1),
                            'matching_in_order': order, 'handlers': _handlerdiag_snapshot(app)})
    except Exception as error:
        log.warning('handlerdiag trace: %s', error)


def _handlerdiag_register(app):
    # Fixed ultra-low group so the trace observes every update FIRST, then returns (no ApplicationHandlerStop) so normal
    # routing is unchanged. Fully defensive: the diagnostic must NEVER break registration, so any failure is swallowed.
    try:
        from telegram.ext import TypeHandler
        if getattr(app, '_ua_handlerdiag', False):
            return
        app._ua_handlerdiag = True
        app.add_handler(TypeHandler(object, _handlerdiag_trace), group=-1000000000)
    except Exception as error:
        log.warning('handlerdiag register: %s', error)


def register(app):
    from telegram.ext import CallbackQueryHandler, ChatMemberHandler, CommandHandler, MessageHandler, filters
    # GROUP-LINK-FIX-002 (08.12): «/start@бот <код>» в группе — строго раньше витрины. Витрина и заказы цепляются через
    # first_group = min(handlers)-1 и оказывались НИЖЕ фиксированного -10000 (FIX-001), поэтому перехватывали команду
    # (BOTSRC-20261208). Берём ту же идиому: группа строго ниже всех уже зарегистрированных (витрина и заказы в
    # lead_bot.py регистрируются раньше нас), дальше start_link делает ApplicationHandlerStop. ANSWERS(-9051) ниже, но
    # это MessageHandler с ~COMMAND и команду /start не ловит.
    app.add_handler(CommandHandler('start', start_link, filters=filters.ChatType.GROUPS & filters.Regex(START)),
                    group=min(app.handlers, default=0) - 1)
    app.add_handler(CallbackQueryHandler(ask, pattern='^%s$' % text.ASK), group=-1)
    app.add_handler(CallbackQueryHandler(like, pattern=r'^%s\d+:[a-z]+:[\w-]+$' % text.LIKE), group=-1)
    app.add_handler(ChatMemberHandler(member, ChatMemberHandler.MY_CHAT_MEMBER), group=-1)
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & ~filters.COMMAND & ~filters.StatusUpdate.ALL, answered),
                    group=ANSWERS)
    bids.register(app)
    _handlerdiag_register(app)
    if app.job_queue is None:
        log.warning('автопоиск: нет job_queue — авто в группы не отправляются')
        return
    if not app.job_queue.get_jobs_by_name(JOB):
        app.job_queue.run_repeating(_job, interval=INTERVAL, first=60, name=JOB)
    if not app.job_queue.get_jobs_by_name(FRESH_JOB):
        app.job_queue.run_repeating(_fresh_job, interval=FRESH, first=45, name=FRESH_JOB)
    try:
        if not app.job_queue.get_jobs_by_name('ua_handler_diag'):
            app.job_queue.run_once(_handlerdiag_startup, when=8, name='ua_handler_diag')
    except Exception as error:
        log.warning('handlerdiag job: %s', error)
