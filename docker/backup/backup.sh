#!/bin/sh
# Nightly: compressed custom-format dumps of the n8n and ops databases, 7 days kept. Restore is tested in CI.
set -eu
while true; do
  ts=$(date -u +%Y%m%dT%H%M%SZ)
  for db in n8n ops; do
    pg_dump -h postgres -U n8n -Fc -d "$db" -f "/backups/$db-$ts.dump"
    echo "backup $db-$ts.dump $(wc -c < /backups/$db-$ts.dump) bytes"
  done
  find /backups -name '*.dump' -mtime +7 -delete
  [ "${BACKUP_ONCE:-}" = "1" ] && exit 0
  sleep "${BACKUP_INTERVAL_S:-86400}"
done
