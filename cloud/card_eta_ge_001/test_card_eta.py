#!/usr/bin/env python3
"""Card ETA fix: the plan, compare-and-set write and rollback on a real SQLite file, the whole lifecycle, page check."""
from contextlib import closing, contextmanager
import datetime
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import card_eta  # noqa: E402
import deployment_controller as controller  # noqa: E402
import deployment_remote as remote  # noqa: E402

TODAY = datetime.date(2026, 12, 9)
SCHEMA = ('CREATE TABLE cars(id INTEGER PRIMARY KEY, auto_number TEXT, vin TEXT, published INTEGER, model TEXT, '
          'year TEXT, status TEXT, eta_manual TEXT, sea_date_out TEXT, opisanie TEXT, opisanie_uk TEXT, price_uah)')
S9, S12 = card_eta.STALE[0], card_eta.STALE[2]
TEXT9 = 'Автомобіль уже викуплений, перевірений за VIN та завантажений у контейнер. ' + S9 + '\n\nСаме зараз бронюйте.'
TEXT12 = 'Отличная возможность.\n\n' + S12 + ' Этапы доставки фиксируются и контролируются.\n\nЗадаток 500 $.'
UK12 = card_eta.STALE[4] + ' Етапи доставки фіксуються й контролюються.'
V9, V10, V12 = (card_eta.CARDS[n] for n in ('UA-0009', 'UA-0010', 'UA-0012'))
ROWS = [(9, 'UA-0009', V9, 1, 'K5', '2018', 'ge_customs', '2026-09-28', '2026-07-01', TEXT9, None, 11500),
        (10, 'UA-0010', V10, 1, 'K5', '2018', 'ge_customs', '2026-09-28', '2026-07-01', 'Машина в пути.', None, 11700),
        (12, 'UA-0012', V12, 1, 'K5', '2018', 'ge_customs', '2026-09-28', '2026-07-01', TEXT12, UK12, 11900),
        (7, 'UA-0007', 'WDD2452322J660244', 1, 'B 180', '2012', 'ua_kyiv', '2026-09-28', None, S12, None, 9900)]
DICT = {'ru': {'Повторити': 'Повторить', 'Автомобіль уже викуплений, перевірений за VIN та завантажений у контейнер. ' + S9:
               'Автомобіль уже викуплений, перевірений за VIN та завантажений у контейнер. ' + S9,
               card_eta.STALE[4] + ' Етапи доставки фіксуються й контролюються.':
               S12 + ' Этапы доставки фиксируются и контролируются.'},
        'uk': {'Повторить': 'Повторити', S12 + ' Этапы доставки фиксируются и контролируются.':
               card_eta.STALE[4] + ' Етапи доставки фіксуються й контролюються.'},
        'ka': {S12 + ' Этапы доставки фиксируются и контролируются.':
               card_eta.STALE[5] + ' მიწოდების ეტაპები ფიქსირდება და კონტროლდება.'}}
SCRIPT = '(function(){var dictionaries = ' + json.dumps(DICT, ensure_ascii=False) + ';})();'
COLUMNS = ('id', 'auto_number', 'vin', 'published', 'model', 'year', 'status', 'eta_manual', 'sea_date_out',
           'opisanie', 'opisanie_uk', 'price_uah')


def as_rows(*rows):
    return [dict(zip(COLUMNS, row)) for row in rows]


class PlanTests(unittest.TestCase):
    def test_plan_lists_exactly_the_approved_changes(self):
        plan = card_eta.plan_for(as_rows(*ROWS), TODAY)
        self.assertEqual([(c['auto_number'], c['field'], c['before'], c['after']) for c in plan['changes']], [
            ('UA-0009', 'eta_manual', '2026-09-28', None),
            ('UA-0009', 'opisanie', TEXT9,
             'Автомобіль уже викуплений, перевірений за VIN та завантажений у контейнер.\n\nСаме зараз бронюйте.'),
            ('UA-0010', 'eta_manual', '2026-09-28', None),
            ('UA-0012', 'eta_manual', '2026-09-28', None),
            ('UA-0012', 'opisanie', TEXT12,
             'Отличная возможность.\n\nЭтапы доставки фиксируются и контролируются.\n\nЗадаток 500 $.'),
            ('UA-0012', 'opisanie_uk', UK12, 'Етапи доставки фіксуються й контролюються.')])
        self.assertEqual(plan['context']['UA-0010']['status'], 'ge_customs')
        self.assertEqual(plan['leftover'], {})

    def test_future_or_missing_date_is_kept(self):
        for value in ('2026-12-20', '', None, 'скоро'):
            row = as_rows(ROWS[1])[0]
            row['eta_manual'] = value
            self.assertEqual(card_eta.eta_changes(row, TODAY), [])
        row = as_rows(ROWS[1])[0]
        row['eta_manual'] = '28.09.2026'
        self.assertEqual(len(card_eta.eta_changes(row, TODAY)), 1)

    def test_car_outside_georgia_refused(self):
        for status in ('ge_to_kyiv', 'ua_kyiv', 'sea'):
            rows = as_rows(*ROWS)
            rows[1]['status'] = status
            with self.assertRaisesRegex(ValueError, 'NOT_IN_GEORGIA'):
                card_eta.plan_for(rows, TODAY)

    def test_text_that_differs_from_the_review_is_reported(self):
        rows = as_rows(*ROWS)
        rows[0]['opisanie'] = 'Орієнтовне прибуття —\n9 вересня 2026 року'
        self.assertEqual(list(card_eta.plan_for(rows, TODAY)['leftover']['UA-0009']), ['opisanie'])
        self.assertIn('9 вересня 2026', card_eta.plan_for(rows, TODAY)['leftover']['UA-0009']['opisanie'])

    def test_cards_are_found_by_vin_once(self):
        with self.assertRaisesRegex(ValueError, 'CARD_IDENTITY'):
            card_eta.plan_for(as_rows(ROWS[0], ROWS[2]), TODAY)
        with self.assertRaisesRegex(ValueError, 'CARD_IDENTITY'):
            card_eta.plan_for(as_rows(*ROWS, ROWS[1]), TODAY)
        rows = as_rows(*ROWS)
        rows[1]['auto_number'] = 'UA-0099'
        with self.assertRaisesRegex(ValueError, 'CARD_IDENTITY'):
            card_eta.plan_for(rows, TODAY)

    def test_strip_takes_one_neighbouring_space(self):
        self.assertEqual(card_eta.strip('a. ' + S9 + ' b.'), 'a. b.')
        self.assertEqual(card_eta.strip(S12 + ' b.'), 'b.')
        self.assertEqual(card_eta.strip(S12), '')
        self.assertEqual(card_eta.strip('без изменений'), 'без изменений')
        crm = S12.replace(' Ориентировочное', '\nОриентировочное').replace('—', '-').replace('2026 года', '2026  года')
        self.assertEqual(card_eta.strip('• ' + crm + ' Этапы.'), '• Этапы.')
        crm = S12.replace('паромом', 'морем')
        self.assertEqual(card_eta.strip('x.\n\n' + crm + ' Этапы.'), 'x.\n\nЭтапы.')

    def test_script_edit_touches_only_the_stale_entries(self):
        edited = card_eta.script_edit(SCRIPT)
        words = card_eta.dictionaries(edited)
        self.assertEqual(words['uk']['Этапы доставки фиксируются и контролируются.'],
                         'Етапи доставки фіксуються й контролюються.')
        self.assertEqual(words['ru']['Автомобіль уже викуплений, перевірений за VIN та завантажений у контейнер.'],
                         'Автомобіль уже викуплений, перевірений за VIN та завантажений у контейнер.')
        self.assertEqual(words['ka']['Этапы доставки фиксируются и контролируются.'],
                         'მიწოდების ეტაპები ფიქსირდება და კონტროლდება.')
        self.assertEqual(words['uk']['Повторить'], 'Повторити')
        self.assertFalse(any(s in edited for s in card_eta.STALE))
        self.assertEqual(card_eta.script_edit(edited), edited)
        with self.assertRaisesRegex(ValueError, 'SCRIPT_STALE_OUTSIDE_DICTIONARY'):
            card_eta.script_edit(SCRIPT + '/* ' + S9 + ' */')
        with self.assertRaisesRegex(ValueError, 'SCRIPT_STALE_OUTSIDE_DICTIONARY'):
            card_eta.script_edit(edited + '/* ' + S9 + ' */')
        collision = dict(DICT, uk=dict(DICT['uk'], **{'Этапы доставки фиксируются и контролируются.': 'інше'}))
        with self.assertRaisesRegex(ValueError, 'SCRIPT_KEY_COLLISION:uk'):
            card_eta.script_edit('var dictionaries = ' + json.dumps(collision, ensure_ascii=False) + ';')

    def test_only_approved_edits_are_allowed(self):
        plan = card_eta.plan_for(as_rows(*ROWS), TODAY)
        self.assertTrue(all(card_eta.allowed(c) for c in plan['changes']))
        eta, text = plan['changes'][0], plan['changes'][1]
        bad = [dict(eta, field='price_uah'), dict(eta, after='2026-12-20'), dict(text, after='free text'),
               dict(text, field='vin'), dict(text, vin='WDD2452322J660244'), dict(eta, vin='WDD2452322J660244'),
               dict(text, vin=V10)]
        self.assertFalse(any(card_eta.allowed(c) for c in bad))


class CrmWriteTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name)/'crm.db'
        with closing(sqlite3.connect(self.db)) as con:
            con.execute(SCHEMA)
            con.executemany('INSERT INTO cars VALUES(%s)' % ','.join('?' * len(COLUMNS)), ROWS)
            con.commit()
        (Path(self.temp.name)/'video').mkdir()
        self.script = Path(self.temp.name)/card_eta.SCRIPT
        self.script.write_text(SCRIPT, encoding='utf-8')
        patcher = patch.object(remote, 'ROOT', Path(self.temp.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def connect(self):
        return closing(sqlite3.connect(self.db))

    def all_rows(self):
        with self.connect() as con:
            return remote.rows(con)

    def test_prepare_lists_changes_and_row_hashes(self):
        plan = remote.prepare(TODAY)
        self.assertEqual(len(plan['changes']), 6)
        rows = {r['id']: r for r in self.all_rows()}
        self.assertEqual(plan['rows_before_sha256'], {str(i): remote.row_digest(rows[i]) for i in (9, 10, 12)})
        self.assertNotEqual(plan['rows_after_sha256']['12'], plan['rows_before_sha256']['12'])
        self.assertEqual(plan['script']['before_sha256'], remote.sha(SCRIPT.encode()))
        self.assertEqual(plan['script']['after_sha256'], remote.sha(card_eta.script_edit(SCRIPT).encode()))

    def test_apply_writes_only_the_listed_fields_and_rollback_restores(self):
        before = self.all_rows()
        changes = remote.prepare(TODAY)['changes']
        with self.connect() as con:
            remote.apply(con, changes, True)
            con.commit()
        after = {r['auto_number']: r for r in self.all_rows()}
        self.assertEqual([after[n]['eta_manual'] for n in ('UA-0009', 'UA-0010', 'UA-0012')], [None] * 3)
        self.assertNotIn('9 вересня', after['UA-0009']['opisanie'])
        self.assertEqual(after['UA-0012']['opisanie_uk'], 'Етапи доставки фіксуються й контролюються.')
        self.assertEqual(after['UA-0007'], {r['auto_number']: r for r in before}['UA-0007'])
        with self.connect() as con:
            remote.apply(con, changes, True)  # idempotent
            remote.apply(con, changes, False)
            con.commit()
        self.assertEqual(self.all_rows(), before)

    def test_concurrent_edit_refused(self):
        changes = remote.prepare(TODAY)['changes']
        with self.connect() as con:
            con.execute("UPDATE cars SET eta_manual='2026-12-05' WHERE id=10")
            with self.assertRaisesRegex(remote.DeploymentError, 'CONCURRENT_CHANGE:eta_manual'):
                remote.apply(con, changes, True)

    def test_field_outside_scope_refused(self):
        changes = remote.prepare(TODAY)['changes']
        changes[0]['field'] = 'price_uah'
        with self.connect() as con:
            with self.assertRaisesRegex(remote.DeploymentError, 'FIELD_SCOPE'):
                remote.apply(con, changes, True)

    def test_other_value_change_refused(self):
        changes = remote.prepare(TODAY)['changes']
        real = remote.rows

        def rows_with_drift(connection, calls=[]):
            calls.append(1)
            if len(calls) == 2:
                connection.execute('UPDATE cars SET price_uah=1 WHERE id=7')
            return real(connection)
        with self.connect() as con, patch.object(remote, 'rows', side_effect=rows_with_drift):
            with self.assertRaisesRegex(remote.DeploymentError, 'UNEXPECTED_CRM_CHANGE'):
                remote.apply(con, changes, True)


class LifecycleTests(CrmWriteTests):
    """The whole install and rollback lifecycle on this package's real plan (bot pause, locks, journal, resume)."""

    def run_lifecycle(self, mode, plan):
        events = self.events

        class FakeApi:
            enabled = True

            def __init__(self, token):
                pass

            def bot(self):
                return {'enabled': FakeApi.enabled, 'state': 'running' if FakeApi.enabled else 'stopped'}

            def set_bot(self, enabled):
                FakeApi.enabled = enabled
                events.append(enabled)
                return self.bot()

        @contextmanager
        def writer():
            with self.connect() as con:
                con.execute('BEGIN IMMEDIATE')
                try:
                    yield con
                finally:
                    con.rollback()
        manifest = {'plan': plan, 'plan_sha256': remote.sha(remote.canonical(plan)), 'run_id': '1'}
        with patch.object(remote, 'API', FakeApi), patch.object(remote, 'load_backup', return_value=(self.saved, manifest)), \
                patch.object(remote, 'writer_exclusion', writer), patch.object(remote, 'no_bot_processes'), \
                patch.object(remote, 'pending_pages', return_value={}):
            return remote.lifecycle(mode, '1', manifest['plan_sha256'], 'a' * 64)

    def test_install_then_rollback(self):
        self.saved = Path(self.temp.name)/'backup'
        self.saved.mkdir()
        (self.saved/remote.SCRIPT_COPY).write_text(SCRIPT, encoding='utf-8')
        self.events = []
        before = self.all_rows()
        plan = remote.prepare(TODAY)
        result = self.run_lifecycle('install', plan)
        self.assertTrue(result['installed'])
        rows = {str(r['id']): r for r in self.all_rows()}
        self.assertEqual({i: remote.row_digest(rows[i]) for i in ('9', '10', '12')}, plan['rows_after_sha256'])
        self.assertEqual(self.script.read_text(encoding='utf-8'), card_eta.script_edit(SCRIPT))
        result = self.run_lifecycle('rollback', plan)
        self.assertTrue(result['restored'])
        self.assertEqual(self.all_rows(), before)
        self.assertEqual(self.script.read_text(encoding='utf-8'), SCRIPT)
        self.assertEqual(self.events, [False, True, False, True])

    def test_script_changed_by_someone_else_refused_and_crm_kept(self):
        self.saved = Path(self.temp.name)/'backup'
        self.saved.mkdir()
        self.events = []
        before = self.all_rows()
        plan = remote.prepare(TODAY)
        self.script.write_text(SCRIPT + '//', encoding='utf-8')
        result = self.run_lifecycle('install', plan)
        self.assertEqual((result['status'], result['error']), ('FAIL', 'DeploymentError:SCRIPT_CONCURRENT_CHANGE'))
        self.assertEqual(self.all_rows(), before)  # the CRM transaction is not committed
        self.assertEqual(self.events, [False, True])


class PublicVerifyTests(unittest.TestCase):
    CHANGES = card_eta.plan_for(as_rows(*ROWS), TODAY)['changes']
    OLD = {'ru': 'Прибытие в Киев ожидается со дня на день · 28 сентября 2026', 'uk': 'Прибуття до Києва очікується з дня на день · 28 вересня 2026'}
    NEW = {'ru': 'Автомобиль в Грузии · Дата отправления в Украину уточняется', 'uk': 'Автомобіль у Грузії · Дата відправлення в Україну уточнюється'}

    def pages(self, line, sentence=''):
        def fetch(name):
            language = 'uk' if name.startswith('ua/') else 'ru'
            return 'x' * 2000 + (line[language] + (sentence if 'UA-0010' not in name else '') if 'UA-00' in name else '')
        return fetch

    def test_marks_cover_every_version_of_the_three_cards(self):
        marks = controller.stale_marks(self.CHANGES)
        self.assertEqual(sorted(marks), sorted(p + 'UA-00%s.html' % n for p in ('', 'ru/', 'ua/') for n in ('09', '10', '12')))
        self.assertEqual(marks['ua/UA-0010.html'], {'28 вересня 2026', 'очікується з дня на день'})
        self.assertEqual(marks['UA-0010.html'], {'28 сентября 2026', 'ожидается со дня на день'})
        self.assertTrue(set(controller.SENTENCE_MARKS) <= marks['ua/UA-0012.html'])
        self.assertEqual(controller.georgia_marks(self.CHANGES)['ua/UA-0009.html'], 'Дата відправлення в Україну уточнюється')

    def test_install_waits_until_the_stale_text_is_gone_and_the_georgia_line_shows(self):
        result = controller.public_verify(self.CHANGES, fetch=self.pages(self.NEW), sleep=None, clock=lambda: 0)
        self.assertEqual(set(result.values()), {'PASS'})
        with self.assertRaisesRegex(RuntimeError, 'REPUBLISH_TIMEOUT:UA-0009.html,UA-0010.html'):
            controller.public_verify(self.CHANGES, fetch=self.pages(self.OLD), sleep=lambda s: None,
                                     clock=iter([0, 10**6]).__next__)
        with self.assertRaisesRegex(RuntimeError, 'REPUBLISH_TIMEOUT:UA-0009.html,UA-0012.html,'):
            controller.public_verify(self.CHANGES, fetch=self.pages(self.NEW, 'Ориентировочное прибытие в Поти/Батуми'),
                                     sleep=lambda s: None, clock=iter([0, 10**6]).__next__)
        blank = {'ru': 'Дата прибытия', 'uk': 'Дата прибуття'}
        with self.assertRaisesRegex(RuntimeError, 'REPUBLISH_TIMEOUT'):
            controller.public_verify(self.CHANGES, fetch=self.pages(blank), sleep=lambda s: None,
                                     clock=iter([0, 10**6]).__next__)

    def test_rollback_waits_until_the_old_text_is_back(self):
        old = self.pages(self.OLD, ' '.join(controller.SENTENCE_MARKS))
        result = controller.public_verify(self.CHANGES, forward=False, fetch=old, sleep=None, clock=lambda: 0)
        self.assertEqual(set(result.values()), {'PASS'})


if __name__ == '__main__':
    unittest.main()
