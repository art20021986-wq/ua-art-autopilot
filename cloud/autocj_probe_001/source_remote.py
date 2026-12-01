"""Read-only probe on the server for AUTOCJ-001 (owner 2026-12-01: his own AutoCJ purchases become CRM drafts, once a day).

Checks only, no AutoCJ login: whether python3.10 here has selenium or playwright, which browser and driver binaries
exist, whether a headless Chrome starts and opens a blank page, whether the public AutoCJ login page opens from the
server (one GET with a browser and one with urllib: status and size only), and whether the AI key file exists (never
read). Nothing is written outside this run's own receipt.
"""
import argparse
import datetime
import json
import os
from pathlib import Path
import re
import resource
import shutil
import subprocess
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
HOME = Path('/home/Carix')
LOGIN = 'https://autocj.co.jp/autocom_login'
BINARIES = ('chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable', 'chrome', 'chromedriver',
            'firefox', 'geckodriver')


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def short(error):
    return type(error).__name__ + ':' + re.sub(r'\s+', ' ', str(error))[:200]


def modules():
    value = {}
    for name in ('selenium', 'playwright'):
        try:
            value[name] = getattr(__import__(name), '__version__', 'ok')
        except Exception as error:
            value[name] = 'missing:' + type(error).__name__
    return value


def binaries():
    value = {name: shutil.which(name) for name in BINARIES}
    for name, path in list(value.items()):
        if path:
            try:
                out = subprocess.run([path, '--version'], capture_output=True, text=True, timeout=20)
                value[name] = '%s %s' % (path, (out.stdout or out.stderr).strip()[:80])
            except Exception as error:
                value[name] = '%s %s' % (path, short(error))
    return value


def selenium_page():
    """A headless Chrome through selenium: a blank page, then the public login page (title and size only)."""
    from selenium import webdriver
    options = webdriver.ChromeOptions()
    for flag in ('--headless=new', '--no-sandbox', '--disable-gpu', '--disable-dev-shm-usage'):
        options.add_argument(flag)
    driver = webdriver.Chrome(options=options)
    try:
        driver.set_page_load_timeout(60)
        driver.get('about:blank')
        driver.get(LOGIN)
        html = driver.page_source
        return {'started': True, 'title': driver.title[:80], 'bytes': len(html),
                'password_field': 'type="password"' in html, 'captcha': bool(re.search(r'(?i)recaptcha|turnstile|hcaptcha', html))}
    finally:
        driver.quit()


def plain_page():
    request = urllib.request.Request(LOGIN, headers={'User-Agent': 'UAART-AutoCJ-Probe/1 (+https://www.uaart.com.ua)'})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return {'status': response.status, 'bytes': len(response.read(2_000_000))}
    except urllib.error.HTTPError as error:
        return {'status': error.code}
    except Exception as error:
        return {'error': short(error)}


def report():
    value = {'status': 'PASS', 'now': stamp(), 'ai_key_file': (HOME / 'anthropic_api.txt').is_file()}
    for key, call in (('modules', modules), ('binaries', binaries), ('plain_page', plain_page),
                      ('selenium_page', selenium_page)):
        try:
            value[key] = call()
        except Exception as error:
            value[key] = {'error': short(error)}
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (240, 250))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': short(error)}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True, remote_write_count=0)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
