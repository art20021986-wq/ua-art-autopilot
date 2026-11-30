"""«👥 Люди» и вход от лица в «Мій кабінет» (CABINET-FIX-001, владелец 30.11, картинка 1 / макет 75 «да»).

Владелец: «я имею право зайти на любого клиента, как и Олег; я на Олега, он на меня… видеть так, как он видит, один в
один»; каждый вход от лица — в журнал (кто, к кому, когда).
Одна ответственность — список людей для управляющих и журнал входов от лица:
- сотрудники — менеджеры сайта без блокировки, с подписью роли (ua_site_roles.label);
- клиенты — логины сайта (ua_auction_clients), с отметкой, есть ли у клиента Telegram-группа (ua_lot_alerts);
- журнал /home/Carix/auction_clients/act_as_log.json: [{by, to, at}], последние KEEP записей, файл 600.
Владелец 30.11: себя в списке не показывать («есть владелец, есть Жук — зачем»): каждый видит других; сотрудники не
попадают в клиенты.
Пишет журнал только сайт (вход от лица), читает кабинет управляющих. Только стандартная библиотека.
"""
import datetime
import fcntl
import logging

import ua_site_roles as roles

log = logging.getLogger(__name__)
ACT_AS = roles.FOLDER / 'act_as_log.json'
KEEP = 500


def full_name(person):
    """«Прізвище Ім'я» без служебного «UA ART»."""
    return ' '.join(x for x in (person.get('surname'), person.get('name')) if x and x != 'UA ART').strip()


def staff(hide=()):
    """Сотрудники для «👥 Люди»: владелец, управляющие, менеджеры (без заблокированных и без `hide` — себя)."""
    import ua_site_managers as managers
    order = {'👑 Владелец': 0, 'Управляющий': 1}
    rows = [{'phone': m['phone'], 'name': full_name(m), 'role': roles.label(m['phone'])}
            for m in managers.all_managers() if not m.get('blocked') and m['phone'] not in hide]
    return sorted(rows, key=lambda r: (order.get(r['role'], 2), r['name']))


def clients():
    """Клиенты с логином для «👥 Люди»: имя, есть ли группа, заблокирован ли вход."""
    import ua_auction_clients as store
    import ua_lot_alerts as alerts
    import ua_site_managers as managers
    grouped = {c['phone'] for c in alerts.contacts() if c['phone'] and c['chat_id']}
    staff_phones = {m['phone'] for m in managers.all_managers()}
    return [{'phone': c['phone'], 'name': full_name(c), 'group': c['phone'] in grouped, 'blocked': bool(c['blocked'])}
            for c in store.all_clients() if c['phone'] not in staff_phones]


def find(phone):
    """Сотрудник (role 'manager') или клиент с этим телефоном, иначе None."""
    import ua_auction_clients as store
    import ua_site_managers as managers
    try:
        manager, client = managers.get(phone), store.get(phone)
    except store.ClientError:
        return None
    if manager is not None and not manager.get('blocked'):
        return dict(manager, role='manager')
    return client if client is not None and not client.get('blocked') else None


def record(actor, target, now=None):
    """Запись журнала «кто → к кому». Ошибка записи вход не останавливает."""
    moment = now or datetime.datetime.now(datetime.timezone.utc)
    try:
        roles.FOLDER.mkdir(parents=True, exist_ok=True)
        with open(roles.FOLDER / '.act_as_log.lock', 'a') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            entries = roles._json(ACT_AS, [])
            entries.append({'by': full_name(actor)[:80], 'to': full_name(target)[:80],
                            'at': moment.isoformat(timespec='seconds')})
            roles._save(ACT_AS, entries[-KEEP:])
    except OSError as error:
        log.warning('журнал входов от лица: не записан: %s', error)


def journal(limit=30):
    """Для кабинета: новые сверху, время по Киеву «30.11 · 08:21»."""
    rows = []
    for entry in reversed(roles._json(ACT_AS, [])[-limit:]):
        try:
            at = datetime.datetime.fromisoformat(entry['at']).astimezone(roles.KYIV).strftime('%d.%m · %H:%M')
        except (KeyError, ValueError):
            at = ''
        rows.append({'by': entry.get('by', ''), 'to': entry.get('to', ''), 'at': at})
    return rows
