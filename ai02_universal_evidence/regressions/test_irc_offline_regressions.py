"""Portable, database-free regression tests for AI-01 Findings A and B.

Copy this file into ``catalog/`` of the tree under test and run::

    python manage.py test catalog.test_irc_offline_regressions -v 2

Every test is a ``SimpleTestCase``: no database is created, no row is written,
no PostgreSQL server is needed. The duplicate-lookup test replaces the model
manager with an in-memory fake that mimics only the query operations
``catalog.duplicates`` uses, so the *shape* of the lookup is what is asserted —
which is exactly where Finding A lived.

Expected results:

* PR #35 ``11149f7`` (before the correction): ``DuplicateLookupBoundTests``
  **fails** — the exact-IRC row is crowded out of the 50-candidate bound by
  name-substring matches with lower primary keys.
* Candidate B ``0d5be25`` and later (correction present, PR #42 ``d66efef``):
  ``DuplicateLookupBoundTests`` **passes**.
* ``SynonymLengthBoundTests`` passes on Candidate B (AI-01's service-level fix).
  The model-level bound (finding N-3) cannot be observed without a database and
  is therefore *not* covered here; ``ai01_findings_probe.py`` covers it.
"""
import types
import unittest
from unittest import mock

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.test import SimpleTestCase

from catalog.duplicates import MAX_DUPLICATE_CANDIDATES, blocking_duplicates, find_duplicates
from catalog.manual_entry import ManualEntryError, validate_synonyms
from catalog.normalization import normalize_search

NAME = 'پاراستامول'
IRC = 'IRC-00051'


class _FakeQuerySet:
    """The subset of a queryset ``catalog.duplicates`` relies on, over a list."""

    def __init__(self, rows):
        self._rows = list(rows)

    # -- chainable, non-filtering -------------------------------------------
    def defer(self, *fields):
        return _FakeQuerySet(self._rows)

    def order_by(self, *fields):
        return _FakeQuerySet(sorted(self._rows, key=lambda row: row.pk))

    # -- filtering ----------------------------------------------------------
    def filter(self, *args, **kwargs):
        rows = self._rows
        for query in args:
            rows = [row for row in rows if _matches_q(row, query)]
        for lookup, value in kwargs.items():
            rows = [row for row in rows if _matches_lookup(row, lookup, value)]
        return _FakeQuerySet(rows)

    def exclude(self, *args, **kwargs):
        rows = self._rows
        for query in args:
            rows = [row for row in rows if not _matches_q(row, query)]
        for lookup, value in kwargs.items():
            rows = [row for row in rows if not _matches_lookup(row, lookup, value)]
        return _FakeQuerySet(rows)

    def __getitem__(self, item):
        return self._rows[item]

    def __iter__(self):
        return iter(self._rows)

    def __len__(self):
        return len(self._rows)


def _matches_q(row, query):
    if not isinstance(query, Q):
        raise AssertionError(f'unsupported filter argument: {query!r}')
    if not query.children:
        return True
    results = []
    for child in query.children:
        if isinstance(child, Q):
            results.append(_matches_q(row, child))
        else:
            lookup, value = child
            results.append(_matches_lookup(row, lookup, value))
    return any(results) if query.connector == 'OR' else all(results)


def _matches_lookup(row, lookup, value):
    if lookup.endswith('__contains'):
        return value in getattr(row, lookup[: -len('__contains')])
    if lookup.endswith('__in'):
        return getattr(row, lookup[: -len('__in')]) in value
    return getattr(row, lookup) == value


def _row(pk, *, irc, name, has_name_in_search_text, manufacturer='سازنده', strength='۵۰۰ mg',
         dosage_form='قرص', package_description='۲۰ عددی'):
    search_text = normalize_search(name) if has_name_in_search_text else normalize_search('چیز دیگر')
    return types.SimpleNamespace(
        pk=pk,
        irc=irc,
        irc_normalized=normalize_search(irc),
        name_fa=name,
        manufacturer=manufacturer,
        strength=strength,
        dosage_form=dosage_form,
        package_description=package_description,
        search_text=search_text,
    )


class DuplicateLookupBoundTests(SimpleTestCase):
    """Finding A: an exact-IRC match must never be crowded out of the bound."""

    def setUp(self):
        # 60 unrelated-by-IRC records whose search text contains the name and
        # whose primary keys are *lower* than the exact-IRC record (pk 51).
        rows = [_row(pk, irc=f'OTHER-{pk:05d}', name=NAME, has_name_in_search_text=True)
                for pk in range(1, 61)]
        rows.append(_row(51, irc=IRC, name='نام دیگر', has_name_in_search_text=False))
        self.rows = rows
        self.fake_model = types.SimpleNamespace(objects=_FakeQuerySet(rows))

    def _find(self):
        values = {'irc': IRC, 'name_fa': NAME, 'manufacturer': 'سازنده',
                  'strength': '۵۰۰ mg', 'dosage_form': 'قرص', 'package_description': '۲۰ عددی'}
        with mock.patch('catalog.duplicates.ProductPresentation', self.fake_model):
            return find_duplicates(values), blocking_duplicates(values)

    def test_exact_irc_match_survives_the_name_cap(self):
        found, blocking = self._find()
        irc_hits = [item for item in found if item['kind'] == 'irc']
        self.assertEqual([item['presentation'].pk for item in irc_hits], [51],
                         'the exact-IRC record must be reported even though 60 '
                         'name matches with lower primary keys precede it')
        # The 50 name matches are identity duplicates and are also blocking;
        # what matters is that the exact-IRC record is among them and is
        # reported under its own kind rather than being hidden entirely.
        assertIn = self.assertIn
        assertIn(51, [item['presentation'].pk for item in blocking])

    def test_the_bound_is_still_enforced(self):
        found, _ = self._find()
        self.assertLessEqual(len(found), MAX_DUPLICATE_CANDIDATES,
                             'the correction must not remove the candidate bound')

    def test_a_name_only_search_reports_no_irc_kind(self):
        values = {'irc': '', 'name_fa': NAME, 'manufacturer': 'سازنده'}
        with mock.patch('catalog.duplicates.ProductPresentation', self.fake_model):
            found = find_duplicates(values)
        self.assertLessEqual(len(found), MAX_DUPLICATE_CANDIDATES)
        self.assertFalse([item for item in found if item['kind'] == 'irc'])


class SynonymLengthBoundTests(SimpleTestCase):
    """Finding B: the normalized synonym must fit the varchar(200) column."""

    def test_two_hundred_ascii_characters_is_accepted(self):
        self.assertEqual(validate_synonyms(['a' * 200]), ['a' * 200])

    def test_two_hundred_and_one_characters_is_refused(self):
        with self.assertRaises(ManualEntryError):
            validate_synonyms(['a' * 201])

    def test_nfkc_expansion_beyond_the_column_is_refused(self):
        # U+FDFA expands to 18 characters under NFKC: 12 of them fit, 13 do not
        # (234 > 200), and a raw-length check alone would accept both.
        self.assertEqual(len(normalize_search('\ufdfa' * 12)), 216)
        with self.assertRaises(ManualEntryError):
            validate_synonyms(['\ufdfa' * 12])
        with self.assertRaises(ManualEntryError):
            validate_synonyms(['\ufdfa' * 13])

    def test_the_bound_is_measured_after_normalization(self):
        # 101 ligatures are 101 raw characters but 202 normalized ones.
        self.assertEqual(len('\ufb01' * 101), 101)
        self.assertEqual(len(normalize_search('\ufb01' * 101)), 202)
        with self.assertRaises(ManualEntryError):
            validate_synonyms(['\ufb01' * 101])


if __name__ == '__main__':
    unittest.main()
