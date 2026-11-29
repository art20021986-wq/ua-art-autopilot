"""Exact edits of installed modules for AUCTION-SEO-001; each refuses a file of another shape or an applied edit.

- ua_seo_sitemap.py: japan.html and usa.html in CORE, so both auction pages are in sitemap.xml.
- ua_korea_ru.py: the Russian Korea page gets its own JSON-LD (ru FAQ, ru URL) — page() copies the Ukrainian block from
  korea.html as it is, so ua_auction_schema runs again on the finished Russian page.
"""
SITEMAP = 'ua_seo_sitemap.py'
SITEMAP_OLD = "CORE = ('index.html', 'katalog.html', 'podbor.html', 'info.html', 'korea.html', 'ru/korea.html')  # KOREA-RU-001"
SITEMAP_NEW = ("CORE = ('index.html', 'katalog.html', 'podbor.html', 'info.html', 'korea.html', 'ru/korea.html',  # KOREA-RU-001\n"
               "        'japan.html', 'usa.html')  # AUCTION-SEO-001")
KOREA_RU = 'ua_korea_ru.py'
MARK = 'AUCTION-SEO-001'
KOREA_RU_TAIL = ('\n\n# AUCTION-SEO-001: the Russian page carries its own structured data (ru FAQ and URL), not the copied uk block.\n'
                 '_ua_auction_seo_base_page = page\n'
                 'def page(source):\n'
                 '    import ua_auction_schema\n'
                 '    return ua_auction_schema.apply(_ua_auction_seo_base_page(source))\n')


def sitemap(value):
    text = value.decode('utf-8')
    if MARK in text or text.count(SITEMAP_OLD) != 1:
        raise ValueError('SITEMAP_SHAPE')
    return text.replace(SITEMAP_OLD, SITEMAP_NEW).encode('utf-8')


def korea_ru(value):
    text = value.decode('utf-8')
    if MARK in text or 'def page(source):' not in text or 'def reconcile(root):' not in text:
        raise ValueError('KOREA_RU_SHAPE')
    return (text.rstrip('\n') + KOREA_RU_TAIL).encode('utf-8')
