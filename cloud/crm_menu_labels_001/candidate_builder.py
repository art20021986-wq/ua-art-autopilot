# -*- coding: utf-8 -*-
"""
Сборка кандидатов из ТОЧНОГО установленного исходника (как cloud/crm_menu_002).

На вход — текущие байты живых файлов (их даёт автопилот на preflight/install).
Трансформ сам строго проверяет фрагменты и отказывается при любом дрейфе,
поэтому ничего не выкатывается, если исходник отличается от ожидаемого.
"""
import hashlib
from pathlib import Path

import candidate
from release_constants import NEW_MODULES, EXPECTED_TEAM_BOT_SHA256_CANDIDATES

HERE = Path(__file__).resolve().parent


def build(source):
    """source: dict {'team_bot.py': bytes}. Возвращает {файл: новые байты}."""
    raw = source.get('team_bot.py')
    if raw is None:
        raise ValueError('INPUT_MISSING:team_bot.py')

    digest = hashlib.sha256(raw).hexdigest()
    # Мягкая сверка: несовпадение не роняет (авторитет — preflight), но помечается.
    drift = digest not in EXPECTED_TEAM_BOT_SHA256_CANDIDATES

    new_team_bot = candidate.team_bot(raw.decode('utf-8')).encode('utf-8')

    result = {'team_bot.py': new_team_bot}
    for name in NEW_MODULES:
        result[name] = (HERE / name).read_bytes()
    return {'files': result, 'observed_sha256': digest, 'hash_drift': drift}
