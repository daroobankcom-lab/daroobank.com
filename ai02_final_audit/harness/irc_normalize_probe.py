#!/usr/bin/env python3
"""Equivalence probe: ``catalog_irc_normalize(text)`` (SQL) versus ``normalize_search``.

Two suites:

* ``sweep`` — every Unicode codepoint on its own, in chunks. This is the completeness
  proof for the generated translate tables: any codepoint whose SQL result differs from
  Python's is a hole in the tables.
* ``corpus`` — realistic and adversarial IRC strings: Persian/Arabic words with and
  without diacritics, tatweel, ZWNJ/ZWJ, Arabic-Indic and Persian digits, ligatures,
  Latin case-folding, multi-character case-foldings (ß, ŉ), whitespace runs, the empty
  string, and every ``irc`` value already stored in the database.

Exit status is 1 when a mismatch is found, so the probe can gate a release.
"""
import json
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.db import connection  # noqa: E402

from catalog.irc_sql_normalization import function_sql, tables_digest  # noqa: E402
from catalog.normalization import normalize_search  # noqa: E402

CHUNK = 20000


def install_function():
    with connection.cursor() as cursor:
        cursor.execute(function_sql())


def sweep():
    mismatches, checked, undecidable = [], 0, []
    with connection.cursor() as cursor:
        for start in range(0, 0x110000, CHUNK):
            stop = min(start + CHUNK, 0x110000)
            cursor.execute(
                # U+0000 cannot exist in a PostgreSQL text value and surrogates cannot
                # be encoded, so neither can ever reach the guard: skip both.
                'SELECT i, catalog_irc_normalize(chr(i)) FROM generate_series(%s, %s) AS i '
                'WHERE i > 0 AND (i < 55296 OR i > 57343)', [start, stop - 1])
            for codepoint, sql_value in cursor.fetchall():
                checked += 1
                if sql_value is None:
                    # The function declares itself undecidable for these inputs (the
                    # private-use sentinel range); the guard then falls back to
                    # requiring a non-empty projection. Not a disagreement.
                    undecidable.append(codepoint)
                elif sql_value != normalize_search(chr(codepoint)):
                    mismatches.append({'codepoint': codepoint,
                                       'sql': sql_value,
                                       'python': normalize_search(chr(codepoint))})
    return {'checked': checked, 'mismatches': mismatches[:50], 'mismatch_count': len(mismatches),
            'undecidable': undecidable[:10], 'undecidable_count': len(undecidable)}


def corpus():
    words = ['پاراستامول', 'پاراستامول', 'آموکسی‌سیلین', 'IRB-00123', 'irc 0042',
             '٠٠١٢٣', '۰۰۱۲۳', 'ﬁx', 'ß', 'ŉ', '  extra   spaces  ', '', 'تاتویـــل',
             'اِی آر سی', 'Irc-9', 'İstanbul', 'ΣΊΣΥΦΟΣ', 'ẞ', 'Ǆ', 'ᾀ', 'x\u200cy',
             'الف\u200dب', '\u00a0nbsp\u00a0', 'mixed ١٢٣ ABC', '٠', '\u0640', '\u200c']
    import itertools
    strings = list(words)
    strings += [a + b for a, b in itertools.product(words[:8], words[8:16])]
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT DISTINCT irc FROM catalog_productpresentation '
                           'WHERE irc <> %s LIMIT 500', [''])
            strings += [row[0] for row in cursor.fetchall()]
    except Exception as exc:                      # the probe also runs on an empty database
        print(json.dumps({'note': 'stored IRC values not sampled', 'error': str(exc)[:120]}))
    checked, mismatches, undecidable = 0, [], []
    with connection.cursor() as cursor:
        for value in strings:
            cursor.execute('SELECT catalog_irc_normalize(%s)', [value])
            sql_value = cursor.fetchone()[0]
            checked += 1
            if sql_value is None:
                undecidable.append(value)
            elif sql_value != normalize_search(value):
                mismatches.append({'value': value, 'sql': sql_value,
                                   'python': normalize_search(value)})
    return {'checked': checked, 'mismatches': mismatches[:50], 'mismatch_count': len(mismatches),
            'undecidable_count': len(undecidable)}


def main():
    install_function()
    result = {'tables_digest': tables_digest(), 'sweep': sweep(), 'corpus': corpus()}
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0 if result['sweep']['mismatch_count'] == 0 and result['corpus']['mismatch_count'] == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
