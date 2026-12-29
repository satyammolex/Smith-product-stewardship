#!/usr/bin/env sh
set -eu

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 /path/to/backup.dump" >&2
  exit 2
fi

: "${POSTGRES_USER:=stewardship}"
: "${POSTGRES_DB:=stewardship}"
backup="$1"

if [ ! -f "$backup" ]; then
  echo "Backup file not found: $backup" >&2
  exit 2
fi

docker compose cp "$backup" postgres:/tmp/stewardship.restore.dump
docker compose exec -T postgres pg_restore \
  -U "$POSTGRES_USER" \
  -d "$POSTGRES_DB" \
  --clean \
  --if-exists \
  /tmp/stewardship.restore.dump
docker compose exec -T postgres rm -f /tmp/stewardship.restore.dump
