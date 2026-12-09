"""Build the INFO-UK candidate: video/info.html with its HTML text in Ukrainian (owner 2026-12-09).

The page is marked lang="uk" but its text is Russian; the site script translates it only in the browser. The
candidate is what visitors already see: the Ukrainian text from the site dictionary through the server's own
ua_card_lang module (info_uk.convert). Russian/Georgian stay on the RU/GE buttons. Nothing else changes.
"""
import importlib.util
from pathlib import Path
import re
import sys
import tempfile

import info_uk

PAGE = 'video/info.html'
SCRIPT = 'video/ua-site-languages.js'
LANG = 'ua_card_lang.py'
SOURCE_FILES = (PAGE,)
DEPENDENCY_SHA256 = {SCRIPT: None, LANG: None}  # read with the page; kept unchanged and checked as protected
H1_UK = '>Умови та гарантії<'
H1_RU = '>Условия и гарантии<'
TAGS = re.compile(r'<(/?[a-zA-Z][a-zA-Z0-9-]*)')


def language_module(code):
    """The ua_card_lang module from the bytes read on the server (the one the card language versions use)."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / 'infouk_card_lang.py'
        path.write_bytes(code)
        spec = importlib.util.spec_from_file_location('infouk_card_lang', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    sys.modules.pop('infouk_card_lang', None)
    return module


def apply(page, script, lang):
    if H1_RU not in page and H1_UK in page:
        raise ValueError('INFO_ALREADY_UKRAINIAN')
    if page.count(H1_RU) != 1 or '<html lang="uk">' not in page:
        raise ValueError('INFO_PAGE_UNEXPECTED')
    words = info_uk.dictionaries(script)
    new, missing, _ = info_uk.convert(page, words, lang)
    if missing:
        raise ValueError('INFO_UNTRANSLATED:%d:%s' % (len(missing), missing[0][:60]))
    if TAGS.findall(new) != TAGS.findall(page) or H1_UK not in new:
        raise ValueError('INFO_STRUCTURE_CHANGED')
    if info_uk.convert(new, words, lang)[0] != new:
        raise ValueError('INFO_NOT_STABLE')
    return new


def build(source, dependencies):
    lang = language_module(dependencies[LANG])
    page = apply(source[PAGE].decode('utf-8'), dependencies[SCRIPT].decode('utf-8'), lang)
    return {PAGE: page.encode('utf-8')}


def is_page(name):
    return False  # stranica.zapisat refuses info.html (UA-SHCHIT-V3); no other writer rewrites it
