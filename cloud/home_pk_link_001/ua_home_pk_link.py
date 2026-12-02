"""HOME-PK-LINK-001 (owner «Да» 2026-12-02): on the home page, right after the heading «Наші авто в наявності та в
дорозі», one text link to the «Авто з Кореї під ключ у Києві» page: the Ukrainian page in Ukrainian, the Russian page in
Russian, none in Georgian (the page switches language in place, so both links are in the page and CSS shows the one for
the current <html lang>). Every other page is returned unchanged; applying twice changes nothing.
"""
import re

MARK = 'ua-pk-link'
HEADING = re.compile(r'<h2\b[^>]*\bdata-uk="Наші авто в наявності та в дорозі"[^>]*>.*?</h2>', re.S)
BLOCK = (
    '<style id="ua-pk-link-style">.ua-pk-link{margin:8px 0 12px;font-size:16px;line-height:1.4}'
    '.ua-pk-link a{color:#f0a63c;font-weight:600;text-decoration:underline}.ua-pk-link .ua-pk-ru{display:none}'
    'html[lang="ru"] .ua-pk-link .ua-pk-uk{display:none}html[lang="ru"] .ua-pk-link .ua-pk-ru{display:inline}'
    'html[lang="ka"] .ua-pk-link{display:none}</style>'
    '<p class="ua-pk-link" data-site-no-translate>'
    '<a class="ua-pk-uk" lang="uk" href="/video/seo/ua/avto-z-korei-do-kyieva-pid-kluch.html">'
    'Авто з Кореї під ключ у Києві — ціни, терміни, наявність →</a>'
    '<a class="ua-pk-ru" lang="ru" href="/video/seo/ru/avto-iz-korei-v-kiev-pod-kluch.html">'
    'Авто из Кореи под ключ в Киеве — цены, сроки, наличие →</a></p>')
OLD = re.compile(r'<style id="ua-pk-link-style">.*?</style><p class="ua-pk-link"[^>]*>.*?</p>', re.S)


def apply(source):
    if not isinstance(source, str):
        return source
    found = HEADING.search(source)
    if not found:
        return source
    source = OLD.sub('', source)
    found = HEADING.search(source)
    return source[:found.end()] + BLOCK + source[found.end():]
