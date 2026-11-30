"""CRM-STAFF-BTN-OFF (owner 2026-11-30 04:20:48Z, event 5e1f5553: «удали эти две позиции с бота CRM… все добавления
людей мы ведём сейчас через сайт»): the «👥 Сотрудники» screen no longer shows «➕ Добавить администратора» and
«➕ Добавить менеджера». Only the two buttons go: staff, roles, open invite codes and the invite handler stay. One exact
edit of team_bot.py (the lines WHOLESALE-PROBE-20261129-R5 read at 1086–1089); any other text is refused."""
NAME = 'team_bot.py'
OLD = '''    rows.append([InlineKeyboardButton("➕ Добавить администратора",
                                      callback_data=f"invite:{db.ROLE_ADMIN}")])
    rows.append([InlineKeyboardButton("➕ Добавить менеджера",
                                      callback_data=f"invite:{db.ROLE_MANAGER}")])
'''
NEW = '''    # CRM-STAFF-BTN-OFF (owner 2026-11-30): the two add-people buttons are off; people are added on the site
'''


def build(source):
    text = source.decode('utf-8')
    if text.count(OLD) != 1:
        raise ValueError('EDIT_TARGET:' + NAME)
    return text.replace(OLD, NEW).encode('utf-8')
