"""CRM-THREE-BUTTONS-001 (owner 29.11): the CRM bot «Клиенты» screen loses three buttons — «🧾 Индивидуальный заказ»,
«🔨 Аукционы онлайн» (the two order groups) and «Кредиты и лизинг» (finance visits). Only the buttons go: the orders, the
folders, the finance data and their screens stay; «Поиск клиента» and «← Назад» stay. One exact edit of
ua_crm_orders_view.home (live text read by WHOLESALE-PROBE-20261129-R3); any other text is refused."""
NAME = 'ua_crm_orders_view.py'
FINANCE = 'finance:visits'  # ua_finance_crm.CALLBACK
OLD = '''def home(orders, now, zone, extra_rows):
    """Statistics, the two groups (owner 2026-11-10), then the screen's other buttons (search, finance, back)."""
    counts = _counts(orders)
    buttons = [[('%s · %d' % (folders.group_label(group), sum(counts[f] for f in members)), 'co:g:' + group)]
               for group, members in folders.GROUPS.items()]
    return {'text': stats(orders, now, zone), 'buttons': buttons + list(extra_rows)}
'''
NEW = '''def home(orders, now, zone, extra_rows):
    """Statistics, then the screen's other buttons (search, back). CRM-THREE-BUTTONS-001 (owner 2026-11-29): no
    «Индивидуальный заказ», «Аукционы онлайн» and «Кредиты и лизинг» buttons; their data and screens stay."""
    return {'text': stats(orders, now, zone),
            'buttons': [row for row in extra_rows if not any(button[1] == 'finance:visits' for button in row)]}
'''


def build(source):
    text = source.decode('utf-8')
    if text.count(OLD) != 1:
        raise ValueError('EDIT_TARGET:' + NAME)
    return text.replace(OLD, NEW).encode('utf-8')
