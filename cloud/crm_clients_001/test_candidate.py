"""Local unit tests for candidate_builder — CRM-CLIENTS (owner 02.01 «добавь клиентов»).

Fixture (cloud/crm_clients_001/fixtures/ua_logistics_web.py.txt) is the current live web module (reconstructed read-only).
Web-only change: the staff `board` gains registered=_registered_clients() (marker clientsreg-v1). The module imports
PA-only modules, so these tests transform + compile (syntax) the result rather than importing it — no DB/runtime needed.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def test_web_patch_applies_compiles_and_marks():
    out = C.transform_web(_WEB)
    compile(out, 'ua_logistics_web.py', 'exec')                                  # result is valid Python
    assert out.count('import ua_auction_clients as _clients') == 1               # defensive import added
    assert out.count(C.WEB_MARKER) == 1                                          # _registered_clients helper added
    assert out.count('rows = _clients.all_clients()') == 1                       # helper reads the registered base
    assert out.count('registered=_registered_clients())  # clientsreg-v1') == 1  # board returns the list
    # safety: no password field introduced; staff_view + owner-only pay gate + confirm flow untouched
    assert out.count('password') == _WEB.count('password')
    assert out.count("_roles.is_owner((real or client)['phone'])") >= 1
    assert out.count('store.staff_view()') == _WEB.count('store.staff_view()')
    assert out.count('store.confirm_declared(') == _WEB.count('store.confirm_declared(')


def test_build_is_web_only_and_changes():
    built = C.build({C.WEB: _WEB.encode('utf-8')})
    assert set(built) == {C.WEB}                                                 # only ua_logistics_web.py is produced
    assert built[C.WEB] != _WEB.encode('utf-8')                                  # and it is actually changed
    assert C.TARGETS == (C.WEB,)                                                 # web-only package


def test_already_patched_guard():
    patched = C.transform_web(_WEB)
    try:
        C.transform_web(patched)
    except C.CandidateError as error:
        assert 'ALREADY_PATCHED' in str(error)
    else:
        raise AssertionError('expected ALREADY_PATCHED on re-transform')


def test_anchors_are_unique_in_live():
    # every anchor the transform depends on must appear exactly once in the live module (fail loud otherwise)
    for anchor in (C._W_IMPORT, C._W_HELPER_ANCHOR, C._W_BOARD):
        assert _WEB.count(anchor) == 1, 'anchor not unique: ' + anchor[:40]


if __name__ == '__main__':
    _t = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _f = []
    for _fn in _t:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            import traceback
            _f.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
            traceback.print_exc()
    print('%d passed, %d failed' % (len(_t) - len(_f), len(_f)))
    sys.exit(1 if _f else 0)
