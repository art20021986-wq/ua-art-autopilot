"""Build the HOME-BLOCKS-002 candidate (owner 2026-11-29: the home page sections, the strip of our cars instead of the
photo, the home photo button out of the CRM bot).

- ua_home_blocks.py (replaced: HOME-BLOCKS-001 -> V2): already called by every page writer through the
  site_ge_inject wrapper HOME-BLOCKS-001 put there, so site_ge_inject.py itself does not change;
- ua_own_strip.py (new): the hourly strip of our cars, video/home/own.html (the release writes it once and adds the
  hourly task);
- cars_ui.py: the HOME-PHOTO-001 block (button «🖼 Фото главной страницы» and its handlers) taken out, exactly as it
  was appended; the later blocks keep the functions they wrap. The ua_home_photo_* files stay on disk unused (other
  packages list them as protected); the CRM data is not touched;
- the static home page now, as the writers will produce it.
Rollback restores every file byte for byte (a home page the CRM sync rewrote since gets the release taken out with
the parts it moved from the pre-install copy).
"""
import ast
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
NEW_MODULES = ('ua_own_strip.py',)
REPLACED_MODULES = ('ua_home_blocks.py',)
# HOME-BLOCKS-002 steps 2-3 (owner 2026-11-30; coordinator: in this release, with session 40's «ok»): the auction
# week tile gets the counts, «Усі країни» and «Знайти авто»; the search block above it keeps only its title.
# {server path: (package file, sha256 of the installed version these copies are built on)}
OTHER_MODULES = {
    'ua_search_home.py': ('ua_search_home.py', 'e34214fc24d2a4c76aee08019888c6752d1bd6aaac62a67474c53106f0963e8f'),
    'korea_auction/country_tabs.py': ('country_tabs.py',
                                      '100334b589f8b8e59e78860207ac296dbccece42c357fc2cbee545a520db15c4'),
}
PAGES = ('video/index.html',)
EDITS = ('cars_ui.py',)
DEPENDENCY_SHA256 = {}

# cars_ui.py: the block HOME-PHOTO-001 appended (cloud/home_photo_001/build_cars_ui.py BLOCK), byte for byte.
PHOTO_BLOCK = '''

# HOME-PHOTO-001: CRM button «Фото главной страницы» (module ua_home_photo_bot).
_ua_home_photo_menu = with_stats_button


def with_stats_button(markup):
    menu = _ua_home_photo_menu(markup)
    try:
        import ua_home_photo_bot
        return ua_home_photo_bot.with_button(markup, menu)
    except Exception as e:
        log.warning('ua_home_photo_bot: кнопка не добавлена: %s', e)
        return menu


_ua_home_photo_register = register


def register(app):
    _ua_home_photo_register(app)
    try:
        import ua_home_photo_bot
        ua_home_photo_bot.register(app)
    except Exception as e:
        log.warning('ua_home_photo_bot не подключён: %s', e)
'''


def sha(value):
    return hashlib.sha256(value).hexdigest()


def targets(root):
    """Existing files the candidate may replace (a new module not yet on the server is added beside them). An update
    over an earlier install of this package reads the installed new modules too, so an unchanged one stays out."""
    return (EDITS + REPLACED_MODULES + tuple(OTHER_MODULES)
            + tuple(name for name in NEW_MODULES + PAGES if (Path(root)/name).is_file()))


def edit_cars_ui(value):
    """cars_ui.py without the home photo button: the HOME-PHOTO-001 block out, nothing else."""
    text = value.decode('utf-8')
    if text.count(PHOTO_BLOCK) == 0 and 'ua_home_photo' not in text:
        return value  # taken out by an earlier install of this package
    if text.count(PHOTO_BLOCK) != 1:
        raise ValueError('CARS_UI_PHOTO_BLOCK:%d' % text.count(PHOTO_BLOCK))
    result = text.replace(PHOTO_BLOCK, '', 1)
    if 'ua_home_photo' in result:
        raise ValueError('CARS_UI_PHOTO_LEFT')
    names = {node.name for node in ast.parse(result).body if isinstance(node, ast.FunctionDef)}
    if not {'with_stats_button', 'register'} <= names:
        raise ValueError('CARS_UI_HOOKS_MISSING')
    return result.encode('utf-8')


def _release(file):
    """This release's copy of a module (loaded from the package by file: the installed one has the same name)."""
    import importlib.util
    import sys
    name = 'hblocks2_release_' + file[:-3]
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, HERE/file)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def release_blocks():
    return _release('ua_home_blocks.py')


def release_search():
    return _release('ua_search_home.py')


def page(html):
    """The home page as the page writers will now produce it (site_ge_inject: the HOME-BLOCKS wrapper, then the
    SEARCH-HOME one); any other page is unchanged."""
    return release_search().apply(release_blocks().apply(html))


def rewind(html, before):
    """The page with this release taken out, the moved parts back from the pre-install copy `before`."""
    return release_blocks().remove(release_search().remove(html, before), before)


def build(source, dependencies):
    """{name: new bytes}."""
    result = {name: (HERE/name).read_bytes() for name in NEW_MODULES + REPLACED_MODULES}
    for name, (file, installed) in OTHER_MODULES.items():
        ours = (HERE/file).read_bytes()
        if name not in source or sha(source[name]) not in (installed, sha(ours)):
            raise ValueError('OTHER_MODULE_CHANGED:' + name)  # built on that exact version; a newer one needs a rebuild
        result[name] = ours
    for name, value in source.items():
        if name in REPLACED_MODULES or name in OTHER_MODULES or name in NEW_MODULES:
            continue
        if name in EDITS:
            result[name] = edit_cars_ui(value)
            continue
        changed = page(value.decode('utf-8')).encode('utf-8')
        if changed != value:
            result[name] = changed
    result = {name: value for name, value in result.items() if source.get(name) != value}  # only what changes
    if 'video/index.html' not in result:
        raise ValueError('HOME_BLOCKS2_PAGE_UNCHANGED')
    return result


def is_page(name):
    return name.endswith('.html')
