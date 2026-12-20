"""Offline tests for the logistics order form VIN autofill (GE-UA-CRM-004).

decode_vin reuses the installed vin_brand (offline WMI) and ua_vin_decode (NHTSA vPIC, no key). Here vPIC is
replaced by a fake opener, so the tests touch no network, no CRM database and no auction/MVS index. The HTML form
is checked for the new fields (VIN button + Марка/Модель/Год), the removal of the old single «Авто» field and all
three languages (RU/UA/KA).

Run: python3 -m unittest -v (from this directory).
"""
import io
import json
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
# Installed neighbours first, then THIS package last so its ua_logistics_web (with decode_vin) wins over CRM-001's.
for path in (REPO / 'cloud/ge_ua_crm_001', REPO / 'cloud/crm_photo_card_001', REPO / 'cloud/crm_new_car_vin_005', HERE):
    sys.path.insert(0, str(path))

import ua_logistics_web as web  # noqa: E402
import ua_logistics as store  # noqa: E402


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def opener(make='', model='', year='', error='0', **extra):
    """A fake vPIC opener: returns one Results row with the given fields."""
    row = {'Make': make, 'Model': model, 'ModelYear': year, 'ErrorCode': error}
    row.update(extra)

    def _open(url, timeout=None):
        return _Resp(json.dumps({'Results': [row]}).encode('utf-8'))
    return _open


def boom(url, timeout=None):
    raise OSError('network down')


class DecodeVinTests(unittest.TestCase):
    def test_known_wmi_and_clean_vpic(self):
        # KMH… is Hyundai by WMI (offline); a clean vPIC decode (ErrorCode 0) adds model and year.
        out = web.decode_vin('KMHD35LE8FU012345', opener(make='HYUNDAI', model='Elantra', year='2015'))
        self.assertEqual(out, {'brand': 'Hyundai', 'model': 'Elantra', 'year': 2015})

    def test_brand_falls_back_to_vpic_make(self):
        # 1HG… is not in the offline WMI table; the brand then comes from the vPIC Make.
        out = web.decode_vin('1HGCM82633A004352', opener(make='HONDA', model='Accord', year='2003'))
        self.assertEqual(out['brand'], 'Honda')
        self.assertEqual(out['model'], 'Accord')
        self.assertEqual(out['year'], 2003)

    def test_dirty_vpic_keeps_brand_drops_model_year(self):
        # ErrorCode != 0: vPIC model/year are not trusted, but the offline brand (WMI) still stands.
        out = web.decode_vin('KMHD35LE8FU012345', opener(make='HYUNDAI', model='Elantra', year='2099', error='1'))
        self.assertEqual(out['brand'], 'Hyundai')
        self.assertEqual(out['model'], '')
        self.assertIsNone(out['year'])

    def test_network_failure_still_gives_offline_brand(self):
        out = web.decode_vin('KMHD35LE8FU012345', boom)
        self.assertEqual(out['brand'], 'Hyundai')
        self.assertEqual(out['model'], '')
        self.assertIsNone(out['year'])

    def test_unknown_everything_is_empty_not_error(self):
        # Unknown WMI and no vPIC Make: every field empty, no exception — the client fills it by hand.
        out = web.decode_vin('ZZZZZZZZZZZZZZZZZ'.replace('Z', 'Z'), opener(make='', model='', year='', error='1'))
        self.assertEqual(out, {'brand': '', 'model': '', 'year': None})

    def test_spaces_and_lowercase_are_normalised(self):
        out = web.decode_vin('  kmhd35le8fu012345 ', opener(make='HYUNDAI', model='Elantra', year='2015'))
        self.assertEqual(out['brand'], 'Hyundai')

    def test_invalid_length_is_refused(self):
        with self.assertRaises(store.Refused):
            web.decode_vin('SHORT', opener())

    def test_forbidden_letters_are_refused(self):
        # I, O, Q are not valid VIN characters.
        with self.assertRaises(store.Refused):
            web.decode_vin('KMHD35LE8FU0123IO', opener())

    def test_empty_is_refused(self):
        with self.assertRaises(store.Refused):
            web.decode_vin('', opener())


class FormHtmlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (HERE / 'logistika.html').read_text(encoding='utf-8')

    def test_old_single_car_field_removed(self):
        self.assertNotIn('f_car', self.html)
        self.assertNotIn('F.car', self.html)

    def test_new_vin_and_three_fields_present(self):
        for token in ('id="f_vin"', 'data-a="vin"', 'id="f_brand"', 'id="f_model"', 'id="f_year"'):
            self.assertIn(token, self.html, token)

    def test_new_translation_keys_in_all_three_languages(self):
        # RU / UA / KA labels for the new fields.
        for ru, ua, ka in (('Марка', 'Марка', 'მარკა'), ('Модель', 'Модель', 'მოდელი'), ('Год', 'Рік', 'წელი'),
                           ('🔍 Определить', '🔍 Визначити', '🔍 ამოცნობა')):
            for value in (ru, ua, ka):
                self.assertIn(value, self.html, value)

    def test_vin_validation_present(self):
        self.assertIn('[A-HJ-NPR-Z0-9]{17}', self.html)
        self.assertIn('e_vin', self.html)
        self.assertIn('e_field', self.html)

    def test_origin_options_unchanged(self):
        for option in ('Поти', 'Батуми', 'Рустави'):
            self.assertIn(option, self.html)


if __name__ == '__main__':
    unittest.main(verbosity=2)
