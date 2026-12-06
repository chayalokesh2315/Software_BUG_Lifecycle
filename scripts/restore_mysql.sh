#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 || ! -f "$1" ]]; then
  echo "Usage: $0 backups/sbl_system_YYYYMMDDTHHMMSSZ.sql.gz" >&2
  exit 2
fi

# WARNING: applies the dump to the configured database. Use a separate empty database for recovery testing.
# Prefer restoring into a separate, empty database for recovery validation.
gzip -dc "$1" | docker compose exec -T mysql sh -c 'exec mysql -u root -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DATABASE"'
echo "Restore stream completed. Validate row counts and application health before switching traffic."
