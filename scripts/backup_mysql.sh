#!/usr/bin/env bash
set -euo pipefail

# Run from the project root with Docker Compose and a configured .env file.
backup_dir="${SBL_BACKUP_DIR:-./backups}"
mkdir -p "$backup_dir"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
file="$backup_dir/sbl_system_${stamp}.sql.gz"

docker compose exec -T mysql sh -c 'exec mysqldump --single-transaction --routines --triggers -u root -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"' \
  | gzip > "$file"

echo "Created $file"
