#!/usr/bin/env python3
"""Cost of the guard on legitimate writes, and what a held per-identity lock costs.

Part 1 (idle): N service creates of distinct IRCs, then N direct model saves.
Part 2 (held lock): session H holds `SELECT ... FOR UPDATE` on one identity's registry
row (D) or on the presentation row (baseline) for HOLD ms; session U creates a record
with a *different* IRC. If the mechanism is per-identity, U must not wait; if it is
global, U waits for the whole hold.

The PostgreSQL facts (backend pid of the holder) are recorded so the wait can be
attributed to a real session rather than to a stopwatch artefact.
"""
import json, os, statistics, threading, time
import django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()
from django.contrib.auth.models import User
from django.db import connection, connections, transaction
from catalog.models import ProductPresentation, PresentationRevision, PresentationSynonym
from catalog.manual_entry import create_presentation

N = int(os.environ.get('N', '40'))
HOLD_MS = int(os.environ.get('HOLD_MS', '250'))
TRIALS = int(os.environ.get('TRIALS', '7'))
TAG = os.environ.get('PROBE_TREE', 'unknown')
p = PRESENTATION_EDITABLE_FIELDS = None

PresentationSynonym.objects.all().delete(); PresentationRevision.objects.all().delete()
ProductPresentation.objects.all().delete()
user, _ = User.objects.get_or_create(username='latency-probe',
                                     defaults=dict(is_staff=True, is_superuser=True))
if not user.is_staff:
    user.is_staff = user.is_superuser = True; user.save()

def data(i):
    return dict(irc=f'LAT-{i}', name_fa=f'نام {i}', manufacturer='سازنده', strength='۵ mg',
                dosage_form='قرص', package_description='جعبه', source_name='منبع',
                source_url='https://example.com', verified_at=None, published=False,
                package_quantity=None, name_en='', generic_name_fa='', generic_name_en='',
                brand_name='', active_ingredients='', registration_holder='', route='',
                package_unit='')

def summary(xs):
    xs = sorted(xs)
    return {'n': len(xs), 'median_ms': round(statistics.median(xs), 2),
            'max_ms': round(xs[-1], 2)}

service, model = [], []
for i in range(N):
    t = time.perf_counter(); create_presentation(actor=user, data=data(i), reason='latency'); service.append((time.perf_counter()-t)*1000)
for i in range(N):
    t = time.perf_counter(); ProductPresentation.objects.create(**data(1000+i)); model.append((time.perf_counter()-t)*1000)

have_holder_table = 'catalog_ircholder' in connection.introspection.table_names()
locked, waits = [], []
for t_i in range(TRIALS):
    irc_held = f'HELD-{t_i}'
    create_presentation(actor=user, data=data(f'h{t_i}'), reason='hold target')
    holder_pid = {}
    def hold():
        c = connections['default']
        try:
            with transaction.atomic(using='default'):
                with c.cursor() as cur:
                    cur.execute('SELECT pg_backend_pid()'); holder_pid['pid'] = cur.fetchone()[0]
                if have_holder_table:
                    with c.cursor() as cur:
                        cur.execute('SELECT 1 FROM catalog_ircholder WHERE irc_normalized = %s FOR UPDATE', [F'held-{t_i}'])
                else:
                    ProductPresentation.objects.select_for_update().filter(irc_normalized=f'held-{t_i}').first()
                time.sleep(HOLD_MS / 1000.0)
        finally:
            c.close()
    th = threading.Thread(target=hold); th.start(); time.sleep(0.05)
    t = time.perf_counter()
    create_presentation(actor=user, data=data(f'u{t_i}'), reason='unrelated')
    waits.append((time.perf_counter()-t)*1000)
    th.join()

print(json.dumps({'tree': TAG, 'n': N, 'hold_ms': HOLD_MS, 'trials': TRIALS,
                  'service_create': summary(service), 'model_save': summary(model),
                  'unrelated_behind_held_identity_lock': summary(waits),
                  'holder_table_present': have_holder_table,
                  'holder_backend_pid_seen': holder_pid.get('pid')}))
