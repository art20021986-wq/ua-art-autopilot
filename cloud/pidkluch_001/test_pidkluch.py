#!/usr/bin/env python3
"""ua_pidkluch: only the two hubs change, exactly as approved by the owner on 2026-12-01."""
import unittest

import ua_pidkluch as p

UK = ('<title>Авто з Кореї під ключ у Києві — ціни та наявність | UA ART</title>'
      '<meta name="description" content="Автомобілі з Кореї під ключ у Києві: 18 авто в каталозі від 10\xa0000 $. Ціна фіксується '
      'в договорі, передоплата 500 $ зараховується у вартість авто. Фото, відео й діагностика кожного авто.">'
      '<link rel="alternate" hreflang="uk" href="https://www.uaart.com.ua/video/seo/ua/avto-z-korei-do-kyieva-pid-kluch.html">'
      '<link rel="alternate" hreflang="ka" href="https://www.uaart.com.ua/video/seo/gu/avtomobili-koreidan-sakartveloshi.html">'
      '<meta property="og:title" content="Авто з Кореї під ключ у Києві — ціни та наявність | UA ART">'
      '<meta property="og:description" content="Автомобілі з Кореї під ключ у Києві: 18 авто в каталозі від 10\xa0000 $. Ціна '
      'фіксується в договорі, передоплата 500 $ зараховується у вартість авто. Фото, відео й діагностика кожного авто.">'
      '<a href="/video/index.html?lang=ka" hreflang="ka" lang="ka">GE</a><ol><li>x</li></ol>'
      '<p>У ціну входить: викуп на аукціоні, звіт і перевірка історії, доставка, розмитнення, сертифікація та всі платежі.</p>')
RU = ('<title>Авто из Кореи под ключ в Киеве — цены и наличие | UA ART</title>'
      '<meta name="description" content="Автомобили из Кореи под ключ в Киеве: 7 авто в каталоге от 9\xa0500 $. Цена фиксируется '
      'в договоре, предоплата 500 $ засчитывается в стоимость авто. Фото, видео и диагностика каждого авто.">'
      '<meta property="og:description" content="Автомобили из Кореи под ключ в Киеве: 7 авто в каталоге от 9\xa0500 $. Цена '
      'фиксируется в договоре, предоплата 500 $ засчитывается в стоимость авто. Фото, видео и диагностика каждого авто.">'
      '<link rel="alternate" hreflang="ka" href="https://www.uaart.com.ua/video/seo/gu/avtomobili-koreidan-sakartveloshi.html">'
      '<p>В цену входит: выкуп на аукционе, отчёт и проверка истории, доставка, растаможка, сертификация и все платежи.</p>')
HUB_UK, HUB_RU = sorted(p.PAGES, reverse=True)


class ApplyTests(unittest.TestCase):
    def test_uk_hub(self):
        html = p.apply(HUB_UK, UK)
        self.assertEqual(html.count('Авто з Кореї під ключ у Києві — ціни, терміни, наявність | UA ART'), 2)
        self.assertEqual(html.count('Авто з Кореї під ключ у Києві: 18 авто від 10\xa0000 $. Ціна фіксується в договорі, '
                                    'передоплата 500 $ зараховується у вартість авто."'), 2)
        self.assertIn('<h2>З чого складається ціна під ключ</h2><ul><li>Викуп на аукціоні</li>', html)
        self.assertNotIn('У ціну входить', html)
        self.assertNotIn('hreflang="ka" href="https://www.uaart.com.ua/video/seo/gu/', html)
        self.assertIn('hreflang="ka" lang="ka">GE</a>', html)  # the visible language button stays
        self.assertIn('hreflang="uk"', html)
        self.assertEqual(p.apply(HUB_UK, html), html)

    def test_ru_hub(self):
        html = p.apply(HUB_RU, RU)
        self.assertIn('<title>Авто из Кореи под ключ в Киеве — цены, сроки, наличие | UA ART</title>', html)
        self.assertIn('content="Авто из Кореи под ключ в Киеве: 7 авто от 9\xa0500 $. Цена фиксируется в договоре, предоплата '
                      '500 $ засчитывается в стоимость авто."', html)
        self.assertIn('<h2>Из чего складывается цена под ключ</h2>', html)
        self.assertNotIn('В цену входит', html)
        self.assertNotIn('hreflang="ka"', html)

    def test_other_pages_unchanged(self):
        for name in ('seo/ua/avto-pid-zamovlennia-kyiv.html', 'seo/ua/avto-z-yaponii-pid-zamovlennia.html', 'index.html'):
            self.assertIs(p.apply(name, UK), UK)

    def test_amounts_are_not_changed(self):
        for name, source in ((HUB_UK, UK), (HUB_RU, RU)):
            html = p.apply(name, source)
            self.assertEqual(html.count('500 $'), source.count('500 $'))


if __name__ == '__main__':
    unittest.main()
