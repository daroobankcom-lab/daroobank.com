#!/usr/bin/env python3
"""Mixed-writer fuzz: every write path at once, for a fixed wall-clock window.

Threads pick at random among the paths a real deployment can reach — service
create, service update, direct model save, ``bulk_create``, queryset ``update()``
and raw SQL — all aiming at a small set of IRCs so they collide constantly. The
probe records, per tree:

* how many writes of each path committed or were refused (by error class),
* whether PostgreSQL reported a deadlock,
* the **invariant** at the end: for every IRC, how many rows hold it, and how many
  of those are unacknowledged claims (``<= 1`` is the contract of the guard).

A tree without a guard is expected to break the invariant; the point of the probe
is to see whether the guard holds it under a workload that no ordered test can
produce, and whether it costs deadlocks.
"""
import json
import os
import random
import threading
import time

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import IntegrityError, connection, connections, transaction  # noqa: E402

from catalog import manual_entry  # noqa: E402
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402
from catalog.normalization import normalize_search  # noqa: E402

try:
    from catalog.models import IrcAcknowledgement, IrcHolder  # noqa: E402
except ImportError:  # pragma: no cover
    IrcAcknowledgement = IrcHolder = None

IRCS = ['FUZZ-1', 'FUZZ-2', 'FUZZ-3']
REASON = 'بررسی همهمهٔ نوشتن'
PATHS = ('service_create', 'service_update', 'model_save', 'bulk_create', 'queryset_update', 'raw_sql')
STATS = {}
LOCK = threading.Lock()


def bump(key):
    with LOCK:
        STATS[key] = STATS.get(key, 0) + 1


def data(name, irc):
    return {'name_fa': name, 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': 'سازندهٔ همهمه',
            'registration_holder': '', 'strength': '5 mg', 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته', 'package_quantity': None, 'package_unit': '',
            'irc': irc, 'source_name': 'فایل همهمه', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    if IrcHolder is not None:
        IrcAcknowledgement.objects.all().delete()
        IrcHolder.objects.all().delete()
    ProductPresentation.objects.all().delete()


def classify(exc):
    text = str(exc).lower()
    if 'deadlock detected' in text:
        return 'deadlock'
    name = type(exc).__name__
    if name == 'DuplicateAcknowledgementRequired':
        return 'product_refusal'
    if name == 'IntegrityError':
        return 'integrity_error'
    if name == 'OperationalError':
        return 'operational_error'
    if name == 'ManualEntryError':
        return 'manual_error'
    return name


def one_write(tag, path):
    irc = random.choice(IRCS)
    name = f'{path} {tag} {random.randint(1, 10**9)}'
    if path == 'service_create':
        manual_entry.create_presentation(actor=USER, data=data(name, irc), reason=REASON)
    elif path == 'service_update':
        target = ProductPresentation.objects.order_by('?').first()
        if target is None:
            return 'skipped'
        cleaned = manual_entry.validate_entry_data(data(name=f'ویرایش {tag} {random.randint(1, 10**9)}', irc=irc))
        manual_entry.update_presentation(actor=USER, presentation=target, data=cleaned, reason=REASON)
    elif path == 'model_save':
        ProductPresentation(**data(name, irc)).save()
    elif path == 'bulk_create':
        row = ProductPresentation(**data(name, irc))
        row.irc_normalized = normalize_search(irc)
        ProductPresentation.objects.bulk_create([row])
    elif path == 'queryset_update':
        target = ProductPresentation.objects.order_by('?').first()
        if target is None:
            return 'skipped'
        with transaction.atomic():
            ProductPresentation.objects.filter(pk=target.pk).update(
                irc=irc, irc_normalized=normalize_search(irc), name_fa=name)
    elif path == 'raw_sql':
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    """INSERT INTO catalog_productpresentation
                       (name_fa, name_en, generic_name_fa, generic_name_en, brand_name, active_ingredients,
                        registration_holder, route, package_unit, synonyms_text, manufacturer, strength,
                        dosage_form, package_description, irc, irc_normalized, source_name, source_url,
                        published, search_text)
                       VALUES (%s,'','','','','','','','','','سازندهٔ همهمه','5 mg','قرص','بسته',
                               %s,%s,'همهمه','https://example.org/manual',false,%s)""",
                    [name, irc, normalize_search(irc), name])
    return 'committed'


def worker(tag, seconds, seed):
    random.seed(seed)
    deadline = time.time() + seconds
    while time.time() < deadline:
        path = random.choice(PATHS)
        try:
            outcome = one_write(tag, path)
        except Exception as exc:  # noqa: BLE001
            outcome = classify(exc)
        bump(f'{path}:{outcome}')
    connections.close_all()


def invariant():
    holding = {}
    for irc in IRCS:
        normalised = normalize_search(irc)
        rows = ProductPresentation.objects.filter(irc_normalized=normalised).count()
        holding[irc] = {'rows_holding': rows}
        if IrcHolder is not None:
            holders = IrcHolder.objects.filter(irc_normalized=normalised)
            holding[irc]['holders'] = holders.count()
            holding[irc]['unacknowledged_holders'] = holders.filter(ack_token__isnull=True).count()
    return holding


def main():
    global USER
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--threads', type=int, default=6)
    parser.add_argument('--seconds', type=float, default=20.0)
    args = parser.parse_args()
    wipe()  # revisions PROTECT their editor, so the rows must go before the user
    User.objects.filter(username='fuzz-writer').delete()
    USER = User.objects.create_user('fuzz-writer', password='fuzz', is_staff=True, is_superuser=True)
    STATS.clear()
    # A stable base row per IRC so updates always have something to edit.
    for index, irc in enumerate(IRCS):
        ProductPresentation(**data(f'پایه {index}', irc)).save()
    started = time.time()
    threads = [threading.Thread(target=worker, args=(f't{i}', args.seconds, 1000 + i))
               for i in range(args.threads)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(args.seconds + 60)
    elapsed = round(time.time() - started, 1)
    result = {'tree': os.environ.get('PROBE_TREE', 'unknown'), 'threads': args.threads,
              'seconds': args.seconds, 'elapsed_s': elapsed,
              'outcomes': dict(sorted(STATS.items())),
              'deadlocks': sum(v for k, v in STATS.items() if k.endswith(':deadlock')),
              'invariant': invariant(),
              'total_rows': ProductPresentation.objects.count()}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    connections.close_all()


if __name__ == '__main__':
    main()
