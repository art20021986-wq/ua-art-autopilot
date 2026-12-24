"""Local unit tests for candidate_builder — the surgical ua_logistics_web staff-gate patch. No live PA."""
import sys
import types as _t
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

SNAPSHOT = Path(__file__).parents[1] / 'ge_ua_crm_001' / 'ua_logistics_web.py'


def test_anchors_present_in_snapshot():
    src = SNAPSHOT.read_text(encoding='utf-8')
    assert src.count(C._STAFF_OLD) == 2, src.count(C._STAFF_OLD)
    assert src.count(C._UPLOAD_OLD) == 1
    assert src.count(C._ACTION_OLD) == 1
    assert C.MARKER not in src


def test_transform_applies_four_edits():
    src = SNAPSHOT.read_text(encoding='utf-8')
    out = C.transform(src)
    assert out.count(C.MARKER) == 2
    # the two actor edits add two new (real or client) uses on top of the one already in create_order
    assert out.count('(real or client)') == src.count('(real or client)') + 2
    assert C._UPLOAD_NEW in out and C._ACTION_NEW in out
    assert C._STAFF_OLD not in out
    assert C._UPLOAD_OLD not in out
    assert C._ACTION_OLD not in out
    # the staff patch adds exactly one line per staff site (the lazy import), so +2 lines overall
    assert len(out.splitlines()) - len(src.splitlines()) == 2


def test_transform_already_patched():
    src = SNAPSHOT.read_text(encoding='utf-8')
    out = C.transform(src)
    try:
        C.transform(out)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)


def test_transform_anchor_not_found():
    try:
        C.transform("def other():\n    return 1\n")
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'STAFF_ANCHOR_NOT_FOUND' in str(e)


def test_build_changes_only_target_bytes():
    src = SNAPSHOT.read_text(encoding='utf-8').encode('utf-8')
    out = C.build({C.TARGET: src})
    assert set(out) == {C.TARGET}
    assert out[C.TARGET] != src
    assert C.sha(out[C.TARGET]) != C.sha(src)


# ── behavioural: the patched staff expression recognises an admin even on a client login ─────────────────────────
def _staff_fn():
    """Build the patched staff expression as a callable via compile (NO exec/eval — forbidden by the execution
    contract), with a fake ua_site_roles whose is_admin reads a provided set."""
    import builtins as _b
    expr = C._STAFF_NEW.split('staff = ', 1)[1].strip()
    src = "def staff_of(real, client, _roles):\n    return " + expr + "\n"
    code = compile(src, '<staff>', 'exec')
    func_code = next(c for c in code.co_consts if isinstance(c, _t.CodeType) and c.co_name == 'staff_of')
    return _t.FunctionType(func_code, {'__builtins__': _b})


def _roles_with(admins):
    ns = _t.SimpleNamespace()
    ns.is_admin = lambda phone: phone in admins
    return ns


def test_patched_gate_grants_manager_login():
    staff_of = _staff_fn()
    roles = _roles_with(set())
    assert staff_of({'role': 'manager'}, {'phone': '+1'}, roles) is True


def test_patched_gate_grants_admin_on_client_login():
    staff_of = _staff_fn()
    roles = _roles_with({'+380992222002'})
    # real is None (ordinary client login), client phone is in the admin registry -> staff True (the new behaviour)
    assert staff_of(None, {'phone': '+380992222002'}, roles) is True


def test_patched_gate_denies_plain_client():
    staff_of = _staff_fn()
    roles = _roles_with({'+380992222002'})
    assert staff_of(None, {'phone': '+70000'}, roles) is False
    # client None must not crash (file() gate can see client None)
    assert staff_of(None, None, roles) is False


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
