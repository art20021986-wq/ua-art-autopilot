"""Draft of a Japanese car card from the auction sheet (JAPAN-SHEET-001, owner 2026-11-29: «автоматически пропишет мне
здесь, и я скажу, что оттуда удалить»).

One job: the checked answer of ua_sheet_ai -> the draft the owner sees line by line: CRM fields (the card's own fields,
in the CRM vocabulary) and extra lines (everything else on the sheet), each removable. No Telegram and no database here.
"""
# CRM vocabulary codes (ai_filter, the same as ua_vin_decode writes).
FUEL = {'бензин': 'gasoline', 'дизель': 'diesel', 'гибрид': 'hybrid', 'электро': 'electric', 'газ': 'lpg'}
GEARBOX = {'автомат': 'automatic', 'механика': 'manual', 'вариатор': 'cvt', 'робот': 'dct'}
DRIVE = {'полный': 'awd', 'передний': 'fwd', 'задний': 'rwd'}
WORDS = {code: word for table in (FUEL, GEARBOX, DRIVE) for word, code in table.items()}
# Card lines in the order the owner sees them: key, label.
FIELDS = (('brand', 'Марка'), ('model', 'Модель'), ('vin', 'Номер кузова / VIN'), ('year', 'Год'),
          ('mileage_km', 'Пробег, км'), ('fuel', 'Топливо'), ('engine_cc', 'Объём, см³'), ('gearbox', 'КПП'),
          ('drive', 'Привод'), ('color', 'Цвет'))
EXTRAS = (('grade', 'Комплектация'), ('model_code', 'Код модели'), ('body', 'Кузов'), ('doors', 'Дверей'),
          ('seats', 'Мест'), ('month', 'Месяц выпуска'), ('score', 'Оценка аукциона'), ('lot_ref', 'Номер лота'),
          ('auction', 'Аукцион'), ('size_cm', 'Размеры, см'), ('volume_m3', 'Объём для перевозки, м³'),
          ('notes', 'Отметки листа'))
LABELS = dict(FIELDS + EXTRAS)
REQUIRED = ('brand', 'model', 'vin', 'year', 'mileage_km', 'color')  # proposed to the owner; country is chosen before


def build(sheet):
    """ua_sheet_ai fields -> {'card': {...}, 'extra': {...}} without empty values."""
    card = {'brand': sheet.get('brand'), 'model': sheet.get('model'),
            'vin': sheet.get('vin') or sheet.get('chassis_no'), 'year': sheet.get('year'),
            'mileage_km': sheet.get('mileage_km'), 'fuel': FUEL.get(sheet.get('fuel')),
            'engine_cc': sheet.get('engine_cc'), 'gearbox': GEARBOX.get(sheet.get('gearbox')),
            'drive': DRIVE.get(sheet.get('drive')), 'color': sheet.get('color') or sheet.get('color_photo')}
    extra = {key: sheet.get(key) for key, _ in EXTRAS}
    if sheet.get('vin') and sheet.get('chassis_no'):
        extra['model_code'] = sheet['chassis_no']  # both on the sheet: VIN in the card, chassis number kept as a line
    if sheet.get('color_photo') and sheet.get('color') and sheet['color_photo'] != sheet['color']:
        extra['notes'] = '; '.join(p for p in (extra.get('notes'), 'цвет по фото: %s' % sheet['color_photo']) if p)
    clean = lambda values: {k: v for k, v in values.items() if v not in (None, '', 0)}  # noqa: E731
    return {'card': clean(card), 'extra': clean(extra)}


def show(key, value):
    if key == 'mileage_km':
        return '{:,}'.format(value).replace(',', ' ')
    return WORDS.get(value, str(value))


def lines(draft):
    """[(key, 'Label: value')] for the draft message, card fields first; missing required fields marked."""
    out = [(key, '%s: %s' % (label, show(key, draft['card'][key]))) for key, label in FIELDS if key in draft['card']]
    out += [(key, '%s: %s' % (label, show(key, draft['extra'][key]))) for key, label in EXTRAS if key in draft['extra']]
    return out


def missing(draft):
    return [key for key in REQUIRED if key not in draft['card']]


def remove(draft, key):
    draft['card'].pop(key, None)
    draft['extra'].pop(key, None)
    return draft


NUMBER_KEYS = {'year': (1950, 2100), 'mileage_km': (0, 2000000), 'engine_cc': (50, 10000)}
CHOICES = {'fuel': FUEL, 'gearbox': GEARBOX, 'drive': DRIVE}


def set_value(draft, key, text):
    """A value the owner typed for one line; False when it does not fit the field."""
    text = ' '.join(str(text or '').split())[:300]
    if not text or key not in LABELS:
        return False
    if key in NUMBER_KEYS:
        digits = ''.join(ch for ch in text if ch.isdigit())
        low, high = NUMBER_KEYS[key]
        if not digits or not low <= int(digits) <= high:
            return False
        value = int(digits)
    elif key in CHOICES:
        value = CHOICES[key].get(text.lower())
        if not value:
            return False
    elif key == 'vin':
        value = text.upper().replace(' ', '')
    else:
        value = text
    draft['card' if key in dict(FIELDS) else 'extra'][key] = value
    return True


def description(draft):
    """Extra lines that go into the card's description (condition_text), one per line."""
    return '\n'.join('%s: %s' % (LABELS[key], show(key, draft['extra'][key])) for key, _ in EXTRAS
                     if key in draft['extra'])
