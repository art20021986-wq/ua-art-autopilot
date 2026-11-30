#!/usr/bin/env python3
"""JAPAN-SHEET-001: sheet answer checking, request shape, photo strip and mirror."""
import importlib.util
import io
import json
from pathlib import Path
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parent))
import ua_car_photo as photo  # noqa: E402
import ua_sheet_ai as sheet  # noqa: E402
import ua_japan_draft as draft  # noqa: E402

# The owner's sheet of 29.11 (Nissan Note, translated page): what the model is expected to return.
NOTE = {'sheet_index': 0, 'brand': 'Nissan', 'model': 'Note', 'model_code': 'NE12', 'chassis_no': 'NE12-212514',
        'vin': '', 'grade': '', 'body': 'хэтчбек', 'color': 'серый', 'color_photo': 'серый', 'score': '4',
        'lot_ref': 'R00572488', 'auction': '', 'size_cm': '410*169*153', 'volume_m3': '10,601', 'notes': '',
        'year': 2018, 'month': 3, 'mileage_km': 119000, 'engine_cc': 1190, 'doors': 5, 'seats': 5,
        'fuel': 'бензин', 'gearbox': 'автомат', 'drive': 'полный', 'bottom_strip': [0.0, 0.08, 0.08, 0.08]}


def reply(answer, stop='end_turn'):
    return {'stop_reason': stop, 'content': [{'type': 'text', 'text': json.dumps(answer, ensure_ascii=False)}]}


def jpeg(width=200, height=100, left=(255, 0, 0)):
    from PIL import Image
    image = Image.new('RGB', (width, height), (255, 255, 255))
    for x in range(width // 2):
        for y in range(height):
            image.putpixel((x, y), left)
    out = io.BytesIO()
    image.save(out, 'JPEG')
    return out.getvalue()


class SheetTests(unittest.TestCase):
    PHOTOS = [('image/jpeg', b'sheet'), ('image/jpeg', b'a'), ('image/jpeg', b'b'), ('image/jpeg', b'c')]

    def test_note_sheet_passes_unchanged(self):
        sent = []
        value = sheet.read(self.PHOTOS, call=lambda body: sent.append(body) or reply(NOTE))
        self.assertEqual(value, NOTE)
        body = sent[0]
        self.assertEqual(body['model'], 'claude-opus-5-5')
        self.assertEqual(body['output_config']['format']['type'], 'json_schema')
        self.assertEqual(sum(1 for c in body['messages'][0]['content'] if c['type'] == 'image'), 4)
        self.assertNotIn('x-api-key', json.dumps(body))

    def test_bad_values_are_dropped(self):
        bad = dict(NOTE, chassis_no='не указан', vin='ABC', fuel='petrol', year=1800, doors=True,
                   sheet_index=9, bottom_strip=[0.9, 'x'])
        value = sheet.read(self.PHOTOS, call=lambda body: reply(bad))
        self.assertEqual((value['chassis_no'], value['vin'], value['fuel'], value['year'], value['doors']),
                         ('', '', '', 0, 0))
        self.assertEqual(value['sheet_index'], -1)
        self.assertEqual(value['bottom_strip'], [0.3, 0.0, 0.0, 0.0])

    def test_sheet_is_never_cropped(self):
        value = sheet.read(self.PHOTOS, call=lambda body: reply(dict(NOTE, bottom_strip=[0.2, 0.1, 0.1, 0.1])))
        self.assertEqual(value['bottom_strip'][0], 0.0)

    def test_errors(self):
        with self.assertRaises(sheet.SheetError) as error:
            sheet.read([], call=lambda body: reply(NOTE))
        self.assertEqual(str(error.exception), 'no_photos')
        for answer, code in ((reply(NOTE, 'refusal'), 'refused'), (reply(NOTE, 'max_tokens'), 'failed'),
                             ({'stop_reason': 'end_turn', 'content': [{'type': 'text', 'text': '[]'}]}, 'failed')):
            with self.assertRaises(sheet.SheetError) as error:
                sheet.read(self.PHOTOS, call=lambda body, a=answer: a)
            self.assertEqual(str(error.exception), code)


@unittest.skipUnless(importlib.util.find_spec('PIL'), 'Pillow exists on the server (preview smoke checks it), not in CI')
class PhotoTests(unittest.TestCase):
    def test_strip_cut_and_mirror(self):
        from PIL import Image
        out = Image.open(io.BytesIO(photo.prepare(jpeg(), strip=0.1, mirror=True)))
        self.assertEqual(out.size, (200, 90))
        self.assertLess(out.getpixel((190, 40))[1], 60)
        self.assertGreater(out.getpixel((10, 40))[1], 200)

    def test_no_mirror_and_cut_limit(self):
        from PIL import Image
        out = Image.open(io.BytesIO(photo.prepare(jpeg(), strip=0.9, mirror=False)))
        self.assertEqual(out.size, (200, 70))
        self.assertLess(out.getpixel((10, 40))[1], 60)


class DraftTests(unittest.TestCase):
    def test_note_draft(self):
        value = draft.build(NOTE)
        self.assertEqual(value['card'], {'brand': 'Nissan', 'model': 'Note', 'vin': 'NE12-212514', 'year': 2018,
                                         'mileage_km': 119000, 'fuel': 'gasoline', 'engine_cc': 1190,
                                         'gearbox': 'automatic', 'drive': 'awd', 'color': 'серый'})
        self.assertEqual(draft.missing(value), [])
        text = [line for _, line in draft.lines(value)]
        self.assertIn('Пробег, км: 119 000', text)
        self.assertIn('Привод: полный', text)
        self.assertIn('Номер лота: R00572488', text)
        self.assertNotIn('Комплектация', ' '.join(text))
        draft.remove(value, 'lot_ref')
        draft.remove(value, 'color')
        self.assertEqual(draft.missing(value), ['color'])
        self.assertNotIn('R00572488', draft.description(value))
        self.assertIn('Кузов: хэтчбек', draft.description(value))

    def test_photo_colour_when_sheet_has_none(self):
        value = draft.build(dict(NOTE, color='', color_photo='белый'))
        self.assertEqual(value['card']['color'], 'белый')


if __name__ == '__main__':
    unittest.main()
