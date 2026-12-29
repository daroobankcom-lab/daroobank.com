#!/usr/bin/env bash
# Restore drill for the Stage-A-D guards: dump a database that holds an acknowledged
# duplicate, restore it (plain and encrypted-at-rest), and check that the invariant and
# the evidence survived the round trip.
set -euo pipefail
export PATH=/tmp/sa/venv/lib/python3.11/site-packages/pgserver/pginstall/bin:$PATH
OUT=${1:-/home/user/daroobank.com/ai02_stageA_evidence/restore}
TREE=${2:-/tmp/sa/stageA-d}
PG="psql -h 127.0.0.1 -p 55490 -U ai02admin -X -q"
mkdir -p "$OUT"
cd "$TREE"
# Fresh database every run: the evidence table is append-only, so a drill that reused
# a database would have to disable the trigger to clear it — which is exactly the
# boundary this drill is meant to respect.
$PG -d stagea -c "DROP DATABASE IF EXISTS drilldb" -c "CREATE DATABASE drilldb"
DAROOBANK_DEBUG=1 POSTGRES_USER=ai02admin POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55490 POSTGRES_DB=drilldb \
  PYTHONPATH="$TREE" /tmp/sa/venv/bin/python manage.py migrate --noinput > "$OUT/migrate.log" 2>&1
echo "== seed"
DAROOBANK_DEBUG=1 POSTGRES_USER=ai02admin POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55490 POSTGRES_DB=drilldb \
  PYTHONPATH="$TREE" /tmp/sa/venv/bin/python - <<'PY'
import os, django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings'); django.setup()
from django.db import connection, transaction
from catalog.irc_guard import acknowledging_duplicates
from catalog.models import ProductPresentation, IrcHolder, IrcAcknowledgement
base = dict(name_fa='نام', name_en='', manufacturer='سازنده', strength='۵ mg', dosage_form='قرص',
            package_description='جعبه', source_name='منبع', source_url='https://example.test/s', search_text='')
# The acknowledgement is transaction-local: under autocommit PostgreSQL ends the
# implicit transaction before the INSERT, so the setting is gone. The service layer
# always runs inside transaction.atomic(); a bare script must do the same.
with transaction.atomic():
    first = ProductPresentation.objects.create(irc='DRILL-1', **base)
    with acknowledging_duplicates(actor=None, reason='restore drill', irc_normalized='drill-1',
                                  duplicate_pks=[first.pk]):
        ProductPresentation.objects.create(irc='DRILL-1', **base)
ProductPresentation.objects.create(irc='DRILL-2', **base)
print('rows', ProductPresentation.objects.count(), 'claims', IrcHolder.objects.count(), 'evidence', IrcAcknowledgement.objects.count())
PY
$PG -d drilldb -Atc "select md5(string_agg(t::text, '|' order by id)) from catalog_ircacknowledgement t" > "$OUT/evidence-md5-source.txt"
$PG -d drilldb -Atc "select md5(string_agg(t::text, '|' order by id)) from catalog_ircholder t" > "$OUT/holders-md5-source.txt"
pg_dump -h 127.0.0.1 -p 55490 -U ai02admin -d drilldb -Fc -f "$OUT/stage-a-d-drill.dump"
openssl enc -aes-256-cbc -pbkdf2 -iter 200000 -salt -pass pass:disposable-drill-only \
  -in "$OUT/stage-a-d-drill.dump" -out "$OUT/stage-a-d-drill.dump.enc"
echo "== restore plain"
$PG -d stagea -c "DROP DATABASE IF EXISTS drillrestored" -c "CREATE DATABASE drillrestored"
pg_restore -h 127.0.0.1 -p 55490 -U ai02admin -d drillrestored --no-owner "$OUT/stage-a-d-drill.dump"
$PG -d drillrestored -Atc "select md5(string_agg(t::text, '|' order by id)) from catalog_ircacknowledgement t" > "$OUT/evidence-md5-restored.txt"
$PG -d drillrestored -Atc "select md5(string_agg(t::text, '|' order by id)) from catalog_ircholder t" > "$OUT/holders-md5-restored.txt"
echo "== restore encrypted"
openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -pass pass:disposable-drill-only \
  -in "$OUT/stage-a-d-drill.dump.enc" -out "$OUT/stage-a-d-drill.decrypted.dump"
cmp "$OUT/stage-a-d-drill.dump" "$OUT/stage-a-d-drill.decrypted.dump" && echo "encrypted round trip byte-identical"
$PG -d stagea -c "DROP DATABASE IF EXISTS drillencrypted" -c "CREATE DATABASE drillencrypted"
pg_restore -h 127.0.0.1 -p 55490 -U ai02admin -d drillencrypted --no-owner "$OUT/stage-a-d-drill.decrypted.dump"
echo "== guards after restore (expect one refusal and one claim)"
for db in drillrestored drillencrypted; do
  set +e
  $PG -d stagea -c "SELECT 1" >/dev/null; $PG -d "$db" -c "INSERT INTO catalog_productpresentation (irc, irc_normalized, name_fa, name_en, manufacturer, strength, dosage_form, package_description, search_text, published, source_name, source_url, active_ingredients, brand_name, generic_name_en, generic_name_fa, package_unit, registration_holder, route, synonyms_text) VALUES ('DRILL-1','', 'ن','','س','۵','ق','ج','',false,'s','https://e.test/s','','','','','','','','')" 2>&1 | sed -n '1,2p' | tee "$OUT/$db-refusal.txt"
  set -e
  $PG -d "$db" -Atc "select count(*) from catalog_ircholder where irc_normalized='drill-1' and ack_token is not null" | sed 's/^/acknowledged claims: /'
done
echo "== md5 comparison"
for f in evidence holders; do
  printf '%s source=%s restored=%s\n' "$f" "$(cat "$OUT/$f-md5-source.txt")" "$(cat "$OUT/$f-md5-restored.txt")"
done
