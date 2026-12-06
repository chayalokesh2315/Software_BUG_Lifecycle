# SBL production upgrade – implementation notes

This package upgrades the supplied Flask SBL application in place. It is not a replacement application and does not include the original SQLite database or uploaded source archives; those remain in the original extracted project and are imported with the migration utility.

## Implemented changes

### Security and identity
- Public registration always creates a Tester; elevated roles can only be granted by an Admin.
- Registration validates usernames, email addresses and 12-character minimum passwords.
- Login attempts are throttled in the database by username/source address; counters are shared across Gunicorn workers.
- Sessions are cleared on login, permanent-session lifetime is bounded, and cookie flags are configurable for HTTPS.
- Logout is POST-only and CSRF-protected.
- Every POST form has a CSRF token; the RCA AJAX request sends its token as well.
- Admin role changes cannot demote the last administrator.
- Security response headers are applied; optional trusted-proxy handling is configurable.
- Bug attachments are outside the public static folder and are served only after bug-level authorization.

### Authorization and lifecycle integrity
- Project/bug scope is enforced on projects, bugs, releases, deployment details, linked Knowledge Base entries, similar-KB suggestions and attachments.
- Only Admins and Managers can assign bugs, assign testers, create releases, create deployments and administer release state.
- Developers can progress bugs assigned to them; assigned Testers can record test outcomes.
- Testers must be members of the project to be assigned as a tester.
- Only same-project bugs in Fixed/Testing/Closed can be attached to a release.
- Notifications for project membership, release and deployment events are committed with the triggering transaction.
- A central audit log records user-role, project, bug, KB, scan, release and deployment events. Admins can review it in the UI.

### Database and operations
- SQLite remains available for local development; MySQL 8+ is supported for production.
- The MySQL adapter supports the application's qmark parameter style and dashboard SQL has dialect-specific expressions.
- Added indexes, audit log, login throttle and persistent AI request-limit tables.
- Added idempotent `migrate_mysql.py` for the additional MySQL tables/indexes.
- Added one-time `migrate_sqlite_to_mysql.py`, which refuses a non-empty target, preserves IDs/relationships, supports dry-run and copies legacy attachments/source archives.
- Added Docker/Gunicorn deployment files, health check, persistent instance volume, backup/restore scripts and a production go-live checklist.

### Scanner and AI
- ZIP extraction checks path traversal, file count and total uncompressed size; uploaded source is scanned but never executed.
- The scanner retains the latest ten uploaded source archives per project while preserving scan history.
- Bug attachments are capped at 10 MB and allowed extensions are checked.
- QR generation now requires the real `qrcode` dependency; it no longer fabricates a non-scannable pseudo-QR.
- AI RCA rate limits are stored in the database rather than process memory.

## Validation performed in this environment

- Python compileall: passed.
- AST parsing of Python source: passed.
- SQLite schema initialization against a copy of the supplied legacy database: passed.
- Legacy SQLite data observed: 11 users, 4 projects, 12 bugs, 6 project scans, 12 notifications.
- POST-form CSRF token audit: passed; RCA AJAX token check: passed.
- ZIP-slip rejection and pure scanner/similarity checks: passed.

## Not yet verified – required before production cutover

- The Flask runtime/integration test suite is included but was not executed here because Flask dependencies could not be installed in this network-restricted environment.
- No live MySQL 8+ server or Docker engine was available here; connection behavior, schema execution, migration, transaction behavior and backup/restore must be tested against your target environment.
- No external HTTPS reverse proxy, SMTP provider, secrets manager, monitoring service or production host was configured.
- The application should receive an end-to-end test and independent security review before handling production data.

A passing local smoke test is not production certification. Complete `PRODUCTION_CHECKLIST.md` in the actual deployment environment.
