"""Tests for CRM-STAFF-NORM candidate_builder: widen the LOGISTAFF admin check to match admins() by last-9 digits.
Pytest-independent (the execution contract runs this file as __main__)."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate_builder as C  # noqa: E402

# Compile the actual NEW expression into a real function (compile + FunctionType; no eval/exec, which the
# execution contract forbids), so the generator expression closes over the function's locals as in real code.
_FN_SRC = "def _probe(_roles, client):\n    return " + C.NEW + "\n"
_FN_CODE = [c for c in compile(_FN_SRC, '<staffnorm-test>', 'exec').co_consts if isinstance(c, types.CodeType)][0]
_PROBE = types.FunctionType(_FN_CODE, {})

# Synthetic POST-LOGISTAFF module fixture: the admin-check fragment appears exactly twice (handle() + file()),
# plus the (real or client) actor widening and the NOTIF-SPLIT _chat line that must survive.
_GATE = ("        import ua_site_roles as _roles\n"
         "        staff = (real is not None and real.get('role') == 'manager')"
         " or (client is not None and _roles.is_admin(client['phone']))\n")
SRC = ("def handle(self, action, environ):\n" + _GATE +
       "            return '200 OK', save_upload(environ['wsgi.input'], length, query, (real or client))\n"
       "    def file(self, media_id, environ, start_response):\n" + _GATE +
       "            return '200 OK', staff_action(action, data, (real or client))\n"
       "        " + C._CHAT_KEEP + "\n")


class _FakeRoles:
    def __init__(self, admins):
        self._a = set(admins)

    def admins(self):
        return set(self._a)

    def is_admin(self, phone):
        return phone in self._a


def _eval_new(admins, client_phone):
    return _PROBE(_FakeRoles(admins), {'phone': client_phone})


def test_anchor_present_twice():
    assert SRC.count(C.OLD) == 2, SRC.count(C.OLD)
    assert C.MARKER not in SRC


def test_transform_widens_both_gates():
    out = C.transform(SRC)
    assert out.count(C.MARKER) == 2
    assert out.count(C.OLD) == 2            # the exact is_admin call is kept as the first operand
    assert out.count('(real or client)') == SRC.count('(real or client)')  # actor widening untouched
    assert out.count(C._CHAT_KEEP) == SRC.count(C._CHAT_KEEP) == 1          # _chat survives


def test_already_patched_refused():
    out = C.transform(SRC)
    try:
        C.transform(out)
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)
    else:
        raise AssertionError('reapply not refused')


def test_wrong_anchor_count_refused():
    one_gate = "def handle():\n" + _GATE   # only one occurrence
    try:
        C.transform(one_gate)
    except C.CandidateError as e:
        assert 'ANCHOR_COUNT:1' in str(e)
    else:
        raise AssertionError('wrong count not refused')


def test_build_returns_single_target_bytes():
    result = C.build({C.TARGET: SRC.encode('utf-8')})
    assert list(result) == [C.TARGET]
    assert result[C.TARGET].decode('utf-8').count(C.MARKER) == 2


def test_norm_matches_across_formats():
    # admins() holds +380… ; a client phone WITHOUT + must still be recognised (last-9 digits).
    assert _eval_new({'+380992222002'}, '380992222002') is True
    assert _eval_new({'+380992222002'}, '0992222002') is True
    assert _eval_new({'+380992222002'}, '+380992222002') is True      # exact is_admin path


def test_norm_denies_non_admin():
    # a different number is NOT granted (last-9 differ, not in admins()).
    assert _eval_new({'+380992222002'}, '+380991110000') is False
    assert _eval_new(set(), '+380992222002') is False


if __name__ == '__main__':
    _tests = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _failed = []
    for _fn in _tests:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:
            _failed.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
    print('%d passed, %d failed' % (len(_tests) - len(_failed), len(_failed)))
    sys.exit(1 if _failed else 0)
