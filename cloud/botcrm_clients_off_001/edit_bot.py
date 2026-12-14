"""BOTCRM-CLIENTS-OFF (owner 2026-12-10, session 54): remove the «➕ Создать клиента»
callback branches ('ac:new' / 'ac:city' / 'ac:ok') and the create tail of _answer() from
ua_auction_clients_bot.py. The bids, deposit, password-reset, block and list handlers and
every menu button stay. Each edit must match exactly once."""
NAME = 'ua_auction_clients_bot.py'
EDITS = (
    ("        elif action == 'new':\n            context.user_data[WAIT] = {'step': 0, 'values': {}}\n            await _show(query.message, view.ask(0))\n        elif action == 'city' and draft and view.STEPS[draft.get('step', 0)][0] == 'city':\n            await _answer(update, context, arg)\n        elif action == 'ok' and draft and draft.get('ready'):\n            context.user_data.pop(WAIT, None)\n            v = draft['values']\n            client, password = await asyncio.to_thread(\n                store.create, v['surname'], v['name'], v['phone'], v['email'], v['city'],\n                update.effective_user.id)\n            await _created(query.message, *view.created(client, password))\n", ''),
    ("    field = view.STEPS[draft['step']][0]\n    draft['values'][field] = text.strip()\n    draft['step'] += 1\n    if draft['step'] < len(view.STEPS):\n        await _show(message, view.ask(draft['step']))\n        return\n    v = draft['values']\n    try:\n        v['phone'] = store.phone(v['phone'])\n    except store.ClientError as error:\n        context.user_data.pop(WAIT, None)\n        await message.reply_text(view.FIELD_ERRORS.get(str(error), str(error)) + '\\nНажмите «➕ Создать клиента» ещё раз.')\n        return\n    draft['ready'] = True\n    await _show(message, view.confirm(v))\n", ''),
)


def build(source):
    text = source.decode('utf-8')
    for old, new in EDITS:
        if text.count(old) != 1:
            raise ValueError('EDIT_TARGET:' + NAME)
        text = text.replace(old, new)
    return text.encode('utf-8')
