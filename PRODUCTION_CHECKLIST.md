# SBL production go-live checklist

## Infrastructure
- [ ] Deploy behind an HTTPS reverse proxy; the Flask/Gunicorn port is not internet-facing.
- [ ] Set `SBL_ENV=production`, a unique random `SBL_SECRET_KEY` (32+ characters), and `SBL_COOKIE_SECURE=1`.
- [ ] Use a least-privilege MySQL account; do not expose MySQL publicly.
- [ ] Store secrets in a secrets manager or protected environment configuration, never in Git.
- [ ] Persist `/app/instance` and monitor available disk space.

## Database and data
- [ ] Apply `schema_mysql.sql` to a new database or run `migrate_mysql.py` on an existing installation.
- [ ] For existing SQLite installations, back up the source DB and files, run the importer in dry-run mode, then migrate before creating any new administrator.
- [ ] Validate row counts, key relationships, attachment downloads, and project archive downloads after migration.
- [ ] Schedule encrypted off-host backups with `scripts/backup_mysql.sh` and test restoration to a separate database.
- [ ] Restrict direct write access to audit records and retain logs according to organizational policy.

## Application security
- [ ] Verify registration cannot create Admin users.
- [ ] Verify CSRF protection on every state-changing form and the RCA AJAX request.
- [ ] Verify project membership and assigned-role checks for bugs, KB entries, releases, attachments, and deployments.
- [ ] Verify login and AI rate limits work across multiple Gunicorn workers.
- [ ] Verify the deployment QR code resolves to a valid QR payload and the public verification token is unguessable.
- [ ] Verify file upload limits, private attachment access, and ZIP traversal/size protections.
- [ ] Rotate any credentials previously committed or embedded in source code.

## Operational readiness
- [ ] Run `python -m compileall -q app tests` and `pytest -q` in CI.
- [ ] Run integration and end-to-end tests against a real MySQL 8+ instance.
- [ ] Test concurrent bug updates, notifications, releases, and deployment verification.
- [ ] Configure error monitoring, structured logs, uptime alerts, and disk/database capacity alerts.
- [ ] Perform backup restoration and incident-response drills.
- [ ] Conduct a security review/penetration test before handling real customer or production data.

A successful local test is not equivalent to a production certification. Complete every checkbox in the target deployment environment.
