"""stranica.py, master_card.py, catalog_design_guard.py: delivery days by the car's country (JAPAN-TERMS-001).

Every place that counted the Korean 75 days (ferry departure → Kyiv) and 15 days (Georgia → Kyiv) now asks
ua_country_terms for the car's numbers; for a Korean car (and any car without a country) they are 75 and 15, so Korean
pages keep every number and every text. Texts with the number get the right word form («15 календарных дней»,
«21 календарного дня»). Each old text must be in the file exactly once (edits.replace_once), else the edit is refused.
"""
from edits import replace_once

T = '__import__("ua_country_terms")'  # one expression, no new module-level names in the edited files

CARD = (  # stranica.py and master_card.py: «Путь автомобиля» (_ua_stage_eta) and the stage texts (_ua068_eta)
    ('        target = released + _ua_stage_dt.timedelta(days=15) if released else None\n',
     '        target = released + _ua_stage_dt.timedelta(days=%s.georgia_days(m)) if released else None  '
     '# JAPAN-TERMS-001\n' % T),
    ('        target = shipped + _ua_stage_dt.timedelta(days=75) if shipped else None\n',
     '        target = shipped + _ua_stage_dt.timedelta(days=%s.sea_days(m)) if shipped else None  '
     '# JAPAN-TERMS-001\n' % T),
    ('                target = shipped + _ua068_dt.timedelta(days=75)\n',
     '                target = shipped + _ua068_dt.timedelta(days=%s.sea_days(row))  # JAPAN-TERMS-001\n' % T),
    ('            target = deposit + _ua068_dt.timedelta(days=15)\n',
     '            target = deposit + _ua068_dt.timedelta(days=%s.georgia_days(row))  # JAPAN-TERMS-001\n' % T),
    ('            "После внесения предоплаты 500 $ автомобиль прибудет в Киев в течение 15 календарных дней.",\n',
     '            "После внесения предоплаты 500 $ автомобиль прибудет в Киев в течение %%s." %% %s.calendar_days('
     '%s.georgia_days(row), "ru"),\n' % (T, T)),
    ('            "Після внесення передоплати 500 $ автомобіль прибуде до Києва протягом 15 календарних днів.",\n',
     '            "Після внесення передоплати 500 $ автомобіль прибуде до Києва протягом %%s." %% %s.calendar_days('
     '%s.georgia_days(row), "uk"),\n' % (T, T)),
    ('        3: "В Грузии · 15 дней до Киева после предоплаты",\n',
     '        3: "В Грузии · %%s до Киева после предоплаты" %% %s.days(%s.georgia_days(row), "ru"),\n' % (T, T)),
    ('        3: "У Грузії · 15 днів до Києва після передоплати",\n',
     '        3: "У Грузії · %%s до Києва після передоплати" %% %s.days(%s.georgia_days(row), "uk"),\n' % (T, T)),
    ('    for old, new in replacements:\n        block = block.replace(old, new)\n',
     '    for old, new in replacements:\n        block = block.replace(old, new)\n'
     '    block = %s.short_texts(block)  # JAPAN-TERMS-001: the same short form for any number of days\n' % T),
)
ROUTE = (  # stranica.py only: the older arrival block (UA-V173, blok_pribytiya)
    ('        cel = vyehal + V173_SROK_GRUZIA * 86400\n',
     '        cel = vyehal + %s.georgia_days(m) * 86400  # JAPAN-TERMS-001\n' % T),
    ('        cel = data_otpravki + V173_DNEY_MORE * 86400\n',
     '        cel = data_otpravki + %s.sea_days(m) * 86400  # JAPAN-TERMS-001\n' % T),
)
GUARD = (  # catalog_design_guard.py: the catalog card texts (_eta)
    ('            target = shipped + dt.timedelta(days=75)\n',
     '            target = shipped + dt.timedelta(days=%s.sea_days(row))  # JAPAN-TERMS-001\n' % T),
    ('            "15 дней до Киева считаются от фактического перехода в этап 3",\n'
     '            "15 днів до Києва рахуються від фактичного переходу на етап 3",\n',
     '            "%%s до Киева считаются от фактического перехода в этап 3" %% %s.days(%s.georgia_days(row), "ru"),\n'
     '            "%%s до Києва рахуються від фактичного переходу на етап 3" %% %s.days(%s.georgia_days(row), "uk"),\n'
     % (T, T, T, T)),
)
PAIRS = {'stranica.py': CARD + ROUTE, 'master_card.py': CARD, 'catalog_design_guard.py': GUARD}
NAMES = tuple(PAIRS)


def build(name, source):
    text = replace_once(source.decode('utf-8'), PAIRS[name], name)
    compile(text, name, 'exec')
    return text.encode('utf-8')
