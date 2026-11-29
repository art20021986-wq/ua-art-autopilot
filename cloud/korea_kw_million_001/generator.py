#!/usr/bin/env python3
"""KOREA-KW-MILLION (owner 29.11: «Делай мне миллион ключевых слов от чего угодно, что связано с Кореей, чтобы
приходили на наш сайт»). Pure and deterministic: no network, no randomness, the same output on every run.

Every Korean-market make and model (Hyundai, Kia, Genesis, SsangYong/KGM, Renault Korea/Samsung, Chevrolet Korea /
GM Daewoo) in Latin and Cyrillic spellings × years 2005–2025 (only the years the model was made) × buyer modifiers ×
oblast centres and big cities × «скільки коштує / як купити» forms, Ukrainian and Russian. Every keyword says «Korea»
(з кореї / из кореи / корейський / аукціон кореї …), has at most 10 words and 80 characters, contains no negative of
the campaign (ads_bulk_001: plan.NEGATIVE + keywords.NEGATIVE_MORE) and no competitor name
(cloud/competitors_20261124/report.md). Ad groups: language × make × model (at most GROUP_LIMIT each, split into
parts), plus city and modifier groups for the general «авто з кореї …» searches.

    python3 generator.py stats            # writes stats.json
    python3 generator.py csv [--all]      # writes seo_list_sample.csv (top SAMPLE by score) or seo_list_full.csv
"""
import csv
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
BULK = HERE.parent / 'ads_bulk_001'
GROUP_LIMIT = 20000      # Google: targeting items (keywords) per ad group
WORDS, CHARS = 10, 80    # Google keyword limits
YEARS = range(2005, 2026)
SAMPLE = 60000           # the recommended part (top by score); also the size of the CSV kept in the repo

# Make: (Latin spellings, Cyrillic spellings). The first spelling is the main one.
MAKES = {
    'Hyundai': (['hyundai'], ['хюндай', 'хендай', 'хундай', 'хьюндай', 'хюндаи']),
    'Kia': (['kia'], ['кіа', 'киа']),
    'Genesis': (['genesis', 'hyundai genesis'], ['генезис', 'дженезис']),
    'Chevrolet': (['chevrolet'], ['шевроле', 'шевролет']),
    'Renault Samsung': (['renault samsung', 'renault korea', 'samsung'], ['рено самсунг', 'самсунг', 'рено корея']),
    'SsangYong': (['ssangyong', 'ssang yong', 'kgm', 'kg mobility'], ['ссангйонг', 'санг йонг', 'санйонг', 'саньенг',
                                                                     'ссанг енг', 'санг енг']),
}
# GM Daewoo: the make's name in Korea until 2011 — only for the models sold under it (and the bare make).
DAEWOO = (['daewoo', 'gm daewoo'], ['деу', 'дэу', 'део'])
DAEWOO_MODELS = {'Matiz', 'Lacetti', 'Gentra', 'Captiva', 'Damas'}
# Make → model: (Latin spellings, Cyrillic spellings, first year, last year, fuel kind).
# Production years on the Korean market are APPROXIMATE (well-known ranges, generations merged), clipped to 2005–2025;
# they only remove impossible «model + year» pairs. Fuel kind: 'ice' (petrol/diesel/LPG/hybrid), 'ev' (electric only),
# 'both' (ICE and electric versions), 'h2' (hydrogen: no fuel modifier).
MODELS = {
    'Hyundai': {
        'Sonata': (['sonata'], ['соната'], 2005, 2025, 'ice'),
        'Avante': (['avante'], ['аванте', 'авант'], 2005, 2025, 'ice'),
        'Elantra': (['elantra'], ['елантра', 'элантра'], 2005, 2025, 'ice'),
        'Grandeur': (['grandeur'], ['грандеур', 'грандер'], 2005, 2025, 'ice'),
        'Azera': (['azera'], ['азера'], 2005, 2017, 'ice'),
        'Tucson': (['tucson'], ['туксон', 'туссан', 'тусон'], 2005, 2025, 'ice'),
        'ix35': (['ix35'], [], 2009, 2015, 'ice'),
        'Santa Fe': (['santa fe', 'santafe'], ['санта фе', 'сантафе'], 2005, 2025, 'ice'),
        'Palisade': (['palisade'], ['палісад', 'палисад', 'палисейд'], 2018, 2025, 'ice'),
        'Veracruz': (['veracruz'], ['веракруз'], 2006, 2015, 'ice'),
        'Kona': (['kona'], ['кона'], 2017, 2025, 'both'),
        'Venue': (['venue'], ['веню'], 2019, 2025, 'ice'),
        'Casper': (['casper'], ['каспер'], 2021, 2025, 'both'),
        'Staria': (['staria'], ['старія', 'стария'], 2021, 2025, 'ice'),
        'Starex': (['starex', 'grand starex', 'h-1', 'h1'], ['старекс', 'гранд старекс'], 2005, 2021, 'ice'),
        'Ioniq': (['ioniq'], ['іонік', 'ионик'], 2016, 2022, 'both'),
        'Ioniq 5': (['ioniq 5'], ['іонік 5', 'ионик 5'], 2021, 2025, 'ev'),
        'Ioniq 6': (['ioniq 6'], ['іонік 6', 'ионик 6'], 2022, 2025, 'ev'),
        'Ioniq 9': (['ioniq 9'], ['іонік 9', 'ионик 9'], 2025, 2025, 'ev'),
        'Veloster': (['veloster'], ['велостер'], 2011, 2022, 'ice'),
        'i30': (['i30'], [], 2007, 2025, 'ice'),
        'i40': (['i40'], [], 2011, 2019, 'ice'),
        'Accent': (['accent', 'verna'], ['акцент'], 2005, 2019, 'ice'),
        'Getz': (['getz', 'click'], ['гетц'], 2005, 2011, 'ice'),
        'Porter': (['porter'], ['портер'], 2005, 2025, 'both'),
        'Nexo': (['nexo'], ['нексо'], 2018, 2025, 'h2'),
        'Maxcruz': (['maxcruz', 'santa fe xl'], [], 2013, 2019, 'ice'),
        'Genesis Coupe': (['genesis coupe'], ['генезис купе'], 2008, 2016, 'ice'),
        'Equus': (['equus'], ['екус', 'экус'], 2005, 2016, 'ice'),
    },
    'Kia': {
        'K3': (['k3'], ['к3'], 2012, 2025, 'ice'),
        'Forte': (['forte'], ['форте'], 2008, 2018, 'ice'),
        'Cerato': (['cerato'], ['черато', 'серато'], 2005, 2018, 'ice'),
        'K5': (['k5'], ['к5'], 2010, 2025, 'ice'),
        'Optima': (['optima'], ['оптіма', 'оптима'], 2005, 2020, 'ice'),
        'Magentis': (['magentis', 'lotze'], ['маджентис'], 2005, 2010, 'ice'),
        'K7': (['k7'], ['к7'], 2009, 2021, 'ice'),
        'Cadenza': (['cadenza'], ['каденза'], 2009, 2021, 'ice'),
        'K8': (['k8'], ['к8'], 2021, 2025, 'ice'),
        'K9': (['k9', 'quoris'], ['к9'], 2012, 2025, 'ice'),
        'Morning': (['morning', 'picanto'], ['морнінг', 'морнинг', 'піканто', 'пиканто'], 2005, 2025, 'ice'),
        'Ray': (['ray'], ['рей'], 2011, 2025, 'both'),
        'Sportage': (['sportage'], ['спортейдж', 'спортаж'], 2005, 2025, 'ice'),
        'Sorento': (['sorento'], ['соренто'], 2005, 2025, 'ice'),
        'Carnival': (['carnival', 'sedona'], ['карнівал', 'карнивал', 'седона'], 2005, 2025, 'ice'),
        'Seltos': (['seltos'], ['селтос'], 2019, 2025, 'ice'),
        'Niro': (['niro'], ['ніро', 'ниро'], 2016, 2025, 'both'),
        'Mohave': (['mohave'], ['мохаве', 'мохав'], 2008, 2025, 'ice'),
        'Stinger': (['stinger'], ['стінгер', 'стингер'], 2017, 2023, 'ice'),
        'Soul': (['soul'], ['соул'], 2008, 2025, 'both'),
        'Stonic': (['stonic'], ['стонік', 'стоник'], 2017, 2020, 'ice'),
        'Rio': (['rio', 'pride'], ['ріо', 'рио'], 2005, 2017, 'ice'),
        'Carens': (['carens'], ['каренс'], 2006, 2018, 'ice'),
        'Bongo': (['bongo'], ['бонго'], 2005, 2025, 'both'),
        'EV3': (['ev3'], [], 2024, 2025, 'ev'),
        'EV6': (['ev6'], [], 2021, 2025, 'ev'),
        'EV9': (['ev9'], [], 2023, 2025, 'ev'),
    },
    'Genesis': {
        'G70': (['g70'], [], 2017, 2025, 'ice'),
        'G80': (['g80'], [], 2016, 2025, 'both'),
        'G90': (['g90', 'eq900'], [], 2015, 2025, 'ice'),
        'GV60': (['gv60'], [], 2021, 2025, 'ev'),
        'GV70': (['gv70'], [], 2020, 2025, 'both'),
        'GV80': (['gv80'], [], 2020, 2025, 'ice'),
    },
    'Chevrolet': {
        'Spark': (['spark'], ['спарк'], 2011, 2022, 'ice'),
        'Matiz': (['matiz'], ['матіз', 'матиз'], 2005, 2011, 'ice'),
        'Cruze': (['cruze'], ['круз'], 2011, 2016, 'ice'),
        'Lacetti': (['lacetti'], ['лачетті', 'лачетти'], 2005, 2011, 'ice'),
        'Gentra': (['gentra'], ['джентра'], 2005, 2015, 'ice'),
        'Aveo': (['aveo'], ['авео'], 2011, 2019, 'ice'),
        'Malibu': (['malibu'], ['малібу', 'малибу'], 2011, 2025, 'ice'),
        'Trax': (['trax'], ['тракс'], 2013, 2025, 'ice'),
        'Trailblazer': (['trailblazer'], ['трейлблейзер'], 2020, 2025, 'ice'),
        'Equinox': (['equinox'], ['еквінокс', 'эквинокс'], 2018, 2025, 'ice'),
        'Orlando': (['orlando'], ['орландо'], 2011, 2018, 'ice'),
        'Captiva': (['captiva', 'winstorm'], ['каптіва', 'каптива'], 2006, 2018, 'ice'),
        'Volt': (['volt'], ['вольт'], 2015, 2019, 'both'),
        'Bolt': (['bolt', 'bolt ev', 'bolt euv'], ['болт'], 2017, 2023, 'ev'),
        'Impala': (['impala'], ['імпала', 'импала'], 2015, 2019, 'ice'),
        'Traverse': (['traverse'], ['траверс'], 2019, 2025, 'ice'),
        'Colorado': (['colorado'], ['колорадо'], 2019, 2025, 'ice'),
        'Damas': (['damas', 'labo'], ['дамас', 'лабо'], 2005, 2013, 'ice'),
    },
    'Renault Samsung': {
        'SM3': (['sm3'], [], 2005, 2020, 'both'),
        'SM5': (['sm5'], [], 2005, 2019, 'ice'),
        'SM6': (['sm6'], [], 2016, 2025, 'ice'),
        'SM7': (['sm7'], [], 2005, 2019, 'ice'),
        'QM3': (['qm3'], [], 2013, 2019, 'ice'),
        'QM5': (['qm5'], [], 2007, 2016, 'ice'),
        'QM6': (['qm6'], [], 2016, 2025, 'ice'),
        'XM3': (['xm3', 'arkana'], ['аркана'], 2020, 2025, 'ice'),
        'Grand Koleos': (['grand koleos', 'koleos'], ['гранд колеос', 'колеос'], 2024, 2025, 'ice'),
    },
    'SsangYong': {
        'Tivoli': (['tivoli'], ['тіволі', 'тиволи'], 2015, 2025, 'ice'),
        'Korando': (['korando'], ['корандо'], 2005, 2025, 'both'),
        'Korando Sports': (['korando sports'], ['корандо спортс'], 2012, 2018, 'ice'),
        'Korando Turismo': (['korando turismo'], ['корандо турізмо', 'корандо туризмо'], 2013, 2019, 'ice'),
        'Rexton': (['rexton'], ['рекстон'], 2005, 2025, 'ice'),
        'Musso': (['musso'], ['муссо'], 2018, 2025, 'ice'),
        'Torres': (['torres'], ['торрес'], 2022, 2025, 'both'),
        'Actyon': (['actyon'], ['актіон', 'актион'], 2006, 2025, 'ice'),
        'Kyron': (['kyron'], ['кайрон'], 2005, 2011, 'ice'),
        'Rodius': (['rodius'], ['родіус', 'родиус'], 2005, 2018, 'ice'),
        'Chairman': (['chairman'], [], 2005, 2017, 'ice'),
    },
}
# Generation codes buyers type («sonata dn8», «k5 dl3», «sorento mq4»): (code, first year, last year), APPROXIMATE.
GENERATIONS = {
    'Sonata': [('nf', 2005, 2009), ('yf', 2009, 2014), ('lf', 2014, 2019), ('dn8', 2019, 2025)],
    'Avante': [('hd', 2006, 2010), ('md', 2010, 2015), ('ad', 2015, 2020), ('cn7', 2020, 2025)],
    'Elantra': [('hd', 2006, 2010), ('md', 2010, 2015), ('ad', 2015, 2020), ('cn7', 2020, 2025)],
    'Grandeur': [('tg', 2005, 2011), ('hg', 2011, 2016), ('ig', 2016, 2022), ('gn7', 2022, 2025)],
    'Tucson': [('tl', 2015, 2020), ('nx4', 2020, 2025)],
    'Santa Fe': [('cm', 2006, 2012), ('dm', 2012, 2018), ('tm', 2018, 2023), ('mx5', 2023, 2025)],
    'Palisade': [('lx2', 2018, 2025)], 'Kona': [('os', 2017, 2023), ('sx2', 2023, 2025)],
    'Starex': [('tq', 2007, 2021)], 'Staria': [('us4', 2021, 2025)], 'Porter': [('2', 2005, 2025)],
    'K3': [('yd', 2012, 2018), ('bd', 2018, 2025)], 'K5': [('tf', 2010, 2015), ('jf', 2015, 2019), ('dl3', 2019, 2025)],
    'K7': [('vg', 2009, 2016), ('yg', 2016, 2021)], 'K8': [('gl3', 2021, 2025)],
    'Sportage': [('sl', 2010, 2015), ('ql', 2015, 2021), ('nq5', 2021, 2025)],
    'Sorento': [('xm', 2009, 2014), ('um', 2014, 2020), ('mq4', 2020, 2025)],
    'Carnival': [('yp', 2014, 2020), ('ka4', 2020, 2025)], 'Morning': [('ta', 2011, 2017), ('ja', 2017, 2025)],
    'Niro': [('de', 2016, 2022), ('sg2', 2022, 2025)], 'Mohave': [('hm', 2008, 2025)],
    'G80': [('dh', 2016, 2020), ('rg3', 2020, 2025)], 'GV80': [('jx1', 2020, 2025)], 'GV70': [('jk1', 2020, 2025)],
}
GAPS = {('SsangYong', 'Actyon'): range(2019, 2024)}  # the old Actyon ended 2018, the new one came in 2024 (approx.)
# Models that buyers search often (main lots on the Korean auctions and the site's own pages): a higher score.
TOP = {'Sonata', 'Avante', 'Grandeur', 'Tucson', 'Santa Fe', 'Palisade', 'Kona', 'Casper', 'Staria', 'Starex',
       'Ioniq 5', 'Porter', 'K3', 'K5', 'K7', 'K8', 'Morning', 'Ray', 'Sportage', 'Sorento', 'Carnival', 'Niro',
       'Seltos', 'EV6', 'G80', 'GV70', 'GV80', 'Malibu', 'Trax', 'Spark', 'QM6', 'SM6', 'XM3', 'Tivoli', 'Torres',
       'Rexton', 'Korando'}

# Oblast centres (without the occupied ones) and big cities: (uk, «в …» uk, ru, «в …» ru).
CITIES = [
    ('київ', 'в києві', 'киев', 'в киеве'), ('харків', 'в харкові', 'харьков', 'в харькове'),
    ('одеса', 'в одесі', 'одесса', 'в одессе'), ('дніпро', 'в дніпрі', 'днепр', 'в днепре'),
    ('запоріжжя', 'в запоріжжі', 'запорожье', 'в запорожье'), ('львів', 'у львові', 'львов', 'во львове'),
    ('кривий ріг', 'в кривому розі', 'кривой рог', 'в кривом роге'),
    ('миколаїв', 'в миколаєві', 'николаев', 'в николаеве'), ('вінниця', 'у вінниці', 'винница', 'в виннице'),
    ('херсон', 'в херсоні', 'херсон', 'в херсоне'), ('полтава', 'в полтаві', 'полтава', 'в полтаве'),
    ('чернігів', 'в чернігові', 'чернигов', 'в чернигове'), ('черкаси', 'в черкасах', 'черкассы', 'в черкассах'),
    ('хмельницький', 'у хмельницькому', 'хмельницкий', 'в хмельницком'),
    ('чернівці', 'у чернівцях', 'черновцы', 'в черновцах'), ('житомир', 'у житомирі', 'житомир', 'в житомире'),
    ('суми', 'в сумах', 'сумы', 'в сумах'), ('рівне', 'у рівному', 'ровно', 'в ровно'),
    ('івано-франківськ', 'в івано-франківську', 'ивано-франковск', 'в ивано-франковске'),
    ('тернопіль', 'у тернополі', 'тернополь', 'в тернополе'), ('луцьк', 'у луцьку', 'луцк', 'в луцке'),
    ('кропивницький', 'у кропивницькому', 'кропивницкий', 'в кропивницком'),
    ('ужгород', 'в ужгороді', 'ужгород', 'в ужгороде'), ('біла церква', 'у білій церкві', 'белая церковь',
                                                         'в белой церкви'),
    ('кременчук', 'у кременчуці', 'кременчуг', 'в кременчуге'), ('бровари', 'у броварах', 'бровары', 'в броварах'),
    ('ірпінь', 'в ірпені', 'ирпень', 'в ирпене'), ('мукачево', 'у мукачеві', 'мукачево', 'в мукачево'),
    ('краматорськ', 'у краматорську', 'краматорск', 'в краматорске'), ('ізмаїл', 'в ізмаїлі', 'измаил', 'в измаиле'),
]

# Language texts. K: «from Korea» forms (first is main). The rest: modifiers around a name {n}.
T = {
    'uk': {
        'K': ['з кореї', 'із кореї', 'з південної кореї'],
        'after': ['ціна', 'вартість', 'під ключ', 'під замовлення', 'доставка', 'розмитнення', 'аукціон', 'лот',
                  'б/у', 'бу', 'вживаний', 'в наявності', 'ціна під ключ', 'під ключ ціна', 'з доставкою'],
        'before': ['купити', 'замовити', 'пригон', 'пригнати', 'привезти', 'доставка', 'розмитнення', 'вартість',
                   'ціна', 'купити вживаний', 'купити бу'],
        'fuel': {'дизель': 'ice', 'газ': 'ice', 'lpg': 'ice', 'lpi': 'ice', 'на газу': 'ice', 'гібрид': 'ice',
                 'hybrid': 'ice', 'електро': 'ev', 'електромобіль': 'ev', 'ev': 'ev'},
        'year_after': ['ціна', 'вартість', 'під ключ', 'під замовлення', 'розмитнення', 'бу', 'вживаний', 'дизель',
                       'гібрид', 'газ'],
        'year_before': ['купити', 'пригон', 'замовити', 'привезти', 'пригнати', 'доставка'],
        'auction': ['{n} аукціон кореї', '{n} з аукціону кореї', '{n} корейський аукціон', '{n} лот корея',
                    '{n} аукціон корея ціна', '{n} {y} аукціон кореї', 'лоти {n} корея'],
        'info': ['скільки коштує {n} з кореї', 'скільки коштує {n} з кореї під ключ', 'скільки коштує {n} {y} з кореї',
                 'як купити {n} в кореї', 'як привезти {n} з кореї', 'ціна {n} в кореї', 'скільки коштує {n} в кореї',
                 'розмитнення {n} з кореї скільки', 'вигідно {n} з кореї', 'як пригнати {n} з кореї'],
        'city': ['{n} з кореї {c}', '{n} з кореї {in}', 'купити {n} з кореї {c}', 'купити {n} з кореї {in}',
                 '{n} з кореї під ключ {c}', 'пригон {n} з кореї {c}'],
        'general': ['авто з кореї', 'машини з кореї', 'автомобілі з кореї', 'корейські авто', 'корейські машини',
                    'пригон авто з кореї', 'авто з аукціону кореї', 'автоаукціон корея', 'аукціон авто корея',
                    'корейське авто', 'автомобіль з кореї', 'машина з кореї', 'авто з південної кореї',
                    'вживані авто з кореї', 'бу авто з кореї', 'корейські авто бу', 'корейські авто з аукціону',
                    'авто з кореї під ключ', 'авто з кореї під замовлення', 'купити авто з кореї',
                    'замовити авто з кореї', 'привезти авто з кореї', 'доставка авто з кореї',
                    'розмитнення авто з кореї', 'ціни на авто з кореї', 'авто з кореї ціни', 'кросовер з кореї',
                    'позашляховик з кореї', 'седан з кореї', 'мінівен з кореї', 'бус з кореї',
                    'електромобіль з кореї', 'гібрид з кореї', 'авто з кореї на газу', 'авто з кореї дизель',
                    'авто з кореї lpg', 'авто з кореї lpi', 'авто з кореї гібрид', 'авто з кореї електро'],
        'gen_city': ['{g} {c}', '{g} {in}'],
        'gen_info': ['скільки коштує авто з кореї', 'скільки коштує пригнати авто з кореї',
                     'як купити авто в кореї', 'як привезти авто з кореї', 'як пригнати авто з кореї',
                     'чи вигідно авто з кореї', 'скільки йде авто з кореї', 'розмитнення авто з кореї калькулятор',
                     'вартість доставки авто з кореї', 'авто з кореї відгуки', 'авто з кореї в україну'],
        'gen_year': ['авто з кореї {y}', 'корейські авто {y}', 'авто {y} з кореї'],
        'city_word': 'Місто', 'mod_word': 'Корея', 'info_word': 'Питання',
    },
    'ru': {
        'K': ['из кореи', 'с кореи', 'из южной кореи'],
        'after': ['цена', 'стоимость', 'под ключ', 'под заказ', 'доставка', 'растаможка', 'аукцион', 'лот', 'б/у',
                  'бу', 'в наличии', 'цена под ключ', 'под ключ цена', 'с доставкой'],
        'before': ['купить', 'заказать', 'пригон', 'пригнать', 'привезти', 'доставка', 'растаможка', 'стоимость',
                   'цена', 'купить бу'],
        'fuel': {'дизель': 'ice', 'газ': 'ice', 'lpg': 'ice', 'lpi': 'ice', 'на газу': 'ice', 'гибрид': 'ice',
                 'hybrid': 'ice', 'электро': 'ev', 'электромобиль': 'ev', 'ev': 'ev'},
        'year_after': ['цена', 'стоимость', 'под ключ', 'под заказ', 'растаможка', 'бу', 'дизель', 'гибрид', 'газ'],
        'year_before': ['купить', 'пригон', 'заказать', 'привезти', 'пригнать', 'доставка'],
        'auction': ['{n} аукцион кореи', '{n} с аукциона кореи', '{n} корейский аукцион', '{n} лот корея',
                    '{n} аукцион корея цена', '{n} {y} аукцион кореи', 'лоты {n} корея'],
        'info': ['сколько стоит {n} из кореи', 'сколько стоит {n} из кореи под ключ', 'сколько стоит {n} {y} из кореи',
                 'как купить {n} в корее', 'как привезти {n} из кореи', 'цена {n} в корее', 'сколько стоит {n} в корее',
                 'растаможка {n} из кореи сколько', 'выгодно ли {n} из кореи', 'как пригнать {n} из кореи'],
        'city': ['{n} из кореи {c}', '{n} из кореи {in}', 'купить {n} из кореи {c}', 'купить {n} из кореи {in}',
                 '{n} из кореи под ключ {c}', 'пригон {n} из кореи {c}'],
        'general': ['авто из кореи', 'авто с кореи', 'машины из кореи', 'автомобили из кореи', 'корейские авто',
                    'корейские машины', 'пригон авто из кореи', 'авто с аукциона кореи', 'автоаукцион корея',
                    'аукцион авто корея', 'корейское авто', 'автомобиль из кореи', 'машина из кореи',
                    'авто из южной кореи', 'бу авто из кореи', 'корейские авто бу', 'корейские авто с аукциона',
                    'авто из кореи под ключ', 'авто из кореи под заказ', 'купить авто из кореи',
                    'заказать авто из кореи', 'привезти авто из кореи', 'доставка авто из кореи',
                    'растаможка авто из кореи', 'цены на авто из кореи', 'авто из кореи цены', 'кроссовер из кореи',
                    'внедорожник из кореи', 'седан из кореи', 'минивэн из кореи', 'бус из кореи',
                    'электромобиль из кореи', 'гибрид из кореи', 'авто из кореи на газу', 'авто из кореи дизель',
                    'авто из кореи lpg', 'авто из кореи lpi', 'авто из кореи гибрид', 'авто из кореи электро'],
        'gen_city': ['{g} {c}', '{g} {in}'],
        'gen_info': ['сколько стоит авто из кореи', 'сколько стоит пригнать авто из кореи', 'как купить авто в корее',
                     'как привезти авто из кореи', 'как пригнать авто из кореи', 'выгодно ли авто из кореи',
                     'сколько идет авто из кореи', 'растаможка авто из кореи калькулятор',
                     'стоимость доставки авто из кореи', 'авто из кореи отзывы', 'авто из кореи в украину'],
        'gen_year': ['авто из кореи {y}', 'корейские авто {y}', 'авто {y} из кореи'],
        'city_word': 'Город', 'mod_word': 'Корея', 'info_word': 'Вопросы',
    },
}
# Model words that mean something else alone («morning з кореї», «spark», «рей»): only typed after the make.
AMBIGUOUS = {'click', 'verna', 'pride', 'morning', 'ray', 'soul', 'venue', 'spark', 'volt', 'bolt', 'bolt ev',
             'bolt euv', 'orlando', 'colorado', 'impala', 'traverse', 'equinox', 'chairman', 'labo', 'damas', 'forte',
             'rio', 'accent', 'kona', 'casper', 'torres', 'trax', 'cruze', 'musso', 'stinger', 'optima',
             'genesis coupe', 'ioniq', 'koleos', 'porter', 'bongo', 'actyon', 'nexo', 'azera', 'equus',
             'морнінг', 'морнинг', 'рей', 'соул', 'веню', 'спарк', 'вольт', 'болт', 'орландо', 'колорадо', 'імпала',
             'импала', 'траверс', 'лабо', 'дамас', 'форте', 'ріо', 'рио', 'акцент', 'кона', 'каспер', 'торрес',
             'тракс', 'круз', 'муссо', 'седона', 'стінгер', 'стингер', 'оптіма', 'оптима',
             'портер', 'бонго', 'авант', 'грандер'}
KOREA = ('корея', 'кореї', 'кореи', 'корее', 'корейс')  # every keyword holds one of these
# Ukrainian car-import competitors named in cloud/competitors_20261124/report.md (and the ad TZ of 26.10).
COMPETITORS = ['plc', 'plc group', 'plc.ua', 'boss auto', 'bossauto', 'bossautoukraine', 'bex auto', 'bex-auto',
               'bexauto', 'lube avto', 'lubeavto', 'buyer auto', 'buyerauto', 'auto ria', 'auto.ria', 'autoria',
               'авторіа', 'автория', 'youcar', 'arrma', 'hapai', 'atlanticexpress', 'atlantic express', 'skoreacar',
               'chinazes', 'columbauto', 'olx']


def _bulk():
    """The campaign's negatives and the current plan (cloud/ads_bulk_001), read without changing anything."""
    if str(BULK) not in sys.path:
        sys.path.insert(0, str(BULK))
    import keywords
    import plan
    return keywords, plan


def norm(text):
    return ' '.join(text.lower().replace('ё', 'е').split())


def blocked():
    """Every word sequence a keyword must not contain: the campaign negatives (phrase) and the competitors."""
    keywords, plan = _bulk()
    return [' %s ' % norm(w) for w in plan.NEGATIVE + keywords.NEGATIVE_MORE + COMPETITORS]


def hits(phrase, sequences):
    """True when the phrase holds one of the word sequences (whole words, in order, as phrase-match negatives)."""
    padded = ' %s ' % phrase
    return any(s in padded for s in sequences)


def valid(phrase, sequences):
    return (len(phrase) <= CHARS and len(phrase.split()) <= WORDS and any(k in phrase for k in KOREA)
            and not hits(phrase, sequences))


def names(make, model):
    """[(name, main)]: «make model» in every spelling as people type it, then the bare model. Latin model names with a
    digit (k5, g80, ioniq 5) are also typed after a Cyrillic make («кіа k5»)."""
    latin_make, cyr_make = MAKES[make]
    if make == 'Chevrolet' and model in DAEWOO_MODELS:
        latin_make, cyr_make = latin_make + DAEWOO[0], cyr_make + DAEWOO[1]
    latin, cyr = MODELS[make][model][:2]
    found = []
    for i, m in enumerate(latin):
        pool = latin_make + (cyr_make if re.search(r'\d', m) else [])
        found += [('%s %s' % (b, m), i == 0 and j == 0) for j, b in enumerate(pool)]
    for m in cyr:
        found += [('%s %s' % (b, m), False) for b in cyr_make]
    found += [(m, False) for m in latin + cyr if m not in AMBIGUOUS and (len(m) >= 4 or re.search(r'\d', m))]
    return [(n, main) for n, main in found if not (make == 'Genesis' and n.startswith('hyundai genesis g'))]


def years(make, model):
    first, last = MODELS[make][model][2:4]
    gap = GAPS.get((make, model), ())
    return [y for y in YEARS if first <= y <= last and y not in gap]


def fuels(lang, kind):
    if kind == 'h2':
        return []
    return [f for f, need in T[lang]['fuel'].items() if kind == 'both' or need == kind]


def _model_phrases(lang, make, model):
    """[(phrase, intent, score)] for one model in one language, best first."""
    t = T[lang]
    k_main, *k_more = t['K']
    top = 20 if model in TOP else 0
    out = []
    for name, main in names(make, model):
        s = top + (25 if main else 0)
        for k in t['K']:
            out.append(('%s %s' % (name, k), 'commercial', 70 + s - (0 if k == k_main else 15)))
        for m in t['after']:
            out.append(('%s %s %s' % (name, k_main, m), 'commercial', 60 + s))
            for k in k_more:
                out.append(('%s %s %s' % (name, k, m), 'commercial', 35 + s))
        for m in t['before']:
            out.append(('%s %s %s' % (m, name, k_main), 'transactional', 62 + s))
            for k in k_more:
                out.append(('%s %s %s' % (m, name, k), 'transactional', 36 + s))
            for a in t['after'][:4] if m in t['before'][:5] else ():  # only after a verb («купити … ціна»)
                out.append(('%s %s %s %s' % (m, name, k_main, a), 'transactional', 40 + s))
        for f in fuels(lang, MODELS[make][model][4]):
            out.append(('%s %s %s' % (name, f, k_main), 'commercial', 50 + s))
            out.append(('%s %s %s' % (name, k_main, f), 'commercial', 48 + s))
            out.append(('купити %s %s %s' % (name, f, k_main) if lang == 'uk' else
                        'купить %s %s %s' % (name, f, k_main), 'transactional', 38 + s))
        for p in t['auction']:
            if '{y}' not in p:
                out.append((p.format(n=name), 'auction', 52 + s))
        for p in t['info']:
            if '{y}' not in p:
                out.append((p.format(n=name), 'informational', 45 + s))
        for c, at, rc, rat in CITIES:
            city, inside = (c, at) if lang == 'uk' else (rc, rat)
            for p in t['city']:
                out.append((p.format(n=name, c=city, **{'in': inside}), 'local', 30 + s + (10 if c == 'київ' else 0)))
        for code, first, last in GENERATIONS.get(model, ()):
            gen = '%s %s' % (name, code)
            for k in t['K']:
                out.append(('%s %s' % (gen, k), 'commercial', 50 + s - (0 if k == k_main else 15)))
            for m in t['after']:
                out.append(('%s %s %s' % (gen, k_main, m), 'commercial', 32 + s))
            for m in t['before'][:5]:
                out.append(('%s %s %s' % (m, gen, k_main), 'transactional', 34 + s))
            for y in years(make, model):
                if first <= y <= last:
                    out.append(('%s %s %s' % (gen, y, k_main), 'commercial', 30 + s))
        for y in years(make, model):
            ys = s + (12 if 2015 <= y <= 2023 else 0)
            for k in t['K']:
                out.append(('%s %s %s' % (name, y, k), 'commercial', 55 + ys - (0 if k == k_main else 15)))
            for m in t['year_after']:
                out.append(('%s %s %s %s' % (name, y, k_main, m), 'commercial', 33 + ys))
            for m in t['year_before']:
                out.append(('%s %s %s %s' % (m, name, y, k_main), 'transactional', 34 + ys))
            for p in t['auction'] + t['info']:
                if '{y}' in p:
                    out.append((p.format(n=name, y=y), 'auction' if p in t['auction'] else 'informational', 28 + ys))
    return out


def _general(lang):
    """[(phrase, group kind, group key, intent, score)] — model-free Korea searches (general, city, info, year)."""
    t = T[lang]
    out = []
    for g in t['general']:
        out.append((g, 'modifier', None, 'commercial', 95))
        for c, at, rc, rat in CITIES:
            city, inside = (c, at) if lang == 'uk' else (rc, rat)
            for p in t['gen_city']:
                out.append((p.format(g=g, c=city, **{'in': inside}), 'city', city, 'local',
                            60 + (20 if c == 'київ' else 0)))
    for g in t['gen_info']:
        out.append((g, 'modifier', None, 'informational', 70))
    for y in YEARS:
        for p in t['gen_year']:
            out.append((p.format(y=y), 'modifier', None, 'commercial', 50))
    for make, (latin, cyr) in MAKES.items():  # the bare make: «kia з кореї», «купити хюндай з кореї», years
        extra = DAEWOO[0] + DAEWOO[1] if make == 'Chevrolet' else []
        for i, b in enumerate(latin + cyr + extra):
            if b in ('samsung', 'самсунг'):  # alone it is the phone maker: only with a model («samsung qm6»)
                continue
            s = 25 if i == 0 else 0
            for k in t['K']:
                out.append(('%s %s' % (b, k), 'brand', make, 'commercial', 75 + s))
            for m in t['after']:
                out.append(('%s %s %s' % (b, t['K'][0], m), 'brand', make, 'commercial', 60 + s))
            for m in t['before']:
                out.append(('%s %s %s' % (m, b, t['K'][0]), 'brand', make, 'transactional', 60 + s))
            for y in YEARS:
                out.append(('%s %s %s' % (b, y, t['K'][0]), 'brand', make, 'commercial', 40 + s))
            for c, at, rc, rat in CITIES:
                city = c if lang == 'uk' else rc
                out.append(('%s %s %s' % (b, t['K'][0], city), 'brand', make, 'local', 35 + s))
    return out


def _prefix(lang):
    return 'UA — ' if lang == 'uk' else 'RU — '


def generate():
    """[{keyword, lang, make, model, intent, score, group, group_type}] — unique after norm, in a fixed order."""
    sequences = blocked()
    seen = set()
    rows = []

    def add(phrase, lang, make, model, intent, score, group, kind):
        phrase = norm(phrase)
        if phrase in seen or not valid(phrase, sequences):
            return
        seen.add(phrase)
        rows.append({'keyword': phrase, 'lang': lang, 'make': make, 'model': model, 'intent': intent,
                     'score': score, 'group': group, 'group_type': kind})

    for lang in ('uk', 'ru'):
        t = T[lang]
        for phrase, kind, key, intent, score in _general(lang):
            if kind == 'city':
                group = '%s%s — %s' % (_prefix(lang), t['city_word'], key.title())
            elif kind == 'brand':
                group = _prefix(lang) + key
            else:
                group = '%s%s — %s' % (_prefix(lang), t['mod_word'], 'загальні' if lang == 'uk' else 'общие')
            add(phrase, lang, key if kind == 'brand' else '', '', intent, score, group, kind)
        for make in MODELS:
            for model in MODELS[make]:
                group = '%s%s %s' % (_prefix(lang), make, model)
                for phrase, intent, score in _model_phrases(lang, make, model):
                    add(phrase, lang, make, model, intent, score, group, 'model')
    return _split(rows)


def _split(rows):
    """Groups over GROUP_LIMIT get parts «— 2», «— 3»… (best-scored keywords stay in the first part)."""
    by_group = {}
    for row in rows:
        by_group.setdefault(row['group'], []).append(row)
    for group, items in by_group.items():
        if len(items) > GROUP_LIMIT:
            items.sort(key=lambda r: -r['score'])  # stable: equal scores keep the generation order
            for i, row in enumerate(items):
                if i >= GROUP_LIMIT:
                    row['group'] = '%s — %d' % (group, i // GROUP_LIMIT + 1)
    return rows


def plan_groups(rows=None, top=None):
    """{group: [keyword]} like keywords.plan() — the shape the nightly loader takes; top: only the best N by score."""
    rows = generate() if rows is None else rows
    if top is not None:
        rows = ranked(rows)[:top]
    groups = {}
    for row in rows:
        groups.setdefault(row['group'], []).append(row['keyword'])
    return groups


def ranked(rows):
    return sorted(rows, key=lambda r: -r['score'])


def existing():
    keywords, _ = _bulk()
    return {norm(k) for ks in keywords.plan().values() for k in ks}


def stats(rows):
    have = existing()
    count = lambda key: dict(sorted(_tally(rows, key).items()))  # noqa: E731
    groups = plan_groups(rows)
    kinds = {r['group']: r['group_type'] for r in rows}
    top = ranked(rows)[:SAMPLE]
    new = [r for r in rows if r['keyword'] not in have]
    return {
        'total_unique': len(rows),
        'per_lang': count('lang'),
        'per_make': {k or '(без марки)': v for k, v in count('make').items()},
        'per_group_type': count('group_type'),
        'per_intent': count('intent'),
        'groups': {'total': len(groups), 'largest': max(map(len, groups.values())),
                   'per_type': dict(sorted(_tally([{'t': kinds[g]} for g in groups], 't').items()))},
        'models': sum(len(m) for m in MODELS.values()),
        'existing_plan': len(have),
        'overlap_with_existing_plan': len(rows) - len(new),
        'new_to_load': len(new),
        'recommended_top': {'size': SAMPLE, 'new_to_load': sum(1 for r in top if r['keyword'] not in have),
                            'per_intent': dict(sorted(_tally(top, 'intent').items())),
                            'per_make': {k or '(без марки)': v for k, v in sorted(_tally(top, 'make').items())},
                            'min_score': top[-1]['score'] if top else None},
        'nights_at_12000': {'all_new': -(-len(new) // 12000),
                            'recommended_new': -(-sum(1 for r in top if r['keyword'] not in have) // 12000)},
    }


def _tally(rows, key):
    found = {}
    for r in rows:
        found[r[key]] = found.get(r[key], 0) + 1
    return found


FIELDS = ['keyword', 'lang', 'make', 'model', 'intent', 'score', 'frequency']


def write_csv(rows, path):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        out = csv.DictWriter(f, FIELDS, extrasaction='ignore', lineterminator='\n')
        out.writeheader()
        for row in rows:
            out.writerow({**row, 'frequency': ''})


def main(argv):
    rows = generate()
    if argv[:1] == ['stats']:
        (HERE / 'stats.json').write_text(json.dumps(stats(rows), ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    elif argv[:1] == ['csv']:
        full = '--all' in argv
        write_csv(rows if full else ranked(rows)[:SAMPLE], HERE / ('seo_list_full.csv' if full else 'seo_list_sample.csv'))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
