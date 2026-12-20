"""CABINET-NOTIFICATIONS-001 — графа «Сповіщення» в кабинете: запись/лента/счётчик «нові».
Чистая логика ua_lot_alerts (без Telegram и веба). Запуск: python3 -m pytest test_notifications.py"""
import time

import ua_lot_alerts as alerts

LOT = {'key': 'korea:111', 'title': 'Hyundai Grandeur', 'year': 2021, 'country': 'korea',
       'house': 'Lotte Auction', 'day': '2026-12-18', 'mileage_km': 45000, 'fuel': 'gasoline',
       'transmission': 'AT', 'start_usd': 12500, 'photo': 'https://x/p.jpg', 'url': 'https://x/lot/111',
       'extra_internal': 'НЕ показывать'}


def test_record_and_read(tmp_path):
    db = tmp_path / 'a.db'
    alerts.record_notification(7, LOT, db=db)
    feed = alerts.notifications(7, db=db)
    assert len(feed) == 1
    item = feed[0]
    assert item['title'] == 'Hyundai Grandeur' and item['year'] == 2021 and item['start_usd'] == 12500
    assert item['country'] == 'korea' and item['url'] == 'https://x/lot/111' and item['photo']
    assert item['created_at']
    assert 'extra_internal' not in item  # только whitelист NOTIFY_FIELDS


def test_no_duplicate_same_lot(tmp_path):
    db = tmp_path / 'a.db'
    alerts.record_notification(7, LOT, db=db)
    alerts.record_notification(7, LOT, db=db)  # тот же лот повторно (бот перезапустился) — не дублировать
    assert len(alerts.notifications(7, db=db)) == 1


def test_per_client_isolation(tmp_path):
    db = tmp_path / 'a.db'
    alerts.record_notification(7, LOT, db=db)
    assert alerts.notifications(8, db=db) == []  # другому клиенту чужое не видно


def test_newest_first_and_limit(tmp_path):
    db = tmp_path / 'a.db'
    for i in range(5):
        alerts.record_notification(7, dict(LOT, key='korea:%d' % i, title='Car %d' % i), db=db)
        time.sleep(0.01)
    feed = alerts.notifications(7, limit=3, db=db)
    assert len(feed) == 3
    assert feed[0]['title'] == 'Car 4' and feed[2]['title'] == 'Car 2'  # новые сверху


def _unread(cid, db):
    """Счётчик «нові» = авто новее отметки прочтения (та же логика, что покажет кабинет)."""
    seen = alerts.notify_seen_at(cid, db=db)
    return [x for x in alerts.notifications(cid, db=db) if x['created_at'] > seen]


def test_seen_counter(tmp_path):
    db = tmp_path / 'a.db'
    assert alerts.notify_seen_at(7, db=db) == ''  # ещё не открывал → всё «нові»
    alerts.record_notification(7, LOT, db=db)
    assert len(_unread(7, db)) == 1  # пришло авто, графа не открыта → «1 нове»
    # клиент открыл графу давно, авто пришло позже → снова «нове»
    alerts.mark_notify_seen(7, when='2000-01-01T00:00:00+00:00', db=db)
    assert len(_unread(7, db)) == 1
    # клиент открыл графу сейчас → всё, что уже в ленте, прочитано
    stamp = alerts.mark_notify_seen(7, db=db)
    assert alerts.notify_seen_at(7, db=db) == stamp
    assert _unread(7, db) == []


def test_missing_optional_fields(tmp_path):
    db = tmp_path / 'a.db'
    alerts.record_notification(7, {'key': 'korea:9', 'title': 'Bare', 'url': 'https://x/9'}, db=db)
    item = alerts.notifications(7, db=db)[0]
    assert item['title'] == 'Bare' and item['year'] is None and item['start_usd'] is None
