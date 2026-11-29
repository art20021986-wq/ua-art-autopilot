"""Build the JAPAN-TRIM-TR-001 candidate (owner 2026-11-29 «Да»: the Japan trim translated into the site's languages).

japan_auction/trim_words.py (new): the dictionary. japan_auction/views.py: two exact edits of the live module (the import
and the trim fields: 'trim' in Ukrainian, 'trim_tr' = [uk, ru, ka] or null). video/japan.html: the lot card's trim row
shows 'trim_tr' in the site language and never Japanese letters (until the collector's next run a Japanese trim is not
shown). Every other byte of both files stays; no other module, page or CRM change.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
DICTIONARY = 'japan_auction/trim_words.py'
VIEWS = 'japan_auction/views.py'
JAPAN = 'video/japan.html'
IMPORT = ('from . import money\n', 'from . import money, trim_words\n')
FIELD = ("'trim': lot['trim'],",
         "'trim': (trim_words.translate(lot['trim']) or ('',))[0], 'trim_tr': trim_words.translate(lot['trim']),")
ROW = ('row("trim",l.trim)',
       '(l.trim_tr?rowh("trim",\'<span data-uk="\'+esc(l.trim_tr[0])+\'" data-ru="\'+esc(l.trim_tr[1])+\'" data-ka="\''
       '+esc(l.trim_tr[2])+\'">\'+esc(l.trim_tr[0])+"</span>"):(/[\\u3040-\\u30ff\\u3400-\\u9fff]/.test(l.trim||"")?"":'
       'row("trim",l.trim)))')
DEPENDENCY_SHA256 = {}


def targets(root):
    """Existing files the candidate edits (the dictionary is added beside them)."""
    return (VIEWS, JAPAN)


def swap(text, pair, name):
    old, new = pair
    if new in text:
        raise ValueError('JAPAN_TRIM_ALREADY_APPLIED:' + name)
    if text.count(old) != 1:
        raise ValueError('JAPAN_TRIM_ANCHOR:' + name)
    return text.replace(old, new)


def unswap(text, pair):
    return text.replace(pair[1], pair[0], 1)


def views(text):
    return swap(swap(text, IMPORT, VIEWS), FIELD, VIEWS)


def page(html):
    return swap(html, ROW, JAPAN)


def build(source, dependencies):
    """{name: new bytes}."""
    return {DICTIONARY: (HERE/'trim_words.py').read_bytes(),
            VIEWS: views(source[VIEWS].decode('utf-8')).encode('utf-8'),
            JAPAN: page(source[JAPAN].decode('utf-8')).encode('utf-8')}


def is_page(name):
    return name.endswith('.html')
