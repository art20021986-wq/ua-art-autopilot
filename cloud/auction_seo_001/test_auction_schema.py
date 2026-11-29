import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ua_auction_schema as schema  # noqa: E402

PAGE = ('<html lang="{lang}"><head><title>Аукціони Кореї онлайн — UA ART COMPANY</title>'
        '<link rel="canonical" href="https://www.uaart.com.ua/video/{path}"></head><body><h1>Аукціони</h1>{faq}</body></html>')
FAQ = ('<section class="kr-sec" id="faq"><style>#faq h3{color:#f0a63c}</style><h2>Часті питання</h2>'
       '<h3><span data-ru="Сколько?">Скільки передоплата?</span></h3><p><span>Від 1 000 $. Окремо — послуга 600 $.</span></p>'
       '<h3><span>Коли торги?</span></h3><p><span>Щодня з понеділка по п&#39;ятницю.</span></p></section>')


def blocks(page):
    return [json.loads(x) for x in re.findall(r'<script type="application/ld\+json" id="ua-auction-ld">(.*?)</script>', page)]


class SchemaTest(unittest.TestCase):
    def test_korea_breadcrumb_and_faq_from_visible_text(self):
        page = schema.apply(PAGE.format(lang='uk', path='korea.html', faq=FAQ))
        [data] = blocks(page)
        crumbs, faq = data['@graph']
        self.assertEqual([i['name'] for i in crumbs['itemListElement']], ['Головна', 'Аукціони Кореї онлайн'])
        self.assertEqual(crumbs['itemListElement'][1]['item'], 'https://www.uaart.com.ua/video/korea.html')
        self.assertEqual([q['name'] for q in faq['mainEntity']], ['Скільки передоплата?', 'Коли торги?'])
        self.assertEqual(faq['mainEntity'][1]['acceptedAnswer']['text'], "Щодня з понеділка по п'ятницю.")
        self.assertLess(page.index('ua-auction-ld'), page.index('</head>'))

    def test_russian_page_in_its_language(self):
        page = schema.apply(PAGE.format(lang='ru', path='ru/korea.html', faq=FAQ))
        crumbs = blocks(page)[0]['@graph'][0]
        self.assertEqual(crumbs['itemListElement'][0]['name'], 'Главная')

    def test_page_without_faq_gets_breadcrumb_only(self):
        data = blocks(schema.apply(PAGE.format(lang='uk', path='usa.html', faq='')))[0]
        self.assertEqual([n['@type'] for n in data['@graph']], ['BreadcrumbList'])

    def test_idempotent_and_replaces_stale_block(self):
        once = schema.apply(PAGE.format(lang='uk', path='japan.html', faq=FAQ))
        self.assertEqual(schema.apply(once), once)
        stale = once.replace('Коли торги?', 'Старе питання?', 1)
        self.assertEqual(len(blocks(schema.apply(stale))), 1)

    def test_other_pages_untouched(self):
        for path in ('index.html', 'katalog.html', 'ua/UA-0017.html'):
            page = PAGE.format(lang='uk', path=path, faq=FAQ)
            self.assertEqual(schema.apply(page), page)
        self.assertEqual(schema.apply('no head'), 'no head')
        self.assertEqual(schema.apply(None), None)

    def test_script_end_cannot_break_out(self):
        source = PAGE.format(lang='uk', path='korea.html', faq=FAQ.replace('Коли торги?', 'a &lt;/script&gt; b'))
        page = schema.apply(source)
        self.assertEqual(page.count('</script>'), source.count('</script>') + 1)  # only the block's own end tag
        self.assertIn('a <\\/script> b', page)


if __name__ == '__main__':
    unittest.main()
