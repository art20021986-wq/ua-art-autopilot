"""Тесты сборщика среза «вход управляющего в CRM из личного кабинета» (CRM-KBSTAFF-001)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import candidate_builder as cb  # noqa: E402

# Модель живой страницы: объявлен вход-скрипт личного кабинета с условием «staff и нет авто»
# в трёх местах (href, текст, ранний return), режим «зайти от лица» и клиентская плитка.
SRC = ('<script>var API="/api/logistics/my",PAGE="/video/logistika.html",WORK="/video/logistika_work.html",D=null;'
       'var T={own:["Кабінет власника ›"],btn:["Кабінет логістики ›"]};function t(k){return T[k][0];}'
       'function draw(){var h1=document.querySelector(".h1");var b=document.createElement("a");'
       'b.href=' + cb.OLD + '?WORK:PAGE;'
       'b.textContent=' + cb.OLD + '?t("own"):t("btn");h1.appendChild(b);'
       'if(' + cb.OLD + ')return;'
       'var cars=D.cars||[],feed=D.feed||[];}'
       'Promise.all([fetch(API)]).then(function(x){var d=x[0];'
       'if(x[1]&&x[1].client&&x[1].client.acting)d.staff=false;D=d;draw();});</script>')


def test_transform_enables_owner_entry():
    out = cb.transform(SRC)
    assert out.count(cb.MARKER) == 3
    assert cb.OLD not in out
    assert out.count(cb.NEW_FN) == 3
    assert out.count(cb.NEW_FN + '?WORK:PAGE') == 1
    assert out.count(cb.NEW_FN + '?t("own"):t("btn")') == 1
    assert out.count('if(' + cb.NEW_FN + ')return;') == 1


def test_client_and_acting_paths_preserved():
    out = cb.transform(SRC)
    assert 'd.staff=false' in out           # «зайти от лица» цел
    assert 'var cars=D.cars||[]' in out     # клиентская плитка цела
    assert 'Кабінет власника ›' in out and 'WORK="/video/logistika_work.html"' in out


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


def test_prereq_required():
    broken = SRC.replace('var API="/api/logistics/my"', 'var API="/x"')
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'PREREQ_MISSING' in str(error)
    else:
        raise AssertionError('missing prereq not refused')


def test_wrong_anchor_count_is_refused():
    broken = SRC.replace('if(' + cb.OLD + ')return;', 'if(D.staff)return;', 1)  # теперь только 2 вхождения
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'ANCHOR:2' in str(error)
    else:
        raise AssertionError('wrong anchor count not refused')


def test_build_returns_single_target_bytes():
    result = cb.build({cb.TARGET: SRC.encode('utf-8')}, {})
    assert list(result) == [cb.TARGET]
    assert isinstance(result[cb.TARGET], bytes)
    assert result[cb.TARGET].decode('utf-8').count(cb.MARKER) == 3


if __name__ == '__main__':
    for name in sorted(n for n in dir() if n.startswith('test_')):
        globals()[name]()
        print('PASS', name)
