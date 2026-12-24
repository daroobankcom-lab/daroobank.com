#!/bin/sh
# Probe a running deploy/nginx.conf: check_proxy.sh HOST ADDRESS HTTP_PORT HTTPS_PORT CERTIFICATE TERM
# For CI and local checks only.
set -eu

host=$1 address=$2 http=$3 https=$4 certificate=$5 term=$6
site=https://$host:$https

fail() { echo "::error::Proxy: $1"; exit 1; }
get() { curl -sS --max-time 20 --cacert "$certificate" --resolve "$host:$https:$address" --resolve "$host:$http:$address" "$@"; }
status() { get -o /dev/null -w '%{http_code}' "$@"; }

for _ in $(seq 1 30); do
  if [ "$(status "$site/static/css/site.css" 2> /dev/null || true)" = 200 ]; then break; fi
  sleep 1
done

for path in css/site.css js/site.js fonts/Vazirmatn.woff2; do
  [ "$(status "$site/static/$path")" = 200 ] || fail "$path is not served"
done
headers=$(get -I "$site/static/css/site.css" | tr -d '\r')
case $headers in *'text/css'*) ;; *) fail 'the stylesheet has the wrong type' ;; esac
case $headers in *'nosniff'*) ;; *) fail 'static files may be sniffed' ;; esac
[ "$(status --path-as-is "$site/static/../etc/nginx/nginx.conf")" != 200 ] || fail 'a path left the static directory'
[ "$(status "$site/static/")" != 200 ] || fail 'the static directory is listed'

[ "$(status -w '%{http_code} %{redirect_url}' "http://$host:$http/about/")" = "301 https://$host/about/" ] ||
  fail 'plain HTTP is not redirected'
[ "$(status "$site/")" = 200 ] || fail 'the home page does not load'
[ "$(status -H 'X-Forwarded-Proto: http' "$site/")" = 200 ] || fail 'a client can set the forwarded scheme'
[ "$(status "$site/api/v1/openapi.json")" = 200 ] || fail 'the API contract does not load'
[ "$(status "$site/staff/login/")" = 404 ] || fail 'the staff portal is reachable'
# The page must be the proxy's own, because with the probes off the server answers 404 as well.
for path in health/live/ health/ready/ about/../health/live/ /health/live/; do
  case $(get --path-as-is "$site/$path") in *'<center>nginx</center>'*) ;; *) fail "$path reaches the server" ;; esac
done
case $(get -I "$site/" | tr -d '\r') in *[Ss]trict-[Tt]ransport-[Ss]ecurity*) ;; *) fail 'the HSTS header is lost' ;; esac
if status -H 'Host: other.example.test' "http://$host:$http/" > /dev/null 2>&1; then fail 'another host name is answered'; fi
[ "$(head -c 70000 /dev/zero | status -X POST --data-binary @- "$site/")" = 413 ] || fail 'a large body is accepted'

refused=0
for _ in $(seq 1 60); do
  [ "$(status "$site/search/?q=$term")" != 429 ] || refused=$((refused + 1))
done
[ "$refused" -gt 0 ] || fail 'requests are not limited'
[ "$(status "$site/static/css/site.css")" = 200 ] || fail 'static files share the page limit'
echo "Proxy checks passed; $refused of 60 quick searches were refused."
