"""Read-only probe on the server for AUTOCJ-001 (owner 2026-12-01: his own AutoCJ purchases become CRM drafts, once a day).

Run 1 (20261201): headless Chrome works on the server, the login page opens, no captcha on it (cloud/autocj_probe_001/
20261201.json). This run: ONE sign-in to the owner's own AutoCJ cabinet in headless Chrome (its own User-Agent, nothing
spoofed) with the account the owner typed into «🔑 Доступ к аукционам» (/home/Carix/auction_logins.json, read only;
accounts already working on Lotte are skipped; from R4 only the account saved last is tried, once; the run stops at the first
success). A captcha, a code request or a block stops the run. Signed in, it reads «Моя страница» and the purchases page
(acj_unit): the links, the cars listed (visible text with e-mails and phone numbers masked) and, for the Nissan
Note NE12-212514, its page: field labels and values, number of photos and whether an auction sheet is there. Nothing is
downloaded to the site, nothing is written outside this run's own receipt; the logins file is not changed.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import time

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
LOGINS = HOME / 'auction_logins.json'
SITES = HOME / 'auction_login_sites.json'
BASE = 'https://autocj.co.jp/ru'
CHASSIS = 'NE12-212514'
WAIT = 25
MAX_OPEN = 12          # car pages opened at most while looking for the Note
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
PHONE = re.compile(r'(?<![\w-])\+?\d[\d\s()-]{8,}\d(?![\w-])')
CAPTCHA = re.compile(r'(?i)recaptcha|hcaptcha|challenges\.cloudflare|turnstile')  # page code: a captcha service
CODE_WORDS = re.compile(r'(?i)\bcaptcha\b|verification code|one-time|код подтверждения|одноразов|\botp\b|two-factor|'
                        r'\b2fa\b')                     # visible text only (R2 stopped on «%2Fassets» in the code)


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def clean(text, secrets=()):
    for secret in secrets:
        if secret:
            text = text.replace(secret, '[SECRET]')
    return PHONE.sub('[PHONE]', EMAIL.sub('[EMAIL]', text))


def mask(login):
    return login[:2] + '***' if len(login) > 2 else '***'


def key(login):
    return hashlib.sha256(login.encode('utf-8')).hexdigest()[:16]


def candidates():
    """The owner's accounts not already working on Lotte (the AutoCJ one was refused there, 40's check, 29.11)."""
    try:
        value = json.loads(LOGINS.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    try:
        sites = json.loads(SITES.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        sites = {}
    found = value.get('accounts') if isinstance(value, dict) else None
    accounts = [a for a in (found or []) if isinstance(a, dict) and a.get('login') and a.get('password')]
    fresh = [a for a in accounts if (sites.get(key(a['login'])) or {}).get('lotte') != 'ok']
    return fresh[-1:]  # R4: only the account saved last (the bot appends; R3 had both older ones refused)


def browser():
    from selenium import webdriver
    options = webdriver.ChromeOptions()
    for flag in ('--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage', '--window-size=1280,1800'):
        options.add_argument(flag)
    options.set_capability('goog:loggingPrefs', {'performance': 'ALL'})  # answers of the site's own API (status only)
    driver = webdriver.Chrome(options=options)
    driver.set_page_load_timeout(60)
    return driver


def visible(driver):
    return driver.execute_script('return document.body ? document.body.innerText : ""') or ''


def links(driver):
    return driver.execute_script(
        'return Array.from(document.querySelectorAll("a[href]")).map(a => [a.getAttribute("href"), '
        '(a.innerText || "").trim().slice(0, 60)])') or []


def settle(driver, seconds=WAIT, until=None):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        time.sleep(1)
        if until and until(driver):
            return True
    return False


def answers(driver):
    """Status of each call to the site's own /api/ during the attempt (path and code; no body, no headers)."""
    found = []
    try:
        entries = driver.get_log('performance')
    except Exception as error:
        return ['log:' + type(error).__name__]
    for entry in entries:
        try:
            message = json.loads(entry['message'])['message']
        except (KeyError, TypeError, ValueError):
            continue
        if message.get('method') == 'Network.responseReceived':
            response = message['params']['response']
            path = re.sub(r'^https?://[^/]+', '', response.get('url', '')).split('?')[0]
            if '/api/' in path:
                found.append('%s %s' % (response.get('status'), path[:80]))
    return found[-12:]


def why(driver, secrets):
    """After a refused attempt: page path, the site's API answers and its visible text (masked)."""
    return {'path': re.sub(r'^https?://[^/]+', '', driver.current_url).split('?')[0], 'api': answers(driver),
            'text': clean(visible(driver), secrets)[:800]}


def second_step(driver):
    return bool(CAPTCHA.search(driver.page_source) or CODE_WORDS.search(visible(driver)))


def sign_in(driver, account):
    """One attempt: 'ok', 'refused', 'second_step' or 'error:<kind>'."""
    from selenium.webdriver.common.by import By
    driver.get(BASE + '/autocom_login?callbackUrl=%2Fru%2Fmy-page')
    settle(driver, 10, lambda d: d.find_elements(By.NAME, 'password'))
    if second_step(driver):
        return 'second_step'
    login = driver.find_element(By.NAME, 'email')
    password = driver.find_element(By.NAME, 'password')
    login.clear()
    login.send_keys(account['login'])
    password.clear()
    password.send_keys(account['password'])
    form = password.find_element(By.XPATH, './ancestor::form')
    buttons = form.find_elements(By.CSS_SELECTOR, 'button[type="submit"]') or form.find_elements(By.TAG_NAME, 'button')
    buttons[-1].click()
    settle(driver, WAIT, lambda d: 'autocom_login' not in d.current_url)
    if 'autocom_login' not in driver.current_url:
        return 'ok'
    if second_step(driver):
        return 'second_step'
    return 'refused'


def page(driver, url, secrets):
    driver.get(url)
    settle(driver, 8)
    text = visible(driver)
    return {'url': driver.current_url.split('?')[0], 'title': driver.title[:80], 'text': clean(text, secrets)[:6000],
            'links': [[h, clean(t, secrets)] for h, t in links(driver) if h and ('my-page' in h or 'unit' in h
                                                                                    or 'purchase' in h.lower())][:80]}


def note_page(driver, start, secrets):
    """The Nissan Note's own page: found by its chassis number among the purchase links."""
    found = [h for h, _ in links(driver) if h and ('unit' in h or 'purchase' in h.lower()) and not h.endswith(start)]
    for href in list(dict.fromkeys(found))[:MAX_OPEN]:
        if href:
            driver.get(href if href.startswith('http') else 'https://autocj.co.jp' + href)
            settle(driver, 6)
            text = visible(driver)
            if CHASSIS in text or CHASSIS.replace('-', '') in text:
                images = driver.execute_script('return Array.from(document.images).map(i => i.currentSrc || i.src)') or []
                return {'url': driver.current_url.split('?')[0], 'text': clean(text, secrets)[:8000],
                        'images': len(images), 'image_hosts': sorted({re.sub(r'^https?://([^/]+).*', r'\1', i)
                                                                      for i in images if i.startswith('http')}),
                        'sheet_words': sorted(set(re.findall(r'(?i)auction sheet|аукционный лист|лист аукциона', text)))}
            driver.back()
            settle(driver, 3)
    return None


def report():
    value = {'status': 'PASS', 'now': stamp(), 'attempts': []}
    accounts = candidates()
    value['candidates'] = len(accounts)
    if not accounts:
        value['status'] = 'NO_ACCOUNT'
        return value
    driver = browser()
    try:
        value['user_agent'] = driver.execute_script('return navigator.userAgent')
        for account in accounts:
            secrets = (account['login'], account['password'])
            try:
                result = sign_in(driver, account)
            except Exception as error:
                result = 'error:' + type(error).__name__
            value['attempts'].append({'login': mask(account['login']), 'result': result})
            if result != 'ok':
                try:
                    value['attempts'][-1]['why'] = why(driver, secrets)
                except Exception as error:
                    value['attempts'][-1]['why'] = 'error:' + type(error).__name__
            if result == 'second_step':
                value['status'] = 'STOP_SECOND_STEP'
                return value
            if result != 'ok':
                continue
            value['my_page'] = page(driver, BASE + '/my-page', secrets)
            value['purchases'] = page(driver, BASE + '/my-page/acj_unit', secrets)
            value['note'] = note_page(driver, '/my-page/acj_unit', secrets)
            value['note_in_list'] = CHASSIS in value['purchases']['text']
            return value
        value['status'] = 'NOT_SIGNED_IN'
        return value
    finally:
        driver.quit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (300, 310))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
