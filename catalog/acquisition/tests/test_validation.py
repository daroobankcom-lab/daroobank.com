import unittest

from catalog.acquisition.validation.quality import Quality, validate_price, validate_product

GOOD = {'source_record_id': 'S1', 'name_fa': 'الف', 'name_en': 'A', 'manufacturer': 'M', 'strength': '10 mg',
        'dosage_form': 'tablet', 'package_description': 'جعبه', 'irc': 'SYN1', 'generic_name': 'G',
        'atc_code': 'X', 'route': 'oral', 'package_quantity': '30'}
URL = 'https://example.invalid/synthetic'


class ProductValidation(unittest.TestCase):
    def test_complete_record_is_valid(self):
        q, problems, warnings = validate_product(GOOD, source_url=URL, authorized=True)
        self.assertIs(q, Quality.VALID)
        self.assertEqual((problems, warnings), ([], []))

    def test_missing_required_field_is_incomplete_not_inferred(self):
        q, problems, _ = validate_product({**GOOD, 'manufacturer': ''}, source_url=URL, authorized=True)
        self.assertIs(q, Quality.INCOMPLETE)
        self.assertTrue(any('manufacturer' in p for p in problems))

    def test_unauthorized_source_blocks_everything(self):
        q, _, _ = validate_product(GOOD, source_url=URL, authorized=False)
        self.assertIs(q, Quality.SOURCE_NOT_AUTHORIZED)

    def test_non_https_or_credential_url_rejected(self):
        for url in ('http://example.invalid/x', 'https://user:pw@example.invalid/x', 'https://example.invalid/x?q=1'):
            with self.subTest(url=url):
                q, _, _ = validate_product(GOOD, source_url=url, authorized=True)
                self.assertIs(q, Quality.REJECTED)

    def test_control_character_rejected(self):
        q, _, _ = validate_product({**GOOD, 'name_en': 'A\x00'}, source_url=URL, authorized=True)
        self.assertIs(q, Quality.REJECTED)

    def test_irc_missing_and_unverified_shape_are_warnings(self):
        q, _, warnings = validate_product({**GOOD, 'irc': ''}, source_url=URL, authorized=True)
        self.assertIs(q, Quality.VALID_WITH_WARNINGS)
        q, _, warnings = validate_product({**GOOD, 'irc': 'A/B C!'}, source_url=URL, authorized=True)
        self.assertTrue(any('shape' in w for w in warnings))


class PriceValidation(unittest.TestCase):
    ROW = {'amount': '120.0', 'currency': 'TOMAN', 'category': 'official_consumer', 'unit': 'package',
           'effective_date': '2026-01-01', 'source_published_date': '2025-12-20'}

    def test_valid_observation_converts_exactly_and_is_not_approved(self):
        q, _, rial = validate_price(self.ROW, authorized=True)
        self.assertIn(q, (Quality.VALID, Quality.VALID_WITH_WARNINGS))
        self.assertEqual(rial, 1200)
        self.assertNotIn('approved', q.value.lower())

    def test_currency_ambiguity_rejected(self):
        q, _, rial = validate_price({**self.ROW, 'currency': ''}, authorized=True)
        self.assertIs(q, Quality.REJECTED)
        self.assertIsNone(rial)

    def test_unknown_category_or_unit_incomplete(self):
        q, _, _ = validate_price({**self.ROW, 'category': 'insurance'}, authorized=True)
        self.assertIs(q, Quality.INCOMPLETE)
        q, _, _ = validate_price({**self.ROW, 'unit': 'pallet'}, authorized=True)
        self.assertIs(q, Quality.INCOMPLETE)

    def test_unit_price_cannot_use_package_unit(self):
        q, _, _ = validate_price({**self.ROW, 'category': 'unit', 'unit': 'package'}, authorized=True)
        self.assertIs(q, Quality.INCOMPLETE)

    def test_missing_effective_date_is_warning_not_invented(self):
        q, problems, _ = validate_price({**self.ROW, 'effective_date': ''}, authorized=True)
        self.assertIs(q, Quality.VALID_WITH_WARNINGS)
        self.assertTrue(any('not stated' in p for p in problems))

    def test_unauthorized_price_source_blocked(self):
        q, _, rial = validate_price(self.ROW, authorized=False)
        self.assertIs(q, Quality.SOURCE_NOT_AUTHORIZED)
        self.assertIsNone(rial)
