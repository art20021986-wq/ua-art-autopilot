"""Чат ставок в группе автопокупки владельца (BID-CHAT-001, владелец 01.12, макеты 87/88 «да»).

Одна ответственность — Telegram-часть ставок (python-telegram-bot, как весь клиентский бот):
- карточка лота: только Корея и только с «Ціна до» (без неё авто не отправляется), торги ещё впереди; кнопки
  «🔎 Лот на сайте» и «✅ Поставил» (владелец 01.12: «Пропустить», «Вопрос» не нужны);
- «✅ Поставил» (на карточке или напоминании): карточка сворачивается в одну строку «ставку поставил … · время» с кнопками
  «🏆 Выиграли / ✖ Не выиграли», ниже — «➡️ Следующая ставка»; план дня обновляется;
- результат одним нажатием; цену выигрыша и видео ставки (по желанию, для TikTok) пишут ответом на свёрнутую строку;
- утром по Корее (с 08:00) — план ставок на день, закреплён, обновляется сам;
- за 15 минут до начала торгов аукциона — напоминание с карточкой первой неотмеченной ставки;
- расшифровка оценки (две буквы, аукционы Кореи) — один раз в группу перед первой карточкой, закреплена.
Записи — ua_bid_store, тексты — ua_bid_text. Сбой пишется в журнал; ничего больше бот не меняет.
"""
import datetime
import logging

import ua_bid_store as store
import ua_bid_text as text

log = logging.getLogger(__name__)
PLAN_JOB, REMIND_JOB = 'ua-bid-plan-001', 'ua-bid-remind-001'
PLAN_HOUR = 8  # по Корее
REPLIES = -9052  # своя группа обработчиков: ответы в группе проходят дальше без изменений


def _korea(now=None):
    return (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(text.zone(text.KOREA))


def _stamp(moment):
    return moment.strftime('%Y/%m/%d %H:%M')


def eligible(rule, lot, now=None):
    """Лот для чата ставок: Корея, задана «Ціна до», торги ещё не начались."""
    when = text.start(lot.get('auction_start'))
    return lot.get('country') == 'korea' and bool(rule.get('usd_max')) and when is not None and when > _korea(now)


def summary(lot):
    """«Kia K5 2.0 · 2021 · AB · 54 000 км» — строка напоминания."""
    engine = '%.1f' % (lot['engine_cc'] / 1000.0) if lot.get('engine_cc') else ''
    parts = [' '.join(x for x in (str(lot.get('title') or ''), engine) if x), str(lot.get('year') or ''),
             lot.get('score') or '', '%s км' % text.n(lot.get('mileage_km') or 0)]
    return ' · '.join(x for x in parts if x)


def _markup(rows):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, url=url) if url else
                                  InlineKeyboardButton(label, callback_data=data) for label, url, data in row]
                                 for row in rows])


async def send_card(bot, chat_id, request, lot):
    """Карточка лота для ставки -> True, если отправлена (лот в этой группе ещё не был)."""
    from telegram.error import BadRequest
    cap = request['criteria']['usd_max']
    bid_id = store.add(chat_id, request['id'], lot, cap, summary(lot))
    if bid_id is None:
        return False
    await legend(bot, chat_id)
    caption, markup = text.card(lot, cap), _markup(text.card_buttons(bid_id, lot['url']))
    message = None
    if lot.get('photo'):
        try:
            message = await bot.send_photo(chat_id, lot['photo'], caption=caption, parse_mode='HTML', reply_markup=markup)
        except BadRequest as error:  # фото не скачалось у Telegram — то же без фото
            log.info('ставки: фото лота %s: %s', lot['key'], error)
    if message is None:
        message = await bot.send_message(chat_id, caption, parse_mode='HTML', reply_markup=markup,
                                         disable_web_page_preview=True)
    store.set_card(bid_id, message.message_id)
    await refresh_plan(bot, chat_id, lot.get('auction_start', '')[:10])
    return True


async def legend(bot, chat_id):
    """Расшифровка оценки — один раз в группу, закреплена."""
    if store.legend_posted(chat_id):
        return
    message = await bot.send_message(chat_id, text.LEGEND, parse_mode='HTML')
    store.set_legend(chat_id, message.message_id)
    try:
        await bot.pin_chat_message(chat_id, message.message_id, disable_notification=True)
    except Exception as error:
        log.info('ставки: расшифровка не закреплена: %s', error)


def _who(user):
    return '@' + user.username if user.username else (user.first_name or 'участник')


async def _delete(bot, chat_id, message_id):
    from telegram.error import TelegramError
    if not message_id:
        return
    try:
        await bot.delete_message(chat_id, message_id)
    except TelegramError as error:
        log.info('ставки: не удалось свернуть сообщение %s: %s', message_id, error)


async def put(update, context):
    """«✅ Поставил»: свернуть карточку, показать результат-кнопки и следующую ставку, обновить план."""
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    bid = store.place(int(query.data[len(text.PUT):]), _who(query.from_user), query.from_user.id)
    if bid is None:
        await query.answer('Уже отмечено')
        raise ApplicationHandlerStop
    await query.answer('Записано: ставка поставлена')
    chat = query.message.chat.id
    await _delete(context.bot, chat, query.message.message_id)
    if bid['card_msg'] != query.message.message_id:
        await _delete(context.bot, chat, bid['card_msg'])
    message = await context.bot.send_message(chat, text.placed(bid), parse_mode='HTML',
                                             reply_markup=_markup(text.result_buttons(bid['id'])))
    store.set_result_msg(bid['id'], message.message_id)
    rest = store.upcoming(chat, _stamp(_korea()))
    if rest:
        await context.bot.send_message(chat, text.following(rest[0]), parse_mode='HTML')
    await refresh_plan(context.bot, chat, bid['start'][:10])
    raise ApplicationHandlerStop


async def outcome(update, context):
    """«🏆 Выиграли» / «✖ Не выиграли»."""
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    won = query.data.startswith(text.WON)
    bid = store.result(int(query.data[len(text.WON if won else text.LOST):]), won, _who(query.from_user))
    if bid is None:
        await query.answer('Уже отмечено')
        raise ApplicationHandlerStop
    await query.answer('Записано')
    await query.edit_message_text(text.won(bid) if won else text.lost(bid), parse_mode='HTML')
    raise ApplicationHandlerStop


async def replies(update, context):
    """Ответ на свёрнутую строку ставки: видео ставки или цена выигрыша."""
    message = update.effective_message
    if message is None or message.reply_to_message is None:
        return
    bid = store.by_message(message.chat.id, message.reply_to_message.message_id)
    if bid is None:
        return
    video = message.video or message.video_note
    if video is not None:
        if store.set_video(bid['id'], video.file_id):
            await message.reply_text(text.VIDEO_SAVED)
        return
    usd = text.price(message.text)
    if usd and bid['status'] == 'won' and not bid['price_usd'] and store.set_price(bid['id'], usd):
        await message.reply_text(text.PRICE_SAVED % text.n(usd))
        await context.bot.edit_message_text(text.won(store.get(bid['id'])), message.chat.id, bid['result_msg'],
                                            parse_mode='HTML')


async def refresh_plan(bot, chat_id, korea_day):
    """Обновить закреплённый план дня, если он уже есть."""
    from telegram.error import BadRequest
    message_id = store.plan_message(chat_id, korea_day)
    if not message_id:
        return
    when = text.start(korea_day + ' 00:00')
    try:
        await bot.edit_message_text(text.plan(store.day(chat_id, korea_day), when), chat_id, message_id,
                                    parse_mode='HTML')
    except BadRequest as error:  # «message is not modified» и т. п.
        log.info('ставки: план не обновлён: %s', error)


async def post_plans(bot, now=None):
    """С 08:00 по Корее — план ставок на день в каждой группе со ставками сегодня (один раз в день)."""
    korea = _korea(now)
    if korea.hour < PLAN_HOUR:
        return 0
    day, sent = korea.strftime('%Y/%m/%d'), 0
    for chat in store.chats(day):
        if store.plan_message(chat, day):
            continue
        message = await bot.send_message(chat, text.plan(store.day(chat, day), korea), parse_mode='HTML')
        store.set_plan(chat, day, message.message_id)
        try:
            await bot.pin_chat_message(chat, message.message_id, disable_notification=True)
        except Exception as error:
            log.info('ставки: план не закреплён: %s', error)
        sent += 1
    return sent


async def remind(bot, now=None):
    """За 15 минут до торгов — напоминание с кнопкой «✅ Поставил» по первой неотмеченной ставке аукциона."""
    korea = _korea(now)
    sent = 0
    for bid in store.due(_stamp(korea), _stamp(korea + store.REMIND)):
        await bot.send_message(bid['chat_id'], text.reminder(bid), parse_mode='HTML',
                               reply_markup=_markup(text.put_buttons(bid['id'])))
        store.reminded(bid['chat_id'], bid['house'], bid['start'])
        sent += 1
    return sent


async def _plan_job(context):
    try:
        await post_plans(context.bot)
    except Exception as error:
        log.warning('ставки: план не отправлен: %s', error)


async def _remind_job(context):
    try:
        await remind(context.bot)
    except Exception as error:
        log.warning('ставки: напоминание не отправлено: %s', error)


def register(app):
    from telegram.ext import CallbackQueryHandler, MessageHandler, filters
    app.add_handler(CallbackQueryHandler(put, pattern=r'^%s\d+$' % text.PUT), group=-1)
    app.add_handler(CallbackQueryHandler(outcome, pattern=r'^(%s|%s)\d+$' % (text.WON, text.LOST)), group=-1)
    app.add_handler(MessageHandler(filters.ChatType.GROUPS & filters.REPLY & ~filters.COMMAND, replies), group=REPLIES)
    if app.job_queue is None:
        log.warning('ставки: нет job_queue — план и напоминания не отправляются')
        return
    if not app.job_queue.get_jobs_by_name(PLAN_JOB):
        app.job_queue.run_repeating(_plan_job, interval=10 * 60, first=90, name=PLAN_JOB)
    if not app.job_queue.get_jobs_by_name(REMIND_JOB):
        app.job_queue.run_repeating(_remind_job, interval=60, first=75, name=REMIND_JOB)
