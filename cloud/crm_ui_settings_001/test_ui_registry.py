# -*- coding: utf-8 -*-
"""Тесты слоя-аксессора реестра настроек CRM. Запуск: python3 -m pytest (или прямой запуск)."""
import importlib.util
import pathlib

_HERE = pathlib.Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, _HERE / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


R = _load("ui_registry")


def test_get_simple():
    assert R.get("CRM.hero_title") == "👑 Управление CRM / логистики"


def test_get_nested_missing_returns_default():
    assert R.get("CRM.nope", "—") == "—"
    assert R.get("NOPE.at.all") is None


def test_get_list_value():
    assert R.get("ROUTE.types") == ["Контейнеровоз", "Ro-Ro"]
    assert len(R.get("STAGES")) == 9


def test_fmt_fills_params():
    s = R.fmt("payment_added", amount=350, client="Иван П.", left=850)
    assert "350" in s and "Иван П." in s and "850" in s


def test_fmt_missing_param_does_not_crash():
    s = R.fmt("payment_added", amount=350)  # нет client/left
    assert "{client}" in s  # остаётся плейсхолдером, без исключения


def test_fmt_unknown_template_is_empty():
    assert R.fmt("does_not_exist") == ""


def _run():
    passed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            passed += 1
            print("ok  ", name)
    print("PASSED", passed)


if __name__ == "__main__":
    _run()
