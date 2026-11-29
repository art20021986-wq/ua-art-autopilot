#!/usr/bin/env python3
"""KOREA-KW-MILLION: the generator is deterministic, unique, within Google limits, free of negatives and competitors."""
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import generator as g  # noqa: E402


def digest(rows):
    return hashlib.sha256(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = g.generate()

    def test_deterministic(self):
        self.assertEqual(digest(g.generate()), digest(self.rows))

    def test_about_a_million_uk_and_ru(self):
        self.assertGreater(len(self.rows), 1000000)
        self.assertEqual({r['lang'] for r in self.rows}, {'uk', 'ru'})

    def test_no_duplicates_after_normalisation(self):
        keys = [r['keyword'] for r in self.rows]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(k == g.norm(k) and 'ё' not in k for k in keys))

    def test_length_rules_and_korea_in_every_keyword(self):
        for r in self.rows:
            k = r['keyword']
            self.assertLessEqual(len(k), 80, k)
            self.assertLessEqual(len(k.split()), 10, k)
            self.assertTrue(re.search('коре[яїие]|корейс', k), k)
            self.assertNotRegex(k, r'[!@%,*^()={};~`<>?\\|]', k)  # characters Google refuses in a keyword

    def test_no_negatives_or_competitors(self):
        keywords, plan = g._bulk()
        banned = {tuple(g.norm(w).split()) for w in plan.NEGATIVE + keywords.NEGATIVE_MORE + g.COMPETITORS}
        self.assertIn(('olx',), banned)
        self.assertIn(('boss', 'auto'), banned)
        sizes = {len(b) for b in banned}
        for r in self.rows:  # every word sequence of the keyword against the banned ones (whole words, in order)
            words = r['keyword'].split()
            grams = {tuple(words[i:i + n]) for n in sizes for i in range(len(words) - n + 1)}
            self.assertFalse(grams & banned, r['keyword'])

    def test_group_limits(self):
        groups = g.plan_groups(self.rows)
        self.assertLessEqual(max(map(len, groups.values())), g.GROUP_LIMIT)
        self.assertLessEqual(len(groups), 20000)  # ad groups per campaign
        self.assertEqual(sum(map(len, groups.values())), len(self.rows))

    def test_big_group_is_split_into_parts(self):
        with patch.object(g, 'GROUP_LIMIT', 1000):
            rows = g._split([dict(r) for r in self.rows if r['group'] == 'UA — Hyundai Sonata'])
        parts = {}
        for r in rows:
            parts[r['group']] = parts.get(r['group'], 0) + 1
        self.assertGreater(len(parts), 1)
        self.assertTrue(all(n <= 1000 for n in parts.values()))
        self.assertIn('UA — Hyundai Sonata — 2', parts)

    def test_no_impossible_model_year(self):
        for r in self.rows:
            if r['model']:
                allowed = set(g.years(r['make'], r['model']))
                for y in map(int, re.findall(r'\b(20[0-2]\d)\b', r['keyword'])):
                    self.assertIn(y, allowed, r['keyword'])
        self.assertNotIn('kia ev6 2019 з кореї', {r['keyword'] for r in self.rows})
        self.assertIn('kia ev6 2022 з кореї', {r['keyword'] for r in self.rows})

    def test_daewoo_only_on_its_models_and_no_ambiguous_bare_model(self):
        keys = {r['keyword'] for r in self.rows}
        self.assertIn('daewoo matiz з кореї', keys)
        self.assertNotIn('daewoo equinox з кореї', keys)
        self.assertNotIn('morning з кореї', keys)
        self.assertNotIn('samsung з кореї', keys)
        self.assertIn('samsung qm6 з кореї', keys)

    def test_committed_stats_and_sample_are_current(self):
        stats = json.loads((g.HERE / 'stats.json').read_text(encoding='utf-8'))
        self.assertEqual(stats, json.loads(json.dumps(g.stats(self.rows), ensure_ascii=False)))
        with open(g.HERE / 'seo_list_sample.csv', encoding='utf-8') as f:
            sample = list(csv.DictReader(f))
        self.assertEqual([s['keyword'] for s in sample], [r['keyword'] for r in g.ranked(self.rows)[:g.SAMPLE]])
        self.assertEqual(list(sample[0]), g.FIELDS)
        self.assertTrue(all(s['frequency'] == '' for s in sample))

    def test_overlap_with_current_plan_is_counted(self):
        have = g.existing()
        self.assertEqual(len(have), 16263)
        stats = g.stats(self.rows)
        self.assertEqual(stats['overlap_with_existing_plan'], sum(1 for r in self.rows if r['keyword'] in have))
        self.assertEqual(stats['new_to_load'] + stats['overlap_with_existing_plan'], len(self.rows))


if __name__ == '__main__':
    unittest.main()
