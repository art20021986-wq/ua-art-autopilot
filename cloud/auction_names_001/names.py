"""AUCTION-NAMES-001 (owner 2026-11-29): makes in their usual spelling and the gearbox in plain words on the auction pages.

One small module for Korea and Japan (the USA collector has the same rule: its own words first, else title case).
make('BMW') -> 'BMW', make('MERCEDES BENZ') -> 'Mercedes-Benz', make('KG MOBILITY (SSANGYONG)') -> 'KG Mobility (SsangYong)';
gear('FAT') -> ('автомат', 'автомат', 'ავტომატიკა'); an unknown code -> None (the code is shown as it is).
"""
import re

MAKES = {
    'bmw': 'BMW', 'mini': 'MINI', 'gmc': 'GMC', 'mercedes-benz': 'Mercedes-Benz', 'mercedes benz': 'Mercedes-Benz',
    'mercedes': 'Mercedes-Benz', 'land rover': 'Land Rover', 'alfa romeo': 'Alfa Romeo', 'kg mobility': 'KG Mobility',
    'kg mobility (ssangyong)': 'KG Mobility (SsangYong)', 'ssangyong': 'SsangYong', 'volkswagen': 'Volkswagen',
    'ds': 'DS', 'mg': 'MG', 'byd': 'BYD', 'renault (samsung)': 'Renault (Samsung)', 'renault samsung': 'Renault Samsung',
    'chevrolet (daewoo)': 'Chevrolet (Daewoo)', 'rolls-royce': 'Rolls-Royce', 'rolls royce': 'Rolls-Royce',
    'aston martin': 'Aston Martin', 'mclaren': 'McLaren', 'lamborghini': 'Lamborghini',
}
AUTOMATIC = ('автомат', 'автомат', 'ავტომატიკა')
MANUAL = ('механіка', 'механика', 'მექანიკა')
GEARS = {'AT': AUTOMATIC, 'FAT': AUTOMATIC, 'CVT': ('варіатор', 'вариатор', 'ვარიატორი'),
         'DCT': ('робот', 'робот', 'რობოტი'), 'AMT': ('робот', 'робот', 'რობოტი'),
         'MT': MANUAL, 'F5': MANUAL, 'F4': MANUAL, 'F6': MANUAL, '5MT': MANUAL, '6MT': MANUAL}


def make(name):
    """The make in its usual spelling: the dictionary first, else every word with a capital first letter."""
    text = re.sub(r'\s+', ' ', name or '').strip()
    return MAKES.get(text.lower()) or '-'.join(
        ' '.join(w[:1].upper() + w[1:].lower() for w in part.split(' ')) for part in text.split('-'))


def gear(code):
    """(Ukrainian, Russian, Georgian) for a gearbox code, or None."""
    return GEARS.get(re.sub(r'\s+', '', code or '').upper())
