"""Реферальная программа в CRM-боте (REFERRAL-001 этап 2, владелец 01.12, макет 93 «да»).

Одна ответственность — Telegram-часть для владельца: раз в час проверка первого договора приглашённых друзей
(ua_referrals.check_orders — только чтение crm.db) и одно сообщение владельцу на каждого нового: «🎁 <друг> оформив
перше авто (<страна · модель>), порекомендував <реферер> → $100 до виплати <реферер>» с кнопкой
«✅ Позначити виплаченим»; нажать может только владелец. Подключается из ua_auction_bids_bot.register.
"""
import asyncio
from html import escape
import logging

import ua_referrals as referrals

log = logging.getLogger(__name__)
JOB = 'referrals-first-order'
INTERVAL = 60 * 60
PAID = 'rf:paid:'


def text(row):
    order = ' · '.join(x for x in (row['order_country'], row['order_model']) if x)
    return ('🎁 <b>%s</b> оформив перше авто%s, порекомендував <b>%s</b> → <b>$%d до виплати</b> %s'
            % (escape(row['friend']), ' (%s)' % escape(order) if order else '', escape(row['referrer']),
               referrals.REWARD_USD, escape(row['referrer'])))


def owners():
    import db
    return [s['user_id'] for s in db.list_staff(active_only=True) if s['role'] == db.ROLE_OWNER]


def _button(referral_id):
    from telegram import InlineKeyboardButton, InlineKeyboardMarkup
    return InlineKeyboardMarkup([[InlineKeyboardButton('✅ Позначити виплаченим', callback_data='%s%d' % (PAID, referral_id))]])


async def check(context):
    try:
        await asyncio.to_thread(referrals.check_orders)
        rows = await asyncio.to_thread(referrals.unnotified)
        chats = await asyncio.to_thread(owners) if rows else []
    except Exception as exc:
        log.warning('referrals: %s', exc)
        return
    for row in rows:
        for chat in chats:
            try:
                await context.bot.send_message(chat, text(row), parse_mode='HTML', reply_markup=_button(row['id']))
            except Exception as exc:
                log.warning('referral %s to %s: %s', row['id'], chat, exc)
        await asyncio.to_thread(referrals.notified, row['id'])


async def paid(update, context):
    query = update.callback_query
    if query.from_user.id not in await asyncio.to_thread(owners):
        await query.answer('Тільки власник')
        return
    done = await asyncio.to_thread(referrals.mark_paid, int(query.data[len(PAID):]), query.from_user.full_name)
    await query.answer('Позначено виплаченим' if done else 'Вже позначено')
    if done:
        await query.edit_message_text((query.message.text_html or '') + '\n✅ <b>Виплачено</b>', parse_mode='HTML')


def register(app, group=0):
    from telegram.ext import CallbackQueryHandler
    app.add_handler(CallbackQueryHandler(paid, pattern=r'^%s[0-9]{1,9}$' % PAID), group=group)
    if app.job_queue is not None and not app.job_queue.get_jobs_by_name(JOB):
        app.job_queue.run_repeating(check, interval=INTERVAL, first=120, name=JOB)
