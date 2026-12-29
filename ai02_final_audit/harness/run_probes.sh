#!/usr/bin/env bash
# Run the three write-path probes, each against a database of its own.
#
# The probes empty the tables before they start, and acknowledgement evidence cannot be
# deleted (that is the point of 0015), so a probe that reuses a database is refused by the
# very guard it is meant to measure. Fresh database per probe, migrated from the tree being
# probed; nothing here touches a database it did not create.
#
#   run_probes.sh <tree> <outdir>
set -uo pipefail
TREE=${1:-/tmp/sa/cand}
OUT=${2:-/tmp/sa/out-probes}
export PATH=/tmp/sa/venv/lib/python3.11/site-packages/pgserver/pginstall/bin:$PATH
HARNESS=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"
export DAROOBANK_DEBUG=1 POSTGRES_USER=ai02admin POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55490 PYTHONPATH="$TREE"
PSQL="psql -h 127.0.0.1 -p 55490 -U ai02admin -X -q -d postgres"
cd "$TREE" || exit 1
for probe in race_and_latency_probe n1_projection_probe n3_synonym_probe irc_normalize_probe; do
  db="probe_$(printf '%s' "$probe" | tr '_' '-')"
  $PSQL -c "DROP DATABASE IF EXISTS \"$db\"" -c "CREATE DATABASE \"$db\"" || exit 1
  POSTGRES_DB=$db /tmp/sa/venv/bin/python manage.py migrate --noinput > "$OUT/$probe-migrate.log" 2>&1 || {
    echo "$probe: migrate failed (see $OUT/$probe-migrate.log)"; exit 1; }
  extra=()
  [ "$probe" = race_and_latency_probe ] && extra=(--label "candidate-$(date -u +%Y%m%dT%H%M%SZ)" --iterations 150 --threads 16 --trials 5)
  POSTGRES_DB=$db /tmp/sa/venv/bin/python "$HARNESS/$probe.py" "${extra[@]}" > "$OUT/$probe.json" 2> "$OUT/$probe.err"
  echo "$probe: rc=$? -> $OUT/$probe.json"
done
