"""SEO-TOP10-KOREA-KYIV (owner «Да» 2026-12-01): the «під ключ у Києві» hub pages only.

Title and description shorter, the «У ціну входить» line becomes the section «З чого складається ціна під ключ» with the
same items, and no Georgian alternate (it leads to a different page about delivery to Georgia). Applied last to the
landing pages; every other page is returned unchanged.
"""
import re

PAGES = {'seo/ua/avto-z-korei-do-kyieva-pid-kluch.html': 'uk', 'seo/ru/avto-iz-korei-v-kiev-pod-kluch.html': 'ru'}
TEXT = {
    'uk': dict(
        title=('Авто з Кореї під ключ у Києві — ціни та наявність | UA ART',
               'Авто з Кореї під ключ у Києві — ціни, терміни, наявність | UA ART'),
        description=(re.compile(r'Автомобілі з Кореї під ключ у Києві: (\d+) авто в каталозі від ([^$"]+) \$\. Ціна фіксується '
                                r'в договорі, передоплата 500 \$ зараховується у вартість авто\. Фото, відео й діагностика '
                                r'кожного авто\.'),
                     r'Авто з Кореї під ключ у Києві: \1 авто від \2 $. Ціна фіксується в договорі, передоплата 500 $ '
                     r'зараховується у вартість авто.'),
        includes=('<p>У ціну входить: викуп на аукціоні, звіт і перевірка історії, доставка, розмитнення, сертифікація та '
                  'всі платежі.</p>',
                  '<h2>З чого складається ціна під ключ</h2><ul><li>Викуп на аукціоні</li><li>Звіт і перевірка історії</li>'
                  '<li>Доставка Корея → Грузія → Київ</li><li>Розмитнення</li><li>Сертифікація</li><li>Усі платежі</li></ul>')),
    'ru': dict(
        title=('Авто из Кореи под ключ в Киеве — цены и наличие | UA ART',
               'Авто из Кореи под ключ в Киеве — цены, сроки, наличие | UA ART'),
        description=(re.compile(r'Автомобили из Кореи под ключ в Киеве: (\d+) авто в каталоге от ([^$"]+) \$\. Цена фиксируется '
                                r'в договоре, предоплата 500 \$ засчитывается в стоимость авто\. Фото, видео и диагностика '
                                r'каждого авто\.'),
                     r'Авто из Кореи под ключ в Киеве: \1 авто от \2 $. Цена фиксируется в договоре, предоплата 500 $ '
                     r'засчитывается в стоимость авто.'),
        includes=('<p>В цену входит: выкуп на аукционе, отчёт и проверка истории, доставка, растаможка, сертификация и все '
                  'платежи.</p>',
                  '<h2>Из чего складывается цена под ключ</h2><ul><li>Выкуп на аукционе</li><li>Отчёт и проверка истории</li>'
                  '<li>Доставка Корея → Грузия → Киев</li><li>Растаможка</li><li>Сертификация</li><li>Все платежи</li></ul>')),
}
GEORGIAN = re.compile(r'<link rel="alternate" hreflang="ka" href="[^"]*">')


def apply(name, html):
    lang = PAGES.get(name)
    if lang is None:
        return html
    t = TEXT[lang]
    html = html.replace(*t['title'])
    pattern, new = t['description']
    html = pattern.sub(lambda m: m.expand(new), html)
    html = html.replace(*t['includes'])
    return GEORGIAN.sub('', html)
