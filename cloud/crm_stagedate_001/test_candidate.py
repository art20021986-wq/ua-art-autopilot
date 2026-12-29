"""Local unit tests for candidate_builder — the CRM-STAGEDATE-001 additive backend patch (ua_logistics.py +
ua_logistics_web.py): an optional manual date for a route stage on step 5. No PythonAnywhere.

Fixtures (cloud/crm_stagedate_001/fixtures/, kept as .py.txt so they are test data, not package modules): the CURRENT
live modules captured read-only by LOGISTSRC-20261229, with secrets token-redacted. Because the redaction replaces
secret literals with a placeholder, the fixtures are NOT valid Python — so these tests check the transform at the STRING
level (anchors land exactly once, markers present, everything else preserved). The real live modules are compiled and
re-validated on PythonAnywhere by the read-only preview (deployment_remote.smoke compiles each patched module) before
any install.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import candidate_builder as C  # noqa: E402

_FIX = Path(__file__).parent / 'fixtures'
_STORE = (_FIX / 'ua_logistics.py.txt').read_text(encoding='utf-8')
_WEB = (_FIX / 'ua_logistics_web.py.txt').read_text(encoding='utf-8')


def test_store_accepts_optional_manual_date():
    out = C.transform_store(_STORE)
    assert out.count("def stage_done(container_id, stage, by, via='hand', db=None, at=None):") == 1
    assert out.count("stamp = str(at)[:40] if at else now()  # srv-stagedate-v1") == 1
    assert out.count('def stage_done(') == 1
    assert out.count('def _need_media(') == 1                              # media mandatory check untouched
    # no schema/arity change: the two `INTO stages VALUES` inserts keep their shape
    assert out.count("INTO stages VALUES") == 2
    assert out.count("INSERT INTO stages VALUES (?, ?, ?, ?, ?)") == 1     # stage_done insert, still 5 values
    assert out.count("INSERT OR IGNORE INTO stages VALUES (?, 9, ?, ?, ?)") == 1  # close_route insert untouched
    # additive: exactly one logic line added (the stamp line gains a branch, signature gains a kwarg)
    assert len(out.splitlines()) == len(_STORE.splitlines())


def test_store_already_patched():
    out = C.transform_store(_STORE)
    try:
        C.transform_store(out)
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)
    else:
        raise AssertionError('expected STORE_ALREADY_PATCHED')


def test_web_passes_date_through():
    out = C.transform_web(_WEB)
    assert out.count("store.stage_done(data['id'], stage, by, at=data.get('at'))") == 1
    assert out.count('store.stage_done(') == 1                             # called exactly once
    assert out.count("if action == 'stage':") == 1                        # stage action kept
    assert "if action == 'pay' and not _roles.is_owner" in out            # OWNERPAY gate untouched elsewhere


def test_web_already_patched():
    out = C.transform_web(_WEB)
    try:
        C.transform_web(out)
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)
    else:
        raise AssertionError('expected WEB_ALREADY_PATCHED')


def test_anchor_missing_aborts():
    for fn in (C.transform_store, C.transform_web):
        try:
            fn('def nothing():\n    return 1\n')
        except C.CandidateError:
            pass
        else:
            raise AssertionError('expected anchor abort for %s' % fn.__name__)


def test_build_returns_both_modules():
    out = C.build({C.STORE: _STORE.encode('utf-8'), C.WEB: _WEB.encode('utf-8')})
    assert sorted(out) == ['ua_logistics.py', 'ua_logistics_web.py']
    assert out[C.STORE] != _STORE.encode('utf-8') and out[C.WEB] != _WEB.encode('utf-8')
