"""Read-only probe on the server for GLOVIS-LOTTE-001 (owner 2026-11-29; the auctions gave permission, event 9d24dd66).

Reads the accounts the owner typed into «🔑 Доступ к аукционам» (/home/Carix/auction_logins.json). Rules (coordinator
29.11): each account is tried at most once per site and never again after a refusal (an account must not be locked);
where a login worked is remembered in SITES (mode 600) and only that site is used later; a captcha, SMS or other second
step stops the probe. Honest client name, a pause between requests.

Lotte (www.lotteautoauction.net): the site's own two steps — POST selectAuctMemLoginCheckAjax.do (JSON resultCd, empty =
accepted) then POST actionLogin.do — and, logged in, one read of the exhibited-car list page (selectMypEntryList.do):
form fields, table columns, row count and a few cleaned rows.
Glovis (auction.autobell.co.kr): its login page is not served to outside clients and its login request is unknown, so
this run only reads the login page from the server (status, forms, field names, scripts); no login is attempted there.

The report never holds a login or a password (accounts are shown masked); no bid; nothing else is written.
"""
import argparse
import hashlib
import http.cookiejar
import json
import os
from pathlib import Path
import re
import resource
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = Path(__file__).resolve().parent
LOGINS = Path('/home/Carix/auction_logins.json')
SITES = Path('/home/Carix/auction_login_sites.json')
UA = 'UAART-AuctionProbe/1 (+https://www.uaart.com.ua)'
LOTTE = 'https://www.lotteautoauction.net'
GLOVIS = 'https://auction.autobell.co.kr'
LOTTE_LOGIN_PAGE = '/hp/auct/cmm/viewLoginUsr.do'
LOTTE_CHECK = '/hp/auct/cmm/selectAuctMemLoginCheckAjax.do'
LOTTE_LOGIN = '/hp/auct/cmm/actionLogin.do'
LOTTE_LIST = '/hp/auct/myp/entry/selectMypEntryList.do'
PAUSE = 4
# A real second step in the markup (a captcha widget or image, a code field); page words like «인증번호» alone are not
# one (Lotte shows them on every page for remote-bidding sign-up) — R1 stopped on them before sending anything.
SECOND_STEP = re.compile(r'(?i)g-recaptcha|class="[^"]*captcha|id="[^"]*captcha|captcha\.(?:do|jsp|png)|name="[^"]*(?:otp|certNo|authNo)')
TRIED = ('ok', 'refused', 'captcha')  # a login was really sent; R1's «stopped» (nothing sent) is tried again
LONG_NUMBER = re.compile(r'\d{6,}')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]+')
PHONE = re.compile(r'01[016789][-\s]?\d{3,4}[-\s]?\d{4}')
ATTR = re.compile(r'([\w:\[\]-]+)\s*=\s*("([^"]*)"|\'([^\']*)\')')


def clean(text, secrets=()):
    """No secrets, e-mails, phones or long numbers (ids, tokens)."""
    for secret in secrets:
        if secret:
            text = text.replace(secret, '[SECRET]')
    text = EMAIL.sub('[EMAIL]', text)
    text = PHONE.sub('[PHONE]', text)
    return LONG_NUMBER.sub('[N]', text)


def text(html):
    html = re.sub(r'(?is)<(script|style|head|noscript)\b.*?</\1>', ' ', html)
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html)).strip()


def attrs(raw):
    return {m.group(1).lower(): (m.group(3) if m.group(3) is not None else m.group(4)) for m in ATTR.finditer(raw)}


def mask(login):
    return login[:2] + '***' if len(login) > 2 else '***'


def key(login):
    return hashlib.sha256(login.encode('utf-8')).hexdigest()[:16]


def accounts(path=LOGINS):
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return []
    found = value.get('accounts') if isinstance(value, dict) else None
    return [a for a in (found or []) if isinstance(a, dict) and a.get('login') and a.get('password')]


def load_sites(path=SITES):
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}
    return value if isinstance(value, dict) else {}


def save_sites(value, path=SITES):
    path = Path(path)
    temporary = path.with_name('.' + path.name + '.tmp')
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
        json.dump(value, handle, sort_keys=True)
    os.replace(temporary, path)


class Browser:
    def __init__(self, base):
        self.base = base
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.requests = 0

    def fetch(self, path, data=None, ajax=False):
        if self.requests:
            time.sleep(PAUSE)
        self.requests += 1
        headers = {'User-Agent': UA, 'Accept-Language': 'ko,en;q=0.8'}
        body = None
        if data is not None:
            body = urllib.parse.urlencode(data).encode()
            headers.update({'Referer': self.base + LOTTE_LOGIN_PAGE, 'Origin': self.base,
                            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'})
        if ajax:
            headers.update({'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*'})
        request = urllib.request.Request(urllib.parse.urljoin(self.base, path), data=body, headers=headers)
        try:
            with self.opener.open(request, timeout=60) as response:
                return response.status, response.geturl(), response.read(8 * 1024 * 1024).decode('utf-8', 'replace')
        except urllib.error.HTTPError as error:
            return error.code, error.geturl(), error.read(1024 * 1024).decode('utf-8', 'replace')


def snippet(html):
    """The cleaned text around a second-step mark, or '' (no second step)."""
    match = SECOND_STEP.search(html)
    return clean(re.sub(r'\s+', ' ', html[max(0, match.start() - 60):match.end() + 60])) if match else ''


def page_shape(html, secrets=(), rows_kept=3):
    """Forms (action and field names), selects (name, option count), tables (columns, row count, a few cleaned rows),
    the .do addresses its scripts call, and whether a second step (captcha, SMS) shows."""
    forms = []
    for match in re.finditer(r'(?is)<form\b([^>]*)>(.*?)</form>', html):
        a = attrs(match.group(1))
        fields = sorted({attrs(t).get('name', '') for t in re.findall(r'(?is)<(?:input|select|textarea)\b[^>]*>',
                                                                       match.group(2))} - {''})
        forms.append({'id': a.get('id', ''), 'action': a.get('action', ''), 'fields': fields[:80]})
    selects = [{'name': attrs(m.group(1)).get('name', ''), 'options': len(re.findall(r'(?i)<option\b', m.group(2)))}
               for m in re.finditer(r'(?is)<select\b([^>]*)>(.*?)</select>', html)][:40]
    tables = []
    for table in re.findall(r'(?is)<table\b.*?</table>', html)[:10]:
        header = [text(c) for c in re.findall(r'(?is)<th\b.*?</th>', table)][:40]
        body = [r for r in re.findall(r'(?is)<tr\b.*?</tr>', table) if '<td' in r.lower()]
        sample = [[clean(text(c), secrets)[:60] for c in re.findall(r'(?is)<td\b.*?</td>', r)][:30] for r in body[:rows_kept]]
        tables.append({'columns': [clean(h, secrets) for h in header], 'rows': len(body), 'sample': sample})
    calls = sorted(set(re.findall(r'["\'](/[\w/]+\.do)', html)))[:80]
    return {'title': clean(text((re.findall(r'(?is)<title>(.*?)</title>', html) or [''])[0]), secrets)[:120],
            'forms': forms[:20], 'selects': selects, 'tables': tables, 'calls': calls,
            'second_step': snippet(html),
            'text': clean(text(html), secrets)[:600]}


def form_values(html, form_id):
    """Field name -> default value of one form (inputs and the selected option of selects)."""
    match = re.search(r'(?is)<form\b[^>]*id="%s".*?</form>' % form_id, html)
    if not match:
        return []
    values = []
    for tag in re.findall(r'(?is)<input\b[^>]*>', match.group(0)):
        a = attrs(tag)
        if a.get('name') and a.get('type', 'text').lower() not in ('checkbox', 'radio', 'button', 'submit'):
            values.append((a['name'], a.get('value', '')))
    for name, body in re.findall(r'(?is)<select\b[^>]*name="([^"]+)"[^>]*>(.*?)</select>', match.group(0)):
        chosen = re.search(r'(?is)<option\b([^>]*\bselected\b[^>]*)>', body) or re.search(r'(?is)<option\b([^>]*)>', body)
        values.append((name, attrs(chosen.group(1)).get('value', '') if chosen else ''))
    return values


def list_detail(html, secrets):
    """R3 (read only): the car list as the browser gets it — the list area after the total, cleaned, the scripts that
    load or page it, and sample image / detail addresses. Enough to write the collector; nothing is clicked."""
    start = html.find('총 출품대수')
    area = html[start:] if start >= 0 else html
    area = re.sub(r'(?is)<(script|style|noscript)\b.*?</\1>', '', area)
    area = re.sub(r'\n\s*\n+', '\n', area)
    scripts = [clean(re.sub(r'\s+', ' ', s), secrets)[:1500] for s in re.findall(r'(?is)<script\b[^>]*>(.*?)</script>', html)
               if re.search(r'(?i)selectMypEntry|pageIndex|fn_search|fnSearch|ajax', s)][:8]
    return {'area': clean(area, secrets)[:12000], 'scripts': scripts,
            'images': sorted(set(re.findall(r'(?i)src="([^"]+\.(?:jpe?g|png|webp)[^"]*)"', area)))[:12],
            'onclicks': sorted(set(clean(o, secrets) for o in re.findall(r'(?i)onclick="([^"]{0,160})"', area)))[:30]}


def lotte(account, secrets, deep=False):
    """One login attempt; on success one read of the exhibited-car list. -> (site result, accepted or None).
    deep (R3, an account that already logged in): also the list's form defaults, the list sent once with them, and its
    detail (list_detail)."""
    browser = Browser(LOTTE)
    status, _, page = browser.fetch(LOTTE_LOGIN_PAGE)
    form = re.search(r'(?is)<form\b[^>]*id="loginForm".*?</form>', page)
    mark = snippet(form.group(0) if form else page)
    if mark:  # nothing sent: not an attempt
        return {'status': 'SECOND_STEP_ON_LOGIN_PAGE', 'mark': mark, 'requests': browser.requests}, 'page'
    data = [('userId', account['login']), ('userPwd', account['password']), ('resultCd', '')]
    status, _, raw = browser.fetch(LOTTE_CHECK, data, ajax=True)
    try:
        check = json.loads(raw)
    except ValueError:
        return {'status': 'CHECK_NOT_JSON', 'http': status, 'text': clean(text(raw), secrets)[:300],
                'requests': browser.requests}, False
    code = str(check.get('resultCd') or '')
    extra = {k: check.get(k) for k in ('auPswdUptEndYn', 'feeEndDtType') if k in check}
    if code:
        return {'status': 'REFUSED', 'result_code': code, **extra, 'requests': browser.requests}, False
    status, url, page = browser.fetch(LOTTE_LOGIN, data)
    after = page_shape(page, secrets)
    if after['second_step']:
        return {'status': 'SECOND_STEP_AFTER_LOGIN', 'mark': after['second_step'], 'http': status, 'url': clean(urllib.parse.urlsplit(url).path),
                'page': after, 'requests': browser.requests}, None
    status, url, listing = browser.fetch(LOTTE_LIST)
    path = urllib.parse.urlsplit(url).path
    logged_in = 'viewLoginUsr' not in path
    value = {'status': 'PASS' if logged_in else 'LOGIN_NOT_KEPT', 'check_extra': extra, 'list_http': status,
             'list_path': clean(path), 'list': page_shape(listing, secrets, rows_kept=5) if logged_in else None,
             'requests': browser.requests, 'no_bid_placed': True}
    if deep and logged_in:
        defaults = form_values(listing, 'listForm')
        value['list_form'] = [(n, clean(v, secrets)[:40]) for n, v in defaults]
        value['list_get'] = list_detail(listing, secrets)
        status, url, sent = browser.fetch(LOTTE_LIST, defaults or [('pageIndex', '1')])
        value['list_post'] = {'http': status, 'path': clean(urllib.parse.urlsplit(url).path),
                              'detail': list_detail(sent, secrets)}
        value['requests'] = browser.requests
    return value, logged_in


def glovis_page():
    """The Glovis login page as the server sees it (no login)."""
    browser = Browser(GLOVIS)
    result = {}
    for path in ('/robots.txt', '/login.do'):
        status, url, page = browser.fetch(path)
        result[path] = {'http': status, 'url': clean(urllib.parse.urlsplit(url).path), 'shape': page_shape(page)}
    result['requests'] = browser.requests
    return result


def report(logins=LOGINS, sites_path=SITES):
    found = accounts(logins)
    value = {'accounts': len(found), 'glovis_login_page': glovis_page(), 'lotte': [], 'login_attempted': {}}
    if not found:
        value['status'] = 'NO_ACCOUNTS'
        return value
    sites = load_sites(sites_path)
    secrets = [x for a in found for x in (a['login'], a['password'])]
    for account in found:
        id_ = key(account['login'])
        memory = sites.setdefault(id_, {})
        entry = {'account': mask(account['login'])}
        if memory.get('lotte') == 'ok':  # R3: this login works on Lotte; read the list in detail
            entry['lotte'], _ = lotte(account, secrets, deep=True)
        elif memory.get('lotte') in TRIED:
            entry['lotte'] = {'status': 'ALREADY_TRIED', 'result': memory['lotte']}
        else:
            result, accepted = lotte(account, secrets)
            if accepted != 'page':
                memory['lotte'] = {True: 'ok', False: 'refused', None: 'captcha'}[accepted]
                save_sites(sites, sites_path)
            entry['lotte'] = result
            if accepted in (None, 'page'):
                value['lotte'].append(entry)
                value['status'] = 'STOPPED_SECOND_STEP'
                return value
        value['lotte'].append(entry)
    value['status'] = 'PASS'
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run', required=True)
    args = parser.parse_args()
    if not re.fullmatch(r'[0-9]+', args.run):
        raise SystemExit('RUN_ID')
    resource.setrlimit(resource.RLIMIT_CPU, (150, 160))
    work = HERE / 'runs' / args.run
    work.mkdir(parents=True, exist_ok=True, mode=0o700)
    receipt = work / 'receipt-probe.json'
    if receipt.exists():
        return 0
    try:
        value = report()
    except Exception as error:
        value = {'status': 'FAIL', 'error': type(error).__name__ + ':' + clean(str(error))[:160]}
    data = json.dumps(value, ensure_ascii=False, sort_keys=True)
    for account in accounts():
        for secret in (account['login'], account['password']):
            if secret and secret in data:
                value = {'status': 'FAIL', 'error': 'SECRET_IN_REPORT'}
    value.update(run_id=args.run, mode='probe', safe_to_stop=True)
    temporary = work / '.receipt-probe.tmp'
    temporary.write_text(json.dumps(value, ensure_ascii=False, sort_keys=True), encoding='utf-8')
    os.chmod(temporary, 0o600)
    os.replace(temporary, receipt)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
