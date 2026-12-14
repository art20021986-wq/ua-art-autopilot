#!/usr/bin/env python3
"""CABINET-NOTIFICATIONS-001 part B — слой ua-cab-notify-v1 реализует согласованный с частью A контракт ленты:
два клиентских эндпоинта, поля карточки (флаг/день торгов/паливо/коробка/ціна), счётчик «нові» по seen_at,
стиль 1:1 кабинета. Чистая проверка модуля сборки (без сети и браузера)."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import cabinet_notify as notify  # noqa: E402

# топливные коды кабинета (ua_lot_alerts.FUELS) — у каждого должно быть слово
FUELS = ('gasoline', 'diesel', 'hybrid', 'electric', 'lpg', 'hydrogen')


class ContractTests(unittest.TestCase):
    def test_feed_endpoints(self):
        self.assertIn('alerts/my_notifications', notify.SCRIPT)   # лента
        self.assertIn('alerts/my_seen', notify.SCRIPT)            # отметка «прочитано» при открытии
        self.assertIn('credentials:"same-origin"', notify.SCRIPT)

    def test_card_field_mapping(self):
        s = notify.SCRIPT
        self.assertEqual(set(notify.FLAGS), {'korea', 'japan', 'usa'})       # country → флаг
        self.assertIn('DOW[L()][d.getDay()]', s)                             # day → «чт 18.12»
        self.assertIn('T["fuel_"+c.fuel]', s)                                # fuel → слово
        self.assertIn('c.transmission==="AT"||c.transmission==="CVT"', s)    # AT/CVT → АКПП
        self.assertIn('price_unknown', s)                                    # start_usd 0/None → «ціна уточнюється»
        self.assertIn('price_start', s)                                      # иначе «старт ≈ N $»
        self.assertIn('(c.created_at||"")>sa', s)                            # счётчик «нові» по seen_at

    def test_texts_three_langs_and_fuels(self):
        for key, vals in notify.TEXT.items():
            self.assertEqual(len(vals), 3, key)                              # uk/ru/ka
        for f in FUELS:
            self.assertIn('fuel_' + f, notify.TEXT, f)
        self.assertEqual(notify.TEXT['title'][0], '🔔 Сповіщення')
        self.assertEqual(len(notify.DOW), 3)
        self.assertTrue(all(len(w) == 7 for w in notify.DOW))               # 7 дней недели на язык

    def test_style_reuses_cabinet_tones(self):
        css = notify.STYLE
        for token in ('#cab-notify:empty{display:none}', '.cnf-card', '.cnf-card.unread{border-color:#f2b544}',
                      '.cnf-badge', '#4ade80', '#0f1c30', '#2a3b55'):
            self.assertIn(token, css, token)

    def test_apply_inserts_above_search_and_is_idempotent(self):
        live = (HERE / 'fixtures' / 'kabinet.html').read_text(encoding='utf-8')
        page = notify.apply(live)
        self.assertLess(page.index('id="cab-notify"'), page.index('id="cab-search"'))
        self.assertEqual(page.count('id="ua-cab-notify-v1-js"'), 1)
        with self.assertRaisesRegex(ValueError, 'NOTIFY_ALREADY'):
            notify.apply(page)


if __name__ == '__main__':
    unittest.main()
