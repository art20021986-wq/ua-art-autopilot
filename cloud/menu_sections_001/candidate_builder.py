"""Build the MENU-SECTIONS-001 candidate (owner «Да» 2026-11-30 on the mockup cloud/photos/49-MENU-SECTIONS.png: the
menu repeats the 6 numbered sections of the home page; «Автомобілі в наявності» and «Замовити авто» give way to sections
3 and 2), on top of SITE-EMAIL-001 as SITE-EMAIL-INSTALL-20261130 installed it.

- ua_site_menu.py (replaced): an item whose section is on the home page (id="razdil-<kind>", HOME-BLOCKS-002 of session
  50) opens it there, numbered 1-6 as on the home page (1 Онлайн-аукціони with «Усі аукціони» and the countries,
  2 Авто під замовлення with the 8 countries under it, 3 Наші авто в наявності та в дорозі, 4 Кредит і лізинг,
  5 «5 кроків до вашого авто», 6 Відгуки та історія продажів), then «Умови купівлі та доставки»; on the home page a tap
  closes the drawer and scrolls to the section. While a section is not on the home page the item keeps its own page
  (catalogue, order form) or is not shown — the menu follows the home page by itself;
- ua_site_menu_daily.py (replaced): the daily check also watches the home page sections (a change rewrites the menu
  block on every page and the CRM bot reports it);
- ua_seo_metadata.py SEO_REVISION: the CRM sync republishes every card once; landings by the install's landing refresh;
  the golden catalogue and the static public pages get the menu now.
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
    # SITE-EMAIL-001 (SITE-EMAIL-INSTALL-20261130 plan, = cloud/site_email_001 on main).
    'ua_site_menu.py': 'a3e91e08b79a0aedd57c1628e59863ec6a740b7c2a9134e69b5e3eef5a616882',
    # SITE-MENU-001 (SITE-MENU-INSTALL-20261130 plan, = cloud/site_menu_001 on main).
    'ua_site_menu_daily.py': 'c6ed3e9b2ea3ecf18b6797d02cb5b9ff28d436f370e3932a6270f6652c7e6caf',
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
# Every menu carries the work email (SITE-EMAIL-001); the smoke tests check it stays.
MAIL = 'mailto:uaartcompanyllc@gmail.com'
TAG = 'MENU-SECTIONS-001'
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
        raise ValueError('MENU_SECTIONS_ALREADY_APPLIED:' + name)
    if len(REVISION.findall(text)) != 1:
        raise ValueError('MENU_SECTIONS_REVISION')
    return REVISION.sub(NEW_REVISION, text).encode('utf-8')


def brand():
    """The installed ua_brand_home with this release's ua_site_menu (the package first on the import path, the server
    after it: `import ua_site_menu` finds the package copy, the rest of the header chain the installed files)."""
    key = 'menusec1_brand_home'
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


def page(html):
    """A public page (and the golden catalogue) as the page writers will now produce it."""
    return brand().apply(html)


golden_page = page


def build(source, dependencies):
    """{name: new bytes}; the replaced modules and the header chain must be the installed ones; unchanged pages are left
    out."""
    for name, digest in REPLACED.items():
        if sha(source[name]) != digest:
            raise ValueError('MENU_SECTIONS_LIVE_MODULE_UNEXPECTED:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if sha(dependencies[name]) != digest:
            raise ValueError('MENU_SECTIONS_LIVE_MODULE_UNEXPECTED:' + name)
    result = {name: (HERE/name).read_bytes() for name in REPLACED}
    for name, value in source.items():
        if name in REPLACED:
            continue
        if name in EDITS:
            result[name] = edit(name, value)
            continue
        html = value.decode('utf-8')
        changed = page(html).encode('utf-8')
        if name == GOLDEN and changed == value:
            raise ValueError('MENU_SECTIONS_GOLDEN_UNCHANGED')
        if changed != value:
            result[name] = changed
    return result


def is_page(name):
    return name.endswith('.html') and name != GOLDEN
