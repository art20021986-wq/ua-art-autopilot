"""The Korea page's old client login line is gone (SITE-MENU-001, session 49; owner 2026-11-29: «Личный кабинет»).

Before: «Вхід для клієнтів» above the lot list + its own login window (JPAUTO-KOREA-001). Now the site has one login
window, ua-login.js, opened from «Особистий кабінет» in the menu on every page; it also tells the page who is logged in
(window.uaAuctionClient and the 'ua-auction-client' event — the bid step uses them, unchanged). «Вийти» is in the
cabinet. apply(html) takes the old block out of the Korea page (the writers keep calling it); remove(html) is the same.
"""
MARK = '<!--UA-KOREA-LOGIN-V1-->'
END = '<!--/UA-KOREA-LOGIN-V1-->'


def remove(html):
    if not isinstance(html, str) or MARK not in html:
        return html
    start = html.index(MARK)
    end = html.find(END, start)
    return html if end < 0 else html[:start] + html[end + len(END):]


def apply(html):
    """The Korea page without the old login line and window (any other page unchanged)."""
    return remove(html)
