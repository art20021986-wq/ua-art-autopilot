"""Local unit tests for candidate_builder — the CRM-RORODEST-001 coordinated backend patch.

  ua_logistics.py (store): DESTS gains 'terminal_odesa' and 'terminal_vinnytsia' (validation list only).
  ua_logistics_web.py (web): DEST_UK Ukrainian labels for the two points; action 'route' records WHO (manager) + WHEN
  into the client route-change notification; the notify feature (roro-say-v1) stays intact.

Fixtures: ua_logistics.py.txt is the pristine live store; ua_logistics_web.py.txt is the CURRENT live web module (it
already carries the notify roro-say-v1 patch). These tests check the transform at the string level (anchors land once,
markers present, nothing dropped, both modules still compile).
"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_STORE = (_FIX / 'ua_logistics.py.txt').read_text(encoding='utf-8')
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def test_store_transform_adds_four_dests_and_compiles():
    out = C.transform(C.STORE, _STORE)
    ast.parse(out)
    assert out.count("DESTS = ('odesa', 'terminal_odesa', 'kyiv', 'terminal_vinnytsia')") == 1
    assert out.count("DESTS = ('odesa', 'kyiv')") == 0  # old 2-tuple fully gone


def test_web_transform_adds_labels_and_route_attribution():
    out = C.transform(C.WEB, _WEB)
    ast.parse(out)
    # Ukrainian client labels for the two new points
    assert out.count("'terminal_odesa': 'Митний термінал Одеса'") == 1
    assert out.count("'terminal_vinnytsia': 'Митний термінал Вінниця'") == 1
    # route action records who (manager name) + when and passes both into the notification
    assert out.count("{'route_line': line, 'by_name': _by, 'at': _at}") == 1
    assert out.count("_by = _full_name(user) or by") == 1
    # client text appends who changed it + date/time
    assert out.count("Змінив: %s, %s.") == 1
    # «Сообщить» (stage notify) now carries + shows WHO notified
    assert out.count("'by_name': (_full_name(user) or by)}") == 1
    assert out.count("Повідомив: %s.") == 1
    # the notify feature stays intact (this release is additive on top of it)
    assert out.count("if action == 'order_stage_notify':  # roro-say-v1") == 1
    assert out.count("if kind == 'rorostage':  # roro-say-v1") == 1
    assert out.count("    if kind == 'ready':") == 1


def test_markers_unique_and_absent_from_source():
    assert C.STORE_MARKER not in _STORE and C.transform(C.STORE, _STORE).count(C.STORE_MARKER) == 1
    assert C.WEB_MARKER not in _WEB and C.transform(C.WEB, _WEB).count(C.WEB_MARKER) == 1


def test_already_patched_guard():
    for name, src in ((C.STORE, _STORE), (C.WEB, _WEB)):
        out = C.transform(name, src)
        try:
            C.transform(name, out)
        except C.CandidateError as e:
            assert 'ALREADY_PATCHED' in str(e)
        else:
            raise AssertionError('expected ALREADY_PATCHED for ' + name)


def test_anchor_missing_aborts():
    for name in (C.STORE, C.WEB):
        try:
            C.transform(name, 'def nothing():\n    return 1\n')
        except C.CandidateError:
            pass
        else:
            raise AssertionError('expected anchor abort for ' + name)


def test_build_returns_both_modules_changed():
    out = C.build({C.STORE: _STORE.encode('utf-8'), C.WEB: _WEB.encode('utf-8')})
    assert sorted(out) == ['ua_logistics.py', 'ua_logistics_web.py']
    assert out[C.STORE] != _STORE.encode('utf-8') and out[C.WEB] != _WEB.encode('utf-8')


if __name__ == '__main__':
    _t = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _f = []
    for _fn in _t:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            _f.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
    print('%d passed, %d failed' % (len(_t) - len(_f), len(_f)))
    sys.exit(1 if _f else 0)
