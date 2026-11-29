"""Structured data for the auction pages (AUCTION-SEO-001, owner 2026-11-29: the site in Google for auction queries).

korea.html, ru/korea.html, japan.html and usa.html get one JSON-LD block in <head>: a BreadcrumbList (home → the page)
and, when the page shows a FAQ (section#faq: h3 question, p answer), a FAQPage built only from that visible text, in the
page's own language — Google requires the marked-up content to be visible. Any earlier block with the same id is
replaced, so the result does not depend on how many times a writer runs it. Other pages are returned unchanged.
"""
import html
import json
import re

ORIGIN = 'https://www.uaart.com.ua'
BLOCK_ID = 'ua-auction-ld'
HOME = {'uk': 'Головна', 'ru': 'Главная'}
PAGES = ('/video/korea.html', '/video/ru/korea.html', '/video/japan.html', '/video/usa.html')
CANONICAL = re.compile(r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']', re.I)
OLD_BLOCK = re.compile(r'<script\s+type="application/ld\+json"\s+id="%s">.*?</script>' % BLOCK_ID, re.S | re.I)
FAQ = re.compile(r'<section\b[^>]*\bid=["\']faq["\'][^>]*>(.*?)</section>', re.S | re.I)
PAIR = re.compile(r'<h3\b[^>]*>(.*?)</h3>\s*<p\b[^>]*>(.*?)</p>', re.S | re.I)
TITLE = re.compile(r'<title\b[^>]*>(.*?)</title>', re.S | re.I)
LANG = re.compile(r'<html\b[^>]*\blang=["\']([a-z]{2})', re.I)


def text(fragment):
    """Visible text of an HTML fragment (tags out, entities decoded, spaces collapsed)."""
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', fragment))).strip()


def page_url(source):
    found = CANONICAL.search(source)
    url = found.group(1) if found else ''
    return url if url.startswith(ORIGIN) and url[len(ORIGIN):] in PAGES else ''


def faq(source):
    section = FAQ.search(source)
    pairs = [(text(q), text(a)) for q, a in PAIR.findall(section.group(1))] if section else []
    return [(q, a) for q, a in pairs if q and a]


def page_name(source):
    found = TITLE.search(source)
    return re.split(r'\s+[—|]\s+', text(found.group(1)))[0] if found else ''


def graph(source, url):
    lang = (LANG.search(source).group(1) if LANG.search(source) else 'uk').lower()
    nodes = [{'@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': 1, 'name': HOME.get(lang, HOME['uk']), 'item': ORIGIN + '/video/index.html'},
        {'@type': 'ListItem', 'position': 2, 'name': page_name(source), 'item': url}]}]
    pairs = faq(source)
    if pairs:
        nodes.append({'@type': 'FAQPage', 'inLanguage': lang, 'mainEntity': [
            {'@type': 'Question', 'name': q, 'acceptedAnswer': {'@type': 'Answer', 'text': a}} for q, a in pairs]})
    return {'@context': 'https://schema.org', '@graph': nodes}


def apply(source):
    if not isinstance(source, str) or '</head>' not in source.lower():
        return source
    url = page_url(source)
    if not url:
        return source
    source = OLD_BLOCK.sub('', source)
    data = json.dumps(graph(source, url), ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    block = '<script type="application/ld+json" id="%s">%s</script>' % (BLOCK_ID, data)
    return re.sub(r'</head\s*>', lambda m: block + m.group(0), source, count=1, flags=re.I)
