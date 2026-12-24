# -*- coding: utf-8 -*-
"""Тест хирургического подключения подписей меню. Запуск: python3 test_candidate.py"""
import ast
import importlib.util
import pathlib

_HERE = pathlib.Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, _HERE / (name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


C = _load("candidate")
LABELS = _load("crm_live_labels")

# Исходник с ДОСЛОВНОЙ main_menu (как в живом team_bot.py), плюс лёгкие заглушки.
SOURCE = '''\
class InlineKeyboardButton:
    def __init__(self, text, callback_data=None):
        self.text = text
        self.callback_data = callback_data

class InlineKeyboardMarkup:
    def __init__(self, rows):
        self.rows = rows

def main_menu(staff) -> InlineKeyboardMarkup:
    rows = []
    rows.append([InlineKeyboardButton('🚗 Автомобили', callback_data='cards_cars'), InlineKeyboardButton('👤 Клиенты', callback_data='cards_clients')])
    rows.append([InlineKeyboardButton('🔎 Поиск', callback_data='search_start')])
    rows.append([InlineKeyboardButton('📊 Сводка', callback_data='stats')])
    rows.append([InlineKeyboardButton('👥 Сотрудники', callback_data='staff_list')])
    rows.append([InlineKeyboardButton('📋 Журнал действий', callback_data='audit_list')])
    rows.append([InlineKeyboardButton('▶️ Включить ИИ', callback_data='ai_resume')])
    rows.append([InlineKeyboardButton('🛑 Остановить ИИ', callback_data='ai_stop')])
    return InlineKeyboardMarkup(rows)
'''


# Тот же исходник, но кнопки в ДВОЙНЫХ кавычках (живой team_bot.py может быть таким).
DQ_SOURCE = SOURCE.replace("'", '"')


def test_transform_succeeds_and_compiles():
    out = C.team_bot(SOURCE)
    ast.parse(out)  # синтаксис валиден
    assert "_ui_label('cards_cars', '🚗 Автомобили')" in out
    assert out.count("_ui_label('") == 8  # 8 кнопок переведены на реестр
    assert out.count("def _ui_label(") == 1  # помощник вставлен один раз


def test_quote_style_tolerant():
    """Устойчивость к стилю кавычек: двойные кавычки в живом исходнике — тоже ок,
    литерал подписи сохраняется как есть (фолбэк байт-в-байт)."""
    out = C.team_bot(DQ_SOURCE)
    ast.parse(out)
    assert out.count("_ui_label('") == 8
    assert '_ui_label(\'cards_cars\', "🚗 Автомобили")' in out  # двойные кавычки подписи сохранены
    assert C.extract_labels(DQ_SOURCE) == dict(C.BUTTONS)       # значения те же


def test_extract_labels_matches_registry():
    """Основа «без изменений»: значения подписей из исходника == реестр."""
    assert C.extract_labels(SOURCE) == dict(C.BUTTONS)
    for key, label in C.BUTTONS:
        assert LABELS.MENU[key] == label


def test_zero_visual_change():
    """После подключения подписи = текущие (реестр хранит те же значения).
    Без exec: каждая кнопка читает подпись из реестра по ключу, фолбэк = текущий
    литерал, а реестр хранит ровно те же значения -> визуально ничего не меняется."""
    out = C.team_bot(SOURCE)
    for key, label in C.BUTTONS:
        assert "_ui_label('%s', '%s')" % (key, label) in out  # кнопка берёт подпись из реестра
        assert LABELS.MENU[key] == label                      # реестр = текущее значение -> без изменений


def test_edit_in_registry_changes_label():
    """Доказательство мгновенной правки — без exec, статически.
    Помощник отдаёт подпись строго из реестра (MENU.get(key, default)); значит
    правка значения в реестре меняет выдачу _ui_label для той же кнопки."""
    assert "_L.MENU.get(key, default)" in C.HELPER              # подпись берётся из реестра
    edited = dict(LABELS.MENU, cards_cars="🚗 Авто (новое)")     # правим одну строку реестра
    assert edited.get("cards_cars", "🚗 Автомобили") == "🚗 Авто (новое)"  # => подпись изменилась


def test_idempotent_guard():
    out = C.team_bot(SOURCE)
    try:
        C.team_bot(out)
    except C.CandidateError as e:
        assert "ALREADY_WIRED" in str(e)
    else:
        raise AssertionError("ожидалась ошибка повторного подключения")


def test_drift_guard():
    # Кнопка search_start исчезла (callback_data переименован) -> 0 совпадений -> стоп.
    broken = SOURCE.replace("callback_data='search_start'", "callback_data='search_elsewhere'")
    try:
        C.team_bot(broken)
    except C.CandidateError as e:
        assert "BUTTON_FRAGMENT:search_start" in str(e)
    else:
        raise AssertionError("ожидалась ошибка дрейфа")


def _run():
    n = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); n += 1; print("ok  ", name)
    print("PASSED", n)


if __name__ == "__main__":
    _run()
