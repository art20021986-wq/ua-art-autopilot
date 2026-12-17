"""CABINET-ADMIN-002 (владелец 17.12): ещё два сотрудника-управляющих по логину-имени — «zina» (Зина) и «olya» (Оля),
права как у Александра/владельца.

Хирургическая правка живого ua_site_roles.py (не полная замена, чтобы не откатить чужие правки файла): расширяем
кортеж FIXED_ADMINS с ('aleksandr',) до ('aleksandr', 'olya', 'zina'). Ветку is_admin() «or phone in FIXED_ADMINS»
НЕ трогаем — она уже на проде (её поставил ADVISOR-ADMIN-001). admins()/refresh() не трогаем: site_admins.json не
перезаписывается и фикс-логины туда не попадают. Если якоря ('aleksandr',) нет (прод не в ожидаемом состоянии) и правка
ещё не применена — отклоняем (EDIT_TARGET), ничего не пишем.
"""
NAME = 'ua_site_roles.py'
OLD = "FIXED_ADMINS = ('aleksandr',)"
NEW = "FIXED_ADMINS = ('aleksandr', 'olya', 'zina')"

# Признак уже применённой правки (идемпотентность): если живой файл уже несёт расширенный кортеж — кандидат == живой.
APPLIED = ("FIXED_ADMINS = ('aleksandr', 'olya', 'zina')",)


def build(source):
    text = source.decode('utf-8')
    if all(mark in text for mark in APPLIED):
        return source  # уже применено: кандидат == живой файл, ничего не меняем (идемпотентно)
    if text.count(OLD) != 1:
        raise ValueError('EDIT_TARGET:' + NAME)
    return text.replace(OLD, NEW).encode('utf-8')
