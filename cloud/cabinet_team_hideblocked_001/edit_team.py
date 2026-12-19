"""CABINET-TEAM-HIDEBLOCKED-001 (владелец 14.12, Картинка 1): в списке «Команда» не показывать убранных
(заблокированных) менеджеров — остаётся один активный Александр; данные и журнал убранной записи (Ларионов) в базе
сохраняются.

Хирургическая правка живого ua_lot_alerts_web.py (не полная замена — чтобы не зависеть от версии файла и не
откатывать чужие правки): в цикле _team пропускаем заблокированных. admins()/site_admins.json и остальной файл не
трогаем. Если якоря нет (прод не в ожидаемом виде) и правка ещё не применена — отклоняем (EDIT_TARGET), ничего не пишем.
"""
NAME = 'ua_lot_alerts_web.py'
OLD = ("    for m in managers.all_managers():\n"
       "        mine = [c for c in people if c['manager_phone'] == m['phone']]")
NEW = ("    for m in managers.all_managers():\n"
       "        if m.get('blocked'):  # убранные из системы (вход снят) в «Команде» не показываем; данные сохраняются\n"
       "            continue\n"
       "        mine = [c for c in people if c['manager_phone'] == m['phone']]")

# Признак уже применённой правки (идемпотентность): строка-пропуск заблокированных внутри _team.
APPLIED = ("if m.get('blocked'):  # убранные из системы (вход снят) в «Команде» не показываем; данные сохраняются",)


def build(source):
    text = source.decode('utf-8')
    if all(mark in text for mark in APPLIED):
        return source  # уже применено: кандидат == живой файл, ничего не меняем (идемпотентно)
    if text.count(OLD) != 1:
        raise ValueError('EDIT_TARGET:' + NAME)
    return text.replace(OLD, NEW).encode('utf-8')
