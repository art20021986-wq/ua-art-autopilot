"""Google review link for the client after the car is handed over (CRM-REVIEW-LINK-001, owner «Да» 2026-11-29).

When an order reaches the stage «Выдано клиенту» (delivered), the CRM bot sends the person who marked it, every owner
and the order's active manager (the manager sees the same as the owner, as ua_pay_bot.recipients) a ready text for the client with the review link, to forward in
WhatsApp, Viber or Telegram. Once per order, without any new table: only the tap that moved the order from the stage
before «delivered» to «delivered» sends (ua_order_book.advance changes the stage only from the stage the person saw;
the bot handles one user's taps in turn), so a second tap or any other screen sends nothing.
"""
import logging

log = logging.getLogger(__name__)
LINK = 'https://g.page/r/CWGxIufFnrBdEBM/review'
CLIENT_TEXT = ('Дякуємо, що обрали UA ART COMPANY! Будемо вдячні за ваш відгук — це 1 хвилина, '
               'а нам дуже допоможе: ' + LINK)
HEADER = 'Авто видано клієнту — %s. Перешліть клієнту цей текст:\n\n'
DELIVERED = 'delivered'


def becomes_delivered(expected):
    """True when the stage the person saw is the one just before «delivered»."""
    from ua_order_book import next_stage
    return next_stage(expected) == DELIVERED


def recipients(actor, owners, manager=None):
    return sorted({int(actor), *map(int, owners), *([int(manager)] if manager else [])})


def order_manager(db, order):
    """The staff member who created the order, when still active."""
    staff = db.get_staff(order['created_by']) if order.get('created_by') else None
    return order['created_by'] if staff and staff['active'] else None


def message(order):
    name = (order.get('name') or order.get('contract_no') or 'заказ %s' % order.get('id')).strip()
    return HEADER % name + CLIENT_TEXT


def stage(book, order_id):
    return book.get(order_id).get('stage')


def prepare(book, order_id, actor, before):
    """(text, chats) when this tap made the order delivered (it was at `before`, the stage just before), else None."""
    import db
    order = book.get(order_id)
    if order.get('stage') != DELIVERED or not becomes_delivered(before):
        return None
    return message(order), recipients(actor, db.staff_ids_by_role(db.ROLE_OWNER), order_manager(db, order))


async def send(bot, book, order_id, actor, before):
    import asyncio
    try:
        ready = await asyncio.to_thread(prepare, book, order_id, actor, before)
    except Exception as exc:
        log.warning('review link %s: %s', order_id, exc)
        return
    if not ready:
        return
    text, chats = ready
    for chat in chats:
        try:
            await bot.send_message(chat, text, disable_web_page_preview=True)
        except Exception as exc:
            log.warning('review link %s to %s: %s', order_id, chat, exc)
