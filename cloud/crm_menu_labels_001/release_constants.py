# -*- coding: utf-8 -*-
"""Константы релиза: подключение подписей главного меню к реестру (срез 1 «тексты и кнопки»)."""

PREVIEW_TASK = 'CRM-MENU-LABELS-PREFLIGHT-002'
INSTALL_TASK = 'CRM-MENU-LABELS-INSTALL-001'
PACKAGE = 'cloud/crm_menu_labels_001'

# Новый модуль данных (реестр живых подписей) — добавляется на сервер.
NEW_MODULES = ('crm_live_labels.py',)
# Модуль, в который вносится хирургическая правка.
REPLACED_MODULES = ('team_bot.py',)

# Ожидаемый текущий хэш team_bot.py. Несколько пакетов фиксировали разные
# значения; авторитетно текущий хэш подтверждает PREFLIGHT по живому исходнику,
# после чего значение здесь закрепляется. До подтверждения — наиболее вероятный.
EXPECTED_TEAM_BOT_SHA256_CANDIDATES = (
    'aebe2c091fdf1f19a8a011784dd70e2d648dc04607ec64374e4ff9f402e995af',
    'bfd2ada58521c3d5a3fc37f4ef7b0883c99b85dcaf2eb43597c99d2c07814c03',
    '4e07fda188390a1fd4995233cffd8cf483d534d447f5ca9edc8ad18f31818c15',
    'e649743e4b63299749182d54f1e247ed4c415a94f03335892c1a86f4f176fe48',
)
