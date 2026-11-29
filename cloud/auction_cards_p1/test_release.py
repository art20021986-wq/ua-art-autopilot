#!/usr/bin/env python3
"""Auction cards release: names, the candidate on copies of the live files (2026-11-29), the strip and the stylesheet."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import candidate_builder as cb  # noqa: E402
import names  # noqa: E402
import release_constants  # noqa: E402

FIXTURES = {cb.KOREA: 'korea_live.html', cb.JAPAN: 'japan_live.html', cb.COLLECT: 'collect_live.txt',
            cb.PUBLIC: 'public_live.txt', cb.VIEWS: 'views_live.txt', cb.STYLE: 'lot_card_live.css', cb.USA: 'usa_live.html'}


def live():
    return {name: (HERE/'fixtures'/local).read_bytes() for name, local in FIXTURES.items()}


class NamesTests(unittest.TestCase):
    def test_makes(self):
        for raw, shown in (('BMW', 'BMW'), ('Bmw', 'BMW'), ('MERCEDES BENZ', 'Mercedes-Benz'),
                           ('Mercedes-Benz', 'Mercedes-Benz'), ('KG MOBILITY (SSANGYONG)', 'KG Mobility (SsangYong)'),
                           ('LAND ROVER', 'Land Rover'), ('MINI', 'MINI'), ('HYUNDAI', 'Hyundai'), ('', '')):
            self.assertEqual(names.make(raw), shown)

    def test_usa_rule_agrees(self):
        # the USA collector (45): its own words first, else title case — the same answers for its words
        for raw in ('bmw', 'mercedes-benz', 'volkswagen', 'TOYOTA'):
            self.assertEqual(names.make(raw), {'bmw': 'BMW', 'mercedes-benz': 'Mercedes-Benz',
                                               'volkswagen': 'Volkswagen'}.get(raw.lower(), raw.title()))

    def test_gearbox(self):
        self.assertEqual(names.gear('AT'), ('автомат', 'автомат', 'ავტომატიკა'))
        self.assertEqual(names.gear('FAT'), names.gear('AT'))
        self.assertEqual(names.gear('F5'), ('механіка', 'механика', 'მექანიკა'))
        self.assertEqual(names.gear('CVT')[0], 'варіатор')
        self.assertIsNone(names.gear('XYZ'))
        self.assertIsNone(names.gear(''))


class CandidateTests(unittest.TestCase):
    def test_only_the_exact_edits(self):
        source = live()
        files = cb.build(source, {})
        self.assertEqual(set(files), set(cb.EDITS) | set(cb.NEW) | set(cb.REPLACED))
        for name, pairs in cb.EDITS.items():
            self.assertEqual(cb.undo(files[name].decode('utf-8'), pairs).encode('utf-8'), source[name], name)
            if name.endswith('.py'):
                compile(files[name], name, 'exec')

    def test_refuses_twice(self):
        files = cb.build(live(), {})
        for name in cb.EDITS:
            with self.assertRaises(ValueError):
                cb.build({**live(), name: files[name]}, {})

    def test_japan_card_and_tiles(self):
        page = cb.build(live(), {})[cb.JAPAN].decode('utf-8')
        self.assertNotIn('row("house",l.house)', page)
        self.assertNotIn('return h.name+', page)
        self.assertIn('{var seen={};return p.filter(', page)  # the if keeps guarding the whole tile
        korea = cb.build(live(), {})[cb.KOREA].decode('utf-8')
        self.assertIn('row("house",l.house)', korea)  # Korea keeps its auction houses

    def test_titles_use_names(self):
        collect = cb.build(live(), {})[cb.COLLECT].decode('utf-8')
        self.assertIn('from . import catalog, lots, names, nbu, schedule, selection, week_tile', collect)
        self.assertIn("return ' '.join([names.make(maker)] + [", collect)
        public = cb.build(live(), {})[cb.PUBLIC].decode('utf-8')
        self.assertIn("'maker': names.make(lot['maker']),", public)
        self.assertIn("'gear_tr': names.gear(lot['transmission']),", public)

    def test_health_checks_are_existing_pages(self):
        for url in release_constants.HEALTH_CHECKS:
            self.assertIn(url.rsplit('/', 1)[1], ('index.html', 'korea.html', 'japan.html', 'usa.html'))


class FrontTests(unittest.TestCase):
    def test_strip(self):
        js = (HERE/'photo-strip.js').read_text(encoding='utf-8')
        for piece in ('IntersectionObserver', "scrollIntoView({behavior: 'smooth'", "loading = i < 2 ? 'eager' : 'lazy'",
                      '.um-gallery', 'script.um-data', '.ps-on .um-stage{display:none}'):
            self.assertIn(piece, js)

    def test_style_phone_and_tablet_only(self):
        css = (HERE/'lot-card.css').read_text(encoding='utf-8')
        self.assertIn('@media (max-width: 760px), (orientation: landscape) and (max-height: 500px), '
                      '(pointer: coarse) and (max-width: 1024px)', css)
        self.assertIn('object-fit: contain', css)


if __name__ == '__main__':
    unittest.main()
