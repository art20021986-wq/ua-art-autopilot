"""«🔎 Автопошук авто» в кабинете клиента (CABINET-MIRROR-001, владелец 29.11: «где блок… Автопоиск автомобиля, это же
самый важный блок»).

Одна ответственность — показать клиенту (по номеру его логина) его запросы на поиск из общей базы кабинета менеджеров
(ua_lot_alerts: клиент с тем же телефоном) и последние авто, которые бот прислал по ним в его группу (posted), с
данными лота из опубликованных lots.json (ua_lot_sources). Лот, которого уже нет на сайте, не показывается. Только чтение.
CLIENT-SEARCH-001 (владелец 01.12, макет 91 «да»): клиент сам задаёт поиски — у каждого запроса его id (удалить),
в ответе списки для формы (марки с моделями, годы, топливо) и есть ли у клиента место в общей базе (группа).
"""
from contextlib import closing

SHOWN = 12  # последних авто


def of_client(phone):
    """{'limit', 'requests', 'lots', 'options'} или None, если клиента нет в общей базе (его ещё не пригласили)."""
    import ua_client_future as future
    import ua_lot_alerts as alerts
    import ua_lot_alerts_web as web
    import ua_lot_sources as sources
    mine = [c['id'] for c in alerts.contacts() if c['phone'] == phone]
    if not mine:
        return None
    requests = [r for contact in mine for r in alerts.requests(contact_id=contact)]
    counts = alerts.posted_counts()
    ids = [r['id'] for r in requests]
    keys = []
    if ids:
        with closing(alerts._connect()) as connection:
            keys = [row[0] for row in connection.execute(
                'SELECT lot_id FROM posted WHERE request_id IN (%s) ORDER BY rowid DESC' % ','.join('?' * len(ids)), ids)]
    every = sources.lots()
    published = {lot['key']: lot for lot in every}
    lots, seen = [], set()
    for key in keys:
        lot = published.get(key)
        if lot and key not in seen:
            seen.add(key)
            lots.append({name: lot[name] for name in ('title', 'year', 'mileage_km', 'fuel', 'start_usd', 'day', 'photo',
                                                       'url', 'country')})
        if len(lots) >= SHOWN:
            break
    return {'limit': future.search_limit(phone),
            'requests': [{'id': r['id'], 'uk': alerts.describe(r['criteria'], 0), 'ru': alerts.describe(r['criteria'], 1),
                          'where_uk': alerts.auctions_text(r['criteria'], 0),
                          'where_ru': alerts.auctions_text(r['criteria'], 1), 'sent': counts.get(r['id'], 0),
                          'criteria': r['criteria']}  # CABINET-SEARCH-V2: для «✏ Редагувати» (заповнити форму)
                         for r in requests],
            'lots': lots, 'options': web.options(every)}
