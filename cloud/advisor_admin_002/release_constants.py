"""CABINET-ADMIN-002 (владелец 17.12): ещё два входа-управляющих по логину-имени — «zina» (Зина) и «olya» (Оля),
права как у Александра (входят в любой кабинет, действуют за любого). Без номеров телефонов.

Меняется один файл: ua_site_roles.py (расширяется FIXED_ADMINS). ua_site_managers.py не трогается (create_login уже на
проде). Пароли для zina/olya генерируются на установке и в репозиторий не попадают.
"""
# Одно место для имён задач: make_release.py пишет запросы, контроллер принимает только эти.
PREVIEW_TASK = 'ADVADMIN2-PREFLIGHT-20261217'
INSTALL_TASK = 'ADVADMIN2-INSTALL-20261217'
PACKAGE = 'cloud/advisor_admin_002'
PREFIX = 'advadmin2'
# Логины новых управляющих (не секрет). Пароли генерируются на установке, в репозиторий не попадают.
ADMIN_LOGINS = ('zina', 'olya')
ADMIN_NAMES = {'zina': 'Зина', 'olya': 'Оля'}
ADMIN_SURNAME = 'UA ART'
NEW_MODULES = ()
