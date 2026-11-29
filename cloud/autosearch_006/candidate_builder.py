"""Build the AUTOSEARCH-006 candidate from the installed AUTOSEARCH-005 state (receipts AUTOSEARCH4/5-INSTALL-20261129).

Owner 29.11 (tasks/AUTOSEARCH-006.md, mockup 51-AUTOSEARCH6-MOCKUP.png, «Первое да, второе да, третье да»):
- new: ua_work_tg.py — the company's work Telegram account (connected in the cabinet by code; creates the client's group
  with the site managers, the client and the bot, then the bot links and brands it), ua_site_login_note.py — the CRM bot
  tells the owner and the managing admin who logged in to «🔎 Автопошук для клієнтів»;
- ua_lot_alerts_web.py: alerts/tgcode, alerts/tglogin, the work account state, «Створити клієнта» creates the group;
- ua_auction_web.py: a manager's correct login is noted (ua_site_login_note.record);
- ua_site_managers_bot.py: registers the CRM bot's login notice job;
- video/kabinet.html: the installed v3 cabinet removed byte for byte, the v4 cabinet («📱 Робочий Telegram») added.
Telethon 1.46.0 goes to /home/Carix/vendor/telethon (deployment_remote.vendor), not into the plan's files.
Nothing else changes.
"""
import hashlib
from pathlib import Path

import cabinet_manager
import cabinet_previous

HERE = Path(__file__).resolve().parent
CABINET = 'video/kabinet.html'
REPLACED = ('ua_lot_alerts_web.py', 'ua_auction_web.py', 'ua_site_managers_bot.py')
NEW = ('ua_work_tg.py', 'ua_site_login_note.py')
# Installed versions (AUTOSEARCH4-INSTALL code_sha256; ua_auction_web.py — the AUTOSEARCH-005 version, so 006 goes after
# 005); any other version stops the build.
SOURCE_SHA256 = {
    'ua_lot_alerts_web.py': '84ab4668ed956265170a3500ab75034d1f45e7783099bdc1061a46f622c35b30',
    'ua_auction_web.py': '5d245ff3ff167fe992a49556e430f640f59e0765b11ce7396c1dceb384dfcaa3',
    'ua_site_managers_bot.py': '75458e9ca7373abfb5de1f2ecaf86a969a0cc3b5191a60e419975e201dddd26d',
    CABINET: 'c5d229ed82e9c2270b21fc1ea0bfab1da53f90d400e9e6992876c308a54aea29',
}
# Unchanged modules the new code relies on: pinned, a different version stops the build.
DEPENDENCY_SHA256 = {
    'ua_lot_alerts.py': '002ff1b6979db26e05d9396d4256409a5c114a15cd91b53c43e910f6c505af91',
    'ua_lot_alerts_bot.py': 'a7b1328bf15b8e1ef25a1d05de16da0d4c44691763f2922cdb5dc419efc30783',
    'ua_lot_alerts_telegram.py': '5eb00e11b4492158c5dc21bf62795a4002c434f1ac24e6dfb996d946ae96bee6',
    'ua_site_managers.py': 'bf4e7b675b82380bcc40c5265566ca69a4d47be2ad2689b71802c4a25ad5662f',
    'ua_site_managers_join.py': 'a8bccfc7c88d0045a7782e16e3012d7fe790daf4be2a0328a3606533d03ae4b9',
    'ua_full_access.py': 'b90f88cacc7193beb0757f0b1236f2daad4b28ac88eb0f20cc3c9b5580b1e781',
}
# The page without any manager section (as AUTOSEARCH-004 built it): removing v3 must give it back.
CABINET_BEFORE = 'b74c5ba586b6071c930eb3bd53f502ca2ff23c708ac6cff7912c6243d63fb212'
SOURCE_FILES = tuple(SOURCE_SHA256)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def cabinet(page):
    """«Мій кабінет» without the installed v3 cabinet, then with the v4 one."""
    for part in (cabinet_previous.SECTION, cabinet_previous.STYLE, cabinet_previous.SCRIPT):
        if page.count(part) != 1:
            raise ValueError('CABINET_V3_UNEXPECTED')
        page = page.replace(part, '')
    return page, cabinet_manager.cabinet(page)


def build(source, dependencies):
    for name, digest in SOURCE_SHA256.items():
        if _sha(source[name]) != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if _sha(dependencies[name]) != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    candidate = {name: (HERE / name).read_bytes() for name in REPLACED + NEW}
    restored, page = cabinet(source[CABINET].decode('utf-8'))
    if _sha(restored.encode('utf-8')) != CABINET_BEFORE:
        raise ValueError('CABINET_NOT_RESTORED')
    candidate[CABINET] = page.encode('utf-8')
    return candidate
