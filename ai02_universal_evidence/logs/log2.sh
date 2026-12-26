#!/usr/bin/env bash
# Append-only worklog writer for the workspace copy (the /tmp copy died with the sandbox).
# usage: ./log2.sh "event"
set -euo pipefail
WL="$(cd "$(dirname "$0")" && pwd)/WORKLOG.tsv"
[ -f "$WL" ] || printf 'utc\tepoch\tuptime_s\tevent\n' > "$WL"
printf '%s\t%s\t%.2f\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(date -u +%s)" "$(cut -d' ' -f1 /proc/uptime)" "$1" >> "$WL"
