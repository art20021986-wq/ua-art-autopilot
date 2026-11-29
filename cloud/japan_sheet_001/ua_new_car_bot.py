"""CRM bot: «Создать новое объявление» at the top of «🚗 Автомобили» — a new car card (NEW-CAR-VIN-001, owner 2026-11-12;
main fields decoded from the VIN: NEW-CAR-VIN-SPEC, owner 2026-11-13; country first and a Japanese car from its auction
sheet: JAPAN-SHEET-001, owner 2026-11-29).

Telegram glue only. The button asks where the car is from (required): «🇰🇷 Корея» goes on as before (the VIN, then the
installed photo_card: brand from the VIN, card unpublished, an existing VIN creates nothing, ua_vin_decode adds the
main fields); «🇯🇵 Япония» asks for the auction sheet and the car photos (ua_japan_bot). Every staff member who sees
«Автомобили» sees the buttons (owner: managers see the same). Any other button or command ends the input, as in the
rest of the bot. A failure only logs; the CRM keeps working.
"""
import asyncio
import logging
import re

BUTTON = 'Создать новое объявление'
START = 'ncv:start'
KOREA, JAPAN = 'ncv:kr', 'ncv:jp'
WAIT = 'new_car_vin'
COUNTRY = 'Откуда автомобиль?'
COUNTRIES = (('🇰🇷 Корея', KOREA), ('🇯🇵 Япония', JAPAN))
ASK = 'Введите VIN-код для создания нового автомобиля'
RETRY = ('VIN-код — 17 латинских букв и цифр (без I, O, Q). Проверьте и введите ещё раз '
         'или откройте другой раздел.')
VIN = re.compile(r'[A-HJ-NPR-Z0-9]{17}')  # ISO 3779 characters
DECODING = '🔎 Расшифровываю VIN…'
log = logging.getLogger(__name__)


def rows():
    """The button row for the top of the «Автомобили» screen."""
    from telegram import InlineKeyboardButton
    return [[InlineKeyboardButton(BUTTON, callback_data=START)]]


def vin_of(text):
    """The VIN typed by the user (spaces and dashes ignored, any case) or None."""
    value = re.sub(r'[\s-]', '', text or '').upper()
    return value if VIN.fullmatch(value) else None


def _staff(update):
    import db
    user = update.effective_user
    staff = db.get_staff(user.id) if user else None
    return staff if staff and staff['active'] else None


async def _checked(update):
    """The pressed button's query, or stop with «only staff»."""
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    if not await asyncio.to_thread(_staff, update):
        await query.answer('Доступ только для сотрудников.', show_alert=True)
        raise ApplicationHandlerStop
    await query.answer()
    return query


async def start(update, context):
    """«Создать новое объявление» -> the country, a required choice."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import ApplicationHandlerStop
    query = await _checked(update)
    _end(context)
    buttons = [[InlineKeyboardButton(label, callback_data=data) for label, data in COUNTRIES]]
    await query.message.reply_text(COUNTRY, reply_markup=InlineKeyboardMarkup(buttons))
    raise ApplicationHandlerStop


async def korea(update, context):
    from telegram.ext import ApplicationHandlerStop
    query = await _checked(update)
    _end(context)
    context.user_data[WAIT] = True
    await query.message.reply_text(ASK)
    raise ApplicationHandlerStop


async def japan(update, context):
    from telegram.ext import ApplicationHandlerStop
    query = await _checked(update)
    _end(context)
    import ua_japan_bot
    await ua_japan_bot.begin(query.message, context)
    raise ApplicationHandlerStop


async def text(update, context):
    """The VIN while the input is open; other messages go on to the bot."""
    from telegram import InlineKeyboardMarkup
    from telegram.ext import ApplicationHandlerStop
    if not context.user_data.get(WAIT):
        return
    staff = await asyncio.to_thread(_staff, update)
    if not staff:
        return
    message = update.effective_message
    vin = vin_of(message.text)
    if not vin:
        await message.reply_text(RETRY)
        raise ApplicationHandlerStop
    context.user_data.pop(WAIT, None)
    thinking = await message.reply_text(DECODING)
    decoded = await _decoded(vin)
    try:
        import photo_card
        data = photo_card.extract(vin)
        data.update({key: value for key, value in decoded.items() if key not in data})
        answer, buttons, card_id = photo_card.create_card(data, staff['user_id'], None)
    except Exception:
        log.exception('new car by VIN failed')
        await thinking.edit_text('Не удалось создать карточку, попробуйте позже.')
        raise ApplicationHandlerStop
    if card_id:
        context.user_data['car_last'] = card_id  # as after a photo: the next message goes to this card
    await thinking.edit_text(answer, parse_mode='HTML',
                             reply_markup=InlineKeyboardMarkup(buttons) if buttons else None)
    raise ApplicationHandlerStop


async def _decoded(vin):
    """Main fields from ua_vin_decode, off the event loop; {} on any failure (the card still gets the brand)."""
    try:
        import ua_vin_decode
        return await asyncio.to_thread(ua_vin_decode.fields, vin)
    except Exception as error:
        log.warning('VIN decode skipped vin=%s error=%s', vin, type(error).__name__)
        return {}


def _end(context):
    context.user_data.pop(WAIT, None)
    try:
        import ua_japan_bot
        ua_japan_bot.end(context)
    except Exception:
        pass


async def cancel(update, context):
    """Any other button or command ends an open input."""
    _end(context)


def register(app):
    from telegram.ext import CallbackQueryHandler, MessageHandler, filters
    group = min(app.handlers, default=0) - 1  # an unused group before the bot's own handlers
    app.add_handler(CallbackQueryHandler(start, pattern='^' + START + '$'), group=group)
    app.add_handler(CallbackQueryHandler(korea, pattern='^' + KOREA + '$'), group=group)
    app.add_handler(CallbackQueryHandler(japan, pattern='^' + JAPAN + '$'), group=group)
    try:
        import ua_japan_bot
        ua_japan_bot.register(app, group)  # its own buttons and the photos, before the generic cancel below
    except Exception:
        log.exception('ua_japan_bot not registered')
    app.add_handler(CallbackQueryHandler(cancel), group=group)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text), group=group)
    app.add_handler(MessageHandler(filters.COMMAND, cancel), group=group)
    for name in ('ua_vin_lots', 'ua_vin_mvs'):  # archive of past auction lots; monthly MVS register index
        try:
            __import__(name).schedule(app)
        except Exception:
            log.exception('%s not scheduled', name)
    return group
