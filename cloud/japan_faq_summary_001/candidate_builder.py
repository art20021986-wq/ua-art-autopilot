"""Build the JAPAN-FAQ-SUMMARY package: two changes in one install (coordinator 30.11 07:32Z).

1. JAPAN-FAQ-TERMS (owner 30.11: «зафиксировать сроки Японии во всю структуру сайта, как у Кореи»; coordinator rule 19):
   video/japan.html gets the Korea page's «Часті питання» block with one question, the delivery time by stage from
   cloud/terms_by_country.md, right before the «Для автобізнесу» card; the page without the block is the page as it was.
2. SUMMARY-LOTTE-001 (owner «да» 2026-11-30T07:24:09Z, event dceaeefd): ua_auction_summary.py counts Korea as the Korea
   list plus the Lotte list and a country total as every car; the installed module must be SEARCH-HOME-001 B's.
"""
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
MODULE = 'ua_auction_summary.py'
REPLACED = {MODULE: 'ua_auction_summary.py'}
NEW, NEW_BYTES, EDITS = {}, {}, {}
INSTALLED_MODULE = 'cc2894e593a733db1595f27acec34880858c097f896299720d94af139a8c242b'  # SEARCH-HOME-001 B (cloud/search_home_b_001)
PAGE = 'video/japan.html'
PAGES = (PAGE,)
ANCHOR = '<section class="kr-sec"><div class="kr-card kr-biz">'
MARK = '<!--UA-JAPAN-FAQ-V1-->'
Q = ('Скільки триває доставка до Києва?', 'Сколько длится доставка до Киева?')
A = ('Близько 6 місяців: купівля → відправка — 1 місяць, пором — 2 місяці, Грузія — 1 місяць, '
     'Грузія → Україна — 3 тижні.',
     'Около 6 месяцев: покупка → отправка — 1 месяц, паром — 2 месяца, Грузия — 1 месяц, '
     'Грузия → Украина — 3 недели.')
BLOCK = (MARK + '<section class="kr-sec" id="faq"><style>#faq h3{color:#f0a63c;font-size:18px;margin:14px 0 4px}'
         '#faq p{margin:0}</style><h2><span data-uk="Часті питання" data-ru="Частые вопросы">Часті питання</span></h2>'
         '<h3><span data-uk="%s" data-ru="%s">%s</span></h3><p><span data-uk="%s" data-ru="%s">%s</span></p>'
         '</section><!--/UA-JAPAN-FAQ-V1-->' % (Q[0], Q[1], Q[0], A[0], A[1], A[0]))
DEPENDENCY_SHA256 = {}


def targets(root):
    return tuple(REPLACED) + PAGES


def page(html):
    """The page with the block once, right before the «Для автобізнесу» card."""
    if MARK in html or 'id="faq"' in html:
        raise ValueError('JAPAN_FAQ_ALREADY_APPLIED')
    if html.count(ANCHOR) != 1 or html.count('id="kl-card"') != 1:
        raise ValueError('JAPAN_FAQ_PAGE_SHAPE')
    return html.replace(ANCHOR, BLOCK + ANCHOR)


def unpage(html):
    """The page with the block taken out (the exact page before the install)."""
    return html.replace(BLOCK, '', 1)



def undo(text, pairs):
    return text


def build(source, dependencies):
    if hashlib.sha256(source[MODULE]).hexdigest() != INSTALLED_MODULE:
        raise ValueError('SUMMARY_MODULE_UNEXPECTED')
    result = {name: (HERE/local).read_bytes() for name, local in REPLACED.items()}
    result[PAGE] = page(source[PAGE].decode('utf-8')).encode('utf-8')
    return result


def is_page(name):
    return name.endswith('.html')
