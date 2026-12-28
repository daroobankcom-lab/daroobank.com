#!/usr/bin/env bash
# Runs the owner's Windows scripts, with PowerShell 7, against the real local stack:
# first start, restart, a new container on the old volume, and the refusals. For CI: it
# must begin without .env and without the volume, and it removes both at the end.
set -euo pipefail
cd "$(dirname "$0")/../.."
log="$(mktemp)"
step='preparation'
if [ -e .env ]; then echo 'There is already a .env here; this check is for a throwaway checkout.' >&2; exit 1; fi

finish() {
  status=$?
  if [ "$status" -ne 0 ]; then
    cat "$log"
    # The log holds only this throwaway run; no secret is printed, which a step below checks.
    detail="$(tail -n 30 "$log" | sed 's/%/%25/g' | awk '{printf "%s%%0A", $0}')"
    echo "::error::Local review check failed at: ${step}%0A${detail}"
  fi
  [ ! -e .env ] || docker compose down -v >/dev/null 2>&1 || true
  rm -f .env "$log"
  exit "$status"
}
trap finish EXIT

script() { pwsh -NoProfile -File "scripts/windows/$1-DarooBank.ps1" "${@:2}" >>"$log" 2>&1; }
# refused REASON SCRIPT [OPTIONS]: it must fail, and for that reason.
refused() {
  local reason="$1" before; shift
  before="$(wc -l <"$log")"
  if script "$@"; then echo "Expected a refusal from: $*" >>"$log"; return 1; fi
  if ! grep -qF -- "$reason" <<<"$(tail -n "+$((before + 1))" "$log")"; then echo "Not refused with: $reason" >>"$log"; return 1; fi
}
sql() { docker compose exec -T db sh -c "psql -U \$POSTGRES_USER -d ${2:-daroobank_demo} -Atc \"$1\"" 2>>"$log"; }
value() { grep "^$1=" .env | cut -d= -f2-; }
page() { curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:8000$1" || true; }
smoke() { node tests/browser/local_review.cjs >>"$log" 2>&1; }
begin() { step="$1"; echo "$(date -u +%T) $1"; echo "== $1" >>"$log"; }

begin 'status and stop before the first start are refused'
refused 'There is no .env file' Status
refused 'There is no .env file' Stop

begin 'first start without demo data'
script Start
[ "$(page /prices/)" = 200 ]
[ "$(sql 'SELECT count(*) FROM catalog_productpresentation' daroobank_dev)" = 0 ]
[ -z "$(git status --porcelain)" ]
before="$(sha256sum .env)"
sql 'CREATE TABLE owner_probe (value integer); INSERT INTO owner_probe VALUES (42);' daroobank_dev >>"$log"

begin 'the database stores text as UTF-8, and a database without it is refused'
[ "$(sql 'SHOW server_encoding' daroobank_dev)" = UTF8 ]
docker compose exec -T web python -m tools.wait_for_database >>"$log" 2>&1
grep -qF 'Database encoding: UTF8.' "$log"
# A database created by hand with another encoding: nothing may be written to it, and the owner
# must read why. This probe is created empty and dropped in the same step.
sql "CREATE DATABASE encoding_probe TEMPLATE template0 ENCODING 'SQL_ASCII' LC_COLLATE 'C' LC_CTYPE 'C'" postgres
if docker compose exec -T -e POSTGRES_DB=encoding_probe web python -m tools.wait_for_database >>"$log" 2>&1; then
  echo 'A database with the wrong encoding was accepted' >>"$log"; false
fi
grep -qF 'needs UTF-8' "$log"
cp .env .env.before-encoding
sed -i 's/^POSTGRES_DB=.*/POSTGRES_DB=encoding_probe/' .env
refused 'needs UTF-8' Start -SkipBuild
mv .env.before-encoding .env
[ "$(sql "SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'" encoding_probe)" = 0 ]
sql 'DROP DATABASE encoding_probe' postgres
[ "$(sql 'SELECT count(*) FROM pg_database WHERE datname = ''encoding_probe''' postgres)" = 0 ]

begin 'no secret is printed or copied into the image'
for name in DAROOBANK_SECRET_KEY POSTGRES_PASSWORD; do
  [ "$(value $name | wc -c)" -ge 48 ]
  if grep -qF "$(value $name)" "$log"; then : >"$log"; echo "The scripts printed $name" >>"$log"; false; fi
done
docker compose exec -T web sh -c 'test ! -e .env && test ! -e .git && test -e .env.example' >>"$log" 2>&1

begin 'only this computer can connect'
[ "$(docker compose port web 8000)" = 127.0.0.1:8000 ]
case "$(docker compose port db 5432)" in 127.0.0.1:*) ;; *) false ;; esac
address="$(hostname -I | cut -d' ' -f1)"
[ "$(curl -s -m 5 -o /dev/null -w '%{http_code}' "http://$address:8000/" || true)" = 000 ]

begin 'a second start changes nothing'
script Start -SkipBuild
[ "$(sha256sum .env)" = "$before" ]

begin 'switching to the demo database leaves the first one alone'
script Start -Demo
[ "$(sql 'SELECT value FROM owner_probe' daroobank_dev)" = 42 ]
[ "$(sql 'SELECT count(*) FROM catalog_productpresentation' daroobank_dev)" = 0 ]
[ "$(sql 'SELECT count(*) FROM catalog_productpresentation')" = 36 ]
[ "$(sql 'SELECT count(*) FROM auth_user')" = 0 ]
[ "$(sql 'SELECT count(*) FROM pricing_priceobservation')" = 0 ]

begin 'every page over HTTP and in Chromium'
smoke
script Status

begin 'an unpublished owner record survives stop and start'
sql "INSERT INTO auth_user (username, password, is_superuser, first_name, last_name, email, is_staff, is_active, date_joined) VALUES ('kept', '!', false, '', '', '', false, false, now())" >>"$log"
script Stop
[ "$(page /)" = 000 ]
refused 'nothing answers' Status
script Start -SkipBuild
[ "$(sql "SELECT count(*) FROM auth_user WHERE username = 'kept'")" = 1 ]
[ "$(sql 'SELECT count(*) FROM catalog_productpresentation')" = 36 ]

begin 'new containers open the existing volume'
old="$(docker compose ps -q web) $(docker compose ps -q db)"
docker compose down >>"$log" 2>&1
script Start -SkipBuild
[ "$(docker compose ps -q web) $(docker compose ps -q db)" != "$old" ]
[ "$(sql "SELECT count(*) FROM auth_user WHERE username = 'kept'")" = 1 ]
{
  docker compose exec -T web python manage.py check
  docker compose exec -T web python manage.py migrate --check
  docker compose exec -T web python manage.py makemigrations --check --dry-run
} >>"$log" 2>&1
smoke

begin 'a database outage is reported and heals'
docker compose stop db >>"$log" 2>&1
refused 'it answers with an error (500)' Status
docker compose start db >>"$log" 2>&1
for _ in $(seq 30); do [ "$(page /prices/)" = 200 ] && break; sleep 1; done
script Status

begin 'going back to the normal database clears the demo flag'
sed -i 's/^POSTGRES_DB=.*/POSTGRES_DB=daroobank_dev/' .env
script Start -SkipBuild
grep -qF 'Turned demo data off' "$log"
[ "$(value DAROOBANK_DEMO_DATA)" = 0 ]
[ "$(sql 'SELECT count(*) FROM catalog_productpresentation' daroobank_dev)" = 0 ]

# The flag is cleared before the seed is asked for, so the name guard is exercised on its own.
begin 'the seed command still refuses a database without the demo name'
if docker compose exec -T web sh -c 'DAROOBANK_DEMO_DATA=1 python manage.py seed_demo_data' >>"$log" 2>&1; then false; fi
grep -qF 'The database name must end in "_demo"' "$log"
[ "$(sql 'SELECT count(*) FROM catalog_productpresentation' daroobank_dev)" = 0 ]

begin 'a lost .env never replaces the password of an existing volume'
docker compose down >>"$log" 2>&1
mv .env "$log.env"
refused '.env is missing, but the database volume' Start -SkipBuild
[ ! -e .env ]
mv "$log.env" .env

begin 'the data follows .env when the folder is renamed'
elsewhere="$(mktemp -d)"
cp .env compose.yaml "$elsewhere"
renamed="$(cd "$elsewhere" && docker compose config --format json | jq -r .volumes.postgres_data.name)"
rm -r "$elsewhere"
docker volume inspect "$renamed" >>"$log" 2>&1

begin 'the application log has no unexpected error'
sed -i 's/^POSTGRES_DB=.*/POSTGRES_DB=daroobank_demo/' .env
sed -i 's/^DAROOBANK_DEMO_DATA=.*/DAROOBANK_DEMO_DATA=1/' .env
script Start -SkipBuild
smoke
if docker compose logs --no-color web | grep -E 'Traceback|ERROR|CRITICAL' >>"$log"; then false; fi
echo 'All local review checks passed.'
