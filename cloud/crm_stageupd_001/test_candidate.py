"""Local unit tests for candidate_builder — the CRM-STAGEUPD-001 additive backend patch (ua_logistics.py +
ua_logistics_web.py): a new stage_set_date() function + «stage_date» web action to set/correct any stage's date. No PythonAnywhere.

Fixtures (cloud/crm_stageupd_001/fixtures/, kept as .py.txt so they are test data, not package modules): the CURRENT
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


def test_store_adds_stage_set_date():
    out = C.transform_store(_STORE)
    assert out.count("def stage_set_date(container_id, stage, by, at=None, db=None):  # srv-stageupd-v1") == 1
    assert out.count("ON CONFLICT(container_id, stage) ") == 1              # upsert only done_at
    assert out.count("DO UPDATE SET done_at = excluded.done_at") == 1
    assert out.count('# srv-stageupd-v1') == 1
    # existing logic untouched
    assert out.count('def stage_done(') == 1
    assert out.count('def close_route(') == 1
    assert out.count('def _need_media(connection, stage, order_id=None, container_id=None):') == 1
    assert out.count("INSERT OR IGNORE INTO stages VALUES (?, 9, ?, ?, ?)") == 1  # close_route insert untouched
    # the new function uses only module-level deps that exist in the live module (compiled server-side by the preview)
    import re
    body = re.search(r'def stage_set_date\(.*?\n    return stamp\n', out, re.S).group(0)
    assert 'raise Refused(' in body and 'now()' in body and '_container_row(' in body
    assert "str(at)[:40] if at else now()" in body                        # empty date -> now()


def test_store_already_patched():
    out = C.transform_store(_STORE)
    try:
        C.transform_store(out)
    except C.CandidateError as e:
        assert 'ALREADY_PATCHED' in str(e)
    else:
        raise AssertionError('expected STORE_ALREADY_PATCHED')


def test_web_adds_stage_date_action():
    out = C.transform_web(_WEB)
    assert out.count("if action == 'stage_date':  # srv-stageupd-v1") == 1
    assert out.count("store.stage_set_date(data['id'], stage, by, at=data.get('at'))") == 1
    assert out.count("    if action == 'stage':") == 1                    # existing stage action kept
    assert out.count("    if action == 'ready':") == 1                    # ready action kept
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
