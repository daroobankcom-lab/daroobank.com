#!/bin/bash
# AI-02 end-to-end reproduction of the duplicate normalized IRC race and its
# scoped-lock remedy, on a cluster this script creates and destroys itself.
#
# Prerequisites:
#   BASE_TREE   a checkout of PR #42 (d66efef) with the complete PR #34 runtime
#               patch applied and Django installed (see ai02_evidence/README.md)
#   PYBIN       python from that environment
#   PGBIN       a PostgreSQL 16 bin directory (pgserver wheels work)
#   PATCH       path to patches/01_scoped_irc_advisory_lock.patch
#
# It never touches an existing cluster: it uses its own data directory, port and
# socket, and refuses to start if the port is already listening.
set -euo pipefail

: "${BASE_TREE:?set BASE_TREE to the prepared PR-42+PR-34 checkout}"
: "${PYBIN:?set PYBIN to the python of that environment}"
: "${PGBIN:?set PGBIN to a PostgreSQL 16 bin directory}"
: "${PATCH:?set PATCH to patches/01_scoped_irc_advisory_lock.patch}"
PORT="${PORT:-55462}"
ROOT="${ROOT:-/tmp/ai02-reproduce}"
TRIALS="${TRIALS:-20}"
BARRIER="${BARRIER:-2}"

WORK="$ROOT/work"
DATA="$ROOT/pgdata"
SOCK="$ROOT/sock"
DB_BASE="reproduce_base"
DB_LOCK="reproduce_lock"
export PGHOST="$SOCK" PGUSER="ai02admin"
export DAROOBANK_DEBUG=1 POSTGRES_USER="$PGUSER" POSTGRES_HOST=127.0.0.1
export POSTGRES_PORT="$PORT"

if "$PGBIN/pg_isready" -p "$PORT" -q 2>/dev/null; then
  echo "port $PORT is already in use; choose another PORT" >&2
  exit 1
fi

case "$ROOT" in
  /|""|/tmp) echo "refusing to use ROOT=$ROOT" >&2; exit 1 ;;
esac
mkdir -p "$ROOT" "$SOCK"
rm -rf "$WORK" "$DATA"
cp -a "$BASE_TREE" "$WORK"
rm -rf "$WORK/.git"
EVIDENCE="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$WORK/harness"
cp "$EVIDENCE"/harness/*.py "$WORK/harness/"

echo "== initdb and start a private cluster on $PORT"
"$PGBIN/initdb" -D "$DATA" -U "$PGUSER" --auth=trust --locale=C -E UTF8 >"$ROOT/initdb.log" 2>&1
"$PGBIN/pg_ctl" -D "$DATA" -o "-p $PORT -k $SOCK -c fsync=off -c synchronous_commit=off -c track_commit_timestamp=on" \
  -l "$ROOT/postgres.log" start >/dev/null
trap '"$PGBIN/pg_ctl" -D "'"$DATA"'" stop -m immediate >/dev/null 2>&1 || true' EXIT

"$PGBIN/createdb" -p "$PORT" "$DB_BASE"
"$PGBIN/createdb" -p "$PORT" "$DB_LOCK"

echo "== migrate the unmodified tree into $DB_BASE"
(cd "$WORK" && PYTHONPATH="$WORK" POSTGRES_DB="$DB_BASE" "$PYBIN" manage.py migrate >/dev/null)

echo "== baseline: the race must reproduce"
(cd "$WORK" && PYTHONPATH="$WORK" POSTGRES_DB="$DB_BASE" "$PYBIN" harness/race_harness.py \
  --cases A,C2,F2 --trials "$TRIALS" --out "$ROOT/out-base" --label reproduce-base)
python3 - "$ROOT/out-base/summary.json" <<'PY'
import json, sys
summary = json.load(open(sys.argv[1]))['summary']
two = {case: v['trials_with_two_rows'] for case, v in summary.items()}
print('baseline two-row trials:', two)
if not all(v > 0 for v in two.values()):
    raise SystemExit('expected the race on every case; the reproduction is not valid')
PY

echo "== apply the scoped-lock proposal to the copy"
(cd "$WORK" && patch -p1 -s < "$PATCH")

echo "== migrate the patched tree into $DB_LOCK"
(cd "$WORK" && PYTHONPATH="$WORK" POSTGRES_DB="$DB_LOCK" "$PYBIN" manage.py migrate >/dev/null)

echo "== patched: the race must not reproduce"
(cd "$WORK" && PYTHONPATH="$WORK" POSTGRES_DB="$DB_LOCK" "$PYBIN" harness/race_harness.py \
  --cases A,C2,F2 --trials "$TRIALS" --barrier-timeout "$BARRIER" \
  --out "$ROOT/out-lock" --label reproduce-lock)
python3 - "$ROOT/out-lock/summary.json" <<'PY'
import json, sys
summary = json.load(open(sys.argv[1]))['summary']
two = {case: v['trials_with_two_rows'] for case, v in summary.items()}
preempt = {case: v['trials_with_barrier_preemption'] for case, v in summary.items()}
print('patched two-row trials:', two)
print('patched barrier preemptions (lock taken before the check):', preempt)
if any(two.values()):
    raise SystemExit('the patched tree still produced a duplicate; investigate before reporting')
PY

echo "== done; evidence under $ROOT, cluster will be stopped"
