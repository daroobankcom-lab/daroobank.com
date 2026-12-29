#!/usr/bin/env python3
"""N-3 probe: the normalized synonym bound at the model and at the database.

``term_normalized`` is ``varchar(200)`` and NFKC expands, so a term that fits the
``term`` column can still fail to fit the projection. Every case below gets its own
presentation, because the ``(presentation, term_normalized)`` uniqueness rule would
otherwise turn a length result into a duplicate-key result.
"""
import json
import os
import sys

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.core.exceptions import ValidationError  # noqa: E402
from django.db import DataError, IntegrityError, connection, transaction  # noqa: E402

from catalog.irc_guard import is_synonym_length_violation  # noqa: E402
from catalog.models import PresentationSynonym, ProductPresentation  # noqa: E402
from catalog.normalization import normalize_search  # noqa: E402

RESULTS = []
COUNTER = [0]


def record(name, expected, actual, detail=None):
    RESULTS.append({'scenario': name, 'expected': expected, 'actual': actual,
                    'ok': expected == actual, 'detail': detail})


def reset():
    with connection.cursor() as c:
        c.execute('DELETE FROM catalog_presentationsynonym')
        c.execute('DELETE FROM catalog_ircacknowledgement')
        c.execute('DELETE FROM catalog_ircholder')
        c.execute('DELETE FROM catalog_productpresentation')


def new_presentation():
    COUNTER[0] += 1
    return ProductPresentation.objects.create(
        irc='SYN-%d' % COUNTER[0], name_fa='نام', name_en='', manufacturer='سازنده',
        strength='۵ mg', dosage_form='قرص', package_description='جعبه', source_name='منبع',
        source_url='https://example.test/source', search_text='')


def model_save(term):
    try:
        PresentationSynonym(presentation=new_presentation(), term=term).save()
        return 'saved'
    except ValidationError:
        return 'ValidationError'


def full_clean(term):
    try:
        PresentationSynonym(presentation=new_presentation(), term=term).full_clean()
        return 'clean'
    except ValidationError as exc:
        return 'length' if 'term' in exc.message_dict else 'other'


def raw_insert(term, normalized=''):
    presentation = new_presentation()
    try:
        with transaction.atomic(), connection.cursor() as c:
            c.execute('INSERT INTO catalog_presentationsynonym (presentation_id, term, term_normalized) '
                      'VALUES (%s, %s, %s)', [presentation.pk, term, normalized])
        with connection.cursor() as c:
            c.execute('SELECT term_normalized FROM catalog_presentationsynonym WHERE presentation_id = %s',
                      [presentation.pk])
            return ('stored', c.fetchone()[0])
    except IntegrityError as exc:
        return ('refused', 'length' if is_synonym_length_violation(exc) else type(exc).__name__)
    except DataError as exc:
        # The ``term`` column itself is varchar(200): a raw writer cannot even
        # hand the trigger a 201-character term.
        return ('refused', 'term-column' if '200' in str(exc) else type(exc).__name__)


def bulk_insert(term):
    presentation = new_presentation()
    try:
        with transaction.atomic():
            PresentationSynonym.objects.bulk_create(
                [PresentationSynonym(presentation=presentation, term=term, term_normalized='')])
        with connection.cursor() as c:
            c.execute('SELECT term_normalized FROM catalog_presentationsynonym WHERE presentation_id = %s',
                      [presentation.pk])
            return ('stored', c.fetchone()[0])
    except IntegrityError as exc:
        return ('refused', 'length' if is_synonym_length_violation(exc) else type(exc).__name__)
    except DataError as exc:
        # The ``term`` column itself is varchar(200): a raw writer cannot even
        # hand the trigger a 201-character term.
        return ('refused', 'term-column' if '200' in str(exc) else type(exc).__name__)


def main():
    reset()
    cases = [
        ('plain_200', 'a' * 200),
        ('plain_201', 'a' * 201),
        ('ligature_fdfa_11', '\ufdfa' * 11),
        ('ligature_fdfa_12', '\ufdfa' * 12),
        ('fi_ligature_100', '\ufb01' * 100),
        ('fi_ligature_101', '\ufb01' * 101),
    ]
    for name, term in cases:
        normalized = normalize_search(term)
        over = len(normalized) > 200
        record(f's_model_save_{name}_normalized_{len(normalized)}',
               'ValidationError' if over else 'saved', model_save(term))
        record(f's_full_clean_{name}', 'length' if over else 'clean', full_clean(term))
        raw = raw_insert(term)
        record(f's_raw_insert_{name}', 'refused' if over else 'stored', raw[0], raw[1])
        bulk = bulk_insert(term)
        record(f's_bulk_insert_{name}', 'refused' if over else 'stored', bulk[0], bulk[1])

    # The ORM stores exactly the normalized value, never the raw term.
    saved = PresentationSynonym(presentation=new_presentation(), term='  IRC  00١2  ')
    saved.save()
    record('s_model_derives_projection', normalize_search('  IRC  00١2  '), saved.term_normalized)

    # A raw writer cannot store a stale projection either (N-3 guard reuses N-1's normalizer).
    stored = raw_insert('RAW  SYN', 'stale-and-wrong')
    record('s_raw_projection_derived', normalize_search('RAW  SYN'),
           stored[1] if stored[0] == 'stored' else stored)

    print(json.dumps({'scenarios': RESULTS,
                      'passed': sum(1 for r in RESULTS if r['ok']),
                      'total': len(RESULTS)}, ensure_ascii=False, indent=1))
    return 0 if all(r['ok'] for r in RESULTS) else 1


if __name__ == '__main__':
    sys.exit(main())
