import secrets
from flask import Blueprint, render_template, request, redirect, url_for, flash, g, abort
from .db import get_db, record_audit
from .auth import login_required, roles_required
from .releases import get_release_or_404

bp = Blueprint("deploy", __name__, url_prefix="/deploy")

ENVIRONMENTS = ["Staging", "Production"]


def qr_svg_data_uri(text):
    """Generate a standards-compliant QR code for the public verification URL."""
    import qrcode
    import io
    import base64
    image = qrcode.make(text)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


@bp.route("/release/<int:release_id>/new", methods=("GET", "POST"))
@roles_required("Admin", "Manager")
def new_deployment(release_id):
    release = get_release_or_404(release_id)
    if request.method == "POST":
        environment = request.form.get("environment", "Staging")
        if environment not in ENVIRONMENTS:
            abort(400)
        token = secrets.token_urlsafe(32)
        db = get_db()
        cur = db.execute(
            """INSERT INTO deployments (release_id, environment, deployed_by, verification_token)
               VALUES (?, ?, ?, ?)""",
            (release_id, environment, g.user["id"], token),
        )
        record_audit(db, g.user["id"], "deployment", cur.lastrowid, "created", {"release_id": release_id, "environment": environment})
        members = db.execute("SELECT pm.user_id FROM project_members pm JOIN releases r ON r.project_id = pm.project_id WHERE r.id = ?", (release_id,)).fetchall()
        from .notifications import create_notification
        for member in members:
            create_notification(member["user_id"], f"A deployment was recorded for release {release['version_number']}.", url_for("deploy.detail", deployment_id=cur.lastrowid))
        db.commit()
        flash("Deployment recorded.", "success")
        return redirect(url_for("deploy.detail", deployment_id=cur.lastrowid))

    return render_template("deploy/new.html", release=release, environments=ENVIRONMENTS)


@bp.route("/<int:deployment_id>")
@login_required
def detail(deployment_id):
    db = get_db()
    deployment = db.execute(
        """SELECT d.*, r.version_number, r.project_id, p.name AS project_name
           FROM deployments d
           JOIN releases r ON r.id = d.release_id
           JOIN projects p ON p.id = r.project_id
           WHERE d.id = ?""",
        (deployment_id,),
    ).fetchone()
    if deployment is None:
        abort(404)
    from . import access
    access.require_project_access(db, deployment["project_id"])
    verify_url = url_for("deploy.verify", token=deployment["verification_token"], _external=True)
    qr_data = qr_svg_data_uri(verify_url)
    return render_template("deploy/detail.html", deployment=deployment, verify_url=verify_url, qr_data=qr_data)


@bp.route("/verify/<token>", methods=("GET", "POST"))
def verify(token):
    """Public field-audit link — reachable via the QR code without login."""
    db = get_db()
    deployment = db.execute(
        """SELECT d.*, r.version_number, p.name AS project_name
           FROM deployments d JOIN releases r ON r.id = d.release_id
           JOIN projects p ON p.id = r.project_id
           WHERE d.verification_token = ?""",
        (token,),
    ).fetchone()
    if deployment is None:
        abort(404)

    if request.method == "POST":
        if deployment["verified"]:
            flash("This deployment has already been verified.", "info")
            return redirect(url_for("deploy.verify", token=token))
        notes = request.form.get("verification_notes", "").strip()[:5000]
        updated = db.execute(
            "UPDATE deployments SET verified = 1, verification_notes = ? WHERE id = ? AND verified = 0",
            (notes, deployment["id"]),
        )
        if updated.rowcount:
            record_audit(db, None, "deployment", deployment["id"], "verified", {"notes": notes})
            if deployment["deployed_by"]:
                db.execute("INSERT INTO notifications (user_id, message, link) VALUES (?, ?, ?)",
                           (deployment["deployed_by"], f"Deployment {deployment['version_number']} was verified.", None))
            db.commit()
            flash("Deployment marked as verified. Thank you.", "success")
        else:
            db.rollback()
            flash("This deployment has already been verified.", "info")
        return redirect(url_for("deploy.verify", token=token))

    return render_template("deploy/verify.html", deployment=deployment)
