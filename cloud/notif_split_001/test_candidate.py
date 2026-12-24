"""Local unit tests for candidate_builder — the surgical ua_logistics_web._chat patch. No live PA."""
import sys
import types as _t
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

SNAPSHOT = Path(__file__).parents[1] / 'ge_ua_crm_001' / 'ua_logistics_web.py'


def test_transform_on_live_snapshot():
    """The newest in-repo snapshot of the live module still carries the exact anchor → patch applies once."""
    src = SNAPSHOT.read_text(encoding='utf-8')
    assert C._OLD_CHAT in src and src.count(C._OLD_CHAT) == 1
    out = C.transform(src)
    assert C._NEW_CHAT in out
    assert C._OLD_CHAT not in out
    # exactly one line changed
    before, after = src.splitlines(), out.splitlines()
    assert len(before) == len(after)
    assert sum(1 for a, b in zip(before, after) if a != b) == 1


def test_transform_anchor_not_found():
    try:
        C.transform("def other():\n    return 1\n")
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'ANCHOR_NOT_FOUND' in str(e)


def test_transform_already_patched():
    try:
        C.transform(C._NEW_CHAT)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)


def test_transform_ambiguous():
    try:
        C.transform(C._OLD_CHAT + "\n" + C._OLD_CHAT)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'ANCHOR_AMBIGUOUS' in str(e)


def test_build_changes_only_target_bytes():
    src = SNAPSHOT.read_text(encoding='utf-8').encode('utf-8')
    out = C.build({C.TARGET: src})
    assert set(out) == {C.TARGET}
    assert out[C.TARGET] != src
    assert C.sha(out[C.TARGET]) != C.sha(src)


# ── behavioural: the patched _chat routes correctly, the original does not ───────────────────────────────────────
def _exec_chat(func_block):
    """Build just the _chat function from its source via compile (NO exec/eval — forbidden by the execution
    contract), with a fake ua_lot_alerts, and return the callable."""
    import builtins as _b
    fake = _t.ModuleType('ua_lot_alerts')
    holder = {}

    def contact_of(phone):
        return holder.get(phone)
    fake.contact_of = contact_of
    sys.modules['ua_lot_alerts'] = fake
    module_code = compile(func_block, '<chat>', 'exec')
    func_code = next(c for c in module_code.co_consts
                     if isinstance(c, _t.CodeType) and c.co_name == '_chat')
    return _t.FunctionType(func_code, {'__builtins__': _b}), holder


def test_patched_chat_prefers_logistics_else_falls_back():
    chat_new, holder = _exec_chat(C._NEW_CHAT)
    holder['+1'] = {'chat_id': -111, 'logistics_group': -222}   # owner: logistics set → new group
    holder['+2'] = {'chat_id': -333, 'logistics_group': None}   # other client: no logistics → old group
    holder['+3'] = {'chat_id': -444}                            # column absent in dict → old group
    assert chat_new('+1') == -222
    assert chat_new('+2') == -333
    assert chat_new('+3') == -444
    assert chat_new('+missing') is None


def test_original_chat_ignores_logistics():
    chat_old, holder = _exec_chat(C._OLD_CHAT)
    holder['+1'] = {'chat_id': -111, 'logistics_group': -222}
    assert chat_old('+1') == -111        # proves the patch is what changes routing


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
