#!/usr/bin/env python3
"""AI-02: two claims in the audit's restriction (§8) checked directly.

1  `catalog.quality_irc.inspect_irc` reports a duplicate pair as inconsistent,
   so the restriction's "re-run the inspector" step has something to find
2  rows with a blank IRC stay legal under every remedy: two blank-IRC rows
   created concurrently must both commit (the lock skips empty keys and the
   index predicate excludes them)
"""
import json
import os
import threading

import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()

from django.contrib.auth.models import User  # noqa: E402
from django.db import connections, transaction  # noqa: E402

from catalog import quality_irc  # noqa: E402
from catalog.manual_entry import create_presentation  # noqa: E402
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402

REASON = 'بررسی کیفیت'


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def data(name, irc):
    return {'name_fa': name, 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': 'سازنده کیفیت',
            'registration_holder': '', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته', 'package_quantity': None, 'package_unit': '',
            'irc': irc, 'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}


def inspector(user):
    wipe()
    anchor = create_presentation(actor=user, data=data('ردیف نخست', 'QUALITY-IRC-1'), reason=REASON)
    try:
        create_presentation(actor=user, data=data('ردیف دوم', 'QUALITY-IRC-1'), reason=REASON,
                            acknowledge_duplicates=True)
        acknowledged = True
    except Exception as exc:
        acknowledged = f'{type(exc).__name__}: {str(exc)[:60]}'
    result = quality_irc.inspect_irc(anchor_id=anchor.pk)
    return {'acknowledged_duplicate_created': acknowledged,
            'inspection': json.loads(json.dumps(result, default=str))}


def blank_irc(user, trials=3):
    out = {'trials': trials, 'both_committed': 0, 'duplicates': 0}
    for _ in range(trials):
        wipe()
        gate = threading.Barrier(2, timeout=60)
        results = [None, None]

        def go(slot):
            try:
                with transaction.atomic():
                    gate.wait(timeout=60)
                    create_presentation(actor=user, data=data(f'بدون شناسه {slot}', ''), reason=REASON)
                results[slot] = 'committed'
            except Exception as exc:
                results[slot] = f'{type(exc).__name__}: {str(exc)[:80]}'
            finally:
                connections.close_all()

        threads = [threading.Thread(target=go, args=(s,)) for s in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(120)
        rows = ProductPresentation.objects.filter(irc_normalized='').count()
        out['both_committed'] += 1 if results == ['committed', 'committed'] else 0
        out['duplicates'] += 1 if rows > 1 else 0
        out.setdefault('sessions', []).append(results)
    return out


if __name__ == '__main__':
    User.objects.filter(username='quality-actor').delete()
    user = User.objects.create_user('quality-actor', password='pw', is_staff=True, is_superuser=True)
    try:
        print(json.dumps({'inspector': inspector(user), 'blank_irc': blank_irc(user)},
                         indent=2, ensure_ascii=False))
    finally:
        wipe()
