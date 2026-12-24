"""Тесты сборщика кандидата среза C1 (вставка входа «Управление CRM / логистики»)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import candidate_builder as cb  # noqa: E402

SRC = ('<style>.x{color:#000}</style>'
       'var H=\'<div class="tb">Мой кабинет</div>\'+'
       '\'<div class="sum"><div class="r" data-go="todo"><b>1</b></div></div>\'+'
       '\'<div class="sec2"></div>\';S.home=function(){};')


def test_transform_inserts_entry_and_style():
    out = cb.transform(SRC)
    assert '\U0001F451 Управление CRM / логистики' in out
    assert '.crmhero{' in out
    assert out.count('<div class="sum">') == 1
    assert 'S.home=function' in out


def test_inverse_restores_exact_source():
    assert cb.inverse(cb.transform(SRC)) == SRC


def test_already_applied_is_refused():
    once = cb.transform(SRC)
    try:
        cb.transform(once)
    except ValueError as error:
        assert 'ALREADY_APPLIED' in str(error)
    else:
        raise AssertionError('reapply was not refused')


def test_missing_home_anchor_is_refused():
    broken = SRC.replace('<div class="sum">', '<div class="other">')
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'HOME_ANCHOR' in str(error)
    else:
        raise AssertionError('missing home anchor was not refused')


def test_missing_style_anchor_is_refused():
    broken = SRC.replace('</style>', '')
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'STYLE_ANCHOR' in str(error)
    else:
        raise AssertionError('missing style anchor was not refused')


def test_build_returns_single_target_bytes():
    result = cb.build({cb.TARGET: SRC.encode('utf-8')}, {})
    assert list(result) == [cb.TARGET]
    assert isinstance(result[cb.TARGET], bytes)
    assert '.crmhero{' in result[cb.TARGET].decode('utf-8')


if __name__ == '__main__':
    for name in sorted(n for n in dir() if n.startswith('test_')):
        globals()[name]()
        print('PASS', name)
