#!/usr/bin/env python3
"""Probe the parts of the acknowledgement protocol a green suite can hide.

Each question is answered by the database, not by an assertion:

A. Is an unacknowledged second claim refused, and by which named constraint?
B. Once the original claim is gone, does the remaining *acknowledged* claim still protect
   the code from a new unacknowledged writer — or does the partial index alone decide?
C. Can a presentation that carries evidence be deleted?
D. Can the evidence row be edited or deleted directly?
E. Can the database session user remove an acknowledgement token with plain SQL — i.e. is
   the exemption something the runtime role could hand itself? (It can. That is the trust
   boundary, stated as a measurement rather than as a claim.)

Run against a freshly created, migrated database: the evidence table is append-only, so a
reused database would refuse the probe's own setup. Every write is deliberate; some are
expected to fail.

    DAROOBANK_DEBUG=1 POSTGRES_*... PYTHONPATH=<tree> python protocol_probe.py
"""
import json
import os
import uuid

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import Permission  # noqa: E402
from django.contrib.auth import get_user_model  # noqa: E402
from django.db import IntegrityError, connection, transaction  # noqa: E402

from catalog.manual_entry import DuplicateAcknowledgementRequired, create_presentation  # noqa: E402
from catalog.models import ProductPresentation  # noqa: E402

ROW = dict(manufacturer='سازنده', strength='10 mg', dosage_form='قرص',
           package_description='جعبه', source_name='منبع', source_url='https://example.org/probe')
DATA = dict(ROW, name_fa='دارو', name_en='Drug', generic_name_fa='دارو', generic_name_en='Drug',
            brand_name='', active_ingredients='ماده', registration_holder='دارنده', route='خوراکی',
            package_quantity=__import__('decimal').Decimal('10'), package_unit='عدد', irc='',
            verified_at=None, published=False)


def constraint_of(exc):
    diag = getattr(getattr(exc, '__cause__', None), 'diag', None)
    return getattr(diag, 'constraint_name', None)


def claims(code):
    with connection.cursor() as cursor:
        cursor.execute("""SELECT p.id, h.ack_token FROM catalog_ircholder h
                            JOIN catalog_productpresentation p ON p.id = h.presentation_id
                           WHERE h.irc_normalized = %s ORDER BY p.id""", [code])
        return [{'presentation': row[0], 'ack_token': (row[1] or '')[:12]} for row in cursor.fetchall()]


def evidence(code):
    with connection.cursor() as cursor:
        cursor.execute("""SELECT id, presentation_id, actor, txid, duplicate_of
                            FROM catalog_ircacknowledgement WHERE irc_normalized = %s ORDER BY id""",
                       [code])
        return [dict(zip(('id', 'presentation', 'actor', 'txid', 'duplicate_of'), row))
                for row in cursor.fetchall()]


def main():
    tag = uuid.uuid4().hex[:6]
    code = 'probe-' + tag
    out = {'irc': code}
    User = get_user_model()
    actor, _ = User.objects.get_or_create(username='protocol-auditor-' + tag)
    actor.is_staff = True
    actor.save()
    actor.user_permissions.add(*Permission.objects.filter(
        content_type__app_label='catalog',
        codename__in=('view_productpresentation', 'add_productpresentation',
                      'change_productpresentation')))

    # A. first claim, then an unacknowledged second claim through the ORM.
    first = ProductPresentation.objects.create(irc=code, name_fa='دارو ۱', name_en='Drug 1', **ROW)
    try:
        ProductPresentation.objects.create(irc=code, name_fa='دارو ۲', name_en='Drug 2', **ROW)
        out['A_unacknowledged_second_claim'] = 'WRITTEN (the guard did not refuse)'
    except IntegrityError as exc:
        out['A_unacknowledged_second_claim'] = f'refused by {constraint_of(exc)}'
    # ... and through the service, which must translate the same refusal.
    try:
        create_presentation(actor=actor, data=dict(DATA, irc=code, name_fa='دارو ۳'), reason='probe')
        out['A2_service_unacknowledged'] = 'WRITTEN (service did not refuse)'
    except DuplicateAcknowledgementRequired:
        out['A2_service_unacknowledged'] = 'refused with DuplicateAcknowledgementRequired'
    # The acknowledged duplicate the rest of the probe needs.
    second = create_presentation(actor=actor, data=dict(DATA, irc=code, name_fa='دارو ۲'),
                                 reason='probe: acknowledged duplicate', acknowledge_duplicates=True)
    out['claims_after_acknowledgement'] = claims(code)
    out['evidence_after_acknowledgement'] = evidence(code)

    # B. Delete the original claim (no evidence, no revision), then try a new writer.
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute('DELETE FROM catalog_productpresentation WHERE id = %s', [first.pk])
        out['B_delete_original'] = 'allowed'
    except IntegrityError as exc:
        out['B_delete_original'] = f'refused by {constraint_of(exc)}'
    try:
        with transaction.atomic():
            third = ProductPresentation.objects.create(irc=code, name_fa='دارو ۴', **ROW)
        out['B_third_claim_after_original_gone'] = f'WRITTEN (presentation {third.pk})'
    except IntegrityError as exc:
        out['B_third_claim_after_original_gone'] = f'refused by {constraint_of(exc)}'
    out['claims_after_third_attempt'] = claims(code)

    # C. Can the row that carries the evidence be deleted?
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute('DELETE FROM catalog_productpresentation WHERE id = %s', [second.pk])
        out['C_delete_acknowledged_row'] = 'DELETED (evidence did not protect its subject)'
    except IntegrityError as exc:
        out['C_delete_acknowledged_row'] = f'refused by {constraint_of(exc)}'

    # D. Direct writes to the evidence table.
    for label, sql, params in (
            ('update', 'UPDATE catalog_ircacknowledgement SET actor = %s WHERE irc_normalized = %s',
             ['tampered', code]),
            ('delete', 'DELETE FROM catalog_ircacknowledgement WHERE irc_normalized = %s', [code])):
        try:
            with transaction.atomic(), connection.cursor() as cursor:
                cursor.execute(sql, params)
            out['D_evidence_' + label] = 'ALLOWED (the append-only claim is false)'
        except IntegrityError as exc:
            out['D_evidence_' + label] = f'refused by {constraint_of(exc)}'

    # E. Can the session remove the exemption with plain SQL? (Inside the trust boundary.)
    try:
        with transaction.atomic(), connection.cursor() as cursor:
            cursor.execute("""UPDATE catalog_ircholder SET ack_token = NULL
                               WHERE presentation_id = %s""", [second.pk])
            cursor.execute('SELECT count(*) FROM catalog_ircholder WHERE irc_normalized = %s '
                           'AND ack_token IS NULL', [code])
            null_tokens = cursor.fetchone()[0]
        out['E_clear_token_with_sql'] = f'allowed; {null_tokens} unacknowledged claim(s) now'
    except IntegrityError as exc:
        out['E_clear_token_with_sql'] = (
            f'refused by {constraint_of(exc)}: clearing it would leave two unacknowledged claims')

    # F. The documented bypass: any session that can set the setting can admit a duplicate.
    bypass_code = 'probe-bypass-' + tag
    insert = """INSERT INTO catalog_productpresentation
                    (irc, irc_normalized, name_fa, name_en, manufacturer, strength, dosage_form,
                     package_description, source_name, source_url, published, search_text,
                     synonyms_text, active_ingredients, brand_name, generic_name_en,
                     generic_name_fa, package_unit, registration_holder, route)
                VALUES (%s, '', %s, 'Bypass', 'سازنده', '10 mg', 'قرص', 'جعبه', 'منبع',
                        'https://example.org/probe', false, '', '', 'ماده', '', 'Bypass', 'دور زدن',
                        'عدد', 'دارنده', 'خوراکی')"""
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('daroobank.irc_ack', 'hand-written-token', true)")
            cursor.execute(insert, [bypass_code, 'دور زدن'])
            cursor.execute(insert, [bypass_code, 'دور زدن ۲'])
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute("SELECT count(*) FROM catalog_ircacknowledgement WHERE irc_normalized = %s",
                       [bypass_code])
        out['F_hand_written_setting'] = (f'admitted a duplicate and wrote '
                                         f'{cursor.fetchone()[0]} evidence row(s); '
                                         f'the evidence names the session user, not the caller')

    out['final_claims'] = claims(code)
    out['final_evidence'] = evidence(code)
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))


if __name__ == '__main__':
    main()
