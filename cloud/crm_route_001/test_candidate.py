"""Local unit tests for candidate_builder — the two route-editor patches (ua_logistics.py + ua_logistics_web.py). No PA.

The store module in the repo (ge_ua_crm_001/ua_logistics.py) is byte-identical to live (probe LOGISTSRC-20261226), so
it is the real fixture for the store patch. The live web module is NOT in the repo (and only a token-redacted copy was
captured), so the web patch is exercised against a minimal synthetic fixture carrying the exact anchors.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_REPO = Path(__file__).parents[1]
_STORE = _REPO / 'ge_ua_crm_001' / 'ua_logistics.py'

_WEB_FIXTURE = (
    "ORIGIN_UK = {'Поти': 'Поті', 'Батуми': 'Батумі', 'Рустави': 'Руставі'}\n"
    "DEST_UK = {'odesa': 'Одеса', 'kyiv': 'Київ'}\n"
    "STAFF_POST = ('pay', 'accept', 'form', 'gps', 'stage', 'ready', 'close', 'cancel', 'media_delete')\n"
    "\n\n"
    "class store:\n"
    "    class Refused(Exception):\n"
    "        pass\n"
    "    @staticmethod\n"
    "    def set_route(i, d, b):\n"
    "        return {'origin': 'Поти', 'route_type': 'Ro-Ro', 'europort': 'Констанца', 'dest': 'odesa', 'car': 'BMW'}\n"
    "\n\n"
    "def _event(order, kind, args, media_ids=(), send=None):\n"
    "    pass\n"
    "\n\n"
    "def text_uk(kind, args):\n"
    "    if kind == 'created':\n"
    "        return 'x'\n"
    "    return ''\n"
    "\n\n"
    "def staff_action(action, data, user, send=None):\n"
    "    by = 'x'\n"
    "    if action == 'pay':\n"
    "        return {}\n"
    "    raise store.Refused('not_found')\n"
)


# ── store (real repo fixture) ─────────────────────────────────────────────────────────────────────────────────────
def test_store_patch_applies_and_compiles():
    out = C.transform_store(_STORE.read_text(encoding='utf-8'))
    assert out.count("ROUTE_TYPES = ('Ro-Ro', 'Контейнеровоз')") == 1
    assert out.count("EUROPORTS = ('Констанца', 'Варна')") == 1
    assert out.count('\nSCHEMA = 2\n') == 1 and '\nSCHEMA = 1\n' not in out
    assert out.count("route_type TEXT NOT NULL DEFAULT ''") == 1
    assert out.count("europort TEXT NOT NULL DEFAULT ''") == 1
    assert out.count(C.STORE_MARKER) == 1
    assert 'duplicate column' in out                      # race-safe migration guard
    compile(out, 'ua_logistics.py', 'exec')


def test_store_already_patched():
    out = C.transform_store(_STORE.read_text(encoding='utf-8'))
    try:
        C.transform_store(out)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'STORE_ALREADY_PATCHED' in str(e)


def test_store_anchor_missing_aborts():
    try:
        C.transform_store("def nothing():\n    return 1\n")
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'STORE_ANCHOR' in str(e)


# ── web (synthetic fixture with the exact anchors) ────────────────────────────────────────────────────────────────
def test_web_patch_applies_and_compiles():
    out = C.transform_web(_WEB_FIXTURE)
    assert out.count("'media_delete', 'route')") == 1
    assert out.count('def _route_line(') == 1
    assert out.count("if action == 'route':") == 1
    assert out.count('store.set_route(') >= 1
    assert out.count("if kind == 'route':") == 1
    assert out.count("raise store.Refused('not_found')") == 1   # dispatch end survives
    compile(out, 'ua_logistics_web.py', 'exec')


def test_web_already_patched():
    out = C.transform_web(_WEB_FIXTURE)
    try:
        C.transform_web(out)
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'WEB_ALREADY_PATCHED' in str(e)


def test_web_anchor_missing_aborts():
    try:
        C.transform_web("STAFF_POST = ('pay',)\n")
        assert False, 'expected CandidateError'
    except C.CandidateError as e:
        assert 'WEB_ANCHOR' in str(e)


def test_build_returns_both_modules_changed():
    sources = {'ua_logistics.py': _STORE.read_bytes(), 'ua_logistics_web.py': _WEB_FIXTURE.encode('utf-8')}
    out = C.build(sources)
    assert set(out) == {'ua_logistics.py', 'ua_logistics_web.py'}
    for name in out:
        assert out[name] != sources[name]
        assert C.sha(out[name]) != C.sha(sources[name])
        compile(out[name], name, 'exec')


# ── behavioural: _route_line + text_uk route template produce the prototype string ───────────────────────────────
# NOTE: no exec()/eval() — the execution contract (automation/execution_contract.py) AST-forbids those in any package
# file. Functions are rebuilt from the compiled module's code objects via FunctionType, with the globals they need.
def _web_funcs(names):
    import types as _t
    import builtins as _b
    out = C.transform_web(_WEB_FIXTURE)
    code = compile(out, 'web', 'exec')
    found = {}

    def walk(co):
        for const in co.co_consts:
            if isinstance(const, _t.CodeType):
                if const.co_name in names:
                    found[const.co_name] = const
                walk(const)

    walk(code)
    glob = {'__builtins__': _b,
            'ORIGIN_UK': {'Поти': 'Поті', 'Батуми': 'Батумі', 'Рустави': 'Руставі'},
            'DEST_UK': {'odesa': 'Одеса', 'kyiv': 'Київ'}}
    return {n: _t.FunctionType(found[n], glob) for n in names}


def test_route_line_and_notification_text():
    fns = _web_funcs(('_route_line', 'text_uk'))
    order = {'origin': 'Поти', 'route_type': 'Ro-Ro', 'europort': 'Констанца', 'dest': 'odesa', 'car': 'BMW'}
    line = fns['_route_line'](order)
    assert line == 'Ro-Ro · Поті → Констанца → Одеса'
    text = fns['text_uk']('route', {'car': 'BMW', 'route_line': line})
    assert 'маршрут оновлено' in text and line in text
    assert fns['text_uk']('whatever', {}) == ''            # unknown kind stays safe


if __name__ == '__main__':
    _tests = [v for k, v in sorted(globals().items()) if k.startswith('test_') and callable(v)]
    _failed = []
    for _fn in _tests:
        try:
            _fn()
            print('ok   ' + _fn.__name__)
        except Exception as _e:  # noqa: BLE001
            _failed.append(_fn.__name__)
            print('FAIL ' + _fn.__name__ + ': ' + repr(_e))
    print('%d passed, %d failed' % (len(_tests) - len(_failed), len(_failed)))
    sys.exit(1 if _failed else 0)
