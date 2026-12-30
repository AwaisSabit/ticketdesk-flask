import os
import secrets

from flask import Flask, send_from_directory


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "ticketdesk-local-dev-key"),
        DATABASE=os.environ.get(
            "TICKETDESK_DB", os.path.join(app.instance_path, "ticketdesk.db")
        ),
        SEED_DEMO=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_HTTPONLY=True,
    )
    if config:
        app.config.update(config)

    os.makedirs(app.instance_path, exist_ok=True)
    db_dir = os.path.dirname(os.path.abspath(app.config["DATABASE"]))
    os.makedirs(db_dir, exist_ok=True)

    @app.route("/favicon.ico")
    def favicon():
        return send_from_directory(
            app.static_folder, "favicon.svg", mimetype="image/svg+xml"
        )

    @app.context_processor
    def inject_csrf():
        from flask import session

        def csrf_token():
            if "_csrf_token" not in session:
                session["_csrf_token"] = secrets.token_urlsafe(24)
            return session["_csrf_token"]

        return {"csrf_token": csrf_token}

    from .db import close_db, init_db

    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()
        if app.config.get("SEED_DEMO"):
            from .seed import seed_demo_data

            seed_demo_data()

    from .auth_views import bp as auth_bp

    app.register_blueprint(auth_bp)
    from .dashboard_views import bp as dashboard_bp

    app.register_blueprint(dashboard_bp)
    from .tickets_views import bp as tickets_bp

    app.register_blueprint(tickets_bp)
    from .overview_views import bp as overview_bp

    app.register_blueprint(overview_bp)
    from .api import bp as api_bp

    app.register_blueprint(api_bp)
    # BLUEPRINTS
    return app
