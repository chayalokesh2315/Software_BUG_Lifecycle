"""One-time, transactional SQLite -> MySQL migration for existing SBL installations.

Run after provisioning the MySQL schema and BEFORE creating a new administrator.
The script refuses a non-empty destination to prevent accidental duplicate imports.
"""
import argparse
import os
import shutil
import sqlite3
from pathlib import Path
from urllib.parse import unquote, urlparse

TABLE_ORDER = [
    "users", "projects", "project_members", "bugs", "bug_comments", "bug_activity",
    "root_cause_analysis", "knowledge_base", "releases", "release_bugs", "deployments",
    "project_scans", "notifications",
]


def mysql_connect(uri):
    try:
        import pymysql
        from pymysql.cursors import DictCursor
    except ImportError as exc:
        raise SystemExit("Install requirements.txt first (PyMySQL is required).") from exc
    if not uri or not uri.startswith(("mysql://", "mysql+pymysql://")):
        raise SystemExit("Set SBL_DATABASE_URL to a mysql+pymysql:// connection URL.")
    parsed = urlparse(uri.replace("mysql+pymysql://", "mysql://", 1))
    database = parsed.path.lstrip("/")
    if not database:
        raise SystemExit("SBL_DATABASE_URL must include the target database name.")
    return pymysql.connect(
        host=parsed.hostname or "localhost", port=parsed.port or 3306,
        user=unquote(parsed.username or ""), password=unquote(parsed.password or ""),
        database=database, charset="utf8mb4", cursorclass=DictCursor,
        autocommit=False, connect_timeout=10,
        ssl={"ca": os.environ["SBL_DB_SSL_CA"]} if os.environ.get("SBL_DB_SSL_CA") else None,
    )


def copy_uploads(source_root, upload_folder, project_upload_folder):
    source_root = Path(source_root)
    pairs = [
        (source_root / "app" / "static" / "uploads", Path(upload_folder)),
        (source_root / "instance" / "project_uploads", Path(project_upload_folder)),
    ]
    copied = 0
    for source, destination in pairs:
        if source.exists():
            destination.mkdir(parents=True, exist_ok=True)
            for item in source.iterdir():
                if item.is_file():
                    shutil.copy2(item, destination / item.name)
                    copied += 1
    return copied


def migrate(source_db, mysql_uri, dry_run=False):
    src = sqlite3.connect(source_db)
    src.row_factory = sqlite3.Row
    target = mysql_connect(mysql_uri)
    copied_rows = {}
    try:
        with target.cursor() as cur:
            cur.execute("SET FOREIGN_KEY_CHECKS=1")
            # Do not merge silently into an existing installation.
            for table in TABLE_ORDER:
                cur.execute("SHOW TABLES LIKE %s", (table,))
                if not cur.fetchone():
                    raise RuntimeError(f"Target table '{table}' is missing. Apply schema_mysql.sql first.")
                cur.execute(f"SELECT COUNT(*) AS n FROM `{table}`")
                if cur.fetchone()["n"]:
                    raise RuntimeError(f"Target table '{table}' is not empty. Migration stopped without importing data.")

            for table in TABLE_ORDER:
                src_tables = {r[0] for r in src.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if table not in src_tables:
                    copied_rows[table] = 0
                    continue
                source_columns = [r[1] for r in src.execute(f"PRAGMA table_info(`{table}`)")]
                cur.execute(f"SHOW COLUMNS FROM `{table}`")
                target_columns = {r["Field"] for r in cur.fetchall()}
                columns = [c for c in source_columns if c in target_columns]
                if not columns:
                    copied_rows[table] = 0
                    continue
                placeholders = ", ".join(["%s"] * len(columns))
                column_sql = ", ".join(f"`{c}`" for c in columns)
                rows = src.execute(f"SELECT {column_sql} FROM `{table}`").fetchall()
                statement = f"INSERT INTO `{table}` ({column_sql}) VALUES ({placeholders})"
                for row in rows:
                    cur.execute(statement, tuple(row[c] for c in columns))
                copied_rows[table] = len(rows)
        if dry_run:
            target.rollback()
        else:
            target.commit()
    except Exception:
        target.rollback()
        raise
    finally:
        target.close()
        src.close()
    return copied_rows


def main():
    from dotenv import load_dotenv
    load_dotenv()
    parser = argparse.ArgumentParser(description="Migrate SBL data from SQLite to MySQL.")
    parser.add_argument("--sqlite", default="sbl_system.db", help="Path to the source SQLite database")
    parser.add_argument("--dry-run", action="store_true", help="Validate and roll back instead of committing")
    parser.add_argument("--skip-files", action="store_true", help="Do not copy attachment/source ZIP files")
    args = parser.parse_args()
    if not os.path.isfile(args.sqlite):
        raise SystemExit(f"SQLite database not found: {args.sqlite}")
    uri = os.environ.get("SBL_DATABASE_URL")
    if not args.skip_files and not args.dry_run:
        upload_folder = os.environ.get("SBL_UPLOAD_FOLDER", "instance/uploads")
        project_folder = os.environ.get("SBL_PROJECT_UPLOAD_FOLDER", "instance/project_uploads")
        count = copy_uploads(Path(args.sqlite).resolve().parent, upload_folder, project_folder)
        print(f"Copied {count} attachment/source archive files before importing rows.")
    rows = migrate(args.sqlite, uri, dry_run=args.dry_run)
    print(("Dry run complete" if args.dry_run else "Database migration committed") + ":")
    for table, count in rows.items():
        print(f"  {table}: {count} rows")
    print("Keep the original SQLite database and a verified backup until the MySQL app passes acceptance tests.")


if __name__ == "__main__":
    main()
