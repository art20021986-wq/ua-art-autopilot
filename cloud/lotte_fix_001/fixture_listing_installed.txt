"""The Lotte exhibited-car list page («출품차량», selectMypEntryList.do) -> lots (AUCTION-AUTO-001, owner «да» 29.11).

One responsibility: reading the page. Each car is one <li class="exhibition-car"> (probe AUCTION-PROBE-20261129-R3):
lot number, name «[maker] model …», the English line «ACTYON (G)1.5T S7 5인 2WD AT», «year · km · colour · 평가 grade»,
«시작가 N만원» and the thumbnail. Korean words are turned into the site's keys (maker in Latin letters, colour and fuel
keys); nothing Korean is kept for the page. No network here.
"""
import re

MAKERS = {
    '현대': 'Hyundai', '기아': 'Kia', '제네시스': 'Genesis', 'KG모빌리티(쌍용)': 'KG Mobility (SsangYong)',
    'KG모빌리티': 'KG Mobility', '쌍용': 'SsangYong', '르노코리아(삼성)': 'Renault Korea', '르노코리아': 'Renault Korea',
    '르노삼성': 'Renault Samsung', '쉐보레(GM대우)': 'Chevrolet', '쉐보레': 'Chevrolet', 'GM대우': 'GM Daewoo',
    '대우': 'Daewoo', '벤츠': 'Mercedes-Benz', '메르세데스-벤츠': 'Mercedes-Benz', 'BMW': 'BMW', '아우디': 'Audi',
    '폭스바겐': 'Volkswagen', '볼보': 'Volvo', '미니': 'MINI', '포드': 'Ford', '토요타': 'Toyota', '도요타': 'Toyota',
    '렉서스': 'Lexus', '혼다': 'Honda', '닛산': 'Nissan', '인피니티': 'Infiniti', '테슬라': 'Tesla', '포르쉐': 'Porsche',
    '랜드로버': 'Land Rover', '재규어': 'Jaguar', '지프': 'Jeep', '크라이슬러': 'Chrysler', '푸조': 'Peugeot',
    '시트로엥': 'Citroen', '링컨': 'Lincoln', '캐딜락': 'Cadillac', '마세라티': 'Maserati', '폴스타': 'Polestar',
    'BYD': 'BYD', '마쯔다': 'Mazda', '스바루': 'Subaru', '미쓰비시': 'Mitsubishi',
}
COLORS = {
    '흰색': 'white', '화이트': 'white', '진주색': 'white', '진주': 'white', '펄': 'white', '검정색': 'black',
    '검정': 'black', '검은색': 'black', '블랙': 'black', '쥐색': 'gray', '회색': 'gray', '그레이': 'gray', '은색': 'silver',
    '실버': 'silver', '은회색': 'silver', '청색': 'blue', '파랑': 'blue', '파란색': 'blue', '남색': 'blue', '블루': 'blue',
    '빨강': 'red', '빨간색': 'red', '적색': 'red', '레드': 'red', '갈색': 'brown', '베이지': 'beige', '녹색': 'green',
    '초록': 'green', '노랑': 'yellow', '노란색': 'yellow', '주황': 'orange', '기타': 'other',
}
FUEL = {'G': 'gasoline', 'D': 'diesel', 'L': 'lpg', 'LPG': 'lpg', 'H': 'hybrid', 'HEV': 'hybrid', 'E': 'electric',
        'EV': 'electric', 'FCEV': 'hydrogen'}
GEARS = ('AT', 'MT', 'CVT', 'DCT', 'AMT')
DIVISIONS = {'SA': '1', 'KS': '2'}  # Lotte's car groups -> the id's second digit (any other: 9)
CAR = re.compile(r'(?is)<li class="exhibition-car">(.*?)</li>')
TOTAL = re.compile(r'(?s)exhibition-count">\s*총\s*<strong>([\d,]+)</strong>')


def text(html):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', html or '')).strip()


def field(block, name):
    match = re.search(r'(?is)<(span|a|p)\b[^>]*class="exhibition-car__%s"[^>]*>(.*?)</\1>' % name, block)
    return text(match.group(2)) if match else ''


def total(html):
    match = TOTAL.search(html)
    return int(match.group(1).replace(',', '')) if match else 0


def lot_id(division, number):
    """A numeric id for the page (#lot-<digits>) that no Korea lot uses: 16 digits starting with 7."""
    digits = re.sub(r'\D', '', number)
    return '7' + DIVISIONS.get(division, '9') + digits[-14:].rjust(14, '0')


def maker(name):
    match = re.match(r'\s*\[([^\]]+)\]', name)
    return MAKERS.get(match.group(1).strip(), '') if match else ''


def english(sub):
    """«ACTYON (G)1.5T S7 5인 2WD AT» -> (model, fuel key, engine cc, trim, gearbox)."""
    tokens = sub.split()
    model, rest = [], []
    for token in tokens:
        (rest if rest or token.startswith('(') or re.match(r'\d', token) else model).append(token)
    fuel_mark = re.match(r'\(([A-Z]+)\)', rest[0]) if rest else None
    fuel = FUEL.get(fuel_mark.group(1)) if fuel_mark else None
    if fuel_mark:
        rest[0] = rest[0][fuel_mark.end():]
    litres = re.match(r'(\d\.\d)', rest[0]) if rest else None
    gear = rest[-1] if rest and rest[-1] in GEARS else ''
    trim = [t for t in rest if t and t != gear and not re.fullmatch(r'\d+인', t)]
    words = ' '.join(w if any(c.isdigit() for c in w) else w.capitalize() for w in model)
    return words, fuel, int(float(litres.group(1)) * 1000) if litres else 0, ' '.join(trim), gear


def meta(value):
    """«2025 · 33,608km · 기타 · 평가 A/C» -> (year, km, colour key, grade)."""
    parts = [p.strip() for p in value.split('·')]
    year = int(parts[0]) if parts and parts[0].isdigit() else 0
    km = next((int(re.sub(r'\D', '', p)) for p in parts if p.lower().endswith('km') and re.search(r'\d', p)), 0)
    color = next((COLORS[p] for p in parts if p in COLORS), '')
    grade = next((p.replace('평가', '').strip() for p in parts if p.startswith('평가')), '')
    return year, km, color, grade


def price(value):
    """«시작가 2,020만원» -> 20 200 000 (KRW); no price -> 0."""
    match = re.search(r'([\d,]+)\s*만원', value)
    return int(match.group(1).replace(',', '')) * 10000 if match else 0


def parse(html, auction_start):
    """Every car of one list page -> lot dicts (the Korea lot keys the page reads, before money and photos)."""
    found = []
    for block in CAR.findall(html):
        view = re.search(r'fnPopupCarView\("([A-Z]+)","([A-Z]*\d+)","(\d+)"\)', block)
        if not view:
            continue
        name = field(block, 'name')
        model, fuel, cc, trim, gear = english(field(block, 'sub'))
        year, km, color, grade = meta(field(block, 'meta'))
        brand = maker(name)
        photo = re.search(r'<img src="(https://imgmk\.lotteautoauction\.net/[^"]+\.(?:jpe?g|png))"', block, re.I)
        found.append({
            'id': lot_id(view.group(1), view.group(2)), 'title': ' '.join(x for x in (brand, model) if x),
            'maker': brand, 'trim': trim, 'year': year, 'mileage_km': km, 'score': grade, 'engine_cc': cc,
            'fuel': fuel, 'transmission': gear, 'drive': '', 'color': color, 'house': '',
            'lot_no': field(block, 'plate').lstrip('0') or '', 'auction_start': auction_start,
            'start_krw': price(field(block, 'price')), 'vin': '', 'photo_url': photo.group(1) if photo else '',
        })
    return found
