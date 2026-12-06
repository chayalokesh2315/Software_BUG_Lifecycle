"""Apply idempotent SBL schema upgrades to an existing MySQL 8+ database."""
import os
from urllib.parse import unquote, urlparse

INDEXES = {
    "idx_project_members_user": ("project_members", "user_id, project_id"),
    "idx_bugs_project_status": ("bugs", "project_id, status"),
    "idx_bugs_assigned_to": ("bugs", "assigned_to, status"),
    "idx_bug_activity_bug_created": ("bug_activity", "bug_id, created_at"),
    "idx_bug_comments_bug_created": ("bug_comments", "bug_id, created_at"),
    "idx_releases_project_created": ("releases", "project_id, created_at"),
    "idx_notifications_user_read_created": ("notifications", "user_id, is_read, created_at"),
    "idx_project_scans_project_created": ("project_scans", "project_id, created_at"),
    "idx_audit_entity_created": ("audit_log", "entity_type, entity_id, created_at"),
    "idx_ai_request_user_time": ("ai_request_limits", "user_id, requested_at"),
    "idx_login_attempts_username_remote_time": ("login_attempts", "username_key, remote_key, attempted_at"),
    "idx_login_attempts_remote_time": ("login_attempts", "remote_key, attempted_at"),
}


def main():
    from dotenv import load_dotenv
    load_dotenv()
    import pymysql
    from pymysql.cursors import DictCursor
    uri = os.environ.get("SBL_DATABASE_URL", "")
    if not uri.startswith(("mysql://", "mysql+pymysql://")):
        raise SystemExit("Set SBL_DATABASE_URL to a mysql+pymysql:// URL.")
    parsed = urlparse(uri.replace("mysql+pymysql://", "mysql://", 1))
    database = parsed.path.lstrip("/")
    if not database:
        raise SystemExit("SBL_DATABASE_URL must include a database name.")
    conn = pymysql.connect(host=parsed.hostname or "localhost", port=parsed.port or 3306,
        user=unquote(parsed.username or ""), password=unquote(parsed.password or ""),
        database=database, charset="utf8mb4", cursorclass=DictCursor, autocommit=False,
        ssl={"ca": os.environ["SBL_DB_SSL_CA"]} if os.environ.get("SBL_DB_SSL_CA") else None)
    try:
        with conn.cursor() as cur:
            cur.execute("SHOW TABLES LIKE 'users'")
            if not cur.fetchone():
                raise RuntimeError("Base schema is missing. Apply schema_mysql.sql first.")
            cur.execute("""CREATE TABLE IF NOT EXISTS audit_log (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                actor_user_id INT NULL,
                entity_type VARCHAR(50) NOT NULL,
                entity_id BIGINT NULL,
                action VARCHAR(100) NOT NULL,
                details TEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            cur.execute("""CREATE TABLE IF NOT EXISTS ai_request_limits (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                requested_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            cur.execute("""CREATE TABLE IF NOT EXISTS login_attempts (
                id BIGINT AUTO_INCREMENT PRIMARY KEY,
                username_key VARCHAR(255) NOT NULL,
                remote_key CHAR(64) NOT NULL,
                attempted_at DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            for name, (table, columns) in INDEXES.items():
                cur.execute("""SELECT COUNT(*) AS n FROM information_schema.statistics
                               WHERE table_schema = DATABASE() AND table_name = %s AND index_name = %s""",
                            (table, name))
                if cur.fetchone()["n"] == 0:
                    cur.execute(f"CREATE INDEX `{name}` ON `{table}` ({columns})")
            cur.execute("""CREATE TABLE IF NOT EXISTS schema_migrations (
                version VARCHAR(100) PRIMARY KEY,
                applied_at DATETIME DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
            cur.execute("INSERT IGNORE INTO schema_migrations(version) VALUES ('004_auth_rate_limit_indexes')")
        conn.commit()
        print("MySQL schema upgrades applied successfully.")
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
