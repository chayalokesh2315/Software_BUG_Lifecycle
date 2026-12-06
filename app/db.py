"""
Database access layer.

Database access layer supporting SQLite (development) and MySQL 8+ (production).
All application SQL uses qmark placeholders; the MySQL adapter translates them.

"""
import sqlite3
import os
from flask import g, current_app

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sbl_system.db")

SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'Tester',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    created_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS project_members (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    project_role TEXT,
    UNIQUE (project_id, user_id),
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS bugs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    reproduction_steps TEXT,
    severity TEXT DEFAULT 'Medium',
    priority TEXT DEFAULT 'Medium',
    status TEXT DEFAULT 'New',
    reported_by INTEGER,
    assigned_to INTEGER,
    assigned_tester INTEGER,
    reopen_count INTEGER DEFAULT 0,
    attachment_path TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (reported_by) REFERENCES users(id),
    FOREIGN KEY (assigned_to) REFERENCES users(id),
    FOREIGN KEY (assigned_tester) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS bug_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bug_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    comment TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bug_id) REFERENCES bugs(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS bug_activity (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bug_id INTEGER NOT NULL,
    user_id INTEGER,
    action TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bug_id) REFERENCES bugs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS root_cause_analysis (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bug_id INTEGER NOT NULL,
    category TEXT NOT NULL,
    root_cause TEXT NOT NULL,
    preventive_action TEXT,
    technical_recommendation TEXT,
    created_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bug_id) REFERENCES bugs(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS knowledge_base (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    bug_id INTEGER,
    title TEXT NOT NULL,
    problem_summary TEXT,
    solution TEXT NOT NULL,
    tags TEXT,
    created_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (bug_id) REFERENCES bugs(id) ON DELETE SET NULL,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS releases (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    version_number TEXT NOT NULL,
    release_type TEXT DEFAULT 'Minor',
    release_notes TEXT,
    status TEXT DEFAULT 'Planned',
    released_at TIMESTAMP NULL,
    created_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS release_bugs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    release_id INTEGER NOT NULL,
    bug_id INTEGER NOT NULL,
    UNIQUE (release_id, bug_id),
    FOREIGN KEY (release_id) REFERENCES releases(id) ON DELETE CASCADE,
    FOREIGN KEY (bug_id) REFERENCES bugs(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS deployments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    release_id INTEGER NOT NULL,
    environment TEXT DEFAULT 'Staging',
    deployed_by INTEGER,
    verification_token TEXT UNIQUE,
    verified INTEGER DEFAULT 0,
    verification_notes TEXT,
    deployed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (release_id) REFERENCES releases(id) ON DELETE CASCADE,
    FOREIGN KEY (deployed_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    message TEXT NOT NULL,
    link TEXT,
    is_read INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS project_scans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    filename TEXT,
    stored_name TEXT,
    files_scanned INTEGER DEFAULT 0,
    findings_count INTEGER DEFAULT 0,
    bugs_created INTEGER DEFAULT 0,
    created_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id INTEGER,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    action TEXT NOT NULL,
    details TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL
);
CREATE TABLE IF NOT EXISTS ai_request_limits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    requested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS login_attempts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username_key TEXT NOT NULL,
    remote_key TEXT NOT NULL,
    attempted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username_ci ON users(LOWER(username));
CREATE UNIQUE INDEX IF NOT EXISTS idx_users_email_ci ON users(LOWER(email));
CREATE INDEX IF NOT EXISTS idx_project_members_user ON project_members(user_id, project_id);
CREATE INDEX IF NOT EXISTS idx_bugs_project_status ON bugs(project_id, status);
CREATE INDEX IF NOT EXISTS idx_bugs_assigned_to ON bugs(assigned_to, status);
CREATE INDEX IF NOT EXISTS idx_bug_activity_bug_created ON bug_activity(bug_id, created_at);
CREATE INDEX IF NOT EXISTS idx_bug_comments_bug_created ON bug_comments(bug_id, created_at);
CREATE INDEX IF NOT EXISTS idx_releases_project_created ON releases(project_id, created_at);
CREATE INDEX IF NOT EXISTS idx_notifications_user_read_created ON notifications(user_id, is_read, created_at);
CREATE INDEX IF NOT EXISTS idx_project_scans_project_created ON project_scans(project_id, created_at);
CREATE INDEX IF NOT EXISTS idx_audit_entity_created ON audit_log(entity_type, entity_id, created_at);
CREATE INDEX IF NOT EXISTS idx_ai_request_user_time ON ai_request_limits(user_id, requested_at);
CREATE INDEX IF NOT EXISTS idx_login_attempts_username_remote_time ON login_attempts(username_key, remote_key, attempted_at);
CREATE INDEX IF NOT EXISTS idx_login_attempts_remote_time ON login_attempts(remote_key, attempted_at);
"""


class MySQLConnectionAdapter:
    """Small compatibility adapter for the project's sqlite-style execute API."""
    def __init__(self, connection):
        self.connection = connection
        self.dialect = "mysql"

    def execute(self, sql, params=()):
        cursor = self.connection.cursor()
        cursor.execute(sql.replace("?", "%s"), params)
        return cursor

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()


def _mysql_connection(uri):
    try:
        import pymysql
        from pymysql.cursors import DictCursor
        from urllib.parse import urlparse, unquote
    except ImportError as exc:
        raise RuntimeError("MySQL is configured but PyMySQL is missing. Install requirements.txt.") from exc

    parsed = urlparse(uri.replace("mysql+pymysql://", "mysql://", 1))
    database = parsed.path.lstrip("/")
    if not database:
        raise RuntimeError("SBL_DATABASE_URL must include a database name.")
    ssl_ca = os.environ.get("SBL_DB_SSL_CA")
    ssl_options = {"ca": ssl_ca} if ssl_ca else None
    remote_host = (parsed.hostname or "localhost").lower()
    if os.environ.get("SBL_ENV", "").lower() == "production" and remote_host not in {"localhost", "127.0.0.1", "mysql"} and not ssl_ca:
        raise RuntimeError("Set SBL_DB_SSL_CA for TLS verification when connecting to remote MySQL.")
    return MySQLConnectionAdapter(pymysql.connect(
        host=parsed.hostname or "localhost",
        port=parsed.port or 3306,
        user=unquote(parsed.username or ""),
        password=unquote(parsed.password or ""),
        database=database,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
        connect_timeout=10,
        ssl=ssl_options,
    ))


def is_mysql(db):
    return getattr(db, "dialect", "sqlite") == "mysql"


def get_db():
    if "db" not in g:
        uri = current_app.config.get("DATABASE_URL")
        if uri and uri.startswith(("mysql://", "mysql+pymysql://")):
            g.db = _mysql_connection(uri)
        elif uri and uri.startswith("sqlite:///"):
            path = uri[len("sqlite:///"):]
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            g.db = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
        elif uri:
            raise RuntimeError("Unsupported SBL_DATABASE_URL. Use mysql+pymysql:// or sqlite:///. ")
        else:
            path = current_app.config.get("SQLITE_PATH", DB_PATH)
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            g.db = sqlite3.connect(path, detect_types=sqlite3.PARSE_DECLTYPES)
            g.db.row_factory = sqlite3.Row
            g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

def close_db(e=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(path=DB_PATH):
    """Initialize local SQLite. MySQL is provisioned using schema_mysql.sql."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(SCHEMA_SQLITE)
    db.commit()
    cols = {r[1] for r in db.execute("PRAGMA table_info(bugs)").fetchall()}
    if "assigned_tester" not in cols:
        db.execute("ALTER TABLE bugs ADD COLUMN assigned_tester INTEGER REFERENCES users(id)")
    if "reopen_count" not in cols:
        db.execute("ALTER TABLE bugs ADD COLUMN reopen_count INTEGER DEFAULT 0")
    db.commit()
    db.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    uri = app.config.get("DATABASE_URL")
    if not uri or uri.startswith("sqlite:"):
        if uri and uri.startswith("sqlite:///"):
            path = uri[len("sqlite:///"):]
        else:
            path = app.config.get("SQLITE_PATH", DB_PATH)
        init_db(path)


def record_audit(db, actor_user_id, entity_type, entity_id, action, details=None):
    """Write an audit event in the caller's transaction."""
    import json
    payload = json.dumps(details, ensure_ascii=False, default=str) if details is not None else None
    db.execute(
        "INSERT INTO audit_log (actor_user_id, entity_type, entity_id, action, details) VALUES (?, ?, ?, ?, ?)",
        (actor_user_id, entity_type, entity_id, action, payload),
    )
