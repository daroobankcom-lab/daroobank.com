import unittest

from catalog.acquisition.matching.identity import IdentityOutcome, classify

BASE = {'irc': 'SYN1001', 'name_fa': 'فرآورده الف', 'manufacturer': 'M1', 'strength': '10 mg',
        'dosage_form': 'tablet', 'route': 'oral', 'package_description': 'جعبه ۳۰', 'package_quantity': '30'}


def v(**changes):
    return {**BASE, **changes}


class IdentityRules(unittest.TestCase):
    def test_exact_irc_and_identity_is_duplicate_not_new(self):
        outcome, matched, _ = classify(v(), [v()])
        self.assertIs(outcome, IdentityOutcome.EXACT_DUPLICATE)
        self.assertEqual(len(matched), 1)

    def test_same_generic_different_strength_is_not_a_duplicate(self):
        outcome, _, _ = classify(v(irc='SYN2002', strength='20 mg'), [v()])
        self.assertIs(outcome, IdentityOutcome.NEW)

    def test_same_ingredient_different_form_is_not_a_duplicate(self):
        outcome, _, _ = classify(v(irc='SYN3003', dosage_form='capsule'), [v()])
        self.assertIs(outcome, IdentityOutcome.NEW)

    def test_same_name_different_package_with_same_irc_is_conflict(self):
        outcome, _, _ = classify(v(package_description='جعبه ۶۰', package_quantity='60'), [v()])
        self.assertIs(outcome, IdentityOutcome.IDENTITY_CONFLICT)

    def test_different_manufacturer_with_same_irc_is_conflict(self):
        outcome, _, _ = classify(v(manufacturer='M2'), [v()])
        self.assertIs(outcome, IdentityOutcome.IDENTITY_CONFLICT)

    def test_persian_digit_package_text_matches_ascii_form(self):
        outcome, _, _ = classify(v(package_description='جعبه 30'), [v(package_description='جعبه ۳۰')])
        self.assertIs(outcome, IdentityOutcome.EXACT_DUPLICATE)

    def test_two_exact_matches_are_ambiguous(self):
        outcome, matched, _ = classify(v(), [v(), v()])
        self.assertIs(outcome, IdentityOutcome.AMBIGUOUS)
        self.assertEqual(len(matched), 2)

    def test_fuzzy_name_without_irc_is_suggestion_only(self):
        candidate = v(irc='', manufacturer='M9')
        existing = [v(irc='')]
        # A different strength without IRC is also only a suggestion, never a merge.
        outcome, matched, suggestions = classify(candidate, existing)
        self.assertIs(outcome, IdentityOutcome.POTENTIAL_DUPLICATE)
        self.assertEqual(matched, [])          # never merged
        self.assertEqual(len(suggestions), 1)

    def test_no_match_is_new(self):
        outcome, matched, suggestions = classify(v(irc='ZZ9', name_fa='کاملاً متفاوت'), [v()])
        self.assertIs(outcome, IdentityOutcome.NEW)
        self.assertEqual((matched, suggestions), ([], []))

    def test_fuzzy_never_merges_into_existing_irc_record(self):
        # Same IRC key is always an IRC rule, never a fuzzy one.
        outcome, matched, _ = classify(v(irc='syn-1001', manufacturer='M1x'), [v()])
        self.assertIs(outcome, IdentityOutcome.IDENTITY_CONFLICT)
        self.assertEqual(len(matched), 1)
