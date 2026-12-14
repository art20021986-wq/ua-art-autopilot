"""Build the USA-TITLE candidate (owner 2026-12-11, this session's chat: «Да» to removing «Copart · IAAI» from the USA
page): after USA-REMOVE the previous supplier's auction names stay only in the usa.html heading, title, SEO description,
Open Graph and breadcrumb. Each is replaced exactly (all languages); nothing else on the page changes. Every phrase must
be found exactly as counted; the page without the edits is the page as it was.
"""
import re

PAGE = 'video/usa.html'
PAGES = (PAGE,)
# (live phrase, new phrase, count on the live page)
REPLACEMENTS = (
    ('Аукціони США Copart та IAAI', 'Аукціони США', 5),
    ('Аукционы США Copart и IAAI', 'Аукционы США', 2),
    ('аукціонів Copart та IAAI', 'аукціонів США', 4),
    ('аукционов Copart и IAAI', 'аукционов США', 2),
    ('აშშ-ის აუქციონები Copart და IAAI', 'აშშ-ის აუქციონები', 2),
    ('ავტომობილები Copart და IAAI აუქციონებიდან', 'ავტომობილები აშშ-ის აუქციონებიდან', 2),
    (' · Copart · IAAI', '', 4),
)
GONE = re.compile(r'copart|iaai', re.I)
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate replaces."""
    return PAGES


def page(html):
    """usa.html without the auction names «Copart» and «IAAI»; everything else as it was."""
    for old, _, count in REPLACEMENTS:
        if html.count(old) != count:
            raise ValueError('USA_TITLE_PAGE_SHAPE:' + old[:30])
    out = html
    for old, new, _ in REPLACEMENTS:
        out = out.replace(old, new)
    if GONE.search(out) or 'class="ey"' not in out or out.count('<h1') != 1 or 'ua-cty' not in out:
        raise ValueError('USA_TITLE_RESULT')
    return out


def build(source, dependencies):
    """{name: new bytes}."""
    return {PAGE: page(source[PAGE].decode('utf-8')).encode('utf-8')}


def restore_text(before):
    return before


def is_page(name):
    return name.endswith('.html')
