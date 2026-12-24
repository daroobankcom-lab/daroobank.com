#!/bin/sh
# Build the production image and probe it against the running Compose database.
# For CI and local checks only: the containers and the image name are disposable.
set -eu

name=daroobank-production-check
host=www.example.test
term=probe-term-that-must-not-be-logged
url=http://127.0.0.1:8001
proxy=daroobank-proxy-check
# nginx stable; the digest keeps the check from changing without a commit.
proxy_image=nginx:stable-alpine@sha256:83cc137be6094da4a311e2882a048eb15d463ff06250f4c05dd611d27468bdce
work=$(mktemp -d)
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
  if [ "$result" -ne 0 ]; then docker logs --tail 50 "$name" 2>&1 || true; docker logs --tail 50 "$proxy" 2>&1 || true; fi
  docker rm -f "$name" "$proxy" > /dev/null 2>&1 || true
  rm -rf "$work"
  drop_role > /dev/null 2>&1 || true
}
trap finish EXIT

network=$(docker inspect -f '{{range $key, $value := .NetworkSettings.Networks}}{{$key}}{{end}}' "$(docker compose ps -q db)")
# Requests come from this host, through the network's gateway address, and from the proxy container.
subnet=$(docker network inspect -f '{{(index .IPAM.Config 0).Subnet}}' "$network")
docker build --quiet --file Dockerfile.production --tag "$name" .
if docker image inspect -f '{{json .Config.Env}}' "$name" | grep -Eq 'SECRET|PASSWORD|DAROOBANK_DEBUG'; then
  fail 'a secret or the debug switch is part of the image settings'
fi
history=$(docker history --no-trunc --format '{{.CreatedBy}}' "$name")
[ -n "$history" ] || fail 'the image history could not be read'
case $history in *SECRET*|*PASSWORD*) fail 'a secret is part of the image history' ;; esac

# Neither setting may start a server: one opens the staff portal, the other never answers.
for setting in DAROOBANK_DEBUG=1 WEB_CONCURRENCY=0; do
  if timeout 60 docker run --rm --env "$setting" "$name" > "$work/refused" 2>&1; then fail "the server accepted $setting"; fi
  grep -q "RuntimeError: ${setting%=*}" "$work/refused" || fail "the server did not refuse $setting by name"
done

# With the staff portal off, the server only reads five tables; the readiness report adds django_migrations.
drop_role
sql <<EOF
CREATE ROLE $role LOGIN PASSWORD '$password' NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
ALTER ROLE $role SET statement_timeout = '10s';
ALTER ROLE $role SET idle_in_transaction_session_timeout = '30s';
GRANT USAGE ON SCHEMA public TO $role;
GRANT SELECT ON catalog_productpresentation, clinical_clinicalpublication, clinical_clinicalpublicationwithdrawal,
  clinical_clinicalperiodicreview, pricing_priceobservation, django_migrations TO $role;
EOF
docker run --detach --name "$name" --network "$network" --network-alias app --publish 127.0.0.1:8001:8000 \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  --env POSTGRES_HOST=db --env POSTGRES_DB --env POSTGRES_USER="$role" --env POSTGRES_PASSWORD="$password" \
  --env DAROOBANK_SECRET_KEY="$key" \
  --env DAROOBANK_ALLOWED_HOSTS="$host" --env DAROOBANK_HSTS_SECONDS=3600 \
  --env DAROOBANK_TRUST_PROXY_SSL_HEADER=1 --env DAROOBANK_TRUSTED_PROXY_CIDRS="$subnet" \
  "$name" > /dev/null

for _ in $(seq 1 30); do
  if in_image python deploy/healthcheck.py 2> /dev/null; then break; fi
  sleep 1
done
in_image python deploy/healthcheck.py || fail 'the server does not answer'

[ "$(in_image id -u)" = 10001 ] || fail 'the server does not run as its own user'
[ "$(in_image stat -c %u /app/manage.py)" = 0 ] || fail 'the server owns its own code'
for path in .env .env.local .git .cache backups node_modules context-probe.dump docs/PRODUCTION_DEPLOYMENT_PLAN.md docs/ARCHITECTURE_DECISIONS tests daroobank/test_error_pages.py daroobank/synthetic_test_settings.py; do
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
for path in about api/v1/search api/v1/openapi.json api/v1/clinical robots.txt sitemap.xml; do
  case $path in *.*) ;; *) path=$path/ ;; esac
  [ "$(status -H 'X-Forwarded-Proto: https' "$url/$path")" = 200 ] || fail "$path does not load"
done
for path in products/999999999 clinical/999999999 api/v1/products/999999999 api/v1/clinical/999999999; do
  [ "$(status -H 'X-Forwarded-Proto: https' "$url/$path/")" = 404 ] || fail "$path does not answer from the database"
done
[ "$(status -H 'X-Forwarded-Proto: https' "$url/$term/")" = 404 ] || fail 'an unknown path is not a 404'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/staff/")" = 404 ] || fail 'the staff portal is reachable'

# The same server behind deploy/nginx.conf, with a certificate made for this run.
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj "/CN=$host" -addext "subjectAltName=DNS:$host" \
  -keyout "$work/privkey.pem" -out "$work/fullchain.pem" 2> /dev/null
docker cp "$name:/app/staticfiles" "$work/static" > /dev/null
# The proxy reads these files as its own user; the key is worthless after this run.
chmod -R a+rX "$work"
docker run --detach --name "$proxy" --network "$network" --user 101 --entrypoint nginx \
  --publish 127.0.0.1:8002:8080 --publish 127.0.0.1:8003:8443 \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  --volume "$PWD/deploy/nginx.conf:/etc/nginx/nginx.conf:ro" --volume "$work/static:/srv/static:ro" \
  --volume "$work/fullchain.pem:/etc/nginx/tls/fullchain.pem:ro" --volume "$work/privkey.pem:/etc/nginx/tls/privkey.pem:ro" \
  "$proxy_image" -g 'daemon off;' > /dev/null
sh deploy/check_proxy.sh "$host" 127.0.0.1 8002 8003 "$work/fullchain.pem" "$term" || fail 'the proxy check failed'
proxy_logs=$(docker logs "$proxy" 2>&1)
case $proxy_logs in *'"status":429'*) ;; *) fail 'the proxy did not log a refused request' ;; esac
case $proxy_logs in *"$term"*) fail 'request content reached the proxy logs' ;; esac

logs=$(docker logs "$name" 2>&1)
case $logs in *'"status": 404'*) ;; *) fail 'a 404 was not logged' ;; esac
case $logs in *"$term"*) fail 'request content reached the logs' ;; esac
case $logs in *"$key"*|*"$password"*) fail 'a secret reached the logs' ;; esac
echo 'Production image checks passed.'
