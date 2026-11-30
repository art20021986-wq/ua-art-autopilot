"""Build the SERVICE-PRICES-001 candidate: ua_kr_prices_bot.py replaced (the installed one must be KR-PRICES-001's) and the
new ua_service_prices.py. The installed ua_kr_prices_store.py, cars_ui.py and ua_full_access.py are pinned. No other change."""
import hashlib
from pathlib import Path

from release_constants import NEW_MODULES

HERE = Path(__file__).resolve().parent
SOURCE_FILES = ('ua_kr_prices_bot.py',)
LIVE_SHA256 = {'ua_kr_prices_bot.py': '01aa696eff097320861731562b194bad4a57fe9fc80775fca43c41b363f2a92f'}
DEPENDENCY_SHA256 = {
    'ua_kr_prices_store.py': '15cdc9a6b23fa12d023134fd8046a0b5d642b7974d794d0c5b653baba70d56f4',
    'cars_ui.py': '55a60f41d36f591c3c955f1d3a8b71d9fa9c7c28e5bf105c532a9e48f90bf9b7',
    'ua_full_access.py': 'b90f88cacc7193beb0757f0b1236f2daad4b28ac88eb0f20cc3c9b5580b1e781',
}


def build(source, dependencies):
    for name, digest in LIVE_SHA256.items():
        if hashlib.sha256(source[name]).hexdigest() != digest:
            raise ValueError('INPUT_HASH:' + name)
    for name, digest in DEPENDENCY_SHA256.items():
        if hashlib.sha256(dependencies[name]).hexdigest() != digest:
            raise ValueError('DEPENDENCY_HASH:' + name)
    return {name: (HERE / name).read_bytes() for name in SOURCE_FILES + NEW_MODULES}
