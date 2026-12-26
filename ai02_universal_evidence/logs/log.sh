#!/bin/bash
# append-only worklog: UTC, epoch, uptime, event
LOG=/tmp/ai02z/WORKLOG.tsv
[ -f "$LOG" ] || printf 'utc\tepoch\tuptime_s\tevent\n' > "$LOG"
printf '%s\t%s\t%s\t%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(date -u +%s)" "$(cut -d' ' -f1 /proc/uptime)" "$*" >> "$LOG"
