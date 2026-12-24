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


def test_transform_succeeds_and_compiles():
    out = C.team_bot(SOURCE)
    ast.parse(out)  # синтаксис валиден
    assert "_ui_label('cards_cars', '🚗 Автомобили')" in out
    assert out.count("_ui_label('") == 8  # 8 кнопок переведены на реестр
    assert out.count("def _ui_label(") == 1  # помощник вставлен один раз


def test_zero_visual_change():
    """После подключения подписи = текущие (реестр хранит те же значения)."""
    out = C.team_bot(SOURCE)
    ns = {}
    exec(compile(out, "team_bot", "exec"), ns)
    menu = ns["main_menu"]({"role": "owner"})
    texts = [b.text for row in menu.rows for b in row]
    assert "🚗 Автомобили" in texts and "📋 Журнал действий" in texts
    # и источник этих подписей — именно реестр:
    assert LABELS.MENU["cards_cars"] == "🚗 Автомобили"


def test_edit_in_registry_changes_label():
    """Доказательство мгновенной правки: меняем значение в реестре -> меняется подпись."""
    out = C.team_bot(SOURCE)
    ns = {}
    exec(compile(out, "team_bot", "exec"), ns)
    # подменяем реестр, который импортирует _ui_label
    import sys, types
    fake = types.ModuleType("crm_live_labels")
    fake.MENU = dict(LABELS.MENU, cards_cars="🚗 Авто (новое)")
    sys.modules["crm_live_labels"] = fake
    try:
        menu = ns["main_menu"]({"role": "owner"})
        texts = [b.text for row in menu.rows for b in row]
        assert "🚗 Авто (новое)" in texts
    finally:
        del sys.modules["crm_live_labels"]


def test_idempotent_guard():
    out = C.team_bot(SOURCE)
    try:
        C.team_bot(out)
    except C.CandidateError as e:
        assert "ALREADY_WIRED" in str(e)
    else:
        raise AssertionError("ожидалась ошибка повторного подключения")


def test_drift_guard():
    broken = SOURCE.replace("🔎 Поиск", "🔎 Поиск авто")  # дрейф подписи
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
