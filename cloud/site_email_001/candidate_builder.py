"""Build the SITE-EMAIL-001 candidate (owner «Да» 2026-11-30 15d3f62d: the work email uaartcompanyllc@gmail.com in the
site contacts), on top of SITE-MENU-001 as SITE-MENU-INSTALL-20261130 installed it.

- ua_site_menu.py (replaced: SITE-MENU-001 -> + the email): the menu's contacts get «✉️ uaartcompanyllc@gmail.com»
  (mailto) last, on every page; its style also places the email in the terms page's header contacts;
- the same ua_site_menu.py (owner 2026-11-30 via the coordinator): the drawer gets the 8 countries strip of the home
  page above «Умови купівлі та доставки» (a country with its own page: «● онлайн», opens it; the others: «під
  замовлення», open the order form for it); the drawer moves to the end of <body> at start and a link in it is not
  closed under the finger (an iPhone tap on «Головна» opened the map under it); the Russian copy of a country page is
  linked only from a Russian page (/ru/ in the address);
- video/info.html: the email after «Офіс на мапі» in the header contacts;
- ua_seo_metadata.py SEO_REVISION: the CRM sync republishes every card once (their menu gets the email); the landings
  are rebuilt by the install's landing refresh; the golden catalogue and the static public pages get it now.
Nothing else changes; rollback restores the files byte for byte.
"""
import hashlib
import importlib.util
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
SERVER = Path('/home/Carix')
NEW_MODULES = ()
REPLACED = {
    # SITE-MENU-001 (SITE-MENU-INSTALL-20261130 plan, = cloud/site_menu_001 on main).
    'ua_site_menu.py': 'b359e69bb5857029be2c4213f0804896517899d55e2c12406a9561ba0640d424',
}
# The installed header chain the pages are built with (read from the server, checked, not changed).
DEPENDENCY_SHA256 = {
    'ua_brand_home.py': '461bb40c841082d132957438660a2f7d22a54b55d38d528b1f5b8a132f3bd0a0',
    'ua_logo_c.py': 'c1e35eecd094427695f20b0c15f6b3e2594826e606d8930f1ef32f5991b9d17b',
    'ua_header_nav.py': 'b266410d91eb7ae105b07f9ecac26c63c1f075b7078b90c26fae001b2baa36dd',
}
GOLDEN = 'catalog_design_golden.html'
PAGES = ('video/index.html', 'video/katalog.html', 'video/podbor.html', 'video/info.html', 'video/privacy.html',
         'video/korea.html', 'video/ru/korea.html', 'video/japan.html', 'video/usa.html', 'video/kabinet.html')
INFO = 'video/info.html'
KABINET = 'video/kabinet.html'
# The cabinet's own compact header (owner 2026-11-30 ~05:20Z: «Когда ты в кабинете, ты должен понимать, что ты в
# кабинете»): logo, «← На сайт» and ☰ only — no contacts, no «Головна / Назад», no switch (ua_site_menu CSS for
# .ua-cab-head). The cabinet's body (session 51) is not touched.
CABINET_HEAD = ('<header class="site-header">', '<header class="site-header ua-cab-head">')
CABINET_BACK = ('<a class="ua-cab-back" href="/video/index.html"><span data-uk="← На сайт" data-ru="← На сайт" '
                'data-ka="← საიტზე">← На сайт</span></a>')
INFO_MAIL = '<a class="ua-mail" href="mailto:uaartcompanyllc@gmail.com">✉️ uaartcompanyllc@gmail.com</a>'
MAIL = 'mailto:uaartcompanyllc@gmail.com'
TAG = 'SITE-EMAIL-001'
REVISION = re.compile(r"^SEO_REVISION = '[A-Z0-9-]+'$", re.M)
NEW_REVISION = "SEO_REVISION = '%s'" % TAG
EDITS = ('ua_seo_metadata.py',)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def page_names(root):
    root = Path(root)
    return tuple(name for name in PAGES if (root/name).is_file())


def targets(root):
    """Existing files the candidate replaces."""
    return tuple(REPLACED) + EDITS + (GOLDEN,) + page_names(root)


def edit(name, value):
    text = value.decode('utf-8')
    if NEW_REVISION in text:
        raise ValueError('SITE_EMAIL_ALREADY_APPLIED:' + name)
    if len(REVISION.findall(text)) != 1:
        raise ValueError('SITE_EMAIL_REVISION')
    return REVISION.sub(NEW_REVISION, text).encode('utf-8')


def brand():
    """The installed ua_brand_home with this release's ua_site_menu (the package first on the import path, the server
    after it: `import ua_site_menu` finds the package copy, the rest of the header chain the installed files)."""
    key = 'siteemail1_brand_home'
    if key not in sys.modules:
        if str(HERE) in sys.path:
            sys.path.remove(str(HERE))
        sys.path.insert(0, str(HERE))
        if str(SERVER) not in sys.path:
            sys.path.append(str(SERVER))
        sys.modules.pop('ua_site_menu', None)
        import ua_site_menu  # noqa: F401  (this release's copy)
        spec = importlib.util.spec_from_file_location(key, SERVER/'ua_brand_home.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules[key] = module
    return sys.modules[key]


def info(html):
    """The terms page with the email after «Офіс на мапі» in the header contacts (once)."""
    if INFO_MAIL in html:
        return html
    if html.count("<a class='karta'") != 1:
        raise ValueError('SITE_EMAIL_INFO_SLOT')
    at = html.index("<a class='karta'")
    end = html.index('</a>', at) + 4
    return html[:end] + INFO_MAIL + html[end:]


def cabinet_head(html):
    """The cabinet with its compact header (once): the header marked, «← На сайт» right after the logo."""
    if CABINET_BACK in html:
        return html
    if html.count(CABINET_HEAD[0]) != 1:
        raise ValueError('SITE_EMAIL_CABINET_HEADER')
    html = html.replace(CABINET_HEAD[0], CABINET_HEAD[1])
    brand = html.find('class="brand"')
    end = html.find('</a>', brand) + 4
    if brand < 0 or end < 4:
        raise ValueError('SITE_EMAIL_CABINET_BRAND')
    return html[:end] + CABINET_BACK + html[end:]


def page(html):
    """A public page (and the golden catalogue) as the page writers will now produce it."""
    return brand().apply(html)


golden_page = page


def build(source, dependencies):
    """{name: new bytes}; the replaced module and the header chain must be the SITE-MENU-001 ones; unchanged pages are
    left out."""
    for name, digest in REPLACED.items():
        if sha(source[name]) != digest:
            raise ValueError('SITE_EMAIL_LIVE_MODULE_UNEXPECTED:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if sha(dependencies[name]) != digest:
            raise ValueError('SITE_EMAIL_LIVE_MODULE_UNEXPECTED:' + name)
    result = {name: (HERE/name).read_bytes() for name in REPLACED}
    for name, value in source.items():
        if name in REPLACED:
            continue
        if name in EDITS:
            result[name] = edit(name, value)
            continue
        html = value.decode('utf-8')
        changed = page(info(html) if name == INFO else cabinet_head(html) if name == KABINET else html).encode('utf-8')
        if name == GOLDEN and changed == value:
            raise ValueError('SITE_EMAIL_GOLDEN_UNCHANGED')
        if changed != value:
            result[name] = changed
    return result


def is_page(name):
    return name.endswith('.html') and name != GOLDEN
