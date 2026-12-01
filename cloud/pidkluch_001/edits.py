"""The ua_seo_landings.py tail for PIDKLUCH-001: the «під ключ» hubs pass through ua_pidkluch last."""
LANDINGS = 'ua_seo_landings.py'
MARK = 'PIDKLUCH-001'
LAST = b'return {k: ua_korea_link.apply(k, v) for k, v in _ua_korea_link_base_pages(*args, **kwargs).items()}'
TAIL = (b'\n\n# PIDKLUCH-001 (owner 2026-12-01): the \xc2\xabpid kliuch\xc2\xbb hubs: title, description, price section, no ka.\n'
        b'_ua_pidkluch_base_pages = pages\n'
        b'def pages(*args, **kwargs):\n'
        b'    import ua_pidkluch\n'
        b'    return {k: ua_pidkluch.apply(k, v) for k, v in _ua_pidkluch_base_pages(*args, **kwargs).items()}\n')


def landings(value):
    body = value.rstrip(b'\n')
    if MARK.encode() in value or not body.endswith(LAST):
        raise ValueError('LANDINGS_SHAPE')
    return body + TAIL
