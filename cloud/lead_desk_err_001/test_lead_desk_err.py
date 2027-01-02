import hashlib
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import controller  # noqa: E402
import source_remote  # noqa: E402


class Masking(unittest.TestCase):
    def test_hides_contacts(self):
        text = source_remote.mask("KeyError: 'Іван Петренко з Ужгорода, тел' a@b.com +380992222002 line 54")
        self.assertNotIn('Іван', text)
        self.assertNotIn('a@b.com', text)
        self.assertNotIn('2222002', text)
        self.assertIn('line 54', text)

    def test_log_filter_keeps_only_traceback(self):
        lines = ['2027-01-02 user Ivan wrote hello', 'Traceback (most recent call last):',
                 '  File "/home/Carix/ua_lead_desk.py", line 54, in screen', 'KeyError: x']
        self.assertEqual([line for line in lines if source_remote.TRACE.search(line)], lines[1:])

    def test_keeps_short_keys(self):
        self.assertIn("'budget'", source_remote.mask("KeyError: 'budget'"))


class Report(unittest.TestCase):
    def setUp(self):
        good = {'id': 1, 'number': 'OR-000001', 'created_at': 1, 'channel': 'web', 'data': {'schema_version': 'v1'}}
        bad = {'id': 2, 'number': 'OR-000002', 'created_at': 1798675200, 'channel': 'web',
               'data': {'schema_version': 'new', 'customer_name': 'Secret Name', 'contact': {'phone': '+380991112233'}}}

        def from_enquiry(row, catalog, detail_view):
            if row['data']['schema_version'] == 'new':
                raise KeyError('budget')

        class Repo:
            def list_requests(self, before=None):
                return [good, bad], None

        class Sources:
            def __init__(self, *args):
                pass

            def all(self):
                raise KeyError('budget')

        class Store:
            def __init__(self, connect):
                pass

            def all(self):
                return {}

            def track_from(self):
                return 0

        loaded = types.SimpleNamespace(service=types.SimpleNamespace(repository=Repo(), catalog=None))
        host = types.SimpleNamespace(current=lambda: loaded, UNAVAILABLE=object())
        self.modules = {
            'ua_order': types.SimpleNamespace(host=host), 'ua_order.host': host,
            'ua_order.crm': types.SimpleNamespace(detail_view=None), 'db': types.SimpleNamespace(connect=None),
            'visits': types.SimpleNamespace(all_leads=list), 'ua_lead_desk_view': types.SimpleNamespace(stats=None),
            'ua_lead_desk_store': types.SimpleNamespace(Store=Store),
            'ua_lead_sources': types.SimpleNamespace(Sources=Sources, from_enquiry=from_enquiry),
            'ua_order_book': types.SimpleNamespace(OrderBook=Store)}
        self.saved = {name: sys.modules.get(name) for name in self.modules}
        sys.modules.update(self.modules)

    def tearDown(self):
        for name, module in self.saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

    def test_finds_bad_row_without_client_data(self):
        original = source_remote.os.chdir
        source_remote.os.chdir = lambda path: None
        try:
            result = source_remote.report()
        finally:
            source_remote.os.chdir = original
        self.assertFalse(result['steps']['sources_all']['ok'])
        self.assertFalse(result['steps']['snapshot_in_thread']['ok'])
        self.assertIn('ua_lead_desk.py', result['module_mtimes'])
        self.assertEqual(result['rows_checked'], 2)
        self.assertEqual([row['number'] for row in result['bad_rows']], ['OR-000002'])
        self.assertEqual(result['bad_rows'][0]['contact_fields'], ['phone'])
        text = json.dumps(result, ensure_ascii=False)
        self.assertNotIn('Secret Name', text)
        self.assertNotIn('1112233', text)


class Controller(unittest.TestCase):
    def test_writes_evidence_and_receipt(self):
        with tempfile.TemporaryDirectory() as root:
            task = 'LEAD-DESK-ERR-20270102'
            request = Path(root, 'tasks/requests/%s.json' % task)
            request.parent.mkdir(parents=True)
            request.write_text(json.dumps({'production_required': False}))
            env = {'UAART_TASK_ID': task, 'UAART_RECEIPT_PATH': 'state/receipts/%s.json' % task,
                   'UAART_REQUEST_PATH': 'tasks/requests/%s.json' % task, 'UAART_RUN_ID': '7',
                   'UAART_REQUEST_SHA256': hashlib.sha256(request.read_bytes()).hexdigest()}
            api = types.SimpleNamespace(run=lambda mode, run, bundle: {'status': 'PASS', 'bad_rows': [{'id': 2}]})
            receipt = controller.execute(env, root=root, api=api, upload=lambda api: 'x')
            self.assertEqual(receipt['bad_rows'], 1)
            self.assertTrue(Path(root, 'cloud/lead_desk_err_001/20270102.json').exists())
            self.assertTrue(Path(root, env['UAART_RECEIPT_PATH']).exists())

    def test_rejects_other_task(self):
        with self.assertRaises(controller.ProbeError):
            controller.validate_identity({'UAART_TASK_ID': 'BOT-WATCH-20270102'}, Path('.'))


if __name__ == '__main__':
    unittest.main()
