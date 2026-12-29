"""Local unit tests for candidate_builder — the two CRM-SERVER-001 display-only patches (ua_logistics.py +
ua_logistics_web.py). No PythonAnywhere.

Fixtures (cloud/crm_server_001/fixtures/, kept as .py.txt so they are test data, not package modules): the CURRENT live
modules captured read-only by LOGISTSRC-20261229, with secrets token-redacted. Because the redaction replaces secret
literals with a placeholder, the fixtures are NOT valid Python — so these tests check the transform at the STRING level
(anchors land exactly once, markers present, everything else preserved). The real live modules are compiled and
re-validated on PythonAnywhere by the read-only preview (deployment_remote.smoke compiles each patched module) before
any install.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_STORE = (_FIX / 'ua_logistics.py.txt').read_text(encoding='utf-8')
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def test_store_surfaces_declarer_label():
    out = C.transform_store(_STORE)
    assert out.count("'by': r['by'], 'srv': 'declarer-v1'") == 1          # declarer label surfaced in _declared_list
    assert out.count('def _declared_list(') == 1
    assert out.count('def declared(connection, order_id):') == 1          # untouched
    assert out.count('def confirm_declared(') == 1                        # untouched
    assert out.count('CREATE TABLE IF NOT EXISTS pay_declared') == 1      # no new table
    # money invariant: payments still INSERTed in exactly the same two functions, none added/removed
    assert out.count('INSERT INTO payments (order_id, amount, part, confirmed_at, confirmed_by)') == 2
    # only one line added (display-only)
    assert len(out.splitlines()) == len(_STORE.splitlines())


def test_store_already_patched():
    out = C.transform_store(_STORE)
    try:
        C.transform_store(out)
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)
    else:
        raise AssertionError('expected STORE_ALREADY_PATCHED')


def test_web_adds_declarer_name_and_board_me():
    out = C.transform_web(_WEB)
    assert out.count('store.declare_payment(data[\'id\'], data.get(\'amount\'), _full_name(user) or by)') == 1
    assert out.count("me={'name': _full_name(real or client), 'is_owner': _roles.is_owner((real or client)['phone']), 'is_admin': staff}") == 1
    assert out.count('store.staff_view()') == 2                           # board + _stage_media, both kept
    assert out.count("_roles.is_owner((real or client)['phone'])") == 2   # pay gate + new board me
    assert out.count('store.confirm_declared(') == 1                      # owner confirm flow kept
    assert "if action == 'pay' and not _roles.is_owner" in out            # OWNERPAY gate untouched


def test_web_already_patched():
    out = C.transform_web(_WEB)
    try:
        C.transform_web(out)
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)
    else:
        raise AssertionError('expected WEB_ALREADY_PATCHED')


def test_anchor_missing_aborts():
    for fn in (C.transform_store, C.transform_web):
        try:
            fn('def nothing():\n    return 1\n')
        except C.CandidateError:
            pass
        else:
            raise AssertionError('expected anchor abort for %s' % fn.__name__)


def test_build_returns_both_modules():
    out = C.build({C.STORE: _STORE.encode('utf-8'), C.WEB: _WEB.encode('utf-8')})
    assert sorted(out) == ['ua_logistics.py', 'ua_logistics_web.py']
    assert out[C.STORE] != _STORE.encode('utf-8') and out[C.WEB] != _WEB.encode('utf-8')


if __name__ == '__main__':
    import traceback
    fns = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    bad = 0
    for fn in fns:
        try:
            fn(); print('PASS', fn.__name__)
        except Exception:
            bad += 1; print('FAIL', fn.__name__); traceback.print_exc()
    print('%d/%d passed' % (len(fns) - bad, len(fns)))
    sys.exit(1 if bad else 0)
