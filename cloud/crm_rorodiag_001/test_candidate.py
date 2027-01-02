"""Local unit tests for the CRM-RORODIAG diagnostic candidate_builder. The transform only appends one harmless comment
marker to the web module (so a read-only preview has a patchable shadow); this package is never installed."""
import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def test_transform_appends_marker_and_compiles():
    out = C.transform(C.WEB, _WEB)
    ast.parse(out)
    assert out.count(C.MARK) == 1
    assert C.MARK not in _WEB
    assert out.endswith(C.MARK + '\n')
    # the rest of the module is untouched (diagnostic only appends)
    assert out[:len(_WEB)] == _WEB or out[:len(_WEB.rstrip('\n'))] == _WEB.rstrip('\n')


def test_already_patched_guard():
    out = C.transform(C.WEB, _WEB)
    try:
        C.transform(C.WEB, out)
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)
    else:
        raise AssertionError('expected ALREADY_PATCHED')


def test_unknown_target_aborts():
    try:
        C.transform('ua_logistics.py', 'x = 1\n')
    except C.CandidateError:
        pass
    else:
        raise AssertionError('expected UNKNOWN_TARGET')


def test_build_changes_web():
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
