"""Pins the staging CSV headers to the existing service-layer formats, read from source text (no Django import)."""
import ast
import unittest
from pathlib import Path

from catalog.acquisition.batching.pipeline import PRICE_CSV
from catalog.acquisition.validation.quality import STAGING_PRODUCT_FIELDS

ROOT = Path(__file__).resolve().parents[3]


def _tuple_assignment(path, name):
    tree = ast.parse((ROOT / path).read_text(encoding='utf-8'))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, 'id', None) == name for t in node.targets):
            return tuple(ast.literal_eval(node.value))
    raise AssertionError(f'{name} not found in {path}')


class StagingFormatDrift(unittest.TestCase):
    def test_product_csv_header_matches_catalog_intake(self):
        self.assertEqual(STAGING_PRODUCT_FIELDS, _tuple_assignment('catalog/intake.py', 'FIELDS'))

    def test_price_csv_header_matches_pricing_importer(self):
        self.assertEqual(PRICE_CSV, _tuple_assignment('pricing/importer.py', 'FIELDS'))

    def test_price_identity_fields_match_pricing_matcher(self):
        identity = _tuple_assignment('pricing/importer.py', 'IDENTITY_FIELDS')
        for f in identity:
            self.assertIn(f, PRICE_CSV)

    def test_source_categories_and_units_match_pricing(self):
        from catalog.acquisition.normalization.price import CATEGORIES, UNITS
        tree = (ROOT / 'pricing/importer.py').read_text(encoding='utf-8')
        for word in CATEGORIES | UNITS:
            self.assertIn(f"'{word}'", tree)
