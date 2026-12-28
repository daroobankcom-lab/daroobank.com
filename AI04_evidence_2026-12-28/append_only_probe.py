"""Measure what AppendOnlyRecord does and does not stop. Synthetic rows only; scratch database."""
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from sources.intelligence.models import MonitoredSource, SourceRegistryChange

user = get_user_model().objects.create(username='synthetic-probe-' + __import__('uuid').uuid4().hex[:8])
source = MonitoredSource.objects.create(
    code='SYN-PROBE-' + __import__('uuid').uuid4().hex[:8], name='Synthetic', authority='Test', official_url='https://example.invalid/',
    registered_by=user)
row = SourceRegistryChange.objects.create(
    source=source, action='registered', after={'probe': 1}, reason='synthetic probe', changed_by=user)
results = {}

# 1. ORM instance save on an existing row
try:
    row.reason = 'edited'
    row.save()
    results['instance_save'] = 'ALLOWED'
except ValidationError:
    results['instance_save'] = 'refused'

# 2. ORM instance delete
try:
    row.delete()
    results['instance_delete'] = 'ALLOWED'
except ValidationError:
    results['instance_delete'] = 'refused'

# 3. QuerySet update
n = SourceRegistryChange.objects.filter(pk=row.pk).update(reason='queryset edited')
results['queryset_update_rows'] = n

# 4. QuerySet bulk_update
row.refresh_from_db()
row.reason = 'bulk edited'
results['queryset_bulk_update_rows'] = SourceRegistryChange.objects.bulk_update([row], ['reason'])

# 5. QuerySet delete
results['queryset_delete_rows'] = SourceRegistryChange.objects.filter(pk=row.pk).delete()[0]

# 6. Raw SQL on the same table: recreate a row first
row2 = SourceRegistryChange.objects.create(
    source=source, action='registered', after={'probe': 2}, reason='raw probe', changed_by=user)
with connection.cursor() as cursor:
    cursor.execute('UPDATE sources_sourceregistrychange SET reason = %s WHERE id = %s', ['raw edited', row2.pk])
    results['raw_sql_update_rows'] = cursor.rowcount
    cursor.execute('DELETE FROM sources_sourceregistrychange WHERE id = %s', [row2.pk])
    results['raw_sql_delete_rows'] = cursor.rowcount

for k, v in results.items():
    print(f'{k}: {v}')
