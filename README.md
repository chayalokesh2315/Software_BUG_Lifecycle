# Smart Bug Lifecycle, Root Cause Analysis and Release Management System

A web-based platform that manages the complete lifecycle of a software
bug — from report, through root cause analysis, to the release and
deployment that fixes it — with role-based access, a searchable
knowledge base, and an analytics dashboard.

Built to match the project synopsis: **Flask (Python) + MySQL + Bootstrap
+ Chart.js**, with the small adjustment described in *"Database: SQLite
by default"* below.

## Modules implemented

1. **User Management** — registration, login, role-based access
   (Admin / Manager / Developer / Tester)
2. **Project Management** — create projects, add team members with a
   project-specific role
3. **Bug Reporting** — title, description, reproduction steps, severity,
   priority, screenshot/log attachment
4. **Bug Assignment & Tracking** — assign to a developer, move through
   New → Assigned → In Progress → Fixed → Testing → Closed, comment
   thread, full activity log
5. **Root Cause Analysis** — category, root cause, preventive action,
   technical recommendation, attached to the bug
6. **Knowledge Base** — searchable articles with resolution steps, can
   link back to the originating bug
7. **Release & Patch Management** — versioned releases, attach fixed
   bugs to a release, status tracking (Planned → In Progress →
   Released → Rolled Back)
8. **Deployment Verification** — record a Staging/Production
   deployment, generates a unique verification link + QR code for
   field-audit sign-off (no login required to verify)
9. **Dashboard & Analytics** — bug counts, status/severity breakdowns,
   top resolvers, and a 14-day report trend, all via Chart.js

10. **Project Upload & Automatic Bug Detection** — upload a whole project
    as a `.zip` when creating a project (or later via *Scan Project*).
    The code is statically scanned (never executed) for syntax errors,
    hardcoded secrets, SQL injection patterns, eval/exec, debug mode,
    weak hashes, XSS sinks, bare excepts, etc., and each finding is
    filed as a bug. Rules live in `app/scanner.py` (`LINE_RULES`).

11. **Smart Recommendations** — a pure-Python TF-IDF/cosine similarity engine
    (`app/similarity.py`, no extra libraries) powers live duplicate-bug
    warnings on the report form and a "Similar Bugs & Past Solutions"
    panel (past root causes + Knowledge Base articles) on every bug.
12. **Advanced Analytics** — dashboard adds average time-to-fix by severity,
    reopened-bug tracking, root-cause category breakdown, developer
    workload, bugs per release and RCA coverage.
13. **Assigned-tester notifications** — Admin/Manager assigns a tester per
    bug; that tester is notified when the developer marks it Fixed.

14. **AI-assisted Root Cause Analysis** — "Suggest Root Cause & Fix" on every
    bug pre-fills the RCA form. With a Google Gemini key (`SBL_AI_KEY`) it
    sends the bug plus similar past bugs and Knowledge Base articles to
    Gemini; without a key, or if the call fails, an offline rule-based
    engine answers instead (`app/ai_assist.py`). A human always reviews
    the suggestion before saving.

### Enabling Gemini (optional)

```bash
# Windows (same terminal window you run the app from)
set SBL_AI_KEY=your-gemini-key
python run.py
```
Never put the key in the code or the zip. Models are tried newest first
(`gemini-3.8-flash`, then `3.7`, then `3.5`) so a retired model does not break the
feature; `SBL_AI_MODEL` pins one model and `SBL_AI_TIMEOUT` changes the wait
(default 20 s). Connections use IPv4 only, because blocked IPv6 on some networks
made requests hang. Run `python test_gemini.py` to check your key and connection.
When a key is set, the bug text is sent to Google to generate the suggestion.

## Quick start

```bash
cd sbl_system
pip install -r requirements.txt

# Optional: load demo data (5 users, a project, bugs, an RCA, a KB
# article, a release, and a verified deployment)
python seed.py

python run.py
# -> open http://127.0.0.1:5000
```

Demo logins (created by `seed.py`):

| Username      | Password    | Role      |
|---------------|-------------|-----------|
| `admin`       | admin123    | Admin     |
| `mgr_priya`   | manager123  | Manager   |
| `dev_rahul`   | dev123      | Developer |
| `dev_asha`    | dev123      | Developer |
| `tester_kiran`| test123     | Tester    |

Or skip seeding and register your own account from the login screen.

## Database configuration (SQLite development / MySQL 8+ production)

The application supports SQLite for local development and MySQL 8+ for production. The database is selected with `SBL_DATABASE_URL`. MySQL uses PyMySQL and a compatibility adapter for the existing parameterized SQL calls.

### Local development (SQLite)

```bash
pip install -r requirements.txt
python run.py
```

SQLite is initialized automatically. To use a separate development database, set `SBL_SQLITE_PATH`.

### Production (MySQL 8+)

1. Create a MySQL 8+ database and a least-privilege application user.
2. Apply the schema once: `mysql -u root -p < schema_mysql.sql`.
3. Set the environment variables shown in `.env.example` (do not commit `.env`). URL-encode special characters in database credentials.
4. Install dependencies with `pip install -r requirements.txt`.
5. Create the first administrator with `python create_admin.py`.
6. Run behind a production WSGI server and HTTPS reverse proxy. Do not use Flask's development server in production.

Example connection URL:

```text
mysql+pymysql://sbl_user:strong_password@127.0.0.1:3306/sbl_system
```

The MySQL schema is provisioned explicitly; the application does not attempt to create or alter a production schema automatically. Review and back up the database before applying future schema migrations.

### Security notes

- Public registration always creates a `Tester`; only an administrator can promote a user.
- `seed.py` contains intentionally weak demo credentials and is disabled unless `SBL_ALLOW_DEMO_SEED=1` is explicitly set. Use it only with disposable local data.
- Set a unique high-entropy `SBL_SECRET_KEY` and `SBL_ENV=production`.
- Set `SBL_COOKIE_SECURE=1` when serving over HTTPS.
- All state-changing HTML forms use CSRF tokens.

## QR verification codes

Deployment verification links are rendered as QR codes. If the
`qrcode` package is installed (`pip install qrcode pillow`), the app
generates spec-compliant QR codes automatically. Without it, it falls
back to a deterministic pattern image so the feature still works
end-to-end offline — swap points out in `app/deploy.py`.

## Project structure

```
sbl_system/
├── run.py                 # entry point
├── seed.py                 # demo data loader
├── requirements.txt
├── schema_mysql.sql        # production MySQL schema
└── app/
    ├── __init__.py          # app factory, blueprint registration
    ├── db.py                # DB connection + SQLite schema
    ├── auth.py               # login/register/roles
    ├── projects.py
    ├── bugs.py
    ├── rca.py
    ├── kb.py
    ├── releases.py
    ├── deploy.py
    ├── dashboard.py
    ├── templates/            # Jinja2 + Bootstrap 5
    └── static/css/style.css
```

## Notes for your report / viva

- Passwords are hashed with Werkzeug's `generate_password_hash`
  (PBKDF2), never stored in plain text.
- File uploads are restricted by extension and size (10MB cap) and
  saved under a randomized filename to avoid collisions/overwrites. Bug attachments are limited to 10 MB and served only through an authorization-checked route.
- Role checks are enforced server-side via the `@roles_required`
  decorator on every write route, not just hidden in the UI.
- The verification link uses a cryptographically random token
  (`secrets.token_urlsafe`), not a guessable sequential ID.


## Notification System

The system includes in-app notifications for important bug workflow events:
- A developer receives a notification when a bug is assigned to them.
- Project testers receive a notification when a bug moves to `Testing`.
- Users can view unread notifications from the bell icon in the navigation bar.
- Notifications can be marked as read individually or all at once.

Notifications are stored in the `notifications` database table.
# Production deployment with Docker Compose

1. Copy `.env.example` to `.env` and set unique, URL-safe MySQL credentials plus a random `SBL_SECRET_KEY` of at least 32 characters.
2. Set `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_ROOT_PASSWORD`, and `SBL_SECRET_KEY` in `.env`.
3. Review `schema_mysql.sql` and back up any existing data before migration.
4. Start the stack: `docker compose up --build -d`.
5. For a brand-new installation, create the first administrator with `docker compose exec web python create_admin.py`. For an existing SQLite installation, migrate the existing users/data first (instructions below); do not create a second administrator beforehand.
6. Put an HTTPS reverse proxy/load balancer in front of port 8000 and set `SBL_COOKIE_SECURE=1` after TLS is configured.
7. Verify `/healthz`, database backups, restore procedure, logs, and monitoring before accepting production traffic.

For direct HTTP smoke testing on localhost, set `SBL_COOKIE_SECURE=0` in `.env`; browser cookies will otherwise be withheld over HTTP. For real deployment, terminate TLS at a trusted reverse proxy and set `SBL_COOKIE_SECURE=1`. The app port is bound to localhost by default. Do not expose MySQL publicly. Use a secrets manager rather than committing `.env`.

## Tests

On Windows, install local dependencies with `pip install -r requirements.txt`; install test dependencies with `pip install -r requirements-dev.txt`. On Linux production, install `pip install -r requirements-prod.txt`. Run `python -m compileall -q app tests` and `pytest -q`. Tests use a temporary SQLite database; MySQL integration tests must also be run against a real MySQL 8+ instance before production release.




## File access

Bug attachments are stored outside Flask's public static directory and served only through an authenticated, bug-authorized download route. Project source archives and attachments are persisted under the Docker instance volume. Uploaded project ZIPs are extracted with path traversal and uncompressed-size checks; source files are scanned as text and never executed.

For internet-facing production, bind the application to a private interface, terminate HTTPS at a trusted reverse proxy, restrict inbound access to that proxy, set `SBL_COOKIE_SECURE=1`, and configure proxy headers only when the app cannot be reached directly by untrusted clients.


## Lifecycle integrity and audit trail

Bug lifecycle changes are recorded in `bug_activity`; project, user-role, release, deployment, and scan operations are recorded in `audit_log`. Notifications are written in the same database transaction as the action that generated them. Linked Knowledge Base entries are filtered through the viewer's bug access scope. Release membership is limited to bugs in the same project that have reached Fixed, Testing, or Closed.

Developers can advance bugs assigned to them through the implementation states; assigned Testers can record test outcomes; Admins and project Managers can administer the workflow. Deployment creation and release administration are restricted to Admins and Managers.


## Existing SQLite data migration

Do not discard the existing `sbl_system.db`. Back it up first. Provision MySQL and apply the base schema, then run the one-time importer from the upgraded project root:

```bash
# .env.example uses localhost port 3307 for the Compose MySQL service.
$env:SBL_DATABASE_URL = "mysql+pymysql://sbl_user:URL_ENCODED_PASSWORD@127.0.0.1:3307/sbl_system"
python migrate_sqlite_to_mysql.py --sqlite "C:\path\to\original\sbl_system.db" --dry-run
python migrate_sqlite_to_mysql.py --sqlite "C:\path\to\original\sbl_system.db"

# If running the app in Docker, copy migrated files into its persistent instance volume:
docker compose up -d web
$web = docker compose ps -q web
docker cp .\instance\uploads\. "$($web):/app/instance/uploads/"
docker cp .\instance\project_uploads\. "$($web):/app/instance/project_uploads/"
docker compose exec web python migrate_mysql.py
```

The importer refuses to write into a non-empty target, preserves primary keys and relationships, and copies legacy attachment and project-upload files from the original project folder. The SQLite database remains untouched. Run `python migrate_mysql.py` after the base schema is present to apply the idempotent audit/index upgrade. Create the first admin only after data migration; existing admin accounts and password hashes are preserved.

If the source database is in the original extracted project directory, run the command with that directory as the working directory or supply its absolute path. File copying assumes the original project folders `app/static/uploads` and `instance/project_uploads` sit beside the SQLite file.


The AI RCA per-user request limit is stored in MySQL/SQLite rather than process memory, so it is shared by Gunicorn workers. Administrators can review recorded events in the Audit Log. The audit log is append-only through the application UI; database administrators should separately restrict direct database mutation and retain backups.


Login attempts are rate-limited per username and source address using database-backed counters (8 attempts per username/source pair and 30 per source address in 15 minutes). The RCA AI limit is also database-backed. The project scanner retains the latest ten source ZIPs per project while preserving scan history. Bug attachments are limited to 10 MB and are never served from the public static directory.


For remote MySQL hosts, configure `SBL_DB_SSL_CA` with the trusted CA certificate. Production connections to remote MySQL hosts fail closed if no CA is configured. The local Docker Compose service name `mysql` is treated as an internal container-network connection.


For backups, run `scripts/backup_mysql.sh` from the Docker Compose project directory. Validate recovery using `scripts/restore_mysql.sh` against a separate empty test database; do not experiment with restores against the live production database.


When running behind a trusted reverse proxy, set `SBL_PROXY_HOPS` to the exact number of trusted proxy hops (commonly `1`) only after blocking direct untrusted access to Gunicorn. This makes HTTPS URL generation and source-IP rate limiting use the forwarded client metadata safely. Leave it at `0` for direct localhost development.
#   S o f t w a r e _ B U G _ L i f e c y c l e  
 #   S o f t w a r e _ B U G _ L i f e c y c l e  
 