import os
from dotenv import load_dotenv
from flask import Flask, session, g, redirect, url_for, flash
from werkzeug.middleware.proxy_fix import ProxyFix
from . import db as db_module

load_dotenv()


def create_app(test_config=None):
    app = Flask(__name__)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SBL_SECRET_KEY"),
        DATABASE_URL=os.environ.get("SBL_DATABASE_URL"),
        SQLITE_PATH=os.environ.get("SBL_SQLITE_PATH", db_module.DB_PATH),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=(os.environ.get("SBL_COOKIE_SECURE", "1" if os.environ.get("SBL_ENV") == "production" else "0") == "1"),
        PERMANENT_SESSION_LIFETIME=3600,
        MAX_CONTENT_LENGTH=50 * 1024 * 1024,
        UPLOAD_FOLDER=os.environ.get("SBL_UPLOAD_FOLDER", os.path.join(app.instance_path, "uploads")),
        PROJECT_UPLOAD_FOLDER=os.environ.get("SBL_PROJECT_UPLOAD_FOLDER", os.path.join(app.instance_path, "project_uploads")),
        MAX_FORM_MEMORY_SIZE=2 * 1024 * 1024,
        SESSION_REFRESH_EACH_REQUEST=True,
    )
    if test_config:
        app.config.update(test_config)
    proxy_hops = int(os.environ.get("SBL_PROXY_HOPS", "0"))
    if proxy_hops > 0:
        # Only enable when the app is reachable exclusively through this trusted proxy chain.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=proxy_hops, x_proto=proxy_hops, x_host=proxy_hops)
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["PROJECT_UPLOAD_FOLDER"], exist_ok=True)
    if not app.config["SECRET_KEY"]:
        if os.environ.get("SBL_ENV", "").lower() == "production":
            raise RuntimeError("SBL_SECRET_KEY must be set in production.")
        app.config["SECRET_KEY"] = "local-development-only-change-me"
    if os.environ.get("SBL_ENV", "").lower() == "production":
        if not app.config.get("DATABASE_URL", "").startswith(("mysql://", "mysql+pymysql://")):
            raise RuntimeError("Production requires SBL_DATABASE_URL configured for MySQL 8+.")
        if len(app.config["SECRET_KEY"]) < 32 or app.config["SECRET_KEY"] == "local-development-only-change-me":
            raise RuntimeError("Production SBL_SECRET_KEY must contain at least 32 characters.")

    from flask_wtf.csrf import CSRFProtect
    CSRFProtect(app)
    db_module.init_app(app)

    from .auth import bp as auth_bp
    from .projects import bp as projects_bp
    from .bugs import bp as bugs_bp
    from .rca import bp as rca_bp
    from .kb import bp as kb_bp
    from .releases import bp as releases_bp
    from .deploy import bp as deploy_bp
    from .dashboard import bp as dashboard_bp
    from .notifications import bp as notifications_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(bugs_bp)
    app.register_blueprint(rca_bp)
    app.register_blueprint(kb_bp)
    app.register_blueprint(releases_bp)
    app.register_blueprint(deploy_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(notifications_bp)

    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
        else:
            g.user = db_module.get_db().execute(
                "SELECT * FROM users WHERE id = ?", (user_id,)
            ).fetchone()

    @app.errorhandler(403)
    def forbidden(_error):
        if g.get("user") is None:
            return redirect(url_for("auth.login"))
        flash("You don't have permission to access that.", "danger")
        return redirect(url_for("dashboard.home"))

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if os.environ.get("SBL_ENV", "").lower() == "production":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    @app.route("/healthz")
    def healthz():
        # A lightweight readiness probe; validates DB connectivity as well as process health.
        db = db_module.get_db()
        db.execute("SELECT 1").fetchone()
        return {"status": "ok"}, 200

    @app.route("/")
    def index():
        if g.user:
            return redirect(url_for("dashboard.home"))
        return redirect(url_for("auth.login"))

    @app.context_processor
    def inject_user():
        unread_notifications = 0
        if g.get("user"):
            unread_notifications = db_module.get_db().execute(
                "SELECT COUNT(*) AS count FROM notifications WHERE user_id = ? AND is_read = 0",
                (g.user["id"],),
            ).fetchone()["count"]
        return {
            "current_user": g.get("user"),
            "unread_notifications": unread_notifications,
        }

    return app
