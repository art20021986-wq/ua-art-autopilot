"""Тесты сборщика среза «кабинет клиента в новом стиле» (CRM-NEWSTYLE-CLIENT-001)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import candidate_builder as cb  # noqa: E402

# Модель живой страницы: заголовок, внешний стиль, несколько inline-блоков и единственный </head>,
# затем тело с данными/скриптом. Трансформ только добавляет блок стиля перед </head>.
SRC = ('<!doctype html><html lang="uk"><head><meta charset="utf-8">'
       '<link rel="stylesheet" href="ua-v203.css">'
       '<style id="ua-cabinet-v1">.cab{color:#fff}</style>'
       '<style id="ua-manager-v13">.mr-g{background:#13233a}</style>'
       '</head><body><div class="cab">'
       '<script>var API="/api/logistics/my";fetch("/api/auction/me");</script>'
       '<b data-uk="Мій кабінет">Мій кабінет</b></div></body></html>')


def test_transform_appends_one_style_block():
    out = cb.transform(SRC)
    assert out.count(cb.MARKER) == 1
    assert out.count(cb.BLOCK) == 1
    assert 'id="ua-newstyle-client"' in out
    # блок стоит непосредственно перед </head>
    assert out.count('</head>') == 1
    assert out.index(cb.BLOCK) + len(cb.BLOCK) == out.index('</head>')


def test_only_style_added_nothing_else_changed():
    out = cb.transform(SRC)
    assert out.replace(cb.BLOCK, '', 1) == SRC            # всё остальное байт-в-байт
    assert out.count('/api/auction/') == SRC.count('/api/auction/')
    assert out.count('/api/logistics/') == SRC.count('/api/logistics/')
    assert out.count('data-uk=') == SRC.count('data-uk=')  # язык/разметка целы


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


def test_wrong_anchor_count_is_refused():
    broken = SRC.replace('</head>', '', 1)  # нет </head>
    try:
        cb.transform(broken)
    except ValueError as error:
        assert 'ANCHOR:0' in str(error)
    else:
        raise AssertionError('missing anchor not refused')


def test_build_returns_single_target_bytes():
    result = cb.build({cb.TARGET: SRC.encode('utf-8')}, {})
    assert list(result) == [cb.TARGET]
    assert isinstance(result[cb.TARGET], bytes)
    assert result[cb.TARGET].decode('utf-8').count(cb.MARKER) == 1


if __name__ == '__main__':
    for name in sorted(n for n in dir() if n.startswith('test_')):
        globals()[name]()
        print('PASS', name)
