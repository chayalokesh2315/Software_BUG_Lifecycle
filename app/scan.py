"""Helper: take an uploaded project .zip, scan it, and auto-create bugs.
Used by app/projects.py (no blueprint of its own)."""
import os
from werkzeug.utils import secure_filename
from flask import current_app
import sqlite3
import shutil
import tempfile
from .db import get_db, record_audit
from .scanner import safe_extract, scan_project, group_findings

MAX_BUGS_PER_SCAN = 100
MAX_ARCHIVES_PER_PROJECT = 10


def ensure_tables(db):
    if not isinstance(db, sqlite3.Connection):
        db.execute("""CREATE TABLE IF NOT EXISTS project_scans (
            id INT AUTO_INCREMENT PRIMARY KEY,
            project_id INT NOT NULL,
            filename VARCHAR(255), stored_name VARCHAR(255),
            files_scanned INT DEFAULT 0, findings_count INT DEFAULT 0,
            bugs_created INT DEFAULT 0, created_by INT,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY (created_by) REFERENCES users(id)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")
    else:
        db.execute("""CREATE TABLE IF NOT EXISTS project_scans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            filename TEXT, stored_name TEXT,
            files_scanned INTEGER, findings_count INTEGER, bugs_created INTEGER,
            created_by INTEGER, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE)""")
        columns = {row[1] for row in db.execute("PRAGMA table_info(project_scans)").fetchall()}
        if "stored_name" not in columns:
            db.execute("ALTER TABLE project_scans ADD COLUMN stored_name TEXT")
    db.commit()


def run_scan_for_project(project_id, zip_file, user):
    """user = g.user row. Returns a summary dict; raises ValueError on bad input."""
    if not zip_file or not zip_file.filename or not zip_file.filename.lower().endswith(".zip"):
        raise ValueError("Please upload a .zip file of your project.")
    db = get_db()
    ensure_tables(db)
    upload_dir = current_app.config["PROJECT_UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    # ".upload" (not ".zip"): the Flask dev-server reloader restarts the app whenever a .zip changes,
    # which would kill this very request in the middle of the scan.
    stored_name = os.urandom(8).hex() + ".upload"
    stored_path = os.path.join(upload_dir, stored_name)
    zip_file.save(stored_path)

    tmp = tempfile.mkdtemp(prefix="sbl_scan_")
    try:
        zpath = stored_path
        src = os.path.join(tmp, "src")
        os.makedirs(src)
        try:
            safe_extract(zpath, src)
        except Exception as e:  # BadZipFile, ValueError
            try:
                os.remove(stored_path)
            except OSError:
                pass
            raise ValueError(str(e) or "Invalid zip file.")
        try:
            scanned, findings = scan_project(src)
        except Exception:
            try:
                os.remove(stored_path)
            except OSError:
                pass
            raise
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    groups = group_findings(findings)
    created = 0
    for grp in groups[:MAX_BUGS_PER_SCAN]:
        if db.execute("SELECT id FROM bugs WHERE project_id=? AND title=?",
                      (project_id, grp["title"])).fetchone():
            continue
        cur = db.execute(
            """INSERT INTO bugs (project_id, title, description, reproduction_steps,
               severity, priority, status, reported_by) VALUES (?,?,?,?,?,?, 'New', ?)""",
            (project_id, grp["title"], grp["description"], grp["steps"],
             grp["severity"], grp["priority"], user["id"]))
        action = "Bug auto-detected by project scanner (upload by %s)." % user["username"]
        db.execute("INSERT INTO bug_activity (bug_id, user_id, action) VALUES (?,?,?)",
                   (cur.lastrowid, user["id"], action))
        record_audit(db, user["id"], "bug", cur.lastrowid, "scanner_created", {"project_id": project_id, "rule_title": grp["title"]})
        created += 1
    scan_cur = db.execute("""INSERT INTO project_scans (project_id, filename, stored_name, files_scanned,
                  findings_count, bugs_created, created_by) VALUES (?,?,?,?,?,?,?)""",
               (project_id, secure_filename(zip_file.filename)[:255], stored_name, scanned, len(findings), created, user["id"]))
    scan_id = scan_cur.lastrowid
    record_audit(db, user["id"], "project_scan", scan_id, "completed", {"files_scanned": scanned, "findings": len(findings), "bugs_created": created})
    db.commit()
    # Retain scan history while limiting stored source archives to the newest ten per project.
    old_scans = db.execute(
        "SELECT id, stored_name FROM project_scans WHERE project_id = ? AND stored_name IS NOT NULL ORDER BY id DESC",
        (project_id,),
    ).fetchall()[MAX_ARCHIVES_PER_PROJECT:]
    for old in old_scans:
        db.execute("UPDATE project_scans SET stored_name = NULL WHERE id = ?", (old["id"],))
    if old_scans:
        db.commit()
        for old in old_scans:
            try:
                os.remove(os.path.join(upload_dir, old["stored_name"]))
            except OSError:
                pass
    return dict(files_scanned=scanned, findings=len(findings), bugs_created=created, groups=groups)
