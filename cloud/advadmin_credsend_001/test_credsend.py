"""ADVADMIN-CREDSEND unit tests: identity regex, credential-path scope, read-path scope, and that execute() sends via
a stub (no network) and never puts the password/token in the receipt or evidence."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import controller as c  # noqa: E402
from transport import INBOX  # noqa: E402


def test_task_regex():
    assert c.TASK.fullmatch('ADVADMIN-CREDSEND-20261211')
    assert c.TASK.fullmatch('ADVADMIN-CREDSEND-20261211-R2')
    assert not c.TASK.fullmatch('ADVADMIN-CREDSEND-x')


def test_credential_path_scope(tmp_path):
    def install_with(path):
        root = tmp_path / path.replace('/', '_')
        (root / 'cloud/advisor_admin_001').mkdir(parents=True)
        (root / c.INSTALL_RECEIPT).write_text(json.dumps(
            {'advisor': {'issued': True, 'login': 'aleksandr', 'credential_path': path}}), encoding='utf-8')
        return root
    good = INBOX + '/advadmin-a/backups/b/advisor_credential.json'
    assert c.credential_path(install_with(good))[0] == good
    for bad in ('/etc/passwd', INBOX + '/../x/advisor_credential.json', INBOX + '/x/other.json'):
        try:
            c.credential_path(install_with(bad))
            assert False, 'must reject ' + bad
        except c.CredsendError as error:
            assert str(error) == 'CREDENTIAL_PATH_SCOPE'


def test_read_path_scope():
    class _Api:
        def request(self, *a, **k):
            raise AssertionError('must not fetch an out-of-scope path')
    try:
        c.get_file(_Api(), '/home/Carix/crm.db', (c.INBOX + '/',))
        assert False, 'must reject out-of-scope read'
    except c.CredsendError as error:
        assert str(error).startswith('READ_PATH_SCOPE')


def test_execute_sends_and_hides_secret(tmp_path, monkeypatch):
    root = tmp_path / 'r'
    (root / 'cloud/advisor_admin_001').mkdir(parents=True)
    cred_path = INBOX + '/advadmin-a/backups/b/advisor_credential.json'
    (root / c.INSTALL_RECEIPT).write_text(json.dumps(
        {'advisor': {'issued': True, 'login': 'aleksandr', 'credential_path': cred_path}}), encoding='utf-8')
    (root / 'tasks/requests').mkdir(parents=True)
    req = root / 'tasks/requests/ADVADMIN-CREDSEND-20261211.json'
    req.write_text(json.dumps({'production_required': False}), encoding='utf-8')
    env = {'UAART_TASK_ID': 'ADVADMIN-CREDSEND-20261211', 'UAART_RUN_ID': '42',
           'UAART_REQUEST_PATH': 'tasks/requests/ADVADMIN-CREDSEND-20261211.json',
           'UAART_REQUEST_SHA256': c.sha(req.read_bytes()),
           'UAART_RECEIPT_PATH': 'state/receipts/ADVADMIN-CREDSEND-20261211.json'}

    class _Api:
        def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
            if endpoint.endswith('advisor_credential.json'):
                return 200, json.dumps({'login': 'aleksandr', 'password': 'S3cr3tPass'}).encode()
            if endpoint.endswith('team_token.txt'):
                return 200, b'BOTTOKEN123\n'
            raise AssertionError('unexpected endpoint ' + endpoint)

    sent = {}
    monkeypatch.setattr(c, 'send_telegram', lambda token, chat, text: sent.update(token=token, chat=chat, text=text) or 777)
    receipt = c.execute(env, root=root, api=_Api())
    # the message carried the password+token to Telegram, but neither is in the receipt/evidence/return
    assert sent['token'] == 'BOTTOKEN123' and sent['chat'] == c.OWNER_ID and 'S3cr3tPass' in sent['text']
    blob = json.dumps(receipt) + (root / c.INSTALL_RECEIPT).read_text()
    for secret in ('S3cr3tPass', 'BOTTOKEN123'):
        assert secret not in json.dumps(receipt), 'secret leaked into receipt'
        assert secret not in (root / 'state/receipts/ADVADMIN-CREDSEND-20261211.json').read_text()
        assert secret not in (root / 'cloud/advadmin_credsend_001/20261211.json').read_text()
    assert receipt['sent'] is True and receipt['login'] == 'aleksandr'


if __name__ == '__main__':
    import tempfile

    class _MP:
        def setattr(self, obj, name, val):
            setattr(obj, name, val)
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            args = {}
            if 'tmp_path' in fn.__code__.co_varnames:
                d = tempfile.mkdtemp(); args['tmp_path'] = Path(d)
            if 'monkeypatch' in fn.__code__.co_varnames:
                args['monkeypatch'] = _MP()
            fn(**args)
            print('ok', name)
    print('ALL CREDSEND TESTS PASS')
