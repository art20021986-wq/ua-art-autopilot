"""Тесты сборщика общего среза (плитки CRM + 4 экрана кабинета управления)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import candidate_builder as cb  # noqa: E402

SRC = ('<style>.x{color:#000}</style>'
       'var S={};S.home=function(){return ["Главная",'
       '\'<div class="tb">Мой кабинет</div>\'+'
       '\'<div class="sum"><div class="r" data-go="todo"></div></div>\'+'
       '\'<div class="sec2"><div class="sh2">Грузия · до отправки <span>шаги 1–4</span></div></div>\'];};'
       'function row(n,ic,t,sm,b,g){return g;}')


def test_transform_adds_four_screens_and_tiles():
    out = cb.transform(SRC)
    for key in cb.SCREEN_KEYS:
        assert ('S.' + key + '=function') in out
    assert cb.MARKER in out
    assert 'CRM' in out and 'управление' in out


def test_inverse_restores_exact_source():
    assert cb.inverse(cb.transform(SRC)) == SRC


def test_already_applied_is_refused():
    once = cb.transform(SRC)
    try:
        cb.transform(once)
    except ValueError as error:
        assert 'ALREADY_APPLIED' in str(error)
    else:
        raise AssertionError('reapply not refused')


def test_missing_screens_anchor_is_refused():
    broken = SRC.replace('var S={};', 'var S=Object();')
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'SCREENS_ANCHOR' in str(error)
    else:
        raise AssertionError('missing screens anchor not refused')


def test_missing_tiles_anchor_is_refused():
    broken = SRC.replace('Грузия', 'Georgia')
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'TILES_ANCHOR' in str(error)
    else:
        raise AssertionError('missing tiles anchor not refused')


def test_build_returns_single_target_bytes():
    result = cb.build({cb.TARGET: SRC.encode('utf-8')}, {})
    assert list(result) == [cb.TARGET]
    assert isinstance(result[cb.TARGET], bytes)
    assert cb.MARKER in result[cb.TARGET].decode('utf-8')


if __name__ == '__main__':
    for name in sorted(n for n in dir() if n.startswith('test_')):
        globals()[name]()
        print('PASS', name)
