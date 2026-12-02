"""The site_ge_inject.py tail for HOME-PK-LINK-001: every page a writer produces passes through ua_home_pk_link last
(only the home page has the heading it looks for)."""
INJECT = 'site_ge_inject.py'
MARK = 'HOME-PK-LINK-001'
LAST = b'    return ua_search_home.apply(_ua_search_home_base_inject(source))'
TAIL = (b'\n\n# HOME-PK-LINK-001: the home page links the \xc2\xab\xd0\xbf\xd1\x96\xd0\xb4 \xd0\xba\xd0\xbb\xd1\x8e\xd1\x87\xc2\xbb page '
        b'under \xc2\xab\xd0\x9d\xd0\xb0\xd1\x88\xd1\x96 \xd0\xb0\xd0\xb2\xd1\x82\xd0\xbe\xc2\xbb (owner \xc2\xab\xd0\x94\xd0\xb0\xc2\xbb 2026-12-02).\n'
        b'_ua_home_pk_link_base_inject = inject_html\n'
        b'def inject_html(source):\n'
        b'    import ua_home_pk_link\n'
        b'    return ua_home_pk_link.apply(_ua_home_pk_link_base_inject(source))\n')


def inject(value):
    body = value.rstrip(b'\n')
    if MARK.encode() in value or not body.endswith(LAST):
        raise ValueError('INJECT_SHAPE')
    return body + TAIL
