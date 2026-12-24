"""Тесты сборщика среза «живой экран Клиенты» (CRM-CABCLI-001)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import candidate_builder as cb  # noqa: E402

# Модель живой страницы после CRM-CABFULL-001: есть маркер кабинета и демо-экран S.clients.
SRC = ('<script>var S={};' + cb.OLD +
       'S.team=function(){return["Команда","x"];};'
       'function esc(s){return s;}var B={orders:[]};</script>'
       '<!--crmfull-v1-->')


def test_transform_replaces_demo_with_live():
    out = cb.transform(SRC)
    assert cb.MARKER in out
    assert cb.OLD not in out
    assert 'B.orders' in out and "return['Клиенты'" in out
    # демо-данные ушли, прочее цело
    assert 'Иван П.' not in out
    assert 'S.team=function' in out and '<!--crmfull-v1-->' in out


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


def test_prereq_crmfull_required():
    broken = SRC.replace('<!--crmfull-v1-->', '')
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'PREREQ_MISSING' in str(error)
    else:
        raise AssertionError('missing crmfull prereq not refused')


def test_missing_anchor_is_refused():
    broken = SRC.replace(cb.OLD, 'S.clients=function(){return["Клиенты","other"];};')
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'ANCHOR' in str(error)
    else:
        raise AssertionError('missing clients anchor not refused')


def test_build_returns_single_target_bytes():
    result = cb.build({cb.TARGET: SRC.encode('utf-8')}, {})
    assert list(result) == [cb.TARGET]
    assert isinstance(result[cb.TARGET], bytes)
    assert cb.MARKER in result[cb.TARGET].decode('utf-8')


if __name__ == '__main__':
    for name in sorted(n for n in dir() if n.startswith('test_')):
        globals()[name]()
        print('PASS', name)
