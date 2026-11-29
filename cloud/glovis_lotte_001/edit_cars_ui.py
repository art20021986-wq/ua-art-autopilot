"""cars_ui.py (CRM bot): connect ua_auction_login (GLOVIS-LOTTE-001, owner 2026-11-29).

One block at the end of the file re-defines with_stats_button() (the main-menu filter team_bot calls) and register(),
keeping the previous ones, as the earlier blocks do (KR-PRICES-001, HOME-PHOTO-001). A failure inside only logs and
keeps the previous menu and handlers. Refused when the block is already there or either function is missing.
"""
import ast

NAME = 'cars_ui.py'
MARK = '# GLOVIS-LOTTE-001'
BLOCK = '''

''' + MARK + ''': «🔑 Доступ к аукционам» in the owner's main menu (module ua_auction_login).
_ua_auction_login_menu = with_stats_button


def with_stats_button(markup):
    menu = _ua_auction_login_menu(markup)
    try:
        import ua_auction_login
        return ua_auction_login.with_button(markup, menu)
    except Exception as e:
        log.warning('ua_auction_login: кнопка не добавлена: %s', e)
        return menu


_ua_auction_login_register = register


def register(app):
    _ua_auction_login_register(app)
    try:
        import ua_auction_login
        ua_auction_login.register(app)
    except Exception as e:
        log.warning('ua_auction_login не подключён: %s', e)
'''


def build(source):
    text = source.decode('utf-8')
    if MARK in text:
        raise ValueError('CARS_UI_ALREADY_INSTALLED')
    names = {node.name for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}
    if not {'with_stats_button', 'register'} <= names:
        raise ValueError('CARS_UI_HOOKS_MISSING')
    return (text.rstrip('\n') + '\n' + BLOCK).encode('utf-8')
