"""Local unit tests for candidate_builder — the CRM-RORONOTIFY-001 additive, web-only backend patch
(ua_logistics_web.py): a new staff action 'order_stage_notify' that publishes a Ro-Ro route stage (sets its date and
notifies the client with the stage media) plus the Ukrainian client text kind 'rorostage'.

Fixture (fixtures/ua_logistics_web.py.txt): the CURRENT live web module (POST the roro-server release, i.e. it already
has the order_stage_date action), bot-token literals replaced by compilable placeholders outside every patch anchor.
These tests check the transform at the string level (anchors land once, markers present, nothing dropped, the module
still compiles, the approved client wording is embedded).
"""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')

# the exact Ukrainian client wording the owner approved (2026-12-31)
_APPROVED_TEMPLATE = "\u26f4 %s \u00b7 %s \u2192 %s \u2014 \u0435\u0442\u0430\u043f \u00ab%s\u00bb \u0432\u0438\u043a\u043e\u043d\u0430\u043d\u043e. \u0424\u043e\u0442\u043e \u0456 \u0432\u0456\u0434\u0435\u043e \u2014 \u043d\u0438\u0436\u0447\u0435 \u0442\u0430 \u0432 \u043a\u0430\u0431\u0456\u043d\u0435\u0442\u0456."


def test_web_transform_lands_and_valid_python():
    out = C.transform(C.WEB, _WEB)
    ast.parse(out)  # the patched module must be valid Python
    assert out.count("if action == 'order_stage_notify':  # roro-say-v1") == 1
    # order_stage_set_date is called by BOTH the new notify action and the existing order_stage_date action
    assert out.count("store.order_stage_set_date(data['id'], stage, by, at=data.get('at'))") == 2
    assert out.count("_event(order, 'rorostage', {'stage': stage}, _stage_media(order=order['id'], stage=stage), send=send)") == 1
    assert out.count("if kind == 'rorostage':  # roro-say-v1") == 1
    # existing actions and text kinds stay intact
    assert out.count("if action == 'order_stage_date':  # roro-server-v1") == 1
    assert out.count("    if action == 'stage':") == 1
    assert out.count("    if action == 'ready':") == 1
    assert out.count("    if kind == 'ready':") == 1


def test_client_text_is_the_approved_wording():
    out = C.transform(C.WEB, _WEB)
    assert _APPROVED_TEMPLATE in out
    # the stage names used in the message
    for name in ('\u0417\u0430\u0432\u0430\u043d\u0442\u0430\u0436\u0435\u043d\u043d\u044f \u043d\u0430 \u043f\u043e\u0440\u043e\u043c',
                 '\u041f\u0440\u0438\u0431\u0443\u0442\u0442\u044f \u0432 \u043f\u043e\u0440\u0442',
                 '\u0420\u043e\u0437\u043c\u0438\u0442\u043d\u0435\u043d\u043d\u044f', '\u0412\u0438\u0434\u0430\u0447\u0430'):
        assert name in out


def test_marker_unique_and_absent_from_source():
    out = C.transform(C.WEB, _WEB)
    assert C.WEB_MARKER not in _WEB and out.count(C.WEB_MARKER) == 1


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


def test_build_returns_web_only():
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
