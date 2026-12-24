# -*- coding: utf-8 -*-
"""
Точная правка установленного team_bot.py: подписи кнопок главного меню
(main_menu) начинают читаться из реестра crm_live_labels.MENU по callback_data,
с фолбэком на текущий текст. Поведение и порядок кнопок не меняются.

Якорь правки — СТАБИЛЬНЫЙ ASCII `callback_data='<ключ>'`, а не точный текст
подписи: так правка устойчива к стилю кавычек и пробелам в живом исходнике
(подпись может быть в одинарных или двойных кавычках). Для каждой кнопки
литерал подписи ищется прямо перед её callback_data и переносится внутрь
_ui_label как фолбэк — БАЙТ-В-БАЙТ сохраняется текущий текст.

Любой дрейф (кнопка не найдена ровно один раз, или уже подключено) — ошибка,
план не идёт. Фолбэк гарантирует прежнюю подпись, даже если реестр недоступен.
"""
import ast
import re

ANCHOR = 'def main_menu(staff) -> InlineKeyboardMarkup:'

HELPER = (
    "def _ui_label(key, default):\n"
    "    \"\"\"Подпись кнопки из реестра crm_live_labels.MENU по callback_data; фолбэк на default.\"\"\"\n"
    "    try:\n"
    "        import crm_live_labels as _L\n"
    "        return _L.MENU.get(key, default)\n"
    "    except Exception:\n"
    "        return default\n"
    "\n\n"
)

# (callback_data, ожидаемое ЗНАЧЕНИЕ подписи) — только статичные кнопки меню.
# Значения сверяются с реестром на preflight (LABEL_MISMATCH при расхождении),
# так что визуально ничего не меняется.
BUTTONS = [
    ("cards_cars",    "🚗 Автомобили"),
    ("cards_clients", "👤 Клиенты"),
    ("search_start",  "🔎 Поиск"),
    ("stats",         "📊 Сводка"),
    ("staff_list",    "👥 Сотрудники"),
    ("audit_list",    "📋 Журнал действий"),
    ("ai_resume",     "▶️ Включить ИИ"),
    ("ai_stop",       "🛑 Остановить ИИ"),
]
KEYS = [key for key, _ in BUTTONS]


class CandidateError(RuntimeError):
    pass


def _button_re(key):
    """InlineKeyboardButton('<подпись>', callback_data='<key>') — терпимо к кавычкам/пробелам.
    Группа label — строковый литерал подписи (в тех же кавычках, что в исходнике)."""
    return re.compile(
        r"InlineKeyboardButton\(\s*"
        r"(?P<label>'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")"
        r"\s*,\s*callback_data\s*=\s*(?P<q>['\"])" + re.escape(key) + r"(?P=q)\s*\)"
    )


def _one_match(source, key):
    found = list(_button_re(key).finditer(source))
    if len(found) != 1:
        raise CandidateError('BUTTON_FRAGMENT:%s(%d)' % (key, len(found)))
    return found[0]


def extract_labels(source):
    """{callback_data: ЗНАЧЕНИЕ подписи} из живого исходника (для сверки с реестром)."""
    return {key: ast.literal_eval(_one_match(source, key).group('label')) for key in KEYS}


def team_bot(source):
    """Возвращает изменённый текст team_bot.py или бросает CandidateError при любом несовпадении."""
    if source.count(ANCHOR) != 1:
        raise CandidateError('TEAM_BOT_ANCHOR')
    if '_ui_label(' in source:
        raise CandidateError('ALREADY_WIRED')
    # Каждая кнопка-меню должна встречаться ровно один раз (валидируем до правки).
    for key in KEYS:
        _one_match(source, key)
    # Вставляем помощник прямо перед main_menu (на текст кнопок не влияет).
    result = source.replace(ANCHOR, HELPER + ANCHOR, 1)
    # Переводим подпись каждой кнопки на чтение из реестра, сохраняя текущий литерал как фолбэк.
    for key in KEYS:
        def repl(m):
            return ("InlineKeyboardButton(_ui_label('%s', %s), callback_data=%s%s%s)"
                    % (key, m.group('label'), m.group('q'), key, m.group('q')))
        result, n = _button_re(key).subn(repl, result, count=1)
        if n != 1:
            raise CandidateError('REWRITE_FAILED:' + key)
    return result
