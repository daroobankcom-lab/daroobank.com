#!/usr/bin/env python3
"""AI-02: what a same-identity waiter does when the key holder is slow.

The scoped-lock proposal makes writers of the same IRC wait for each other. If a
holder stalls (a slow batch, a paused debugger, a forgotten transaction), the
waiter waits for exactly as long as the holder lives, unless the application
sets a bound. This probe measures both cases:

  A  waiter without `lock_timeout`  -> blocks until the holder commits
  B  waiter with `lock_timeout`     -> fails with a `lock_not_available` error
     and the caller sees `OperationalError` (nothing in manual_entry maps 55P03)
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

from catalog.manual_entry import create_presentation  # noqa: E402
from catalog.write_locks import lock_irc  # noqa: E402
from catalog.models import PresentationRevision, PresentationSynonym, ProductPresentation  # noqa: E402
from catalog.normalization import normalize_search  # noqa: E402

REASON = 'بررسی انتظار قفل'
HOLD_SECONDS = 3.0


def wipe():
    PresentationSynonym.objects.all().delete()
    PresentationRevision.objects.all().delete()
    ProductPresentation.objects.all().delete()


def data(tag, irc):
    return {'name_fa': f'ردیف {tag}', 'name_en': '', 'generic_name_fa': '', 'generic_name_en': '',
            'brand_name': '', 'active_ingredients': '', 'manufacturer': f'سازنده {tag}',
            'registration_holder': '', 'strength': '10 mg', 'dosage_form': 'قرص', 'route': '',
            'package_description': 'بسته', 'package_quantity': None, 'package_unit': '',
            'irc': irc, 'source_name': 'فایل مدیر', 'source_url': 'https://example.org/manual',
            'verified_at': None, 'published': False}


def wait_with(lock_timeout):
    out = {}
    held = threading.Event()

    def holder():
        try:
            with transaction.atomic():
                lock_irc(normalize_search('WAIT-IRC-1'))
                held.set()
                time.sleep(HOLD_SECONDS)
        finally:
            connections.close_all()

    def waiter():
        held.wait(timeout=10)
        started = time.perf_counter()
        try:
            with transaction.atomic():
                if lock_timeout:
                    with connection.cursor() as c:
                        c.execute(f"SET LOCAL lock_timeout = '{lock_timeout}'")
                create_presentation(actor=USER, data=data('منتظر', 'WAIT-IRC-1'), reason=REASON)
            out['waiter'] = 'committed'
        except Exception as exc:
            out['waiter'] = f'{type(exc).__name__}: {str(exc)[:90]}'
        finally:
            out['waited_s'] = round(time.perf_counter() - started, 2)
            connections.close_all()

    threads = [threading.Thread(target=holder), threading.Thread(target=waiter)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    out['holder_held_s'] = HOLD_SECONDS
    return out


if __name__ == '__main__':
    User.objects.filter(username='wait-actor').delete()
    USER = User.objects.create_user('wait-actor', password='pw', is_staff=True, is_superuser=True)
    try:
        wipe()
        no_bound = wait_with(None)
        wipe()
        bounded = wait_with('500ms')
        print(json.dumps({'hold_seconds': HOLD_SECONDS, 'no_lock_timeout': no_bound,
                          'lock_timeout_500ms': bounded}, indent=2, ensure_ascii=False))
    finally:
        wipe()
