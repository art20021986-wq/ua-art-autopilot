"""The login check the CRM bot runs right after «Введите пароль» (AUCTION-AUTO-001, owner «да» 29.11 586dd6d6).

One attempt per login, password and site (accounts.tried); the result is recorded; a working login also reads the
list page once for the car count. Glovis: its login page is not served to the server (probes 29.11), so it is not tried.
-> {'status': 'ok' | 'refused' | 'captcha' | 'error' | 'already', 'result': …, 'cars': N}
"""
from . import accounts, listing, site


def run(account, sites=None, browser=None):
    memory = accounts.sites(sites)
    if accounts.tried(memory, account):
        return {'status': 'already', 'result': accounts.entry(memory, account).get('lotte'), 'cars': None}
    browser = browser or site.Browser()
    try:
        site.login(browser, account['login'], account['password'])
        _, html = site.first_page(browser)
    except site.LoginError as error:
        accounts.record(account, error.args[0], path=sites)
        return {'status': error.args[0], 'cars': None}
    except OSError:
        accounts.record(account, 'error', path=sites)
        return {'status': 'error', 'cars': None}
    accounts.record(account, 'ok', path=sites)
    return {'status': 'ok', 'cars': listing.total(html)}
