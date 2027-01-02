"""Local unit tests for candidate_builder — the CRM-RORODEST-STAFFPOST web fix.

Bug (owner live test 2027-01-02): «Сообщить» returned «Не получилось» and the Ro-Ro stage date would not save. The POST
handler dispatches an action only when it is in the STAFF_POST whitelist, else returns 404; order_stage_notify /
order_stage_date / stage_date had staff_action branches but were never in STAFF_POST. Fix: one edit adds those three to
STAFF_POST.

Fixture: ua_logistics_web.py.txt is the CURRENT live web module (already carries the DEST_UK.get safety fix and the
rorodest-v1 features). These tests check the transform at the string level (the anchor lands once, the whitelist now
contains the three actions, the earlier fixes survive, the module still compiles).
"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def _staff_post_members(text):
    import re
    m = re.search(r"STAFF_POST = \(([^)]*)\)", text)
    return [x.strip().strip("'") for x in m.group(1).split(',')]


def test_web_transform_whitelists_stage_actions_and_compiles():
    out = C.transform(C.WEB, _WEB)
    ast.parse(out)
    members = _staff_post_members(out)
    for a in ('order_stage_notify', 'order_stage_date', 'stage_date'):
        assert a in members, a + ' must be whitelisted after the fix'
    # the bug state (those actions absent) must be gone
    before = _staff_post_members(_WEB)
    assert 'order_stage_notify' not in before  # fixture carries the bug
    # the three actions already have staff_action branches — the fix only whitelists them
    assert out.count("if action == 'order_stage_notify':  # roro-say-v1") == 1
    assert out.count("if action == 'order_stage_date':  # roro-server-v1") == 1


def test_earlier_dest_fix_stays_intact():
    out = C.transform(C.WEB, _WEB)
    assert out.count("DEST_UK.get(args['dest'], '—')") == 2
    assert out.count("DEST_UK.get(order['dest'], '—')") == 1
    assert out.count("Повідомив: %s.") == 1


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
