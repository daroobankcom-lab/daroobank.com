import unittest
from decimal import Decimal

from catalog.acquisition.normalization.irc import irc_key, irc_shape_ok
from catalog.acquisition.normalization.price import PriceError, to_rial, parse_amount
from catalog.acquisition.normalization.text import search_key, has_unsafe_control


class TextNormalization(unittest.TestCase):
    def test_persian_and_arabic_letters_and_digits_map_for_search_only(self):
        self.assertEqual(search_key('كتاب ۱۲۳'), 'کتاب 123')
        self.assertEqual(search_key('يك ٣'), 'یک 3')

    def test_zwnj_and_marks_removed_from_search_key_only(self):
        original = 'فرآورده\u200cهای'
        self.assertEqual(search_key(original), 'فرآورده های')
        self.assertIn('\u200c', original)  # the original value is never rewritten by the key

    def test_control_characters_detected(self):
        self.assertTrue(has_unsafe_control('a\x00b'))
        self.assertTrue(has_unsafe_control('a\x1fb'))
        self.assertFalse(has_unsafe_control('فرآورده\u200c'))


class IrcNormalization(unittest.TestCase):
    def test_separators_removed_for_key_only(self):
        self.assertEqual(irc_key(' ir-12 34 '), 'IR1234')
        self.assertEqual(irc_key('۱۲۳-۴۵'), '12345')

    def test_shape_is_conservative_not_an_official_format(self):
        self.assertTrue(irc_shape_ok('SYN1001'))
        self.assertFalse(irc_shape_ok('SYN 1001 / A!'))
        self.assertFalse(irc_shape_ok(''))


class PriceConversion(unittest.TestCase):
    def test_toman_to_rial_is_exact(self):
        self.assertEqual(to_rial('120', 'TOMAN'), 1200)
        self.assertEqual(to_rial('1.5', 'TOMAN'), 15)
        self.assertEqual(to_rial('120', 'RIAL'), 120)

    def test_persian_digits_accepted(self):
        self.assertEqual(to_rial('۱۲۰٫۰', 'TOMAN'), 1200)

    def test_currency_must_be_explicit(self):
        with self.assertRaises(PriceError):
            to_rial('120', '')
        with self.assertRaises(PriceError):
            to_rial('120', 'USD')

    def test_fractional_rial_rejected_not_rounded(self):
        with self.assertRaises(PriceError):
            to_rial('0.05', 'TOMAN')
        with self.assertRaises(PriceError):
            to_rial('1.55', 'TOMAN')

    def test_separators_exponents_and_non_positive_rejected(self):
        for bad in ('1,200', '1e3', '-5', '0', '', '1.25', 'abc'):
            with self.subTest(bad=bad), self.assertRaises(PriceError):
                to_rial(bad, 'RIAL')

    def test_parse_amount_keeps_original_decimal(self):
        self.assertEqual(parse_amount('120.0'), '120.0')
        self.assertEqual(Decimal(parse_amount('120.0')), Decimal('120'))
