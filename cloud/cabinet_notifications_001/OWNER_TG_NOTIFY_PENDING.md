# ОТЛОЖЕННЫЙ патч — простые Telegram-уведомления в ветку владельца (is_purchase)

СТАТУС: НЕ часть текущей установки CABINET-NOTIFICATIONS-001 (графа «Сповіщення»). Отдельное
изменение, РЕШАЕТ владелец (вопрос a/b: «простые уведомления» вместо чата ставок). НЕ внедрять, пока:
(1) владелец выбрал вариант «a» (простые уведомления), и (2) координатор назначил слот/пакет.
Прислано сессией-аудитором session_012KEXacezNB4wGrXNTw1HMs (по решению координатора), 14.12.

ПОЧЕМУ ОТДЕЛЬНО (моя рекомендация координатору): текущий пакет A owner-approved именно как графа
«Сповіщення» (Картинка 1/2) и уже протестирован (39/39), SOURCE_SHA256 зафиксированы. Этот патч:
- меняет то, что владелец увидит в СВОЕЙ Telegram-группе (trade-off: заменяет чат ставок на простые
  уведомления) — другое owner-решение, не входит в одобрение графы кабинета;
- трогает ua_lot_alerts_bot.py и ДОБАВЛЯЕТ 4-й файл ua_lot_alerts_telegram.py (его нет в пакете A);
- завязан на a/b владельца.
⇒ лучше отдельным пакетом/слотом после «a» владельца, чтобы не блокировать графу кабинета и не
смешивать одобрения. Код напишу по отмашке (owner «a» + packaging координатора).

## План (от аудитора, verbatim) — прод-файлы = group_ua_texts_001. ua_lot_alerts.py НЕ трогаем.

### ua_lot_alerts_bot.py
(1) found-фильтр: снять для владельца гейт Корея/Ціна-до/future:
    было:  found = [lot for lot in lots if alerts.matches(rule, lot) and (not purchase or bids.eligible(rule, lot))]
    стало: found = [lot for lot in lots if alerts.matches(rule, lot)]
(2) убрать «молчание» владельца (вернуть «поки не знайдено» как клиентам; опционально):
    было:  if purchase:\n        pass\n    elif found:
    стало: if found:
(3) всегда обычная карточка, со временем для владельца:
    for lot in new[:SHOWN]:
        await _send_lot(bot, chat, lot, request['id'], with_time=purchase)
        alerts.record_posted(request['id'], [lot['key']])
(4) _send_lot принимает with_time и отдаёт в caption (вызовы send_photo/send_message):
    def _send_lot(bot, chat, lot, request_id, with_time=False):
      ... caption=text.caption(lot, with_time) ...
(5) total = 0 if purchase else alerts.review_due(...). ⚠️ import ua_bid_chat as bids НЕ удалять —
    нужен обработчикам ставок (put/outcome/plan/remind), если их оставляем.

### ua_lot_alerts_telegram.py — caption()
    def caption(lot, with_time=False):
        ...
        day = _day(lot.get('day'))
        hhmm = str(lot.get('auction_start') or '')[11:16]   # «YYYY/MM/DD HH:MM» → «HH:MM» (Корея)
        when = (' · торги <b>%s%s</b>' % (day, (' о %s (Корея)' % hhmm) if with_time and hhmm else '')) if day else ''
        lines.append(' · '.join(place) + when)
    → клиент (with_time=False) — байт-в-байт прежняя; владельцу «…торги Пн 15.12 о 12:00 (Корея)».
    ОПЦИЯ: добавить киевское время (start()/zone() как в ua_bid_text.card()).

TRADE-OFF (= вариант «a» владельца): заменяет ставочный чат на простые уведомления. Хочет оба режима
→ отдельный план (две карточки/два чата). ОПЦИЯ «только будущие аукционы» (без Кореи/цены): мини-
проверка future по auction_start в п.1.
Предусловия (код не лечит): чат владельца привязан (chat_id), в запросе ≥1 страна, фильтры не
отсекают все лоты.

Тесты части этого патча (когда внедряем): (т1) purchase по Японии/США или Корея-без-«Ціна до» →
раньше 0, теперь _send_lot вызван; (т2) caption(lot, with_time=True) содержит HH:MM, caption(lot) — без
времени; (т3) клиентская ветка зовёт _send_lot без времени.
