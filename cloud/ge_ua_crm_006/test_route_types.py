"""Тесты типа маршрута (GE-UA-CRM-006, Картинка 65): контейнеровоз / Ro-Ro + порты.
Проверяется модель ua_logistics.py: выбор типа и портов, валидация, миграция старой базы, отражение в представлениях.
Контейнеровоз: порты ещё не утверждены владельцем → его выбор пока корректно отклоняется (route_ports_unset)."""
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

import ua_logistics as L


def _formed(db):
    """Создать принятый маршрут (контейнер) из одной машины, вернуть его id."""
    oid = L.create_order('+380991112233', 'Иван', {
        'car': 'Toyota Camry', 'vin': 'JT123456789012345', 'origin': 'Поти', 'dest': 'odesa'}, 'manager', db=db)
    L.confirm_payment(oid, 'full', 'manager', db=db)
    for kind in ('photo', 'video'):
        L.add_media(1, kind, kind, 'f', 1, 'image/jpeg', 'manager', order_id=oid, db=db)
    L.accept_car(oid, 'manager', db=db)
    return L.form_container([oid], 'manager', db=db), oid


class RouteTypeTests(unittest.TestCase):
    def setUp(self):
        fd, self.db = tempfile.mkstemp(suffix='.db')
        os.close(fd)

    def tearDown(self):
        os.unlink(self.db)

    # ── Ro-Ro: happy path ──
    def test_set_roro_stores_type_and_ports(self):
        cid, _ = _formed(self.db)
        res = L.set_route(cid, 'roro', 'Поти', 'Констанца', 'manager', db=self.db)
        self.assertEqual(res, {'route_type': 'roro', 'port_from': 'Поти', 'port_to': 'Констанца'})
        staff = L.staff_view(db=self.db)
        cont = [c for c in staff['containers'] if c['id'] == cid][0]
        self.assertEqual(cont['route_type'], 'roro')
        self.assertEqual(cont['port_from'], 'Поти')
        self.assertEqual(cont['port_to'], 'Констанца')
        self.assertEqual(cont['route_line'], 'Ro-Ro · Поти → Констанца')

    def test_roro_second_port_option(self):
        cid, _ = _formed(self.db)
        L.set_route(cid, 'roro', 'Батуми', 'Варна', 'manager', db=self.db)
        cont = [c for c in L.staff_view(db=self.db)['containers'] if c['id'] == cid][0]
        self.assertEqual((cont['port_from'], cont['port_to']), ('Батуми', 'Варна'))

    def test_client_sees_route(self):
        cid, oid = _formed(self.db)
        L.set_route(cid, 'roro', 'Поти', 'Констанца', 'manager', db=self.db)
        view = L.client_view('+380991112233', db=self.db)
        container = view['cars'][0]['container']
        self.assertEqual(container['route_type'], 'roro')
        self.assertEqual(container['route_line'], 'Ro-Ro · Поти → Констанца')

    # ── нет автовоза, только два типа ──
    def test_no_avtovoz_type(self):
        self.assertNotIn('avtovoz', L.ROUTE_TYPES)
        self.assertEqual(set(L.ROUTE_TYPES), {'container', 'roro'})
        self.assertNotIn('Автовоз', L.ROUTE_TYPE_LABEL.values())

    # ── валидация ──
    def test_bad_type_refused(self):
        cid, _ = _formed(self.db)
        with self.assertRaises(L.Refused) as e:
            L.set_route(cid, 'avtovoz', 'Поти', 'Констанца', 'manager', db=self.db)
        self.assertIn('route_type', str(e.exception))

    def test_roro_bad_port_refused(self):
        cid, _ = _formed(self.db)
        with self.assertRaises(L.Refused):  # Одесса не в списке прибытия Ro-Ro
            L.set_route(cid, 'roro', 'Поти', 'Одесса', 'manager', db=self.db)
        with self.assertRaises(L.Refused):  # Констанца не порт отправления
            L.set_route(cid, 'roro', 'Констанца', 'Варна', 'manager', db=self.db)

    def test_container_ports_unset_refused(self):
        """Контейнеровоз выбирается как тип, но порты ещё не утверждены владельцем → отклоняем, не выдумываем."""
        cid, _ = _formed(self.db)
        with self.assertRaises(L.Refused) as e:
            L.set_route(cid, 'container', 'Поти', 'Одесса', 'manager', db=self.db)
        self.assertIn('route_ports_unset', str(e.exception))

    def test_closed_route_refused(self):
        cid, oid = _formed(self.db)
        # довести до закрытия: этапы 2..8, готовность, закрыть
        for stage in range(2, 9):
            for kind in ('photo', 'video'):
                L.add_media(stage, kind, kind, 'f', 1, 'image/jpeg', 'm', container_id=cid, db=self.db)
            L.stage_done(cid, stage, 'm', db=self.db)
        for kind in ('photo', 'video'):
            L.add_media(9, kind, kind, 'f', 1, 'image/jpeg', 'm', order_id=oid, db=self.db)
        L.car_ready(oid, 'm', db=self.db)
        L.close_route(cid, 'm', db=self.db)
        with self.assertRaises(L.Refused) as e:
            L.set_route(cid, 'roro', 'Поти', 'Констанца', 'm', db=self.db)
        self.assertIn('state', str(e.exception))

    # ── миграция старой базы без колонок ──
    def test_migration_adds_columns(self):
        legacy = tempfile.mkstemp(suffix='.db')[1]
        try:
            con = sqlite3.connect(legacy)
            con.executescript('CREATE TABLE containers (id INTEGER PRIMARY KEY, formed_at TEXT NOT NULL, '
                              "formed_by TEXT NOT NULL, gps TEXT NOT NULL DEFAULT '', gps_at TEXT, "
                              'closed_at TEXT, closed_by TEXT);')
            con.execute("INSERT INTO containers (id, formed_at, formed_by) VALUES (7, '2026-01-01T00:00:00', 'm')")
            con.commit()
            con.close()
            # первое же открытие через модель должно добавить колонки без потери данных
            with closing(L._connect(legacy)) as con2:
                cols = {r[1] for r in con2.execute('PRAGMA table_info(containers)')}
            self.assertTrue({'route_type', 'port_from', 'port_to'} <= cols)
            L.set_route(7, 'roro', 'Поти', 'Варна', 'm', db=legacy)
            with closing(L._connect(legacy)) as con3:
                got = con3.execute('SELECT route_type, port_from, port_to FROM containers WHERE id=7').fetchone()
            self.assertEqual(tuple(got), ('roro', 'Поти', 'Варна'))
        finally:
            os.unlink(legacy)

    # ── справочник для UI ──
    def test_routes_meta_catalog(self):
        meta = L.routes_meta()
        self.assertEqual(meta['types'], ['container', 'roro'])
        self.assertEqual(meta['ports']['roro']['from'], ['Поти', 'Батуми'])
        self.assertEqual(meta['ports']['roro']['to'], ['Констанца', 'Варна'])
        self.assertEqual(meta['ports']['container']['from'], [])  # ждём владельца
        self.assertEqual(meta['ports']['container']['to'], [])
        self.assertIn('routes', L.staff_view(db=self.db))

    def test_route_summary_empty_when_unset(self):
        cid, _ = _formed(self.db)
        cont = [c for c in L.staff_view(db=self.db)['containers'] if c['id'] == cid][0]
        self.assertEqual(cont['route_line'], '')  # тип ещё не выбран


if __name__ == '__main__':
    unittest.main()
