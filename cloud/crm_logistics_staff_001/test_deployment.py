"""Local structural tests for the CRM-LOGISTAFF package — modules import cleanly, constants and scoping hold. No PA."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402
import release_constants as R  # noqa: E402
import deployment_transport as T  # noqa: E402
import deployment_remote as RE  # noqa: E402
import deployment_controller as CT  # noqa: E402


def test_task_ids_and_target():
    assert R.PREVIEW_TASK.startswith('CRM-LOGISTAFF-')
    assert R.INSTALL_TASK.startswith('CRM-LOGISTAFF-')
    assert R.TARGET_MODULE == 'ua_logistics_web.py'
    assert C.TARGET == 'ua_logistics_web.py'


def test_remote_target_matches_constants():
    assert RE.MODULE == R.TARGET_MODULE
    assert 'ua_logistics_web.py' not in RE.PROTECTED_MODULES  # the one file replaced is excluded
    assert 'ua_site_roles.py' in RE.PROTECTED_MODULES
    assert 'ua_site_managers.py' in RE.PROTECTED_MODULES
    assert 'ua_auction_web.py' in RE.PROTECTED_MODULES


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


def test_chat_keep_constant_present():
    assert "logistics_group" in C._CHAT_KEEP and "chat_id" in C._CHAT_KEEP


if __name__ == "__main__":
    _tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    _failed = []
    for _fn in _tests:
        try:
            _fn()
            print("ok   " + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            _failed.append(_fn.__name__)
            print("FAIL " + _fn.__name__ + ": " + repr(_e))
    print("%d passed, %d failed" % (len(_tests) - len(_failed), len(_failed)))
    sys.exit(1 if _failed else 0)
