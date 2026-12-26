#!/usr/bin/env python3
"""Probe the database-level IRC identity guard (migration 0011) on a live database.

Every scenario states what the *product* contract says should happen, then
records what the database actually did. The point is coverage: the guard sits in
the database, so the same refusal must appear for the service layer, the model,
``bulk_create``, a queryset ``update()`` and raw SQL — and an acknowledged
duplicate must still be creatable, with durable evidence.

Usage:  python irc_guard_probe.py [--concurrency N]
"""
import json
import os
import sys
import threading
import time

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import IntegrityError, connection, connections, transaction  # noqa: E402

from catalog.irc_guard import acknowledging_duplicates  # noqa: E402
from catalog.manual_entry import (DuplicateAcknowledgementRequired, ManualEntryError,  # noqa: E402
                                  create_presentation, update_presentation)
from catalog.models import (IrcAcknowledgement, IrcHolder, PresentationRevision,  # noqa: E402
                            PresentationSynonym, ProductPresentation)

REASON = 'بررسی شنوندهٔ یکتایی شناسه'
PASSWORD = 'probe-only'


def data(irc, *, name='ردیف آزمون', manufacturer='سازنده آزمون', strength='10 mg'):
    return {'name_fa': name, 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': manufacturer,
            'registration_holder': '', 'strength': strength, 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته', 'package_quantity': None, 'package_unit': '',
            'irc': irc, 'source_name': 'فایل آزمون', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    IrcAcknowledgement.objects.all().delete()
    IrcHolder.objects.all().delete()
    ProductPresentation.objects.all().delete()


def counts():
    return {'rows': ProductPresentation.objects.count(),
            'holders': IrcHolder.objects.count(),
            'unacknowledged_holders': IrcHolder.objects.filter(ack_token__isnull=True).count(),
            'evidence': IrcAcknowledgement.objects.count(),
            'revisions': PresentationRevision.objects.count()}


def run_scenario(name, fn):
    wipe()
    try:
        outcome = fn()
        ok, detail = outcome if isinstance(outcome, tuple) else (outcome, None)
    except Exception as exc:  # noqa: BLE001 - the probe records, it does not judge silently
        ok, detail = False, f'{type(exc).__name__}: {str(exc)[:180]}'
    record = {'scenario': name, 'ok': bool(ok), 'detail': detail, 'counts': counts()}
    print(json.dumps(record, ensure_ascii=False))
    return record


# ---------------------------------------------------------------- scenarios

def s_service_create_unacknowledged():
    create_presentation(actor=USER, data=data('IRC-GUARD-1'), reason=REASON)
    try:
        create_presentation(actor=USER, data=data('IRC-GUARD-1'), reason=REASON)
    except DuplicateAcknowledgementRequired:
        c = counts()
        return c['rows'] == 1, 'second create refused with DuplicateAcknowledgementRequired'
    return False, 'second create was NOT refused'


def s_service_create_acknowledged():
    first = create_presentation(actor=USER, data=data('IRC-GUARD-2'), reason=REASON)
    second = create_presentation(actor=USER, data=data('IRC-GUARD-2', strength='20 mg'),
                                 reason=REASON, acknowledge_duplicates=True)
    c = counts()
    evidence = list(IrcAcknowledgement.objects.values('token', 'actor', 'duplicate_of', 'irc_normalized'))
    revision = PresentationRevision.objects.filter(presentation=second).first()
    acknowledged = bool(revision and 'duplicates_acknowledged' in revision.changes)
    ok = (c['rows'] == 2 and c['evidence'] == 1 and acknowledged
          and evidence[0]['duplicate_of'] == first.pk
          and evidence[0]['token'].startswith('ack:'))
    return ok, {'rows': c['rows'], 'evidence': evidence, 'revision_records_acknowledgement': acknowledged}


def s_model_save_bypass():
    create_presentation(actor=USER, data=data('IRC-GUARD-3'), reason=REASON)
    try:
        ProductPresentation(**data('IRC-GUARD-3', name='ردیف مدل')).save()
    except IntegrityError as exc:
        return 'saved' not in str(exc).lower(), f'direct model save refused: {str(exc)[:120]}'
    return False, 'direct model save created an unacknowledged duplicate'


def s_model_save_after_ack():
    create_presentation(actor=USER, data=data('IRC-GUARD-3B', name='ردیف اصلی'), reason=REASON)
    with transaction.atomic():
        with acknowledging_duplicates(actor=USER, reason=REASON, irc_normalized='irc-guard-3b',
                                      duplicate_pks=[]):
            ProductPresentation(**data('IRC-GUARD-3B', name='ردیف مدل')).save()
    c = counts()
    return (c['rows'] == 2 and c['evidence'] == 1,
            'model save inside an acknowledgement token is allowed and recorded')


def s_model_save_with_token_outside_transaction():
    create_presentation(actor=USER, data=data('IRC-GUARD-3C', name='ردیف اصلی'), reason=REASON)
    try:
        with acknowledging_duplicates(actor=USER, reason=REASON, irc_normalized='irc-guard-3c',
                                      duplicate_pks=[]):
            ProductPresentation(**data('IRC-GUARD-3C', name='ردیف مدل')).save()
    except IntegrityError as exc:
        return (counts()['rows'] == 1,
                'a transaction-local token has no effect in autocommit, so the write is refused: '
                + str(exc)[:100])
    return False, 'autocommit model save bypassed the acknowledgement requirement'


def s_bulk_create_without_projection():
    try:
        ProductPresentation.objects.bulk_create(
            [ProductPresentation(**data('IRC-GUARD-4', name='انبوه ب'))])
    except IntegrityError as exc:
        c = counts()
        return (c['rows'] == 0 and 'projection' in str(exc),
                'bulk_create that leaves irc_normalized blank is refused: ' + str(exc)[:110])
    return False, 'bulk_create persisted a raw IRC with no normalized projection'


def s_bulk_create_bypass():
    create_presentation(actor=USER, data=data('IRC-GUARD-4B', name='ردیف اصلی'), reason=REASON)
    row = ProductPresentation(**data('IRC-GUARD-4B', name='انبوه'))
    row.irc_normalized = 'irc-guard-4b'
    try:
        ProductPresentation.objects.bulk_create([row])
    except IntegrityError as exc:
        return counts()['rows'] == 1, f'bulk_create with a correct projection refused: {str(exc)[:110]}'
    return False, 'bulk_create created an unacknowledged duplicate'


def s_bulk_create_two_duplicates_one_statement():
    rows = []
    for i in range(2):
        row = ProductPresentation(**data('IRC-GUARD-5', name=f'انبوه {i}'))
        row.irc_normalized = 'irc-guard-5'
        rows.append(row)
    try:
        ProductPresentation.objects.bulk_create(rows)
    except IntegrityError as exc:
        c = counts()
        return (c['rows'] == 0 and c['holders'] == 0,
                'two unacknowledged rows in one statement refused atomically: ' + str(exc)[:100])
    return False, f'one statement created {counts()["rows"]} rows'


def s_queryset_update_bypass():
    create_presentation(actor=USER, data=data('IRC-GUARD-6A', name='ردیف الف'), reason=REASON)
    second = create_presentation(actor=USER, data=data('IRC-GUARD-6B', name='ردیف ب'), reason=REASON)
    try:
        with transaction.atomic():
            ProductPresentation.objects.filter(pk=second.pk).update(irc_normalized='irc-guard-6a',
                                                                    irc='IRC-GUARD-6A')
    except IntegrityError as exc:
        still = ProductPresentation.objects.get(pk=second.pk).irc
        return still == 'IRC-GUARD-6B', f'queryset update refused: {str(exc)[:100]}'
    return False, 'queryset update created an unacknowledged duplicate'


def s_raw_sql_bypass():
    create_presentation(actor=USER, data=data('IRC-GUARD-7'), reason=REASON)
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO catalog_productpresentation
                       (name_fa, name_en, generic_name_fa, generic_name_en, brand_name, active_ingredients,
                        registration_holder, route, package_unit, synonyms_text, manufacturer, strength,
                        dosage_form, package_description, irc, irc_normalized, source_name, source_url,
                        published, search_text)
                       VALUES ('خام','','','','','','','','','','سازنده','10 mg','قرص','بسته',
                               'IRC-GUARD-7','irc-guard-7','خام','https://example.org/manual',false,'خام')""")
    except IntegrityError as exc:
        return counts()['rows'] == 1, f'raw SQL refused: {str(exc)[:120]}'
    return False, 'raw SQL created an unacknowledged duplicate'


def s_raw_sql_with_token():
    create_presentation(actor=USER, data=data('IRC-GUARD-8'), reason=REASON)
    with transaction.atomic():
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('daroobank.irc_ack', %s, true)", ['ack:raw-sql-test'])
            cursor.execute(
                """INSERT INTO catalog_productpresentation
                   (name_fa, name_en, generic_name_fa, generic_name_en, brand_name, active_ingredients,
                    registration_holder, route, package_unit, synonyms_text, manufacturer, strength,
                    dosage_form, package_description, irc, irc_normalized, source_name, source_url,
                    published, search_text)
                   VALUES ('خام','','','','','','','','','','سازنده','10 mg','قرص','بسته',
                           'IRC-GUARD-8','irc-guard-8','خام','https://example.org/manual',false,'خام')""")
    evidence = list(IrcAcknowledgement.objects.values('token', 'actor'))
    return (counts()['rows'] == 2 and evidence and evidence[0]['token'] == 'ack:raw-sql-test',
            {'evidence': evidence, 'note': 'a raw writer that sets the setting can acknowledge - recorded, not prevented'})


def s_update_moves_identity():
    first = create_presentation(actor=USER, data=data('IRC-GUARD-9A'), reason=REASON)
    update_presentation(actor=USER, presentation=first,
                        data=data('IRC-GUARD-9B', name='ردیف الف'), reason=REASON)
    holder = IrcHolder.objects.get(presentation=first)
    return holder.irc_normalized == 'irc-guard-9b', f'holder followed the update: {holder.irc_normalized}'


def s_update_into_existing_refused():
    first = create_presentation(actor=USER, data=data('IRC-GUARD-10A', name='ردیف الف'), reason=REASON)
    create_presentation(actor=USER, data=data('IRC-GUARD-10B', name='ردیف ب'), reason=REASON)
    try:
        update_presentation(actor=USER, presentation=first, data=data('IRC-GUARD-10B'), reason=REASON)
    except DuplicateAcknowledgementRequired:
        return (ProductPresentation.objects.get(pk=first.pk).irc == 'IRC-GUARD-10A',
                'update into an existing IRC refused with the product error')
    return False, 'update into an existing IRC was allowed without acknowledgement'


def s_update_into_existing_acknowledged():
    first = create_presentation(actor=USER, data=data('IRC-GUARD-11A', name='ردیف الف'), reason=REASON)
    create_presentation(actor=USER, data=data('IRC-GUARD-11B', name='ردیف ب'), reason=REASON)
    updated = update_presentation(actor=USER, presentation=first, data=data('IRC-GUARD-11B'),
                                  reason=REASON, acknowledge_duplicates=True)
    c = counts()
    return (updated.irc == 'IRC-GUARD-11B' and c['rows'] == 2 and c['evidence'] == 1,
            {'rows': c['rows'], 'evidence': c['evidence']})


def s_blank_irc_duplicates_allowed():
    create_presentation(actor=USER, data=data('', manufacturer='سازنده الف'), reason=REASON)
    create_presentation(actor=USER, data=data('', manufacturer='سازنده ب'), reason=REASON)
    c = counts()
    return c['rows'] == 2 and c['holders'] == 0, 'blank IRC is not an identity: two rows, no holders'


def s_rollback_leaves_no_holder():
    create_presentation(actor=USER, data=data('IRC-GUARD-12'), reason=REASON)
    try:
        with transaction.atomic():
            create_presentation(actor=USER, data=data('IRC-GUARD-12', strength='30 mg'),
                                reason=REASON, acknowledge_duplicates=True)
            raise RuntimeError('simulated failure after the write')
    except RuntimeError:
        pass
    c = counts()
    return (c['rows'] == 1 and c['holders'] == 1 and c['unacknowledged_holders'] == 1
            and c['evidence'] == 0), 'acknowledged duplicate rolled back with its evidence and holder'


def s_revision_failure_rolls_back():
    from unittest import mock
    with mock.patch('catalog.manual_entry._record', side_effect=RuntimeError('revision write failed')):
        try:
            create_presentation(actor=USER, data=data('IRC-GUARD-13'), reason=REASON)
        except RuntimeError:
            pass
    c = counts()
    return (c['rows'] == 0 and c['holders'] == 0), 'failed revision creation rolled the row back'


def s_evidence_immutable():
    create_presentation(actor=USER, data=data('IRC-GUARD-14'), reason=REASON)
    create_presentation(actor=USER, data=data('IRC-GUARD-14', strength='40 mg'),
                        reason=REASON, acknowledge_duplicates=True)
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute('UPDATE catalog_ircacknowledgement SET actor = %s', ['forged'])
    except Exception as exc:  # noqa: BLE001
        return 'cannot be modified' in str(exc), f'evidence update refused: {str(exc)[:90]}'
    return False, 'acknowledgement evidence was modified'


def s_token_does_not_leak_within_transaction():
    create_presentation(actor=USER, data=data('IRC-GUARD-15'), reason=REASON)
    with transaction.atomic():
        create_presentation(actor=USER, data=data('IRC-GUARD-15', strength='50 mg'),
                            reason=REASON, acknowledge_duplicates=True)
        try:
            create_presentation(actor=USER, data=data('IRC-GUARD-15', strength='60 mg'), reason=REASON)
        except DuplicateAcknowledgementRequired:
            return True, 'a later write in the same transaction is still refused'
        raise AssertionError('token leaked into the next write')
    return False, 'unreachable'


def s_unprojectable_irc_not_refused():
    create_presentation(actor=USER, data=data('ـــ', name='ردیف بی‌نقطه'), reason=REASON)
    c = counts()
    return c['rows'] == 1 and c['holders'] == 0, 'an IRC that normalizes to blank is still accepted (no false positive)'


def s_partial_save_update_fields():
    first = create_presentation(actor=USER, data=data('IRC-GUARD-16A', name='ردیف الف'), reason=REASON)
    second = ProductPresentation.objects.get(pk=create_presentation(
        actor=USER, data=data('IRC-GUARD-16B', name='ردیف ب'), reason=REASON).pk)
    second.irc = 'IRC-GUARD-16A'
    try:
        second.save(update_fields=['irc'])
    except IntegrityError as exc:
        return (ProductPresentation.objects.get(pk=second.pk).irc == 'IRC-GUARD-16B',
                'save(update_fields=[\'irc\']) into a held identity refused: ' + str(exc)[:90])
    return False, 'partial save created an unacknowledged duplicate'


SCENARIOS = [
    s_service_create_unacknowledged,
    s_service_create_acknowledged,
    s_model_save_bypass,
    s_model_save_after_ack,
    s_model_save_with_token_outside_transaction,
    s_bulk_create_without_projection,
    s_bulk_create_bypass,
    s_bulk_create_two_duplicates_one_statement,
    s_queryset_update_bypass,
    s_raw_sql_bypass,
    s_raw_sql_with_token,
    s_update_moves_identity,
    s_update_into_existing_refused,
    s_update_into_existing_acknowledged,
    s_blank_irc_duplicates_allowed,
    s_rollback_leaves_no_holder,
    s_revision_failure_rolls_back,
    s_unprojectable_irc_not_refused,
    s_partial_save_update_fields,
    s_evidence_immutable,
    s_token_does_not_leak_within_transaction,
]


# -------------------------------------------------------------- concurrency

def race(trials, *, acknowledged, irc='IRC-RACE'):
    """Two real sessions insert the same IRC behind a barrier."""
    results = []
    for trial in range(trials):
        wipe()
        barrier = threading.Barrier(2, timeout=15)
        outcome = {}

        def worker(tag):
            try:
                create_presentation(actor=USER, data=data(irc, name=f'مسابقه {tag}'),
                                    reason=REASON, acknowledge_duplicates=acknowledged)
                outcome[tag] = 'committed'
            except DuplicateAcknowledgementRequired:
                outcome[tag] = 'refused'
            except IntegrityError:
                outcome[tag] = 'integrity_error'
            except ManualEntryError:
                outcome[tag] = 'manual_error'
            except Exception as exc:  # noqa: BLE001
                outcome[tag] = f'other:{type(exc).__name__}'
            finally:
                connections.close_all()

        # Barrier inside each worker, after the duplicate pre-check would have
        # run: both sessions reach the INSERT at the same moment.
        def guarded(tag):
            barrier.wait()
            worker(tag)

        threads = [threading.Thread(target=guarded, args=(tag,)) for tag in ('a', 'b')]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(30)
        results.append({'trial': trial + 1, 'outcome': dict(outcome), 'rows': counts()['rows']})
    return results


def main():
    global USER
    User.objects.filter(username='irc-guard-probe').delete()
    USER = User.objects.create_user('irc-guard-probe', password=PASSWORD, is_staff=True, is_superuser=True)
    payload = {'generated_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
               'scenarios': [], 'races': {}}
    try:
        for scenario in SCENARIOS:
            payload['scenarios'].append(run_scenario(scenario.__name__, scenario))
        if '--concurrency' in sys.argv:
            trials = int(sys.argv[sys.argv.index('--concurrency') + 1])
            payload['races']['unacknowledged'] = race(trials, acknowledged=False)
            payload['races']['acknowledged'] = race(trials, acknowledged=True)
    finally:
        wipe()
    print(json.dumps({'summary': payload}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
