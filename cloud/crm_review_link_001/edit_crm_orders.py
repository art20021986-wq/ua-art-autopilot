"""ua_crm_orders.py tail (CRM-REVIEW-LINK-001): after «next stage» makes an order delivered, send the review text.

The original callback runs first and unchanged (it ends with ApplicationHandlerStop); the review text follows only
for the tap that moved the order from the stage before «delivered». register() picks the new callback by name.
"""
NAME = 'ua_crm_orders.py'
MARK = 'CRM-REVIEW-LINK-001'
TAIL = ('\n\n# CRM-REVIEW-LINK-001: the Google review text for the client once the car is handed over.\n'
        '_ua_review_base_callback = callback\n'
        'async def callback(update, context):\n'
        '    parts = (update.callback_query.data or \'\').split(\':\')\n'
        '    review = len(parts) > 3 and parts[1] == \'next\'\n'
        '    try:\n'
        '        import ua_review_link\n'
        '        review = review and ua_review_link.becomes_delivered(parts[3])\n'
        '    except Exception as exc:\n'
        '        review = False\n'
        '        log.warning(\'review link: %s\', exc)\n'
        '    try:\n'
        '        await _ua_review_base_callback(update, context)\n'
        '    finally:\n'
        '        if review:\n'
        '            await ua_review_link.send(context.bot, _book(), int(parts[2]), update.effective_user.id)\n')
ANCHORS = ('async def callback(update, context):', "if action == 'next':", 'def _book():',
           "app.add_handler(CallbackQueryHandler(callback, pattern=r'^co:'), group=group)")


def build(value):
    text = value.decode('utf-8')
    if MARK in text:
        raise ValueError('REVIEW_LINK_ALREADY_APPLIED')
    if any(anchor not in text for anchor in ANCHORS):
        raise ValueError('CRM_ORDERS_SHAPE')
    return (text.rstrip('\n') + TAIL).encode('utf-8')
