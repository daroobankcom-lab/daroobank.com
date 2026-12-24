#!/bin/sh
# Look for known vulnerabilities in the image that deploy/check_image.sh built, system packages included.
# Fails on a high or critical finding that already has a fix; the counts name everything else.
set -eu

name=daroobank-production-check
# Grype 0.124.0, by digest. It downloads the current vulnerability list on every run.
scanner=anchore/grype@sha256:1f1dad752e12491125b49047ad830c58b511b9a1346111d9136e91b52ff71da2
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

docker save --output "$work/image.tar" "$name"
chmod -R a+rX "$work"
# The scanner reads a file, not the Docker socket.
if ! docker run --rm --read-only --tmpfs /tmp:size=4g --cap-drop ALL --security-opt no-new-privileges \
  --env GRYPE_DB_CACHE_DIR=/tmp/db --env GRYPE_CHECK_FOR_APP_UPDATE=false \
  --volume "$work/image.tar:/image.tar:ro" "$scanner" docker-archive:/image.tar --output json > "$work/report.json"; then
  echo '::error::The image scan could not run.'
  exit 1
fi
summary=$(jq -er '
  "\(.distro.name) \(.distro.version), " + (.matches | "\(length) findings: " +
  (group_by(.vulnerability.severity) | map("\(.[0].vulnerability.severity) \(length)") | join(", ")))' "$work/report.json")
fixable=$(jq -r '[.matches[] | select((.vulnerability.severity | IN("High", "Critical")) and .vulnerability.fix.state == "fixed")
  | "\(.vulnerability.id) \(.artifact.name) \(.artifact.version) (fixed in \(.vulnerability.fix.versions | join(" or ")))"]
  | unique | join("; ")' "$work/report.json")
echo "::notice::Image scan: $summary"
if [ -n "$fixable" ]; then
  echo "::error::Image scan, fix available: $fixable"
  exit 1
fi
