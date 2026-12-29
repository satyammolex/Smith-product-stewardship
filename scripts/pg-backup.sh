#!/usr/bin/env sh
set -eu

: "${POSTGRES_USER:=stewardship}"
: "${POSTGRES_DB:=stewardship}"
: "${BACKUP_DIR:=./backups}"

mkdir -p "$BACKUP_DIR"
timestamp=$(date -u +%Y%m%dT%H%M%SZ)
output="$BACKUP_DIR/${POSTGRES_DB}-${timestamp}.dump"

docker compose exec -T postgres pg_dump \
  -U "$POSTGRES_USER" \
  -d "$POSTGRES_DB" \
  --format=custom \
  --file="/tmp/stewardship.dump"

docker compose cp postgres:/tmp/stewardship.dump "$output"
docker compose exec -T postgres rm -f /tmp/stewardship.dump
chmod 600 "$output"
echo "PostgreSQL backup written: $output"
