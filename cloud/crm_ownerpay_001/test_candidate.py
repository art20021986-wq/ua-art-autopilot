"""Local unit tests for candidate_builder — the surgical owner-only pay guard in ua_logistics_web. No live PA.

The live module is the CRM-LOGISTAFF-patched one, so the test fixture is built by applying that patch to the repo
snapshot (ge_ua_crm_001/ua_logistics_web.py) and then exercising THIS patch on top of it.
"""
import sys
import types as _t
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_REPO = Path(__file__).parents[1]
_SNAPSHOT = _REPO / 'ge_ua_crm_001' / 'ua_logistics_web.py'


def _live():
    """The current live module: the repo snapshot with the CRM-LOGISTAFF staff-gate/actor patch applied.

    The LOGISTAFF builder shares the module name `candidate_builder`, so it is loaded from its file path under a
    distinct name to avoid clobbering THIS package's C."""
    import importlib.util
    path = _REPO / 'crm_logistics_staff_001' / 'candidate_builder.py'
    spec = importlib.util.spec_from_file_location('logistaff_candidate_builder', path)
    logistaff = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(logistaff)
    return logistaff.transform(_SNAPSHOT.read_text(encoding='utf-8'))


def test_anchors_present_in_live_fixture():
    src = _live()
    assert src.count(C._ACTION_OLD) == 1, src.count(C._ACTION_OLD)
    assert C._IMPORT_REQUIRED in src
    assert C.MARKER not in src


def test_transform_inserts_one_owner_guard():
    src = _live()
    out = C.transform(src)
    assert out.count(C.MARKER) == 1
    assert "{'error': 'owner_only'}" in out
    assert "if action == 'pay' and not _roles.is_owner((real or client)['phone']):" in out
    # the dispatch line survives (it is the last line of the replacement)
    assert C._ACTION_OLD in out
    # exactly two new lines (the guard: an if and its return)
    assert len(out.splitlines()) - len(src.splitlines()) == 2
    # the CRM-LOGISTAFF staff gate and the NOTIF-SPLIT _chat line are untouched
    assert out.count("_roles.is_admin(client['phone'])") == src.count("_roles.is_admin(client['phone'])")
    # whatever _chat lines exist are preserved (the repo snapshot predates NOTIF-SPLIT, the live module has it)
    assert out.count(C._CHAT_KEEP) == src.count(C._CHAT_KEEP)


def test_transform_already_patched():
    out = C.transform(_live())
    try:
        C.transform(out)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)


def test_transform_requires_logistaff_import():
    # the raw snapshot has neither the `_roles` import nor the post-LOGISTAFF actor line → abort, never mis-patch
    try:
        C.transform(_SNAPSHOT.read_text(encoding='utf-8'))
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'LOGISTAFF_IMPORT_MISSING' in str(e)


def test_transform_action_anchor_not_found():
    src = C._IMPORT_REQUIRED + "\ndef other():\n    return 1\n"
    try:
        C.transform(src)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'ACTION_ANCHOR_NOT_FOUND' in str(e)


def test_build_changes_only_target_bytes():
    src = _live().encode('utf-8')
    out = C.build({C.TARGET: src})
    assert set(out) == {C.TARGET}
    assert out[C.TARGET] != src
    assert C.sha(out[C.TARGET]) != C.sha(src)
    # the patched module still compiles
    compile(out[C.TARGET], C.TARGET, 'exec')


# ── behavioural: the inserted guard lets ONLY the owner confirm a payment ────────────────────────────────────────
def _guard_fn():
    """Compile the exact inserted guard as a predicate (True = allowed through to staff_action)."""
    import builtins as _b
    src = ("def pay_allowed(action, real, client, _roles):\n"
           "    if action == 'pay' and not _roles.is_owner((real or client)['phone']):\n"
           "        return False\n"
           "    return True\n")
    code = compile(src, '<guard>', 'exec')
    fn = next(c for c in code.co_consts if isinstance(c, _t.CodeType) and c.co_name == 'pay_allowed')
    return _t.FunctionType(fn, {'__builtins__': _b})


def _roles_with(owners):
    ns = _t.SimpleNamespace()
    ns.is_owner = lambda phone: phone in owners
    return ns


def test_owner_may_confirm_pay():
    allowed = _guard_fn()
    roles = _roles_with({'+380992222002'})
    # owner signs in with a client account (real is None, client carries the phone)
    assert allowed('pay', None, {'phone': '+380992222002'}, roles) is True


def test_manager_may_not_confirm_pay():
    allowed = _guard_fn()
    roles = _roles_with({'+380992222002'})
    # an ordinary manager (not the owner) is refused for 'pay'
    assert allowed('pay', {'phone': '+380990000001', 'role': 'manager'}, None, roles) is False
    # a site admin who is not the owner, acting via their client login, is also refused
    assert allowed('pay', None, {'phone': '+380991111111'}, roles) is False


def test_non_pay_actions_unaffected():
    allowed = _guard_fn()
    roles = _roles_with(set())  # even with no owner configured, non-pay staff actions pass the guard
    for action in ('accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete'):
        assert allowed(action, {'phone': '+380990000001', 'role': 'manager'}, None, roles) is True
