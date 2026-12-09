"""Owner-approved card fix (2026-12-09): three cars in Georgia stop promising a past arrival.

UA-0009, UA-0010, UA-0012 are in Georgia (owner), the date to Kyiv is not known yet: the passed manual arrival date
is cleared, so the card says «Автомобиль в Грузии · Дата отправления в Украину уточняется» (the generator's own
Georgia line). The stale arrival sentences in the UA-0009 and UA-0012 descriptions are removed; the same sentences go
from the site language dictionary (ru, uk, ka), so the card language versions are still built.
Cards are identified by VIN; every other field and row stays as it is.
"""
import datetime
import json
import re

CARDS = {'UA-0009': 'KNAGU416BJA242741', 'UA-0010': 'KNAGU416BKA324445', 'UA-0012': 'KNAGU416BJA244187'}
TEXT_CARDS = ('UA-0009', 'UA-0012')
ETA_FIELD = 'eta_manual'
SCRIPT = 'video/ua-site-languages.js'
DICTIONARIES = 'var dictionaries = '
IDENTITY = ('id', 'auto_number', 'vin')
# The stale sentences, in every language the card text and the dictionary hold them (owner: «удаляю»).
STALE = (
    # UA-0009 (its description is Ukrainian) and the Georgian translation
    'Зараз Kia K5 прямує до порту Поті/Батумі. Орієнтовне прибуття — 9 вересня 2026 року, '
    'тому чекати залишилося зовсім недовго.',
    'ახლა Kia K5 ფოთის/ბათუმის პორტისკენ მიემართება. სავარაუდო ჩამოსვლა — 9 სექტემბერი 2026 წელი, '
    'ამიტომ ლოდინი სულ ცოტა დარჩა.',
    # UA-0012: Russian description, Ukrainian and Georgian translations
    'Сейчас автомобиль находится в контейнере и следует паромом. Ориентировочное прибытие в Поти/Батуми — '
    '28 сентября 2026 года, после чего автомобиль продолжит путь в Украину.',
    # the same sentence as the CRM keeps it (the site prints «паромом» for «морем»)
    'Сейчас автомобиль находится в контейнере и следует морем. Ориентировочное прибытие в Поти/Батуми — '
    '28 сентября 2026 года, после чего автомобиль продолжит путь в Украину.',
    'Зараз автомобіль перебуває в контейнері та прямує поромом. Орієнтовне прибуття до Поті/Батумі — '
    '28 вересня 2026 року, після чого автомобіль продовжить шлях в Україну.',
    'ახლა ავტომობილი კონტეინერშია და ბორნით გადაადგილდება. ფოთში/ბათუმში სავარაუდო ჩამოსვლა — '
    '28 სექტემბერი 2026 წელი, რის შემდეგაც ავტომობილი გზას უკრაინისკენ გააგრძელებს.',
)
# Any of these left in a text field after the edit means the text differs from what was reviewed: the install stops.
LEFTOVER = ('9 вересня 2026', '28 сентября 2026', '28 вересня 2026', '9 სექტემბერი 2026', '28 სექტემბერი 2026')
# Reported for review, not changed: what decides the arrival line once the manual date is gone.
CONTEXT = ('status', 'eta_manual', 'sea_date_out', 'sea_container', 'ge_released', 'ge_to_kyiv_at')


def parse_date(value):
    text = str(value or '').strip()
    for form, size in (('%Y-%m-%d', 10), ('%d.%m.%Y', 10)):
        try:
            return datetime.datetime.strptime(text[:size], form).date()
        except ValueError:
            continue
    return None


def pattern(sentence):
    """The sentence as the CRM may keep it: any run of spaces/line breaks, any dash, for the reviewed words."""
    parts = []
    for char in sentence:
        if char == ' ':
            parts.append(r'\s+')
        elif char in '—–-':
            parts.append('[—–-]')
        else:
            parts.append(re.escape(char))
    return re.compile(''.join(parts).replace(r'\s+\s+', r'\s+'))


PATTERNS = tuple(pattern(sentence) for sentence in STALE)


def strip(text):
    """The text without the stale sentences; one neighbouring space goes with each, nothing else changes."""
    for compiled in PATTERNS:
        while True:
            found = compiled.search(text)
            if not found:
                break
            start, end = found.span()
            if start > 0 and text[start - 1] == ' ':
                start -= 1
            elif text[end:end + 1] == ' ':
                end += 1
            text = text[:start] + text[end:]
    return text


def excerpt(value):
    """Where a stale date still is in a field (for the preview report)."""
    text = str(value)
    for mark in LEFTOVER:
        if mark in text:
            i = text.index(mark)
            return text[max(i - 220, 0):i + 80]
    return ''


def card(rows, number):
    vin = CARDS[number]
    found = [row for row in rows if str(row.get('vin') or '').strip().upper() == vin]
    if len(found) != 1 or found[0].get('auto_number') != number:
        raise ValueError('CARD_IDENTITY:%s:%d' % (number, len(found)))
    return found[0]


def change(row, field, after):
    return {'id': row['id'], 'auto_number': row.get('auto_number'), 'vin': row['vin'], 'field': field,
            'before': row[field], 'after': after}


def eta_changes(row, today):
    status = str(row.get('status') or '').strip().lower()
    if not status.startswith('ge_') or status == 'ge_to_kyiv':
        raise ValueError('NOT_IN_GEORGIA:%s:%s' % (row.get('auto_number'), status))
    eta = parse_date(row.get(ETA_FIELD))
    return [change(row, ETA_FIELD, None)] if eta is not None and eta < today else []


def text_changes(row):
    return [change(row, field, strip(value)) for field, value in sorted(row.items())
            if field not in IDENTITY + (ETA_FIELD,) and isinstance(value, str) and strip(value) != value]


def allowed(item):
    """The only edits this package may write: a past manual date cleared, or the stale sentences removed."""
    if item['vin'] not in CARDS.values():
        return False
    if item['field'] == ETA_FIELD:
        return item['after'] is None and parse_date(item['before']) is not None
    before = item['before']
    return (item['field'] not in IDENTITY and item['vin'] in (CARDS[n] for n in TEXT_CARDS)
            and isinstance(before, str) and item['after'] == strip(before) and item['after'] != before)


def plan_for(rows, today):
    changes, context, leftover = [], {}, {}
    for number in sorted(CARDS):
        row = card(rows, number)
        context[number] = {k: row.get(k) for k in CONTEXT if k in row}
        changes += eta_changes(row, today)
        if number in TEXT_CARDS:
            edits = text_changes(row)
            changes += edits
            after = dict(row, **{c['field']: c['after'] for c in edits})
            found = {f: excerpt(v) for f, v in after.items() if f not in IDENTITY + (ETA_FIELD,)
                     and any(mark in str(v) for mark in LEFTOVER)}
            if found:
                leftover[number] = found
    return {'changes': changes, 'context': context, 'leftover': leftover}


def dictionaries(script):
    start = script.index(DICTIONARIES) + len(DICTIONARIES)
    return json.JSONDecoder().raw_decode(script[start:])[0]


def literal(text):
    return json.dumps(text, ensure_ascii=False)


def script_edit(script):
    """The site script with the stale sentences removed from the dictionary keys and values (every language).

    Each changed string is replaced as a whole JSON string; afterwards no stale sentence may remain anywhere in the
    script and the dictionaries must equal the old ones with stripped keys and values. Already edited → as it is.
    """
    words = dictionaries(script)
    strings = {s for language in words.values() for pair in language.items() for s in pair
               if isinstance(s, str) and strip(s) != s}
    if not strings:
        if any(sentence in script for sentence in STALE):
            raise ValueError('SCRIPT_STALE_OUTSIDE_DICTIONARY')
        return script
    edited = script
    for text in sorted(strings, key=len, reverse=True):
        if literal(text) not in edited:
            raise ValueError('SCRIPT_LITERAL_MISSING')
        edited = edited.replace(literal(text), literal(strip(text)))
    if any(sentence in edited for sentence in STALE):
        raise ValueError('SCRIPT_STALE_OUTSIDE_DICTIONARY')
    wanted = {}
    for name, language in words.items():
        stripped = {strip(k): strip(v) if isinstance(v, str) else v for k, v in language.items()}
        if len(stripped) != len(language):
            raise ValueError('SCRIPT_KEY_COLLISION:' + name)
        wanted[name] = stripped
    if dictionaries(edited) != wanted:
        raise ValueError('SCRIPT_DICTIONARY_DRIFT')
    return edited
