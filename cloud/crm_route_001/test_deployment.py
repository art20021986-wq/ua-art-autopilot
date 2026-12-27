"""Local structural tests for the CRM-ROUTE package — modules import cleanly, constants and scoping hold. No PA."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402
import release_constants as R  # noqa: E402
import deployment_transport as T  # noqa: E402
import deployment_remote as RE  # noqa: E402
import deployment_controller as CT  # noqa: E402


def test_task_ids_and_targets():
    assert R.PREVIEW_TASK.startswith('CRM-ROUTE-')
    assert R.INSTALL_TASK.startswith('CRM-ROUTE-')
    assert C.TARGETS == ('ua_logistics.py', 'ua_logistics_web.py')


def test_remote_targets_and_protected():
    assert RE.MODULES == C.TARGETS
    # the two files that are replaced are NOT in the protected (must-not-change) set
    assert 'ua_logistics.py' not in RE.PROTECTED_MODULES
    assert 'ua_logistics_web.py' not in RE.PROTECTED_MODULES
    # things the patched code relies on must stay byte-identical
    assert 'ua_site_roles.py' in RE.PROTECTED_MODULES
    assert 'ua_auction_web.py' in RE.PROTECTED_MODULES
    assert set(RE.MARKERS) == set(C.TARGETS)
    assert str(RE.LOGDB).endswith('logistics/logistics.db')


def test_transport_prefix_and_inbox():
    assert T.PREFIX == 'route'
    assert T.INBOX.endswith('cloud/crm_route_001')


def test_controller_health_pages():
    assert '/video/logistika.html' in CT.EXPECTED
    assert '/video/logistika_work.html' in CT.EXPECTED
    assert CT.EXPECTED['/video/logistika.html'] == '/api/logistics/'


def test_transport_inbox_scoping():
    api = T.API('dummy-token')
    for bad in ('/home/Carix/elsewhere/x.json', T.INBOX + '/../escape.json'):
        try:
            api.file(bad, missing=True)
            assert False, 'expected INBOX_SCOPE for ' + bad
        except T.TransportError as e:
            assert 'INBOX_SCOPE' in str(e)


def test_transport_run_mode_guard():
    api = T.API('dummy-token')
    try:
        api.run('testnotify', '1', 'a' * 64)
        assert False, 'expected RUN_IDENTITY (mode not supported)'
    except T.TransportError as e:
        assert 'RUN_IDENTITY' in str(e)


def test_markers_are_the_builder_markers():
    assert RE.MARKERS['ua_logistics.py'] == C.STORE_MARKER
    assert RE.MARKERS['ua_logistics_web.py'] == C.WEB_MARKER


if __name__ == '__main__':
    _tests = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _failed = []
    for _fn in _tests:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            _failed.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
    print('%d passed, %d failed' % (len(_tests) - len(_failed), len(_failed)))
    sys.exit(1 if _failed else 0)
