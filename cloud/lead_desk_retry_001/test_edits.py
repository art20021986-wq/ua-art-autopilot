#!/usr/bin/env python3
"""The lead desk edit applies once to the installed source (fixture: the installed file rebuilt from the
STAFF-FULL-ACCESS-001 fixture and its edits; same line numbers as the live traceback), compiles, and behaves:
a passing StorageUnavailable is retried, a lasting one becomes a plain message with «Обновить», writes are not
retried, other errors still raise."""
import asyncio
import importlib.util
import sys
import tempfile
import types
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder  # noqa: E402
import edit_lead_desk  # noqa: E402
import edits  # noqa: E402

SOURCE = (HERE/'fixtures'/'ua_lead_desk.txt').read_bytes()


class StorageUnavailable(Exception):
    pass


class ApplicationHandlerStop(Exception):
    pass


def load():
    """The edited desk as a module, with its imports stubbed (no Telegram, no storage)."""
    stubs = {'ua_contract_files': types.ModuleType('ua_contract_files'),
             'ua_lead_calendar': types.ModuleType('ua_lead_calendar'),
             'ua_lead_desk_view': types.ModuleType('ua_lead_desk_view'),
             'ua_lead_desk_store': types.SimpleNamespace(CONTRACT='c', IN_WORK='w', STOPPED='s'),
             'telegram': types.SimpleNamespace(), 'telegram.ext': types.SimpleNamespace(ApplicationHandlerStop=ApplicationHandlerStop),
             'telegram.error': types.SimpleNamespace(BadRequest=type('BadRequest', (Exception,), {}))}
    saved = {name: sys.modules.get(name) for name in stubs}
    sys.modules.update(stubs)
    try:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'ua_lead_desk.py'
            path.write_bytes(edits.apply(SOURCE, edit_lead_desk.EDITS))
            spec = importlib.util.spec_from_file_location('ua_lead_desk_candidate', path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
    finally:
        for name, value in saved.items():
            if value is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = value
    return module, stubs


class Query:
    def __init__(self, data):
        self.data, self.shown = data, None

    async def answer(self, *args, **kwargs):
        pass


class Edits(unittest.TestCase):
    def test_applies_once_and_compiles(self):
        result = edits.apply(SOURCE, edit_lead_desk.EDITS)
        compile(result, 'ua_lead_desk.py', 'exec')
        text = result.decode()
        self.assertEqual(text.count('await self._read('), 4)
        self.assertNotIn('await asyncio.to_thread(self.screen', text)
        self.assertIn('await asyncio.to_thread(self.store.set_status', text)  # the write stays single
        self.assertIn('await asyncio.to_thread(self.make_order', text)
        with self.assertRaises(ValueError):
            edits.apply(result, edit_lead_desk.EDITS)

    def test_builder_touches_only_the_desk(self):
        self.assertEqual(candidate_builder.SOURCE_FILES, ('ua_lead_desk.py',))
        self.assertEqual(set(candidate_builder.build({'ua_lead_desk.py': SOURCE}, {})), {'ua_lead_desk.py'})


class Behaviour(unittest.TestCase):
    def setUp(self):
        self.module, self.stubs = load()
        self.module.asyncio = types.SimpleNamespace(to_thread=asyncio.to_thread, sleep=self._no_sleep)
        self.sleeps = []

    async def _no_sleep(self, seconds):
        self.sleeps.append(seconds)

    def desk(self, screen):
        desk = self.module.Desk.__new__(self.module.Desk)
        desk.authorize = lambda update: True
        desk.screen = screen
        shown = []

        async def show(query, value):
            shown.append(value)
        desk._show = show
        return desk, shown

    def tap(self, desk, data):
        update = types.SimpleNamespace(callback_query=Query(data), effective_user=types.SimpleNamespace(id=1))
        context = types.SimpleNamespace(user_data={})
        sys.modules['telegram.ext'] = self.stubs['telegram.ext']
        try:
            with self.assertRaises(ApplicationHandlerStop):
                asyncio.run(desk.callback(update, context))
        finally:
            sys.modules.pop('telegram.ext', None)

    def test_passing_outage_is_retried(self):
        calls = []

        def screen(action, key):
            calls.append(action)
            if len(calls) < 3:
                raise StorageUnavailable()
            return {'text': 'ok', 'buttons': []}
        desk, shown = self.desk(screen)
        self.tap(desk, 'ld:f:general')
        self.assertEqual(len(calls), 3)
        self.assertEqual(shown, [{'text': 'ok', 'buttons': []}])
        self.assertEqual(self.sleeps, [1, 2])

    def test_lasting_outage_is_a_plain_message(self):
        def screen(action, key):
            raise StorageUnavailable()
        desk, shown = self.desk(screen)
        self.tap(desk, 'ld:g:order')
        self.assertEqual(shown, [{'text': self.module.UNAVAILABLE_TEXT, 'buttons': [[('Обновить', 'ld:g:order')]]}])
        self.assertEqual(self.module.UNAVAILABLE_TEXT, 'Заявки временно не загрузились — нажмите «Обновить».')

    def test_other_errors_still_raise(self):
        def screen(action, key):
            raise RuntimeError('bug')
        desk, shown = self.desk(screen)
        update = types.SimpleNamespace(callback_query=Query('ld:home'), effective_user=types.SimpleNamespace(id=1))
        sys.modules['telegram.ext'] = self.stubs['telegram.ext']
        try:
            with self.assertRaises(RuntimeError):
                asyncio.run(desk.callback(update, types.SimpleNamespace(user_data={})))
        finally:
            sys.modules.pop('telegram.ext', None)
        self.assertEqual(shown, [])


if __name__ == '__main__':
    unittest.main()
