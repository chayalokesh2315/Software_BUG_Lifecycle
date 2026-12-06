from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from .db import get_db, record_audit
from .auth import login_required, roles_required
from . import access
from flask import abort

bp = Blueprint("kb", __name__, url_prefix="/kb")


@bp.route("/")
@login_required
def list_articles():
    db = get_db()
    q = request.args.get("q", "").strip()
    scope_sql, scope_params = access.bug_scope(g.user, "b")
    visibility = f"(k.bug_id IS NULL OR k.bug_id IN (SELECT b.id FROM bugs b WHERE {scope_sql}))"
    if q:
        like = f"%{q}%"
        articles = db.execute(
            f"""SELECT k.*, u.username FROM knowledge_base k LEFT JOIN users u ON u.id = k.created_by
               WHERE {visibility} AND (k.title LIKE ? OR k.problem_summary LIKE ? OR k.solution LIKE ? OR k.tags LIKE ?)
               ORDER BY k.created_at DESC""",
            (*scope_params, like, like, like, like),
        ).fetchall()
    else:
        articles = db.execute(
            f"""SELECT k.*, u.username FROM knowledge_base k LEFT JOIN users u ON u.id = k.created_by
               WHERE {visibility} ORDER BY k.created_at DESC""", scope_params
        ).fetchall()
    return render_template("kb/list.html", articles=articles, q=q)


@bp.route("/new", methods=("GET", "POST"))
@roles_required("Admin", "Manager")
def new_article():
    bug_id = request.args.get("bug_id", type=int)
    if request.method == "POST":
        db = get_db()
        title = request.form.get("title", "").strip()
        problem_summary = request.form.get("problem_summary", "").strip()
        solution = request.form.get("solution", "").strip()
        tags = request.form.get("tags", "").strip()
        linked_bug_id = request.form.get("bug_id", type=int) or None

        if linked_bug_id and not access.can_view_bug(db, g.user, linked_bug_id):
            abort(404)
        if not title or not solution:
            flash("Title and solution are required.", "danger")
        elif len(title) > 200 or len(tags) > 255:
            flash("Title must be at most 200 characters and tags at most 255 characters.", "danger")
        else:
            cur = db.execute(
                """INSERT INTO knowledge_base (bug_id, title, problem_summary, solution, tags, created_by)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (linked_bug_id, title, problem_summary, solution, tags, g.user["id"]),
            )
            record_audit(db, g.user["id"], "knowledge_base", cur.lastrowid, "created", {"bug_id": linked_bug_id, "title": title})
            db.commit()
            flash("Knowledge base article saved.", "success")
            return redirect(url_for("kb.list_articles"))

    return render_template("kb/new.html", bug_id=bug_id)


@bp.route("/<int:article_id>")
@login_required
def detail(article_id):
    db = get_db()
    article = db.execute(
        """SELECT k.*, u.username FROM knowledge_base k LEFT JOIN users u ON u.id = k.created_by
           WHERE k.id = ?""", (article_id,),
    ).fetchone()
    if article is None:
        abort(404)
    if article["bug_id"] and not access.can_view_bug(db, g.user, article["bug_id"]):
        abort(404)
    return render_template("kb/detail.html", article=article)
