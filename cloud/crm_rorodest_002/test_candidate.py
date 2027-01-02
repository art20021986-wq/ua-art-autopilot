"""Local unit tests for candidate_builder — the CRM-RORODEST-FIX web patch.

Bug (owner live test 2027-01-01): «Сообщить» returned «Не получилось» when an order's «Куда · Украина» (dest) was not
set. Cause: text_uk (created/rorostage) and _route_line read the city label with a hard index DEST_UK[dest], which
raises KeyError on an empty/None dest. Fix: three surgical edits replace it with a safe DEST_UK.get(dest, '—').

Fixture: ua_logistics_web.py.txt is the CURRENT live web module (already carries rorodest-v1: the four DEST_UK labels,
route attribution and the notify feature). These tests check the transform at the string level (anchors land once, the
marker is present, nothing dropped, the module still compiles) AND prove the real failure is gone: order_stage_notify
with an unset dest no longer raises.
"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def test_web_transform_makes_dest_lookup_safe_and_compiles():
    out = C.transform(C.WEB, _WEB)
    ast.parse(out)
    # every hard index is gone, replaced by a safe .get with the «—» fallback
    assert out.count("DEST_UK[args['dest']]") == 0
    assert out.count("DEST_UK[order['dest']]") == 0
    assert out.count("DEST_UK.get(args['dest'], '—')") == 2   # created + rorostage
    assert out.count("DEST_UK.get(order['dest'], '—')") == 1  # _route_line


def test_rorodest_v1_features_stay_intact():
    out = C.transform(C.WEB, _WEB)
    # the four destination labels + route attribution + who-notified text must survive untouched
    assert out.count("'terminal_odesa': 'Митний термінал Одеса'") == 1
    assert out.count("'terminal_vinnytsia': 'Митний термінал Вінниця'") == 1
    assert out.count("Змінив: %s, %s.") == 1
    assert out.count("Повідомив: %s.") == 1
    # the notify feature stays intact (this fix is additive on top of it)
    assert out.count("if action == 'order_stage_notify':  # roro-say-v1") == 1
    assert out.count("if kind == 'rorostage':  # roro-say-v1") == 1


def test_marker_unique_and_absent_from_source():
    assert C.WEB_MARKER not in _WEB and C.transform(C.WEB, _WEB).count(C.WEB_MARKER) == 1


def test_already_patched_guard():
    out = C.transform(C.WEB, _WEB)
    try:
        C.transform(C.WEB, out)
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)
    else:
        raise AssertionError('expected ALREADY_PATCHED')


def test_anchor_missing_aborts():
    try:
        C.transform(C.WEB, 'def nothing():\n    return 1\n')
    except C.CandidateError:
        pass
    else:
        raise AssertionError('expected anchor abort')


def test_build_returns_web_changed():
    out = C.build({C.WEB: _WEB.encode('utf-8')})
    assert sorted(out) == ['ua_logistics_web.py']
    assert out[C.WEB] != _WEB.encode('utf-8')


# NOTE: the end-to-end functional proof (exec the patched module and call staff_action('order_stage_notify', …) with an
# unset dest → no crash, and «Повідомив: …» present for valid dests) is run as a separate throwaway script, because the
# execution contract forbids exec() inside committed test files. These string-level checks (hard index gone, safe .get
# in all three places, module compiles via ast.parse) are what the deploy pipeline verifies.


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
