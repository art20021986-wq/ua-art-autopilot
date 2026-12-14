"""ADVISOR-ADMIN-001 (владелец 10.12): постоянный управляющий по логину-имени «aleksandr» — права как у владельца.

Хирургическая правка живого ua_site_roles.py (не полная замена, чтобы не откатить чужие правки файла): добавляем
FIXED_ADMINS и дописываем в is_admin() «or phone in FIXED_ADMINS». Больше ничего не трогаем — admins() и refresh()
остаются как есть, поэтому site_admins.json не перезаписывается и фикс-логин туда не попадает. Якорь is_admin()
одинаков во всех известных версиях файла; если его нет или он не единственный — правка отклоняется (EDIT_TARGET).
"""
NAME = 'ua_site_roles.py'
OLD = 'def is_admin(phone):\n    return phone in admins()\n'
NEW = (
    "FIXED_ADMINS = ('aleksandr',)  # ADVISOR-ADMIN-001: постоянный управляющий по логину-имени, права как у владельца;\n"
    "# не зависит от site_admins.json и не затирается его refresh() (в сам файл не пишется).\n"
    "\n"
    "\n"
    "def is_admin(phone):\n"
    "    return phone in admins() or phone in FIXED_ADMINS\n"
)


# Признаки уже применённой правки (идемпотентность): если живой файл УЖЕ несёт FIXED_ADMINS и OR-ветку is_admin —
# кандидат равен живому (before==after), правка не нужна. Нужна для доустановки, когда прод уже в целевом состоянии.
APPLIED = ("FIXED_ADMINS = ('aleksandr',)", 'return phone in admins() or phone in FIXED_ADMINS')


def build(source):
    text = source.decode('utf-8')
    if all(mark in text for mark in APPLIED):
        return source  # уже применено: кандидат == живой файл, ничего не меняем (идемпотентно)
    if text.count(OLD) != 1:
        raise ValueError('EDIT_TARGET:' + NAME)
    return text.replace(OLD, NEW).encode('utf-8')
