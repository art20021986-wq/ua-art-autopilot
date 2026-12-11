"""ADVADMIN-TGDELETE unit tests: identity regex, pinned target, and that execute() calls deleteMessage with the bot
token (via a stub, no network) and keeps the token out of the receipt/evidence."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import controller as c  # noqa: E402


def test_task_regex():
    assert c.TASK.fullmatch('ADVADMIN-TGDELETE-20261211')
    assert c.TASK.fullmatch('ADVADMIN-TGDELETE-20261211-R2')
    assert not c.TASK.fullmatch('ADVADMIN-TGDELETE-x')


def test_pinned_target():
    assert c.CHAT_ID == 397376186 and c.MESSAGE_ID == 28870 and c.TOKEN_PATH == '/home/Carix/team_token.txt'


def test_execute_deletes_and_hides_token(tmp_path, monkeypatch):
    root = tmp_path / 'r'
    (root / 'tasks/requests').mkdir(parents=True)
    req = root / 'tasks/requests/ADVADMIN-TGDELETE-20261211.json'
    req.write_text(json.dumps({'production_required': False}), encoding='utf-8')
    env = {'UAART_TASK_ID': 'ADVADMIN-TGDELETE-20261211', 'UAART_RUN_ID': '5',
           'UAART_REQUEST_PATH': 'tasks/requests/ADVADMIN-TGDELETE-20261211.json',
           'UAART_REQUEST_SHA256': c.sha(req.read_bytes()),
           'UAART_RECEIPT_PATH': 'state/receipts/ADVADMIN-TGDELETE-20261211.json'}

    class _Api:
        def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
            assert endpoint.endswith('team_token.txt')
            return 200, b'BOTTOKEN999\n'

    seen = {}
    monkeypatch.setattr(c, 'delete_message', lambda token, chat, mid: seen.update(token=token, chat=chat, mid=mid) or (True, ''))
    receipt = c.execute(env, root=root, api=_Api())
    assert seen == {'token': 'BOTTOKEN999', 'chat': c.CHAT_ID, 'mid': c.MESSAGE_ID}
    assert receipt['deleted'] is True and receipt['message_id'] == c.MESSAGE_ID
    assert 'BOTTOKEN999' not in (root / 'state/receipts/ADVADMIN-TGDELETE-20261211.json').read_text()
    assert 'BOTTOKEN999' not in (root / 'cloud/advadmin_tgdelete_001/20261211.json').read_text()


if __name__ == '__main__':
    import tempfile

    class _MP:
        def setattr(self, obj, name, val):
            setattr(obj, name, val)
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            args = {}
            if 'tmp_path' in fn.__code__.co_varnames:
                args['tmp_path'] = Path(tempfile.mkdtemp())
            if 'monkeypatch' in fn.__code__.co_varnames:
                args['monkeypatch'] = _MP()
            fn(**args)
            print('ok', name)
    print('ALL TGDELETE TESTS PASS')
