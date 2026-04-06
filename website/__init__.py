"""
Flask application factory for Byte-Sized Business Boost.

Uses the Application Factory pattern so the app can be created with
different configs (e.g. testing vs production) without module-level
side effects. Extensions (SQLAlchemy, LoginManager) are initialised
here and shared across all blueprints via the `db` module-level object.
"""
import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

# Module-level db instance — imported by models.py and views.py
db = SQLAlchemy()
DB_NAME = "bizboost.db"


def create_app():
    """
    Create and configure the Flask application.

    Steps:
      1. Instantiate Flask with instance-folder support.
      2. Set config values (secret key, DB URI, upload folder).
      3. Initialise extensions (SQLAlchemy, LoginManager).
      4. Register blueprints (views, auth) under the root prefix.
      5. Create all DB tables inside the app context.
      6. Register the user-loader callback for Flask-Login.

    Returns:
        Flask: Fully configured application instance.
    """
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    # Default paths resolved relative to the package root
    default_db_path       = os.path.join(app.instance_path, DB_NAME)
    default_upload_folder = os.path.join(app.root_path, "static", "uploads")

    # ── Configuration ──────────────────────────────────────────────────────
    # SECRET_KEY signs session cookies; override via environment in production
    app.config["SECRET_KEY"]                  = os.getenv("SECRET_KEY", "dev-secret-biz")
    # SQLite by default; swap for Postgres in prod by setting DATABASE_URL env var
    app.config["SQLALCHEMY_DATABASE_URI"]     = os.getenv("DATABASE_URL", f"sqlite:///{default_db_path}")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    # Directory where uploaded business logos are stored
    app.config["UPLOAD_FOLDER"]               = os.getenv("UPLOAD_FOLDER", default_upload_folder)
    # Disable browser caching of static files during development so CSS/JS
    # changes are reflected immediately without a hard refresh
    app.config["SEND_FILE_MAX_AGE_DEFAULT"]   = 0    
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)

    from .views import views
    from .auth  import auth

    app.register_blueprint(views, url_prefix="/")
    app.register_blueprint(auth,  url_prefix="/")

    from .models import User
    with app.app_context():
        db.create_all()
        print("Database ready!")

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        return User.query.get(int(user_id))

    return app
