"""ADVADMIN2-CREDWIPE unit tests: identity regex, credential-path scope, and that execute() DELETEs then verifies 404
via a stub (no network), never reading the password."""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import controller as c  # noqa: E402
from transport import INBOX  # noqa: E402


def test_task_regex():
    assert c.TASK.fullmatch('ADVADMIN2-CREDWIPE-20261211')
    assert c.TASK.fullmatch('ADVADMIN2-CREDWIPE-20261211-R2')
    assert not c.TASK.fullmatch('ADVADMIN2-CREDWIPE-x')


def test_credential_path_scope(tmp_path):
    def install_with(path):
        root = tmp_path / path.replace('/', '_')
        (root / 'cloud/advisor_admin_002').mkdir(parents=True)
        (root / c.INSTALL_RECEIPT).write_text(json.dumps({'advisor': {'credential_path': path}}), encoding='utf-8')
        return root
    good = INBOX + '/advadmin-a/backups/b/advisor_credential.json'
    assert c.credential_path(install_with(good)) == good
    for bad in ('/etc/passwd', INBOX + '/../x/advisor_credential.json', INBOX + '/x/other.json'):
        try:
            c.credential_path(install_with(bad))
            assert False, 'must reject ' + bad
        except c.CredwipeError as error:
            assert str(error) == 'CREDENTIAL_PATH_SCOPE'


def test_execute_deletes_then_confirms_gone(tmp_path):
    root = tmp_path / 'r'
    (root / 'cloud/advisor_admin_002').mkdir(parents=True)
    cred = INBOX + '/advadmin-a/backups/b/advisor_credential.json'
    (root / c.INSTALL_RECEIPT).write_text(json.dumps({'advisor': {'credential_path': cred}}), encoding='utf-8')
    (root / 'tasks/requests').mkdir(parents=True)
    req = root / 'tasks/requests/ADVADMIN2-CREDWIPE-20261211.json'
    req.write_text(json.dumps({'production_required': False}), encoding='utf-8')
    env = {'UAART_TASK_ID': 'ADVADMIN2-CREDWIPE-20261211', 'UAART_RUN_ID': '7',
           'UAART_REQUEST_PATH': 'tasks/requests/ADVADMIN2-CREDWIPE-20261211.json',
           'UAART_REQUEST_SHA256': c.sha(req.read_bytes()),
           'UAART_RECEIPT_PATH': 'state/receipts/ADVADMIN2-CREDWIPE-20261211.json'}

    calls = []

    class _Api:
        def request(self, method, endpoint, data=None, content_type=None, allowed=(200,)):
            calls.append(method)
            return (204, b'') if method == 'DELETE' else (404, b'')

    receipt = c.execute(env, root=root, api=_Api())
    assert calls == ['DELETE', 'GET'] and receipt['wiped'] is True and receipt['status'] == 'FINISHED'


if __name__ == '__main__':
    import tempfile
    for name, fn in sorted(globals().items()):
        if name.startswith('test_') and callable(fn):
            if 'tmp_path' in fn.__code__.co_varnames:
                fn(Path(tempfile.mkdtemp()))
            else:
                fn()
            print('ok', name)
    print('ALL CREDWIPE TESTS PASS')
