"""CRM bot: a Japanese car from its auction sheet (JAPAN-SHEET-001, owner 2026-11-29: «по этой карточке всё распознал и
автоматически внёс… я скажу, что оттуда удалить… обязательно уведомляй, когда создашь объявление, чтобы перед
публикацией я установил цену»).

Telegram glue only, after «Создать новое объявление» → «🇯🇵 Япония» (ua_new_car_bot):
1. the owner sends the auction sheet and the car photos (one album or several messages); 4 s after the last one
   ua_sheet_ai reads them all at once;
2. the draft shows every line (ua_japan_draft) with a «❌» button to drop it, «✏️» for a missing required field and
   for the trim; «✅ Сохранить черновик» saves only when the required fields are there;
   the car photos prepared by ua_car_photo (seller's strip cut, mirrored) are shown in the chat with the draft, so the
   owner sees them before saving (that also gives the Telegram file ids, the way every CRM photo is stored);
3. ua_japan_card creates the unpublished card (country Japan; stages as for Korea) and adds those photos;
4. the owner and the managing admins (ua_full_access) get «🆕 Новое авто готово — укажите цену» with «💵 Указать
   цену» (the CRM's own price input) and «← Открыть карточку». Publishing stays the CRM's own button.
While the input is open the photos do not reach the CRM's photo intake. Any other button or command ends it.
"""
import asyncio
import logging
import time

STATE = 'japan_sheet'
PREFIX = 'ncv:j:'
DELAY = 4.0          # seconds after the last photo of an album
WAIT_SECONDS = 30 * 60
MAX_PHOTOS = 20
PROMPT = ('Пришлите фото листа аукциона и фото машины (можно одним альбомом, до %d фото).' % MAX_PHOTOS)
READING = '🔎 Распознаю лист и фото…'
NO_SHEET = 'Лист аукциона на фото не найден. Пришлите фото листа ещё раз.'
FAILED = 'Не удалось распознать фото, попробуйте ещё раз.'
NO_KEY = 'Ключ ИИ не задан: пришлите его боту одним сообщением (sk-ant-…).'
ASK_VALUE = 'Введите: %s'
ASK_GRADE = 'Введите комплектацию.'
SAVING = '💾 Сохраняю карточку и фото…'
NOTICE = '🆕 <b>Новое авто готово — укажите цену ($)</b>\n%s · 🇯🇵 %s\nНа сайте не опубликовано.'
log = logging.getLogger(__name__)


def _state(user_data):
    state = user_data.get(STATE)
    if state and time.time() - state['at'] > WAIT_SECONDS:
        user_data.pop(STATE, None)
        return None
    return state


def end(context):
    context.user_data.pop(STATE, None)


async def begin(message, context):
    context.user_data[STATE] = {'at': time.time(), 'photos': [], 'draft': None, 'wait': None, 'busy': False}
    await message.reply_text(PROMPT)


def _staff(user_id):
    import db
    staff = db.get_staff(user_id)
    return staff if staff and staff['active'] else None


def _photo_of(message):
    """(file_id, unique_id, mime) of a photo or an image sent as a file; None otherwise."""
    if message.photo:
        best = message.photo[-1]
        return best.file_id, best.file_unique_id, 'image/jpeg'
    document = message.document
    if document and str(document.mime_type or '').startswith('image/'):
        return document.file_id, document.file_unique_id, document.mime_type
    return None


async def on_photo(update, context):
    from telegram.ext import ApplicationHandlerStop
    state = _state(context.user_data)
    message = update.effective_message
    if not state or state['draft'] or state['busy'] or not message:
        return
    item = _photo_of(message)
    if not item:
        return
    if len(state['photos']) < MAX_PHOTOS:
        state['photos'].append(item + (message.message_id,))
    name = 'jsheet:%d' % update.effective_user.id
    for job in context.job_queue.get_jobs_by_name(name):
        job.schedule_removal()
    context.job_queue.run_once(_read_job, DELAY, name=name, chat_id=message.chat_id,
                               user_id=update.effective_user.id)
    raise ApplicationHandlerStop  # the photos are the sheet, not photos of an open card


async def _read_job(context):
    user_data = context.application.user_data[context.job.user_id]
    state = _state(user_data)
    if not state or state['busy'] or state['draft']:
        return
    state['busy'] = True
    bot, chat = context.bot, context.job.chat_id
    note = await bot.send_message(chat, READING)
    try:
        photos = state['photos']
        data = [bytes(await (await bot.get_file(p[0])).download_as_bytearray()) for p in photos]
        import ua_sheet_ai
        sheet = await asyncio.to_thread(ua_sheet_ai.read, [(p[2], d) for p, d in zip(photos, data)])
    except Exception as error:
        code = str(error)
        log.warning('Japanese sheet not read: %s', type(error).__name__ + ':' + code[:40])
        state['busy'], state['photos'] = False, []
        await note.edit_text(NO_KEY if code == 'no_key' else FAILED)
        return
    if sheet['sheet_index'] < 0:
        state['busy'], state['photos'] = False, []
        await note.edit_text(NO_SHEET)
        return
    import ua_japan_draft
    cars = [(sheet['bottom_strip'][n], data[n]) for n in range(len(photos)) if n != sheet['sheet_index']]
    state.update(draft=ua_japan_draft.build(sheet), cars=await _show_photos(bot, chat, cars))
    state['busy'] = False
    text, markup = _draft_view(state)
    await note.edit_text(text, parse_mode='HTML', reply_markup=markup)


async def _show_photos(bot, chat, cars):
    """The car photos as they will be on the site (strip cut, mirrored), sent to the chat before saving (owner
    2026-11-30: «присылай, чтобы я видел, как ты их сделал»); returns their Telegram ids for the card."""
    from telegram import InputMediaPhoto
    import ua_car_photo
    items = []
    try:
        for start in range(0, len(cars), 10):  # Telegram albums hold up to 10 photos
            media = [InputMediaPhoto(await asyncio.to_thread(ua_car_photo.prepare, data, strip))
                     for strip, data in cars[start:start + 10]]
            sent = await bot.send_media_group(chat, media)
            items += [(m.photo[-1].file_id, m.photo[-1].file_unique_id, m.message_id) for m in sent if m.photo]
    except Exception:
        log.exception('Japanese car photos not prepared')
    return items


def _draft_view(state):
    import html
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    import ua_japan_draft as D
    draft = state['draft']
    card = draft['card']
    title = ' '.join(str(card[k]) for k in ('brand', 'model', 'year') if k in card) or 'Япония'
    body = ['<b>🇯🇵 Черновик · %s</b>' % html.escape(title), 'Нажмите ❌, чтобы убрать строку.', '']
    body += [html.escape(line) for _, line in D.lines(draft)]
    body.append('Фото машины: %d' % len(state.get('cars', [])))
    lacking = D.missing(draft)
    if lacking:
        body += ['', '⚠️ Нужно заполнить: ' + ', '.join(D.LABELS.get(k, k) for k in lacking)]
    rows, pair = [], []
    for key, _ in D.lines(draft):
        pair.append(InlineKeyboardButton('❌ ' + D.LABELS[key], callback_data=PREFIX + 'x:' + key))
        if len(pair) == 2:
            rows.append(pair)
            pair = []
    if pair:
        rows.append(pair)
    rows += [[InlineKeyboardButton('✏️ ' + D.LABELS[key], callback_data=PREFIX + 'e:' + key)] for key in lacking]
    if 'grade' not in draft['extra']:
        rows.append([InlineKeyboardButton('✏️ Комплектация', callback_data=PREFIX + 'e:grade')])
    rows.append([InlineKeyboardButton('✅ Сохранить черновик', callback_data=PREFIX + 'save')])
    return '\n'.join(body), InlineKeyboardMarkup(rows)


async def on_button(update, context):
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    if not await asyncio.to_thread(_staff, query.from_user.id):
        await query.answer('Доступ только для сотрудников.', show_alert=True)
        raise ApplicationHandlerStop
    state = _state(context.user_data)
    if not state or not state['draft']:
        await query.answer('Черновик устарел — нажмите «Создать новое объявление» ещё раз.', show_alert=True)
        raise ApplicationHandlerStop
    action = query.data[len(PREFIX):]
    import ua_japan_draft as D
    if action.startswith('x:'):
        D.remove(state['draft'], action[2:])
        await query.answer('Убрано')
        text, markup = _draft_view(state)
        await query.message.edit_text(text, parse_mode='HTML', reply_markup=markup)
    elif action.startswith('e:') and action[2:] in D.LABELS:
        await query.answer()
        state['wait'] = action[2:]
        await query.message.reply_text(ASK_GRADE if state['wait'] == 'grade' else ASK_VALUE % D.LABELS[state['wait']])
    elif action == 'save':
        await _save(query, context, state)
    else:
        await query.answer()
    raise ApplicationHandlerStop


async def on_text(update, context):
    """A value typed for a field the owner chose with «✏️»; other messages go on to the bot."""
    from telegram.ext import ApplicationHandlerStop
    state = _state(context.user_data)
    if not state or not state.get('wait'):
        return
    import ua_japan_draft as D
    key, value = state['wait'], ' '.join((update.effective_message.text or '').split())[:300]
    if not D.set_value(state['draft'], key, value):
        await update.effective_message.reply_text('Не понял значение. ' + ASK_VALUE % D.LABELS[key])
        raise ApplicationHandlerStop
    state['wait'] = None
    text, markup = _draft_view(state)
    await update.effective_message.reply_text(text, parse_mode='HTML', reply_markup=markup)
    raise ApplicationHandlerStop


async def _save(query, context, state):
    import ua_japan_draft as D
    if D.missing(state['draft']):
        await query.answer('Сначала заполните: ' + ', '.join(D.LABELS[k] for k in D.missing(state['draft'])),
                           show_alert=True)
        return
    if state['busy']:
        await query.answer('Уже сохраняю…')
        return
    state['busy'] = True
    await query.answer()
    note = await query.message.reply_text(SAVING)
    actor = (await asyncio.to_thread(_staff, query.from_user.id))['user_id']
    import ua_japan_card
    try:
        card_id, number = await asyncio.to_thread(ua_japan_card.save, state['draft'], actor)
    except ua_japan_card.Exists as exists:
        state['busy'] = False
        await note.edit_text('Карточка с таким номером кузова уже есть: %s. Новая не создана.' % exists.number,
                             reply_markup=_open_markup(exists.card_id))
        end(context)
        return
    except Exception:
        log.exception('Japanese card not saved')
        state['busy'] = False
        await note.edit_text('Не удалось сохранить карточку, попробуйте ещё раз.')
        return
    end(context)
    context.user_data['car_last'] = card_id
    added = 0
    try:
        if state.get('cars'):
            added = await asyncio.to_thread(ua_japan_card.add_photos, card_id, state['cars'], actor)
    except Exception:
        log.exception('Japanese card photos not added card=%s', card_id)
    await note.edit_text('✅ Создана карточка <b>%s</b> (на сайте не опубликована), фото: %d.' % (number, added),
                         parse_mode='HTML', reply_markup=_open_markup(card_id))
    title = ' '.join(str(state['draft']['card'].get(k, '')) for k in ('brand', 'model', 'year')).strip()
    await _notify(context.bot, card_id, number, title)


def _open_markup(card_id):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton('← Открыть карточку', callback_data='car_open:%d' % card_id)]])


async def _notify(bot, card_id, number, title):
    """«Укажите цену» to the owner and the managing admins (the same message for each: managers see the same)."""
    import html
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    import ua_full_access
    markup = InlineKeyboardMarkup([[InlineKeyboardButton('💵 Указать цену', callback_data='car_setf:%d:price_uah' % card_id),
                                    InlineKeyboardButton('← Открыть карточку', callback_data='car_open:%d' % card_id)]])
    for user_id in sorted(ua_full_access.ids()):
        try:
            await bot.send_message(user_id, NOTICE % (html.escape(number), html.escape(title)), parse_mode='HTML',
                                   reply_markup=markup)
        except Exception as error:
            log.warning('price notice not sent: %s', type(error).__name__)


def register(app, group):
    from telegram.ext import CallbackQueryHandler, MessageHandler, filters
    app.add_handler(CallbackQueryHandler(on_button, pattern='^' + PREFIX), group=group)
    own = group - 1  # photos and typed values before the VIN input and the bot's own handlers
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.IMAGE, on_photo), group=own)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text), group=own)
