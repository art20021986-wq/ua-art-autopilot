#!/usr/bin/env python3
"""JAPAN-SHEET-001: the draft is saved only through the CRM's own paths (create, country, description, photo queue)."""
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ua_japan_card as card  # noqa: E402
import ua_japan_draft as draft  # noqa: E402
import test_sheet  # noqa: E402


def stubs(existing=None):
    log = []
    fast = types.SimpleNamespace(
        parsed_from_data=lambda data: data,
        clean_car=lambda data, ai, text: {k: (v.lower() if k == 'color' else v) for k, v in data.items() if k != 'vin'})
    ai_filter = types.SimpleNamespace(find_by_vin=lambda vin: existing)
    photo_card = types.SimpleNamespace(create_card=lambda data, actor, inbox: log.append(('create', data, actor))
                                       or ('ok', [], 31))
    db = types.SimpleNamespace(update_card_field=lambda *a: log.append(('field',) + a),
                               get_card=lambda table, cid: {'auto_number': 'UA-0031'})
    country = types.SimpleNamespace(JAPAN='japan', set_country=lambda *a: log.append(('country',) + a))
    queue = []
    cars_ui = types.SimpleNamespace(
        _v165_spool_enqueue=lambda cid, target, fid, actor, tag='', unique_id=None, message_id=None:
            queue.append((cid, target, fid, unique_id, message_id)) or {'state': 'accepted'},
        _v165_spool_drain=lambda max_items=100: log.append(('drain',)) or {'error': ''})
    modules = {'ai_fast_schema': fast, 'ai_filter': ai_filter, 'photo_card': photo_card, 'db': db,
               'ua_car_country': country, 'cars_ui': cars_ui}
    return modules, log, queue


class CardTests(unittest.TestCase):
    def test_save_creates_sets_japan_and_description(self):
        modules, log, _ = stubs()
        value = draft.build(dict(test_sheet.NOTE, color='Серый'))
        with patch.dict(sys.modules, modules):
            self.assertEqual(card.save(value, 7), (31, 'UA-0031'))
        created = log[0][1]
        self.assertEqual(created['vin'], 'NE12-212514')  # the chassis number survives normalisation
        self.assertEqual(created['color'], 'серый')
        self.assertEqual(log[1], ('country', 31, 'japan', 7))
        self.assertEqual(log[2][:4], ('field', 'cars', 31, 'condition_text'))
        self.assertIn('Номер лота: R00572488', log[2][4])

    def test_existing_chassis_creates_nothing(self):
        modules, log, _ = stubs(existing={'id': 5, 'auto_number': 'UA-0005'})
        with patch.dict(sys.modules, modules), self.assertRaises(card.Exists) as error:
            card.save(draft.build(test_sheet.NOTE), 7)
        self.assertEqual((error.exception.card_id, error.exception.number), (5, 'UA-0005'))
        self.assertEqual(log, [])

    def test_photos_go_through_the_crm_queue(self):
        modules, log, queue = stubs()
        with patch.dict(sys.modules, modules):
            self.assertEqual(card.add_photos(31, [('f1', 'u1', 11), ('f2', 'u2', 12)], 7), 2)
        self.assertEqual(queue, [(31, 'photos', 'f1', 'u1', 11), (31, 'photos', 'f2', 'u2', 12)])
        self.assertEqual(log, [('drain',)])


if __name__ == '__main__':
    unittest.main()
