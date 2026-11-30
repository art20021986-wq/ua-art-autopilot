"""CRM bot: «💵 Цены услуг» (SERVICE-PRICES-001, owner 2026-11-30, mockup 69 «да»; was «💲 Цены Корея», KR-PRICES-001).

Telegram glue only; the numbers and texts are in ua_service_prices. Main menu → «💵 Цены услуг» → 🇰🇷 Корея / 🇯🇵 Япония
→ the steps top to bottom (first «Покупка авто» with its rule and the wholesale price) → ✏️ one step: send a number, or
«📝 Что входит» and send a text. The owner and the managing administrator (ua_full_access) see and use it; every action
checks again. Any other button or command ends an open input. A failure only logs; the CRM keeps working.
"""
import asyncio
from html import escape
import logging

import ua_service_prices as prices

BUTTON = '💵 Цены услуг'
PREFIX = 'krp:'
HOME = PREFIX + 'home'
BACK = 'menu'  # the bot's main menu
OWNER_MENU_MARK = 'staff_list'  # «👥 Сотрудники» is in the owner's and the managing administrator's menu only
WAIT = 'kr_prices_month'
SHORT = {'purchase': '1. Покупка', 'fob': '2. FOB', 'container': '3. Контейнер', 'port': '4. Порт', 'truck': '5. Автовоз',
         'broker': '6. Брокер', 'cert': '7. Сертификация'}
log = logging.getLogger(__name__)


def with_button(original, menu):
    """Main menu with the button for those whose own menu has «👥 Сотрудники»."""
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    try:
        if any(getattr(b, 'callback_data', None) == OWNER_MENU_MARK for row in original.inline_keyboard for b in row) \
                and not any(getattr(b, 'callback_data', None) == HOME for row in menu.inline_keyboard for b in row):
            return InlineKeyboardMarkup(list(menu.inline_keyboard) + [[InlineKeyboardButton(BUTTON, callback_data=HOME)]])
    except Exception:
        log.exception('service prices: menu button skipped')
    return menu


def _allowed(update):
    import ua_full_access
    user = update.effective_user
    return bool(user) and int(user.id) in {int(i) for i in ua_full_access.ids()}


def _usd(value):
    return 'уточнить' if value is None else '{:,} $'.format(value).replace(',', ' ')


def home_screen():
    return {'text': '<b>💵 Цены услуг</b>\nВыберите страну.',
            'buttons': [[(name, PREFIX + 'c:' + code) for code, name in prices.COUNTRIES], [('← В меню', BACK)]]}


def country_screen(country, values, texts):
    name = dict(prices.COUNTRIES)[country]
    lines = ['<b>%s · цены по этапам, сверху вниз</b>' % escape(name), '']
    for number, (key, label) in enumerate(prices.STEPS, 1):
        value = values.get(key)
        line = '%d. <b>%s</b> — <b>%s</b>' % (number, escape(label), _usd(value))
        if key == 'purchase' and value is not None:
            line += ' · опт <b>%s</b>' % _usd(prices.wholesale(value))
        lines.append(line)
        if key == 'purchase':
            lines.append('    +%d $ за каждые %s $ сверх %s $ цены авто' % (
                prices.PLUS, '{:,}'.format(prices.STEP).replace(',', ' '), '{:,}'.format(prices.FROM).replace(',', ' ')))
        if key == 'container' and value is not None:
            lines.append('    %s за авто (контейнер на 4 авто)' % _usd(value // 4))
        if texts.get(key):
            lines.append('    Входит: ' + escape(texts[key]))
    lines += ['', 'Нажмите ✏️ — изменить цену или «Что входит».']
    edit = [('✏️ ' + SHORT[key], '%se:%s:%s' % (PREFIX, country, key)) for key, _ in prices.STEPS]
    buttons = [edit[i:i + 3] for i in range(0, len(edit), 3)] + [[('← Страны', HOME)]]
    return {'text': '\n'.join(lines), 'buttons': buttons}


def step_screen(country, key, values, texts):
    label = dict(prices.STEPS)[key]
    value = values.get(key)
    now = _usd(value) + (' · опт %s (−%d %%)' % (_usd(prices.wholesale(value)), prices.WHOLESALE)
                         if key == 'purchase' and value is not None else '')
    text = ('<b>✏️ %s — %s</b>\nСейчас: <b>%s</b>\nЧто входит: %s\n\nПришлите новую цену числом (в долларах) или нажмите '
            '«📝 Что входит».') % (escape(label), escape(dict(prices.COUNTRIES)[country]), now,
                                   escape(texts.get(key) or '— уточнить —'))
    if key == 'container':
        text += '\nКонтейнер — цена за весь контейнер (на авто считается 1/4).'
    return {'text': text, 'buttons': [[('📝 Что входит', '%sn:%s:%s' % (PREFIX, country, key)),
                                       ('← К списку', PREFIX + 'c:' + country)]]}


ERRORS = {'format': 'Нужно одно целое число в долларах, например 600. Попробуйте ещё раз.',
          'limit': 'Слишком большое число (больше 100 000 $). Проверьте и пришлите ещё раз.'}


async def _show(message, screen, edit=None):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    markup = InlineKeyboardMarkup([[InlineKeyboardButton(t, callback_data=d) for t, d in row]
                                   for row in screen['buttons']])
    if edit is not None:
        try:
            await edit.edit_message_text(screen['text'], parse_mode='HTML', reply_markup=markup)
            return
        except Exception:
            pass
    await message.reply_text(screen['text'], parse_mode='HTML', reply_markup=markup)


def _read(country):
    from ua_kr_prices_store import today_kyiv
    return prices.prices(country, today_kyiv()), prices.notes(country)


async def callback(update, context):
    from telegram.ext import ApplicationHandlerStop
    query = update.callback_query
    if not await asyncio.to_thread(_allowed, update):
        await query.answer('Только для владельца и управляющего', show_alert=True)
        raise ApplicationHandlerStop
    await query.answer()
    context.user_data.pop(WAIT, None)
    parts = query.data[len(PREFIX):].split(':')
    try:
        if parts[0] == 'c' and len(parts) == 2 and parts[1] in dict(prices.COUNTRIES):
            await _show(query.message, country_screen(parts[1], *(await asyncio.to_thread(_read, parts[1]))), query)
        elif parts[0] in ('e', 'n') and len(parts) == 3 and parts[1] in dict(prices.COUNTRIES) \
                and parts[2] in dict(prices.STEPS):
            country, key = parts[1], parts[2]
            context.user_data[WAIT] = ('price' if parts[0] == 'e' else 'note', country, key)
            if parts[0] == 'e':
                await _show(query.message, step_screen(country, key, *(await asyncio.to_thread(_read, country))), query)
            else:
                await query.message.reply_text('Пришлите одним сообщением, что входит в «%s» (до %d знаков).'
                                               % (dict(prices.STEPS)[key], prices.NOTE))
        else:
            await _show(query.message, home_screen(), query)
    except Exception:
        log.exception('service prices: screen failed')
        await query.message.reply_text('Цены временно недоступны, попробуйте позже.')
    raise ApplicationHandlerStop


async def text(update, context):
    """A number or a text while a step is open; other messages go on to the bot."""
    from telegram.ext import ApplicationHandlerStop
    wait = context.user_data.get(WAIT)
    if not isinstance(wait, tuple) or not await asyncio.to_thread(_allowed, update):
        return
    kind, country, key = wait
    message = update.effective_message
    try:
        if kind == 'price':
            from ua_kr_prices_store import today_kyiv
            await asyncio.to_thread(prices.set_price, country, key, message.text or '', today_kyiv())
        else:
            await asyncio.to_thread(prices.set_note, country, key, message.text or '')
    except prices.PriceError as error:
        await message.reply_text(ERRORS.get(str(error), ERRORS['format']))
        raise ApplicationHandlerStop
    except Exception:
        log.exception('service prices: save failed')
        context.user_data.pop(WAIT, None)
        await message.reply_text('Не удалось сохранить, попробуйте позже.')
        raise ApplicationHandlerStop
    context.user_data.pop(WAIT, None)
    screen = country_screen(country, *(await asyncio.to_thread(_read, country)))
    screen['text'] = '✅ Сохранено.\n\n' + screen['text']
    await _show(message, screen)
    raise ApplicationHandlerStop


async def cancel(update, context):
    """Any other button or command ends an open input."""
    context.user_data.pop(WAIT, None)


def register(app):
    from telegram.ext import CallbackQueryHandler, MessageHandler, filters
    group = min(app.handlers, default=0) - 1  # an unused group before the bot's own handlers
    app.add_handler(CallbackQueryHandler(callback, pattern='^' + PREFIX), group=group)
    app.add_handler(CallbackQueryHandler(cancel), group=group)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text), group=group)
    app.add_handler(MessageHandler(filters.COMMAND, cancel), group=group)
    return group
