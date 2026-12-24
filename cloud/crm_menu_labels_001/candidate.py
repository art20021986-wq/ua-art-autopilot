# -*- coding: utf-8 -*-
"""
Точная правка установленного team_bot.py: подписи кнопок главного меню
(main_menu) начинают читаться из реестра crm_live_labels.MENU по callback_data,
с фолбэком на текущий текст. Поведение и порядок кнопок не меняются.

Паттерн — как в cloud/crm_menu_002/candidate.py: ищем точный фрагмент,
проверяем, что встречается ровно один раз, заменяем один раз. Любой дрейф
исходника останавливает план (фрагмент не найден -> ошибка -> деплой не идёт).

Фолбэк гарантирует: даже если реестр недоступен, подпись остаётся прежней.
"""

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

# (callback_data, точная текущая подпись) — только статичные кнопки меню.
BUTTONS = [
    ("cards_cars",   "🚗 Автомобили"),
    ("cards_clients","👤 Клиенты"),
    ("search_start", "🔎 Поиск"),
    ("stats",        "📊 Сводка"),
    ("staff_list",   "👥 Сотрудники"),
    ("audit_list",   "📋 Журнал действий"),
    ("ai_resume",    "▶️ Включить ИИ"),
    ("ai_stop",      "🛑 Остановить ИИ"),
]


class CandidateError(RuntimeError):
    pass


def _pair(key, label):
    old = "InlineKeyboardButton('%s', callback_data='%s')" % (label, key)
    new = "InlineKeyboardButton(_ui_label('%s', '%s'), callback_data='%s')" % (key, label, key)
    return old, new


def team_bot(source):
    """Возвращает изменённый текст team_bot.py или бросает CandidateError при любом несовпадении."""
    if source.count(ANCHOR) != 1:
        raise CandidateError('TEAM_BOT_ANCHOR')
    if '_ui_label(' in source:
        raise CandidateError('ALREADY_WIRED')
    # Каждая кнопка-литерал должна встречаться ровно один раз.
    for key, label in BUTTONS:
        old, _new = _pair(key, label)
        if source.count(old) != 1:
            raise CandidateError('BUTTON_FRAGMENT:' + key)
    # Вставляем помощник прямо перед main_menu.
    result = source.replace(ANCHOR, HELPER + ANCHOR, 1)
    # Переводим подписи на чтение из реестра.
    for key, label in BUTTONS:
        old, new = _pair(key, label)
        result = result.replace(old, new, 1)
    return result
