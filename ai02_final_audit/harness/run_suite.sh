#!/usr/bin/env bash
# Run one Django test suite the way the repository's CI does: with the isolated
# synthetic settings module, which allocates a random test_daroobank_synthetic_<hex>
# database per run and rejects --keepdb/--parallel.
# usage: run_suite.sh <worktree> <db> <logfile> [test labels...]
set -uo pipefail
TREE=$1; DB=$2; LOG=$3; shift 3
export PATH=/tmp/sa/venv/lib/python3.11/site-packages/pgserver/pginstall/bin:$PATH
export DAROOBANK_DEBUG=1
export POSTGRES_HOST=127.0.0.1 POSTGRES_PORT=55490 POSTGRES_USER=ai02admin POSTGRES_DB="$DB"
export PYTHONPATH="$TREE"
cd "$TREE" || exit 1
{
  echo "suite start $(date -u +%Y-%m-%dT%H:%M:%SZ) tree=$TREE db=$DB args=${*:-<all>}"
  /tmp/sa/venv/bin/python manage.py test --settings=daroobank.synthetic_test_settings --noinput "$@" 2>&1
  echo "suite exit $? $(date -u +%Y-%m-%dT%H:%M:%SZ)"
} > "$LOG" 2>&1
