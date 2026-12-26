#!/usr/bin/env bash
# Reproduce the AI-02 universal IRC evidence on a clean machine.
#
# Needs: git, Python 3.11, a PostgreSQL 16 server you are allowed to create
# databases on, and network access to origin. Expect ~2.5 h for the full run
# (two full suites dominate; the probes take a few minutes each).
#
# Nothing here writes to a branch, a pull request or main. Every tree is a
# detached worktree in $WORK. Delete $WORK when you are done.
set -euo pipefail
PY=${PY:-python}

REPO=${REPO:-$(cd "$(dirname "$0")/.." && pwd)}
WORK=${WORK:-/tmp/ai02-reproduce}
CANDIDATE_B=0d5be257cebd          # AI-01 Candidate B, tree 38c05acaa582
PR35=11149f788bcf                 # PR #35
EVIDENCE="$REPO/ai02_universal_evidence"

: "${PGHOST:?set PGHOST}" "${PGUSER:?set PGUSER}" "${PGPORT:?set PGPORT}"
for db in repro_b repro_bplus repro_d; do createdb "$db" 2>/dev/null || true; done

git -C "$REPO" fetch origin +refs/heads/*:refs/remotes/origin/* 2>/dev/null || true

fresh_tree() {  # name ref
  rm -rf "$WORK/$1"
  git -C "$REPO" worktree prune
  git -C "$REPO" worktree add --detach "$WORK/$1" "$2" >/dev/null
  echo "$WORK/$1"
}

run_probe() {  # tree db script outfile
  ( cd "$1" && DAROOBANK_DEBUG=1 POSTGRES_DB="$2" PYTHONPATH="$1" \
      $PY "$EVIDENCE/harness/$3" > "$4" 2>"$4.err" )
  sed -n '/^{/,$p' "$4" > "$4.json" || true
}

echo "== trees"
B=$(fresh_tree candB "$CANDIDATE_B"); echo "candidate B: $B"
P=$(fresh_tree pr35 "$PR35");          echo "PR #35:     $P"
D=${D_TREE:-$WORK/candB-d};            # apply the patch to a copy of B
rm -rf "$D"; cp -a "$B" "$D"
( cd "$D" && git apply "$EVIDENCE/patches/05_irc_acknowledgement_registry.patch" )
echo "D candidate: $D"

echo "== migrations (D) — fresh, then onto a database that already holds a duplicate"
( cd "$D" && $PY manage.py migrate --noinput )          # full graph, 0011 included
( cd "$D" && $PY manage.py migrate catalog 0010 --noinput )   # back to the pre-guard schema
( cd "$D" && python - <<'PYORM'
import django, os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'daroobank.settings')
django.setup()
from catalog.models import ProductPresentation
fields = dict(name_fa='نام', manufacturer='سازنده', strength='۵ mg', dosage_form='قرص',
              package_description='جعبه', source_name='منبع', source_url='https://example.com',
              published=False)
for _ in range(2):
    ProductPresentation.objects.create(irc='dup-1', **fields)   # the model has no guard
print('inserted', ProductPresentation.objects.count(), 'rows, two sharing one IRC')
PYORM
)
( cd "$D" && $PY manage.py migrate catalog --noinput )          # 0011 over the duplicate
psql -d repro_d -Atc "SELECT count(*) FILTER (WHERE ack_token IS NULL) AS unacknowledged, count(*) FILTER (WHERE ack_token IS NOT NULL) AS acknowledged FROM catalog_ircholder"
psql -d repro_d -Atc "SELECT irc_normalized, token, duplicate_of FROM catalog_ircacknowledgement"
( cd "$D" && $PY manage.py migrate catalog 0010 --noinput && $PY manage.py migrate catalog --noinput ) \
  && echo "rollback and re-forward on populated duplicate data: OK"

echo "== probes"
run_probe "$B" repro_b race_probe.py "$WORK/race-baseline.json"
run_probe "$D" repro_d race_probe.py "$WORK/race-D.json"
run_probe "$B" repro_b repair_duplicate_probe.py "$WORK/repair-baseline.json"
run_probe "$D" repro_d repair_duplicate_probe.py "$WORK/repair-D.json"
run_probe "$D" repro_d irc_guard_probe.py "$WORK/guard-D.json"
run_probe "$P" repro_b ai01_findings_probe.py "$WORK/ai01-pr35.json"
run_probe "$B" repro_b ai01_findings_probe.py "$WORK/ai01-candB.json"

echo "== portable regression module (no database needed)"
for t in "$P" "$B" "$D"; do
  cp "$EVIDENCE/regressions/test_irc_offline_regressions.py" "$t/catalog/"
  ( cd "$t" && POSTGRES_DB=repro_b $PY manage.py test catalog.test_irc_offline_regressions --noinput 2>&1 | tail -3 )
  rm -f "$t/catalog/test_irc_offline_regressions.py"   # it moves source-count pins
done

echo "== full suites (the slow part; ~20 min each)"
( cd "$B" && POSTGRES_DB=repro_b $PY manage.py test --noinput 2>&1 | tail -4 ) | tee "$WORK/suite-B.log"
( cd "$D" && POSTGRES_DB=repro_d $PY manage.py test --noinput 2>&1 | tail -4 ) | tee "$WORK/suite-D.log"

cat <<'NOTE'

Expected, so that a difference is visible rather than mysterious:

* race-baseline: 23-26 of 31 create/create trials duplicate; model/bulk 31/31.
* race-D: 0 of 31 on every scenario.
* repair-baseline: the stale projection creates a duplicate; repair-D: refused.
* ai01-pr35: 3 failures in the offline module fit the two findings; ai01-candB: 7/7 OK.
* suite-B: 5 failures (deadlock_timeout pin, isolated-database teardown and three
  migration-cleanup probes that need the project's own test-database machinery).
* suite-D: those five plus the families in AI02_IRC_REGRESSION_TEST_MATRIX.md §3.1a —
  28 guard refusals, 12 inspection-policy, ~45 count pins, 17 environment.
NOTE
