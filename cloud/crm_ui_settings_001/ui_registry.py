# -*- coding: utf-8 -*-
"""
Слой-аксессор к реестру настроек интерфейса CRM.

Единственная ответственность: безопасно отдавать значения из
`crm_ui_settings.py` живым модулям. Живые модули зависят ТОЛЬКО от этого
маленького интерфейса (get/fmt), а не от структуры словарей напрямую.

Принципы:
- только стандартная библиотека, без сторонних зависимостей;
- всегда есть фолбэк: отсутствие ключа не роняет интерфейс, а возвращает
  default (или безопасную строку), чтобы правка реестра не могла сломать сайт;
- без логики представления — только доступ к данным.
"""
import importlib.util
import pathlib

_SETTINGS_PATH = pathlib.Path(__file__).with_name("crm_ui_settings.py")


def _load_settings():
    spec = importlib.util.spec_from_file_location("crm_ui_settings", _SETTINGS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_S = _load_settings()

# Корень поиска — публичные словари реестра (имена в ВЕРХНЕМ регистре).
_ROOT = {name: getattr(_S, name) for name in dir(_S) if name.isupper()}


def get(path, default=None):
    """Значение по точечному пути, напр. get("CRM.hero_title").

    Возвращает default, если любой участок пути отсутствует.
    """
    node = _ROOT
    for part in str(path).split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return default
    return node


class _SafeDict(dict):
    """Отсутствующий ключ шаблона остаётся как {ключ}, а не роняет форматирование."""

    def __missing__(self, key):
        return "{" + key + "}"


def fmt(template_key, **kwargs):
    """Шаблон уведомления из NOTIFICATIONS с безопасной подстановкой.

    Неизвестный ключ шаблона -> пустая строка; недостающий параметр
    остаётся как плейсхолдер, форматирование не падает.
    """
    template = get("NOTIFICATIONS." + str(template_key), "")
    if not template:
        return ""
    return template.format_map(_SafeDict(**kwargs))
