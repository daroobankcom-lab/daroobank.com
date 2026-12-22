#!/bin/sh
# Build the production image and probe it against the running Compose database.
# For CI and local checks only: the containers and the image name are disposable.
set -eu

name=daroobank-production-check
host=www.example.test
term=probe-term-that-must-not-be-logged
url=http://127.0.0.1:8001

fail() { echo "::error::Production image: $1"; exit 1; }
status() { curl -sS -o /dev/null -w '%{http_code}' -H "Host: $host" "$@"; }
in_image() { docker exec "$name" "$@"; }
finish() {
  result=$?
  if [ "$result" -ne 0 ]; then docker logs --tail 50 "$name" 2>&1 || true; fi
  docker rm -f "$name" > /dev/null 2>&1 || true
}
trap finish EXIT

network=$(docker inspect -f '{{range $key, $value := .NetworkSettings.Networks}}{{$key}}{{end}}' "$(docker compose ps -q db)")
# Requests from this host reach the container from the network's gateway address.
gateway=$(docker network inspect -f '{{(index .IPAM.Config 0).Gateway}}' "$network")
docker build --quiet --file Dockerfile.production --tag "$name" .
docker run --detach --name "$name" --network "$network" --publish 127.0.0.1:8001:8000 \
  --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges \
  --env POSTGRES_HOST=db --env POSTGRES_DB --env POSTGRES_USER --env POSTGRES_PASSWORD \
  --env DAROOBANK_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')" \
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
for path in .env .env.local .git docs tests daroobank/test_error_pages.py daroobank/synthetic_test_settings.py; do
  if in_image test -e "$path"; then fail "$path was copied into the image"; fi
done
for path in css/site.css js/site.js fonts/Vazirmatn.woff2; do
  in_image test -s "staticfiles/$path" || fail "$path was not collected"
done
in_image python manage.py check_deployment_readiness --strict || fail 'the strict readiness report is not clean'

[ "$(status "$url/")" = 301 ] || fail 'a plain request is not redirected'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/")" = 200 ] || fail 'the home page does not load'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/search/?q=$term")" = 200 ] || fail 'search does not load'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/$term/")" = 404 ] || fail 'an unknown path is not a 404'
[ "$(status -H 'X-Forwarded-Proto: https' "$url/staff/")" = 404 ] || fail 'the staff portal is reachable'
logs=$(docker logs "$name" 2>&1)
case $logs in *'"status": 404'*) ;; *) fail 'a 404 was not logged' ;; esac
case $logs in *"$term"*) fail 'request content reached the logs' ;; esac
echo 'Production image checks passed.'
