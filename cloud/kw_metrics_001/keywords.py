"""The keyword list for KW-METRICS: the «Ядро запросов» section of the SEO plan, plus an optional extra list file.

Plan section lines: "uk: a; b; …" / "ru: …" (continuation lines without a prefix belong to the last language) and
"Бренды площадок (K Car, Lotte, …)". Extra file: the same "uk:" / "ru:" / "brand:" lines, '#' starts a comment.
Brands are asked in both languages. Limits are Google's (KeywordPlanIdeaService.GenerateKeywordHistoricalMetrics).
"""
import re

SECTION = '## Ядро запросов'
LANGS = ('uk', 'ru')
MAX_LENGTH, MAX_WORDS = 80, 10  # Google: a keyword is at most 80 characters and 10 words
CHUNK = 10000  # Google: at most 10,000 keywords in one GenerateKeywordHistoricalMetrics request
RUN_LIMIT = 20000  # keywords per run (both languages): the report must stay under the 12 MB receipt read
BRANDS = re.compile(r'Бренды[^(]*\(([^)]*)\)')
LINE = re.compile(r'(uk|ru|brand):\s*(.*)')


class KeywordError(ValueError):
    pass


def split(text):
    return [' '.join(part.split()).rstrip('.') for part in text.split(';') if part.strip().rstrip('.')]


def section(text):
    lines, inside, seen = [], False, False
    for line in text.splitlines():
        if line.startswith('## '):
            inside = line.startswith(SECTION)
            seen = seen or inside
        elif inside:
            lines.append(line)
    if not seen:
        raise KeywordError('PLAN_SECTION_MISSING')
    return lines


def parse(lines):
    """{'uk': [...], 'ru': [...], 'brand': [...]} from prefixed lines."""
    found, current = {'uk': [], 'ru': [], 'brand': []}, None
    for raw in lines:
        line = raw.split('#', 1)[0].strip()
        brands, match = BRANDS.search(line), LINE.match(line)
        if brands:
            found['brand'] += [' '.join(b.split()) for b in brands.group(1).split(',') if b.strip()]
            current = None
        elif match:
            current = match.group(1)
            found[current] += split(match.group(2))
        elif line and current:
            found[current] += split(line)
        else:
            current = None
    return found


def build(plan_text, extra_text=None):
    """The request's keyword object: per language the core queries, then the brands; brands listed apart."""
    found = parse(section(plan_text))
    if extra_text:
        for name, items in parse(extra_text.splitlines()).items():
            found[name] += items
    brands = unique(found['brand'])
    return check({lang: unique(found[lang] + brands) for lang in LANGS} | {'brands': brands})


def unique(items):
    seen, out = set(), []
    for item in items:
        if item.casefold() not in seen:
            seen.add(item.casefold())
            out.append(item)
    return out


def check(value):
    """The same object if every keyword is valid for Google, else KeywordError."""
    if not isinstance(value, dict) or set(value) != set(LANGS) | {'brands'}:
        raise KeywordError('KEYWORDS_OBJECT')
    total = 0
    for name, items in value.items():
        if not isinstance(items, list) or len(unique(items)) != len(items):
            raise KeywordError('KEYWORDS_LIST:' + name)
        for item in items:
            if (not isinstance(item, str) or not item or item != ' '.join(item.split()) or len(item) > MAX_LENGTH
                    or len(item.split()) > MAX_WORDS or not item.isprintable()):
                raise KeywordError('KEYWORD_INVALID:%s:%r' % (name, str(item)[:90]))
        total += len(items) if name in LANGS else 0
    if not set(value['brands']) <= set(value['uk']) & set(value['ru']):
        raise KeywordError('BRANDS_NOT_ASKED')
    if not 0 < total <= RUN_LIMIT:
        raise KeywordError('KEYWORDS_COUNT:%d' % total)
    return value


def chunks(items, size=None):
    size = size or CHUNK
    return [items[i:i + size] for i in range(0, len(items), size)]
