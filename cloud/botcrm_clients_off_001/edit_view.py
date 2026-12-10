"""BOTCRM-CLIENTS-OFF (owner 2026-12-10, session 54): clients are created only on the
site by invitation, so «➕ Создать клиента» and its manual-create flow come off the CRM
auction-clients screen. This module removes the button and the create-only code from
ua_auction_clients_view.py (NEW, STEPS, CITY, ask(), confirm(), created()); card(),
access_text(), FIELD_ERRORS and every other screen stay. Each edit must match exactly once."""
NAME = 'ua_auction_clients_view.py'
EDITS = (
    ("'ac:new' (start),\n'ac:city:<city>', 'ac:ok' / 'ac:cancel' (confirm the new client), 'ac:c:<phone>' (card)", "'ac:c:<phone>' (card)"),
    ('[[NEW], [(', '[[('),
    ("NEW = ('➕ Создать клиента', 'ac:new')\n", ''),
    ("# The questions, in order: (field, question).\nSTEPS = (('phone', 'Телефон клиента (это его логин), например +380991112233:'),\n         ('surname', 'Фамилия:'), ('name', 'Имя:'), ('email', 'Почта:'),\n         ('city', 'Город (нажмите «Киев» или напишите другой):'))\nCITY = 'Киев'\n", ''),
    ("def ask(step):\n    field, question = STEPS[step]\n    buttons = [[(CITY, 'ac:city:' + CITY)]] if field == 'city' else []\n    return {'text': '<b>Новый клиент аукционов</b> · шаг %d из %d\\n%s%s' % (step + 1, len(STEPS), question, CANCEL_HINT),\n            'buttons': buttons}\n\n\ndef confirm(draft):\n    lines = ['<b>Проверьте данные клиента</b>',\n             'Телефон (логин): %s' % escape(draft['phone']), 'Фамилия: %s' % escape(draft['surname']),\n             'Имя: %s' % escape(draft['name']), 'Почта: %s' % escape(draft['email']), 'Город: %s' % escape(draft['city'])]\n    return {'text': '\\n'.join(lines), 'buttons': [[('✅ Создать', 'ac:ok'), ('✖ Отмена', 'ac:cancel')]]}\n\n\n", ''),
    ("\n\n\ndef created(client, password):\n    view = card(client)\n    view['text'] = ('✅ Клиент создан. Перешлите клиенту сообщение ниже.\\n\\n' + view['text'])\n    return view, access_text(client, password)\n\n\n", '\n\n\n'),
)


def build(source):
    text = source.decode('utf-8')
    for old, new in EDITS:
        if text.count(old) != 1:
            raise ValueError('EDIT_TARGET:' + NAME)
        text = text.replace(old, new)
    return text.encode('utf-8')
