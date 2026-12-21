"""CABINET-NOTIFICATIONS-001 — графа «Сповіщення» в кабинете клиента (владелец 14.12, макет «Да»).

Переиспользует существующий конвейер доставки лотов, новой логики подбора нет:
- ua_lot_alerts.py: таблицы notifications / notify_seen + record_notification / notifications /
  notify_seen_at / mark_notify_seen;
- ua_lot_alerts_bot.py: deliver() — рядом с record_posted вызывает record_notification(client, lot)
  для клиентских групп (не для автопокупки владельца) — в кабинет попадает то же авто, что и в Telegram;
- ua_lot_alerts_web.py: клиентские эндпоинты alerts/my_notifications (лента + отметка) и alerts/my_seen.

Часть A (бэкенд). Часть B (показ в video/kabinet.html, слой ua-cab-notify-v1) — у сессии
«Личный кабинет» по контракту этих эндпоинтов. HTML здесь не меняется.

SOURCE_SHA256 — предполагаемо-живые версии (последние установки: CABINET-SEARCH-V2 для
ua_lot_alerts.py / ua_lot_alerts_web.py; UA-TEXTS-001 для ua_lot_alerts_bot.py). Точные хэши
подтверждаются на preview (INPUT_HASH — страховка пайплайна).
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPLACED = ('ua_lot_alerts.py', 'ua_lot_alerts_bot.py', 'ua_lot_alerts_web.py')
NEW = ()
SOURCE_SHA256 = {
    'ua_lot_alerts.py': '468b34af371fb97ac7bb4f2b2c3dd716a5fbc9891c58b81414b074b0dd29b871',
    'ua_lot_alerts_web.py': '131070d3631b96bbee4f4086e89ec32fa20944c47b709d951cd0021748684595',  # CABINET-SEARCH-V2 + SELF-CLIENT-001 (live 16.12)
    'ua_lot_alerts_bot.py': 'a643d4c84ef960a8239a62baf0c5d8510887ad7032e44a50b06820021401e177',  # HANDLERDIAG live (a643d4c8, 09.12 diagnostic on prod)
}
DEPENDENCY_SHA256 = {}
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def build(source, dependencies):
    """Проверить, что живые исходники совпадают с базой, и вернуть кандидаты (пропатченные файлы пакета)."""
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    return {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
