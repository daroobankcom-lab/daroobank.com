#!/usr/bin/env python3
"""Independently test AI-01's two corrections, against the original failing cases.

Finding A — bounded exact-IRC lookup: 50 lower-pk rows whose name contains the
prospective name, plus one exact-IRC row at a higher pk. A single combined query
bounded at 50 can return only the name candidates and lose the exact match.

Finding B — normalized synonym length: ``term_normalized`` is ``varchar(200)``.
NFKC normalisation expands some characters (U+FDFA becomes 18 characters), so a
short raw term can produce an oversized normalized value.

The probe runs on whatever tree it is given, so the same file measures PR #35 and
AI-01's candidate B.
"""
import json
import os
import sys
import traceback

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.core.exceptions import ValidationError  # noqa: E402
from django.db import connections  # noqa: E402

from catalog import manual_entry  # noqa: E402
from catalog.manual_entry import ManualEntryError, create_presentation, validate_synonyms  # noqa: E402
from catalog.models import PresentationSynonym, PresentationRevision, ProductPresentation  # noqa: E402

REASON = 'بررسی اصلاح‌های AI-01'
FILLER_NAME = 'آمپول تست هم‌نام'          # every filler row shares this name substring
EXACT_IRC = 'EXACT-IRC-1'


def data(*, name, irc, manufacturer='سازنده تست', strength='5 mg'):
    return {'name_fa': name, 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': manufacturer,
            'registration_holder': '', 'strength': strength, 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته', 'package_quantity': None, 'package_unit': '',
            'irc': irc, 'source_name': 'فایل تست', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def finding_a():
    """Return the duplicate evidence for a prospective row whose IRC already exists."""
    wipe()
    for index in range(50):
        ProductPresentation.objects.create(
            name_fa=f'{FILLER_NAME} {index}', manufacturer='سازنده پرکننده', strength='5 mg',
            dosage_form='قرص', package_description='بسته', irc=f'FILLER-{index}',
            source_name='فایل تست', source_url='https://example.org/manual')
    exact = ProductPresentation.objects.create(
        name_fa='ردیف با شناسهٔ دقیق', manufacturer='سازنده دقیق', strength='5 mg',
        dosage_form='قرص', package_description='بسته', irc=EXACT_IRC,
        source_name='فایل تست', source_url='https://example.org/manual')
    prospective = data(name=FILLER_NAME, irc=EXACT_IRC, manufacturer='سازنده دقیق')
    found = manual_entry.find_duplicates(prospective)
    kinds = [item['kind'] for item in found]
    exact_pks = [item['presentation'].pk for item in found if item['kind'] == 'irc']
    blocking = manual_entry.blocking_duplicates(prospective)
    return {'candidates_returned': len(found),
            'kinds': {kind: kinds.count(kind) for kind in sorted(set(kinds))},
            'exact_irc_pk_expected': exact.pk,
            'exact_irc_found': exact_pks,
            'blocking_duplicates': len(blocking),
            'exact_match_hidden': exact.pk not in exact_pks}


LIGATURE = '\ufdfa'          # ARABIC LIGATURE SALLALLAHOU ALAYHE WASALLAM -> 18 chars
LIGATURE_EXPANSION = 18


def finding_b():
    cases = {}

    def attempt(label, terms):
        try:
            cleaned = validate_synonyms(terms)
        except ManualEntryError as exc:
            cases[label] = {'result': 'refused by validation', 'error': type(exc).__name__}
            return
        except Exception as exc:  # noqa: BLE001
            cases[label] = {'result': 'validation raised', 'error': f'{type(exc).__name__}: {str(exc)[:90]}'}
            return
        # Validation passed: push it to the database and see what happens there.
        try:
            create_presentation(actor=USER, data=data(name=f'مترادف {label}', irc=f'SYN-{label}'),
                                synonyms=cleaned, reason=REASON)
            stored = list(PresentationSynonym.objects.values_list('term_normalized', flat=True))
            cases[label] = {'result': 'accepted', 'normalized_lengths': [len(v) for v in stored]}
        except ManualEntryError as exc:
            cases[label] = {'result': 'service refused', 'error': f'{type(exc).__name__}: {str(exc)[:90]}'}
        except Exception as exc:  # noqa: BLE001
            cases[label] = {'result': 'database or other error',
                            'error': f'{type(exc).__name__}: {str(exc)[:120]}'}

    attempt('raw_200_plain', ['ا' * 200])
    attempt('raw_201_plain', ['ا' * 201])
    attempt('expansion_12_ligatures', [LIGATURE * 12])            # 12 raw chars -> 216 normalized
    attempt('expansion_11_ligatures', [LIGATURE * 11])            # 11 raw chars -> 198 normalized
    attempt('expansion_100_fi_ligatures', ['\ufb01' * 100])      # 200 normalized, exactly at the limit
    attempt('expansion_101_fi_ligatures', ['\ufb01' * 101])      # 202 normalized, over the limit
    attempt('expansion_200_ligatures', [LIGATURE * 200])          # 3600 normalized
    # A writer that skips the service entirely: does the model bound the value?
    wipe()
    presentation = ProductPresentation.objects.create(
        name_fa='ردیف مترادف مستقیم', manufacturer='سازنده', strength='5 mg', dosage_form='قرص',
        package_description='بسته', irc='SYN-DIRECT', source_name='فایل تست',
        source_url='https://example.org/manual')
    try:
        PresentationSynonym(presentation=presentation, term=LIGATURE * 12).save()
        cases['model_level_direct_write'] = {'result': 'accepted',
                                             'stored_length': len(presentation.synonyms.first().term_normalized)}
    except ManualEntryError as exc:
        cases['model_level_direct_write'] = {'result': 'refused by the service error type',
                                             'error': type(exc).__name__}
    except ValidationError as exc:
        cases['model_level_direct_write'] = {'result': 'refused by the model',
                                             'error': f'ValidationError: {str(exc)[:90]}'}
    except Exception as exc:  # noqa: BLE001
        cases['model_level_direct_write'] = {'result': 'database or other error',
                                             'error': f'{type(exc).__name__}: {str(exc)[:110]}'}
    return {'ligature_expansion_per_char': LIGATURE_EXPANSION, 'cases': cases}


def main():
    global USER
    User.objects.filter(username='ai01-probe').delete()
    USER = User.objects.create_user('ai01-probe', password='probe', is_staff=True, is_superuser=True)
    payload = {'tree': os.environ.get('PROBE_TREE', 'unknown'),
               'django': django.get_version()}
    try:
        payload['finding_a_exact_irc_lookup'] = finding_a()
    except Exception:  # noqa: BLE001
        payload['finding_a_exact_irc_lookup'] = {'error': traceback.format_exc()[-400:]}
    try:
        payload['finding_b_synonym_length'] = finding_b()
    except Exception:  # noqa: BLE001
        payload['finding_b_synonym_length'] = {'error': traceback.format_exc()[-400:]}
    finally:
        wipe()
        connections.close_all()
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
