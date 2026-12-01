"""Build the SITE-EMAIL-002 candidate (owner 2026-12-01: «Это официальная наша почта» — uaart.llc@outlook.com instead of
uaartcompanyllc@gmail.com everywhere on the site), on top of MENU-SECTIONS-001 as MENU-SECTIONS-INSTALL-20261130
installed it. The old address is only in two places (live site checked 2026-12-01, 81 pages of the sitemap):

- ua_site_menu.py (replaced): the menu contacts' email line (every page with the menu, cards included);
- video/info.html: the email after «Офіс на мапі» in the header contacts;
- ua_seo_metadata.py SEO_REVISION: the CRM sync republishes every card once; landings by the install's landing refresh;
  the golden catalogue and the static public pages get it now.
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
    # MENU-SECTIONS-001 (MENU-SECTIONS-INSTALL-20261130 plan, = cloud/menu_sections_001 on main).
    'ua_site_menu.py': 'c81322da67aacb057bf5fb4d8e57634fe6ecf98756cec40cf84d5bf72a6ecba6',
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
# The terms page's header contacts (SITE-EMAIL-001 put the old one there).
OLD_INFO_MAIL = '<a class="ua-mail" href="mailto:uaartcompanyllc@gmail.com">✉️ uaartcompanyllc@gmail.com</a>'
INFO_MAIL = '<a class="ua-mail" href="mailto:uaart.llc@outlook.com">✉️ uaart.llc@outlook.com</a>'
OLD = 'uaartcompanyllc@gmail.com'
MAIL = 'mailto:uaart.llc@outlook.com'
TAG = 'SITE-EMAIL-002'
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
        raise ValueError('SITE_EMAIL2_ALREADY_APPLIED:' + name)
    if len(REVISION.findall(text)) != 1:
        raise ValueError('SITE_EMAIL2_REVISION')
    return REVISION.sub(NEW_REVISION, text).encode('utf-8')


def brand():
    """The installed ua_brand_home with this release's ua_site_menu (the package first on the import path, the server
    after it: `import ua_site_menu` finds the package copy, the rest of the header chain the installed files)."""
    key = 'siteemail2_brand_home'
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
    """The terms page with the official email in its header contacts (once)."""
    if INFO_MAIL in html:
        return html
    if html.count(OLD_INFO_MAIL) != 1:
        raise ValueError('SITE_EMAIL2_INFO_SLOT')
    return html.replace(OLD_INFO_MAIL, INFO_MAIL)


def page(html):
    """A public page (and the golden catalogue) as the page writers will now produce it."""
    return brand().apply(html)


golden_page = page


def build(source, dependencies):
    """{name: new bytes}; the replaced modules and the header chain must be the installed ones; unchanged pages are left
    out."""
    for name, digest in REPLACED.items():
        if sha(source[name]) != digest:
            raise ValueError('SITE_EMAIL2_LIVE_MODULE_UNEXPECTED:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if sha(dependencies[name]) != digest:
            raise ValueError('SITE_EMAIL2_LIVE_MODULE_UNEXPECTED:' + name)
    result = {name: (HERE/name).read_bytes() for name in REPLACED}
    for name, value in source.items():
        if name in REPLACED:
            continue
        if name in EDITS:
            result[name] = edit(name, value)
            continue
        html = value.decode('utf-8')
        changed = page(info(html) if name == INFO else html).encode('utf-8')
        if name == GOLDEN and changed == value:
            raise ValueError('SITE_EMAIL2_GOLDEN_UNCHANGED')
        if changed != value:
            result[name] = changed
    return result


def is_page(name):
    return name.endswith('.html') and name != GOLDEN
