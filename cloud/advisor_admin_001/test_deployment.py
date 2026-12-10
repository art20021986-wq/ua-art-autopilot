"""ADVISOR-ADMIN-001 candidate build: full replacement of two files, live hashes pinned, candidate compiles."""
import hashlib
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

import candidate_builder as cb  # noqa: E402

# Current prod versions (as of AUTOSEARCH-008): managers = autosearch_004 copy, roles = autosearch_008 copy.
LIVE = {
    'ua_site_managers.py': ROOT / 'cloud' / 'autosearch_004' / 'ua_site_managers.py',
    'ua_site_roles.py': ROOT / 'cloud' / 'autosearch_008' / 'ua_site_roles.py',
}


def _source():
    return {name: path.read_bytes() for name, path in LIVE.items()}


def test_source_files_and_pins():
    assert cb.SOURCE_FILES == ('ua_site_managers.py', 'ua_site_roles.py')
    assert set(cb.LIVE_SHA256) == set(cb.SOURCE_FILES)
    for name, path in LIVE.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == cb.LIVE_SHA256[name], name


def test_build_returns_candidate_and_compiles():
    candidate = cb.build(_source(), {})
    assert set(candidate) == set(cb.SOURCE_FILES)
    for name in cb.SOURCE_FILES:
        assert candidate[name] == (HERE / name).read_bytes()  # candidate is this package's new file
        compile(candidate[name], name, 'exec')


def test_input_hash_guard():
    tampered = _source()
    tampered['ua_site_roles.py'] += b'\n# drift\n'
    try:
        cb.build(tampered, {})
        assert False, 'INPUT_HASH must fire on drifted source'
    except ValueError as error:
        assert str(error) == 'INPUT_HASH:ua_site_roles.py'


def test_new_file_only_changes_two():
    candidate = cb.build(_source(), {})
    assert 'ua_auction_web.py' not in candidate and 'ua_auction_clients.py' not in candidate


def _run_all():
    for name, function in sorted(globals().items()):
        if name.startswith('test_') and callable(function):
            function()
            print('ok', name)


if __name__ == '__main__':
    _run_all()
    print('ALL DEPLOYMENT TESTS PASS')
