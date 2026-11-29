"""CRM-CLIENTS-OFF (owner 2026-11-29: «Договора тоже… убирай… всё в сайте будем делать»; CRM keeps only the wholesale
client register): the CRM bot main menu no longer shows «👤 Клиенты» (orders by contracts); «🤝 Оптовые клиенты» takes its
place, for exactly the roles that had «👤 Клиенты». Only the button goes: orders, folders, payments and contract files
stay on the server untouched. One exact edit of ua_menu_extra.with_buttons (live text = cloud/auction_home_001 copy with
the AUTOSEARCH-008 rename, hash read by WHOLESALE-PROBE-20261129-R5); any other text is refused."""
NAME = 'ua_menu_extra.py'
OLD = '''        if button is not None:
            rows.append([button])
'''
NEW = '''        if button is not None:  # CRM-CLIENTS-OFF: «🤝 Оптовые клиенты» in place of «👤 Клиенты»
            rows.append([InlineKeyboardButton(AUCTION[0], callback_data=AUCTION[1]) if data == AFTER else button])
'''


def build(source):
    text = source.decode('utf-8')
    if text.count(OLD) != 1:
        raise ValueError('EDIT_TARGET:' + NAME)
    return text.replace(OLD, NEW).encode('utf-8')
