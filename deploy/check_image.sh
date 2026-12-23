#!/bin/sh
# Build the production image and probe it against the running Compose database.
# For CI and local checks only: the containers and the image name are disposable.
set -eu

name=daroobank-production-check
host=www.example.test
term=probe-term-that-must-not-be-logged
url=http://127.0.0.1:8001
role=daroobank_image_check
password=$(python3 -c 'import secrets; print(secrets.token_hex(32))')
key=$(python3 -c 'import secrets; print(secrets.token_hex(32))')

fail() { echo "::error::Production image: $1"; exit 1; }
status() { curl -sS -o /dev/null -w '%{http_code}' -H "Host: $host" "$@"; }
in_image() { docker exec "$name" "$@"; }
sql() { docker compose exec -T db psql -q -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"; }
drop_role() {
  printf '%s\n' "SELECT 'DROP OWNED BY $role; DROP ROLE $role' FROM pg_roles WHERE rolname = '$role' \\gexec" | sql
}
finish() {
  result=$?
  if [ "$result" -ne 0 ]; then docker logs --tail 50 "$name" 2>&1 || true; fi
  docker rm -f "$name" > /dev/null 2>&1 || true
  drop_role > /dev/null 2>&1 || true
}
trap finish EXIT

network=$(docker inspect -f '{{range $key, $value := .NetworkSettings.Networks}}{{$key}}{{end}}' "$(docker compose ps -q db)")
# Requests from this host reach the container from the network's gateway address.
gateway=$(docker network inspect -f '{{(index .IPAM.Config 0).Gateway}}' "$network")
docker build --quiet --file Dockerfile.production --tag "$name" .
if docker image inspect -f '{{json .Config.Env}}' "$name" | grep -Eq 'SECRET|PASSWORD|DAROOBANK_DEBUG'; then
  fail 'a secret or the debug switch is part of the image settings'
fi
history=$(docker history --no-trunc --format '{{.CreatedBy}}' "$name")
[ -n "$history" ] || fail 'the image history could not be read'
case $history in *SECRET*|*PASSWORD*) fail 'a secret is part of the image history' ;; esac

# With the staff portal off, the server only reads five tables; the readiness report adds django_migrations.
drop_role
sql <<EOF
CREATE ROLE $role LOGIN PASSWORD '$password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT USAGE ON SCHEMA public TO $role;
GRANT SELECT ON catalog_productpresentation, clinical_clinicalpublication, clinical_clinicalpublicationwithdrawal,
  clinical_clinicalperiodicreview, pricing_priceobservation, django_migrations TO $role;
EOF
docker run --detach --name "$name" --network "$network" --publish 127.0.0.1:8001:8000 \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  --env POSTGRES_HOST=db --env POSTGRES_DB --env POSTGRES_USER="$role" --env POSTGRES_PASSWORD="$password" \
  --env DAROOBANK_SECRET_KEY="$key" \
  --env DAROOBANK_ALLOWED_HOSTS="$host" --env DAROOBANK_HSTS_SECONDS=3600 \
  --env DAROOBANK_TRUST_PROXY_SSL_HEADER=1 --env DAROOBANK_TRUSTED_PROXY_CIDRS="$gateway/32" \
  "$name" > /dev/null

for attempt in $(seq 1 30); do
  if in_image python deploy/healthcheck.py 2> /dev/null; then break; fi
  sleep 1
done
in_image python deploy/healthcheck.py || fail 'the server does not answer'

[ "$(in_image id -u)" = 10001 ] || fail 'the server does not run as its own user'
[ "$(in_image stat -c %u /app/manage.py)" = 0 ] || fail 'the server owns its own code'
for path in .env .env.local .git .cache backups node_modules context-probe.dump docs tests daroobank/test_error_pages.py daroobank/synthetic_test_settings.py; do
  if in_image test -e "$path"; then fail "$path was copied into the image"; fi
done
for path in css/site.css js/site.js fonts/Vazirmatn.woff2; do
  in_image test -s "staticfiles/$path" || fail "$path was not collected"
done
in_image python manage.py check_deployment_readiness --strict || fail 'the strict readiness report is not clean'
in_image python -m pip check || fail 'the installed packages do not agree'
for statement in 'CREATE TABLE image_check (value integer)' 'DELETE FROM pricing_priceobservation WHERE false' \
  'SELECT 1 FROM auth_user'; do
  case $(in_image python manage.py shell -c \
    "from django.db import connection; connection.cursor().execute('$statement')" 2>&1 || true) in
    *'permission denied'*) ;; *) fail "the server role was allowed: $statement" ;;
  esac
done

[ "$(status "$url/")" = 301 ] || fail 'a plain request is not redirected'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/")" = 200 ] || fail 'the home page does not load'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/search/?q=$term")" = 200 ] || fail 'search does not load'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/prices/")" = 200 ] || fail 'the price page does not load'
for path in products/999999999 clinical/999999999 api/v1/products/999999999 api/v1/clinical/999999999; do
  [ "$(status -H 'X-Forwarded-Proto: https' "$url/$path/")" = 404 ] || fail "$path does not answer from the database"
done
[ "$(status -H 'X-Forwarded-Proto: https' "$url/$term/")" = 404 ] || fail 'an unknown path is not a 404'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/staff/")" = 404 ] || fail 'the staff portal is reachable'
logs=$(docker logs "$name" 2>&1)
case $logs in *'"status": 404'*) ;; *) fail 'a 404 was not logged' ;; esac
case $logs in *"$term"*) fail 'request content reached the logs' ;; esac
case $logs in *"$key"*|*"$password"*) fail 'a secret reached the logs' ;; esac
echo 'Production image checks passed.'
