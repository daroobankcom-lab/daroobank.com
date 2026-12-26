#!/usr/bin/env python3
"""AI-02 writer-path probes for paths the main race harness does not cover.

  H  projection repair (catalog.projection_repair.apply_projection) recomputes
     irc_normalized under a row lock with no duplicate check
  I  update vs update: two sessions move two different rows onto the same IRC
  E1 the session-scoped CSV confirm lock, same session key (the documented case)
  E2 the same lock statement, two different session keys (cross-session)

Each probe reports what the database actually contains afterwards, with
xmin/commit timestamps where a row is involved.
"""
import json
import os
import threading
import time

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connection, connections, transaction  # noqa: E402

from catalog import projection_repair  # noqa: E402
from catalog.manual_entry import create_presentation, import_rows, update_presentation  # noqa: E402
from catalog.manual_views import IMPORT_CONFIRM_LOCK, IMPORT_CONFIRM_LOCK_SCOPE  # noqa: E402
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

REASON = 'بررسی مسیر نوشتن'
IRC = 'RACE-IRC-1'
DATA = {'name_fa': 'داروی هم‌زمان', 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
        'brand_name': '', 'active_ingredients': '', 'manufacturer': 'سازنده فرضی',
        'registration_holder': '', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': '',
        'package_description': 'بسته ۱۰ عددی', 'package_quantity': None, 'package_unit': '',
        'irc': IRC, 'source_name': 'فایل مدیر',
        'source_url': 'https://example.org/manual', 'verified_at': None, 'published': False}
ROW = {'source_record_id': '1', 'name_fa': 'داروی هم‌زمان', 'name_en': '',
       'manufacturer': 'سازنده فرضی', 'strength': '10 mg', 'dosage_form': 'قرص',
       'package_description': 'بسته ۱۰ عددی', 'irc': IRC}


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def rows_with(normalized=IRC.lower()):
    with connection.cursor() as c:
        c.execute("""SELECT id, irc, irc_normalized, xmin::text,
                            to_char(pg_xact_commit_timestamp(xmin), 'HH24:MI:SS.US')
                     FROM catalog_productpresentation WHERE irc_normalized = %s ORDER BY id""",
                  [normalized])
        return [{'id': r[0], 'irc': r[1], 'irc_normalized': r[2], 'xmin': r[3], 'commit_ts': r[4]}
                for r in c.fetchall()]


def probe_h(user):
    """A stale projection repaired into a duplicate, with no duplicate check."""
    wipe()
    first = create_presentation(actor=user, data=dict(DATA), reason=REASON)
    second = create_presentation(actor=user, data={**DATA, 'irc': 'STALE-RAW'},
                                 reason=REASON, acknowledge_duplicates=True)
    # Simulate the legacy state the repair tool exists for: raw IRC already equals
    # the target value while the derived projection is empty/stale.
    with connection.cursor() as c:
        c.execute("UPDATE catalog_productpresentation SET irc = %s, search_text = %s, "
                  "irc_normalized = '' WHERE id = %s", [IRC, 'stale', second.pk])
    before = rows_with()
    preview = projection_repair.preview_projection(presentation_id=second.pk)
    applied = None
    error = None
    if preview.get('status') == 'needs_repair':
        try:
            applied = projection_repair.apply_projection(
                presentation_id=second.pk, token=preview['token'], synthetic_confirmed=True)
        except Exception as exc:
            error = f'{type(exc).__name__}: {exc}'
    return {'first_pk': first.pk, 'second_pk': second.pk,
            'preview_status': preview.get('status'), 'preview_fields': preview.get('fields'),
            'applied': applied, 'error': error,
            'rows_sharing_normalized_before': len(before),
            'rows_sharing_normalized_after': len(rows_with()),
            'rows_after': rows_with()}


def probe_i(user):
    """Two sessions move two different rows onto the same IRC."""
    wipe()
    left = create_presentation(actor=user, data={**DATA, 'irc': 'LEFT-1', 'name_fa': 'چپ'}, reason=REASON)
    right = create_presentation(actor=user, data={**DATA, 'irc': 'RIGHT-1', 'name_fa': 'راست'},
                                reason=REASON)
    evidence = [None, None]
    gate = threading.Barrier(2, timeout=60)

    def mover(slot, pk):
        from django.db import connection as conn
        ev = {}
        try:
            with transaction.atomic():
                conn.cursor().execute("SELECT current_setting('transaction_isolation')")
                ev['isolation'] = conn.cursor().connection.info.transaction_status
                target = ProductPresentation.objects.get(pk=pk)
                gate.wait(timeout=60)
                update_presentation(actor=user, presentation=target, data=dict(DATA), reason=REASON)
            ev['committed'] = True
        except Exception as exc:
            ev['committed'] = False
            ev['error'] = f'{type(exc).__name__}: {exc}'
        finally:
            evidence[slot] = ev
            connections.close_all()

    threads = [threading.Thread(target=mover, args=(0, left.pk)),
               threading.Thread(target=mover, args=(1, right.pk))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    return {'sessions': evidence, 'rows_sharing_normalized': len(rows_with()), 'rows': rows_with()}


def probe_e(user, same_session: bool):
    """The view's confirm lock, reproduced at protocol level."""
    wipe()
    key_a = 'session-alpha'
    key_b = key_a if same_session else 'session-beta'
    evidence = [None, None]
    barrier = threading.Barrier(2, timeout=60)

    def confirm(slot, key):
        from django.db import connection as conn
        ev = {}
        started = time.monotonic()
        try:
            with transaction.atomic():
                with conn.cursor() as c:
                    c.execute(IMPORT_CONFIRM_LOCK, [IMPORT_CONFIRM_LOCK_SCOPE + key])
                ev['lock_acquired'] = True
                # Both sessions reach the duplicate check only after their own lock.
                try:
                    barrier.wait(timeout=8)
                except threading.BrokenBarrierError:
                    pass
                result = import_rows(actor=user, rows=[dict(ROW)], source_name='فایل مدیر',
                                     source_url='https://example.org/manual', reason=REASON)
                ev['created'] = len(result['created'])
                ev['skipped'] = len(result['skipped'])
            ev['committed'] = True
        except Exception as exc:
            ev['committed'] = False
            ev['error'] = f'{type(exc).__name__}: {exc}'
        finally:
            ev['seconds'] = round(time.monotonic() - started, 3)
            evidence[slot] = ev
            connections.close_all()

    threads = [threading.Thread(target=confirm, args=(0, key_a)),
               threading.Thread(target=confirm, args=(1, key_b))]
    for t in threads:
        t.start()
    for t in threads:
        t.join(120)
    return {'same_session_key': same_session, 'keys': [key_a, key_b], 'sessions': evidence,
            'rows': len(rows_with())}


if __name__ == '__main__':
    User.objects.filter(username='probe-actor').delete()
    user = User.objects.create_user('probe-actor', password='pw', is_staff=True, is_superuser=True)
    out = {}
    out['H_projection_repair'] = probe_h(user)
    out['I_update_vs_update'] = probe_i(user)
    out['E1_confirm_lock_same_session'] = probe_e(user, True)
    out['E2_confirm_lock_cross_session'] = probe_e(user, False)
    wipe()
    User.objects.filter(username='probe-actor').delete()
    print(json.dumps(out, indent=2, ensure_ascii=False, default=str))
