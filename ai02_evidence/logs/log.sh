#!/bin/sh
# Append-only worklog entry: UTC, unix epoch, monotonic uptime, event.
LOG=/tmp/ai02x/WORKLOG.tsv
[ -f "$LOG" ] || printf 'utc\tepoch\tuptime_s\tevent\n' >> "$LOG"
printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(date +%s)" "$(cut -d' ' -f1 /proc/uptime)" "$*" >> "$LOG"
printf '%s | %s | %s\n' "$(date -u +%H:%M:%SZ)" "$(date +%s)" "$*"
