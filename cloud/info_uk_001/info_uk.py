"""INFO-UK-001: the terms page (video/info.html) is marked lang="uk" but its HTML text is Russian; the site script
translates it only in the browser. This makes the HTML itself Ukrainian, exactly as visitors see it now.

The Ukrainian text comes from the site's own dictionary (ua-site-languages.js) through ua_card_lang (the module the
card language versions use). The RU and GE buttons keep working: where the script cannot turn a Ukrainian phrase back
into the same Russian/Georgian text, the element gets data-ru/data-uk/data-ka, which the script reads first.
Pure function; nothing is written here.
"""
import html

VOID = ('meta', 'link', 'img', 'br', 'hr', 'input', 'source', 'base', 'wbr')


def dictionaries(script):
    import json
    start = script.index('var dictionaries = ') + len('var dictionaries = ')
    return json.JSONDecoder().raw_decode(script[start:])[0]


def convert(source, words, lang):
    """(Ukrainian page, untranslated phrases, phrases pinned with data-*). lang: the ua_card_lang module."""
    out, missing, pinned, stack, position = [], [], [], [], 0
    pins = {}  # index in out of an opening tag -> (ru, uk, ka)

    def child(entry):
        if stack:
            stack[-1]['children'] += 1

    for match in lang.TAG.finditer(source):
        text = source[position:match.start()]
        if text:
            parent = stack[-1] if stack else None
            skipped = any(e['tag'] in lang.SKIP or e['attrs'].get('data-site-no-translate') is not None for e in stack)
            if lang.clean(text):
                child(text)
            if not skipped and lang.clean(text):
                attrs = parent['attrs'] if parent else {}
                data_uk = parent and (attrs.get('data-uk') or attrs.get('data-ua'))
                plain = html.unescape(text)
                new = data_uk if data_uk and attrs.get('data-ru') is not None else lang.phrase(plain, words['uk'])
                if new != plain:
                    if parent and attrs.get('data-ru') is None:
                        back_ru = lang.clean(_phrase(new, words['ru'], lang))
                        back_ka = lang.clean(_phrase(new, words['ka'], lang))
                        want_ka = lang.clean(_phrase(plain, words['ka'], lang))
                        if back_ru != lang.clean(plain) or back_ka != want_ka:
                            pins[parent['index']] = (lang.clean(plain), lang.clean(new), want_ka)
                            pinned.append(lang.clean(plain))
                    text = html.escape(new, quote=False)
                elif lang.RUSSIAN_ONLY.search(new):
                    missing.append(lang.clean(new))
            out.append(text)
        position = match.end()
        whole = match.group(0)
        if whole.startswith('<!--'):
            out.append(whole)
            continue
        closing, tag, raw = match.group(1), match.group(2).lower(), match.group(3)
        if closing:
            while stack:
                entry = stack.pop()
                if entry['index'] in pins and entry['children'] != 1:
                    raise ValueError('PIN_NOT_SINGLE_TEXT:' + pins[entry['index']][0][:40])
                if entry['tag'] == tag:
                    break
            out.append(whole)
            continue
        child(tag)
        attrs = lang.attributes(raw)
        if not any(e['tag'] in lang.SKIP for e in stack):
            raw = lang._attributes_uk(tag, raw, attrs, words['uk'], missing)
        out.append('<%s%s>' % (match.group(2), raw))
        if not raw.rstrip().endswith('/') and tag not in VOID:
            stack.append({'tag': tag, 'attrs': attrs, 'index': len(out) - 1, 'raw': raw, 'name': match.group(2),
                          'children': 0})
    out.append(source[position:])
    for index, (ru, uk, ka) in pins.items():
        name = lang.TAG.match(out[index]).group(2)
        raw = lang.TAG.match(out[index]).group(3)
        for key, value in (('data-ru', ru), ('data-uk', uk), ('data-ka', ka)):
            raw = lang.set_attribute(raw, key, value)
        out[index] = '<%s%s>' % (name, raw)
    return ''.join(out), missing, pinned


def _phrase(value, table, lang):
    """The script's dictionary lookup in another language table (same whitespace rule as ua_card_lang.phrase)."""
    found = table.get(lang.clean(value))
    return value if found is None else found
