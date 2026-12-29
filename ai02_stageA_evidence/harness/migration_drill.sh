#!/usr/bin/env bash
# Forward and backward drill for the D migrations on a disposable database.
# The point is not "does migrate run" but "does every step have a real reverse".
set -uo pipefail
export PATH=/tmp/sa/venv/lib/python3.11/site-packages/pgserver/pginstall/bin:$PATH
TREE=${1:-/tmp/sa/stageA-d}
OUT=${2:-/home/user/daroobank.com/ai02_stageA_evidence/migrations}
mkdir -p "$OUT"
PSQL="psql -h 127.0.0.1 -p 55490 -U ai02admin -X -q"
export DAROOBANK_DEBUG=1 POSTGRES_USER=ai02admin POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55490 PYTHONPATH="$TREE"
cd "$TREE"
$PSQL -d stagea -c "DROP DATABASE IF EXISTS migdrill" -c "CREATE DATABASE migdrill"
POSTGRES_DB=migdrill /tmp/sa/venv/bin/python manage.py migrate --noinput > "$OUT/forward-all.log" 2>&1
echo "forward to head: $?" | tee "$OUT/drill-summary.txt"
for step in 0015 0014 0013 0012 0011 0010 0009; do
  POSTGRES_DB=migdrill /tmp/sa/venv/bin/python manage.py migrate catalog "$step" > "$OUT/backward-$step.log" 2>&1
  echo "backward to $step: $? leaves=$(POSTGRES_DB=migdrill /tmp/sa/venv/bin/python - <<'PY'
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE','daroobank.settings'); django.setup()
from django.db.migrations.recorder import MigrationRecorder
from django.db import connection
applied = sorted(name for app, name in MigrationRecorder(connection).applied_migrations() if app == 'catalog')
print(applied[-1])
PY
)" | tee -a "$OUT/drill-summary.txt"
done
POSTGRES_DB=migdrill /tmp/sa/venv/bin/python manage.py migrate --noinput > "$OUT/forward-from-0009.log" 2>&1
echo "forward from 0009 to head: $?" | tee -a "$OUT/drill-summary.txt"
POSTGRES_DB=migdrill /tmp/sa/venv/bin/python manage.py inspect_postgresql_schema > "$OUT/inspection-after-drill.json" 2>&1
python3 - "$OUT/inspection-after-drill.json" <<'PY'
import json, sys
report = json.loads(open(sys.argv[1]).read().splitlines()[0])
keys = ('status','expected_partial_unique_indexes','missing_partial_unique_indexes','unsupported_unique_constraints',
        'disabled_triggers','invalid_indexes','unvalidated_constraints','missing_unique_keys')
print('after drill:', {k: report.get(k) for k in keys})
PY
