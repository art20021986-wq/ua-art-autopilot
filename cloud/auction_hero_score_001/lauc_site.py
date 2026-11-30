"""Lotte Auto Auction for the owner's account (AUCTION-AUTO-001; the auction gave permission, owner event 9d24dd66).

One responsibility: talking to www.lotteautoauction.net the way its own pages do (probes AUCTION-PROBE-20261129-R2/R3):
the two login steps, then the exhibited-car list page. Honest client name, a pause between requests, never a captcha or
code step (stop and report), never a button that changes the account (bids, favourites, Excel).
"""
import http.cookiejar
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = 'https://www.lotteautoauction.net'
LOGIN_PAGE = '/hp/auct/cmm/viewLoginUsr.do'
CHECK = '/hp/auct/cmm/selectAuctMemLoginCheckAjax.do'
LOGIN = '/hp/auct/cmm/actionLogin.do'
LIST = '/hp/auct/myp/entry/selectMypEntryList.do'
UA = 'UAART-AuctionLots/1 (+https://www.uaart.com.ua)'
PAUSE = 3
UNIT = 100  # the list's largest page
# A real second step in the markup (a captcha widget or image, a code field); page words alone are not one.
SECOND_STEP = re.compile(r'(?i)g-recaptcha|class="[^"]*captcha|id="[^"]*captcha|captcha\.(?:do|jsp|png)|'
                         r'name="[^"]*(?:otp|certNo|authNo)')
ATTR = re.compile(r'([\w:\[\]-]+)\s*=\s*("([^"]*)"|\'([^\']*)\')')


class LoginError(RuntimeError):
    """args[0]: 'refused' (the site said no; never retried with the same password), 'captcha' or 'error'."""


def attrs(raw):
    return {m.group(1).lower(): (m.group(3) if m.group(3) is not None else m.group(4)) for m in ATTR.finditer(raw)}


class Browser:
    def __init__(self, pause=PAUSE, sleep=time.sleep):
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        self.requests, self.pause, self.sleep = 0, pause, sleep

    def fetch(self, path, data=None, ajax=False):
        if self.requests:
            self.sleep(self.pause)
        self.requests += 1
        headers = {'User-Agent': UA, 'Accept-Language': 'ko,en;q=0.8'}
        body = None
        if data is not None:
            body = urllib.parse.urlencode(data).encode()
            headers.update({'Referer': BASE + LOGIN_PAGE, 'Origin': BASE,
                            'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8'})
        if ajax:
            headers.update({'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*'})
        request = urllib.request.Request(urllib.parse.urljoin(BASE, path), data=body, headers=headers)
        try:
            with self.opener.open(request, timeout=60) as response:
                return response.geturl(), response.read(16 * 1024 * 1024).decode('utf-8', 'replace')
        except urllib.error.HTTPError as error:
            return error.geturl(), error.read(1024 * 1024).decode('utf-8', 'replace')


def login(browser, user, password):
    """The site's two steps. Raises LoginError; returns None when logged in."""
    _, page = browser.fetch(LOGIN_PAGE)
    form = re.search(r'(?is)<form\b[^>]*id="loginForm".*?</form>', page)
    if SECOND_STEP.search(form.group(0) if form else page):
        raise LoginError('captcha')
    data = [('userId', user), ('userPwd', password), ('resultCd', '')]
    _, raw = browser.fetch(CHECK, data, ajax=True)
    try:
        code = str(json.loads(raw).get('resultCd') or '')
    except (ValueError, AttributeError):
        raise LoginError('error') from None
    if code:
        raise LoginError('refused')
    _, page = browser.fetch(LOGIN, data)
    if SECOND_STEP.search(page):
        raise LoginError('captcha')


def form_values(html):
    """The list form's fields with their defaults (as the browser sends them)."""
    match = re.search(r'(?is)<form\b[^>]*id="listForm".*?</form>', html)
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


def auction_start(html, values):
    """«2026/11/30 13:00» (Korea time) from the form's auction day and the page's «… 13시»; '' when unknown."""
    day = dict(values).get('searchAuctDt', '')
    hour = re.search(r'경매일[^<]{0,40}?(\d{1,2})시', re.sub(r'<[^>]+>', ' ', html))
    if not re.fullmatch(r'\d{8}', day):
        return ''
    return '%s/%s/%s %02d:00' % (day[:4], day[4:6], day[6:], int(hour.group(1)) if hour else 13)


def logged_in(url):
    return 'viewLoginUsr' not in urllib.parse.urlsplit(url).path


def first_page(browser):
    """The list page as the menu opens it -> (form defaults, html). Raises LoginError('error') when not logged in."""
    url, html = browser.fetch(LIST)
    if not logged_in(url):
        raise LoginError('error')
    return form_values(html), html


def page(browser, values, number):
    """One page of the list (UNIT cars) with the form's defaults."""
    data = [(k, v) for k, v in values if k not in ('pageIndex', 'searchPageUnit')]
    url, html = browser.fetch(LIST, data + [('searchPageUnit', str(UNIT)), ('pageIndex', str(number))])
    if not logged_in(url):
        raise LoginError('error')
    return html
