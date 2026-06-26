"""Flask application factory for Byte-Sized Business Boost."""
from __future__ import annotations

import os
import secrets

from flask import Flask, abort, render_template, request, session
from flask_login import LoginManager, current_user
from flask_sqlalchemy import SQLAlchemy
from werkzeug.middleware.proxy_fix import ProxyFix

# Module-level db instance — imported by models.py and views.py
db = SQLAlchemy()
DB_NAME = "bizboost.db"


def _env_bool(name: str, default: bool = False) -> bool:
    """Parse boolean configuration values from environment variables.
    
    Accepts common boolean representations ('1', 'true', 'yes', 'on') to ensure
    flexible configuration across different deployment environments.
    """
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def create_app():
    """Application factory function that creates and configures the Flask app instance.
    
    Sets up database, security policies, authentication, and request middleware.
    All sensitive configurations are read from environment variables.
    """
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(os.path.join(app.instance_path, "uploads"), exist_ok=True)

    # Default paths resolved relative to the instance folder for persistence.
    default_db_path       = os.path.join(app.instance_path, DB_NAME)
    default_upload_folder = os.path.join(app.instance_path, "uploads")

    # === Application Configuration ===
    # Secret key used for session encryption and CSRF token generation
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-biz")
    
    # Database configuration with automatic connection pooling health checks
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", f"sqlite:///{default_db_path}")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_pre_ping": True,  # Verify database connections are alive before reusing
    }
    
    # File upload configuration with 5MB default limit
    app.config["UPLOAD_FOLDER"] = os.getenv("UPLOAD_FOLDER", default_upload_folder)
    app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_CONTENT_LENGTH", str(5 * 1024 * 1024)))
    
    # === Session Security Configuration ===
    # Prevent client-side JavaScript from accessing session cookies
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    # Enable HTTPS-only cookies in production
    app.config["SESSION_COOKIE_SECURE"] = _env_bool("SESSION_COOKIE_SECURE", False)
    
    # === Remember-me Cookie Security ===
    app.config["REMEMBER_COOKIE_HTTPONLY"] = True
    app.config["REMEMBER_COOKIE_SECURE"] = _env_bool("REMEMBER_COOKIE_SECURE", False)
    
    # Preferred URL scheme matches cookie security settings
    app.config["PREFERRED_URL_SCHEME"] = "https" if app.config["SESSION_COOKIE_SECURE"] else "http"
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Middleware: Handle X-Forwarded-* headers from reverse proxies (nginx, load balancers)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    # Initialize the database extension with the app instance
    db.init_app(app)

    # === Route Registration ===
    # Import and register blueprints for modular route organization
    from .routes import views
    from .auth  import auth

    app.register_blueprint(views, url_prefix="/")  # Public views (home, business listings)
    app.register_blueprint(auth,  url_prefix="/")  # Authentication routes (login, signup)

    # === Database Initialization ===
    # Create all database tables based on model definitions
    from .models import User
    from sqlalchemy import inspect, text
    with app.app_context():
        db.create_all()
        # Lightweight migration: add the Deal.starts_at column to pre-existing
        # databases. create_all() only creates missing tables, never alters
        # existing ones, so we patch the column in by hand if it's absent.
        inspector = inspect(db.engine)
        deal_columns = {col["name"] for col in inspector.get_columns("deal")}
        if "starts_at" not in deal_columns:
            db.session.execute(text("ALTER TABLE deal ADD COLUMN starts_at DATE"))
            db.session.commit()

    # === Authentication & Session Management ===
    # Set up Flask-Login for user session management
    login_manager = LoginManager()
    login_manager.login_view = "auth.login"  # Redirect unauthenticated users to login
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        """Load user from database for session restoration.
        
        Only returns active users; inactive accounts are treated as logged-out.
        """
        user = User.query.get(int(user_id))
        if not user or not user.is_active_acct:
            return None
        return user

    # === Global Template Context ===
    @app.context_processor
    def inject_user():
        return {"user": current_user}

    # === CSRF Protection ===
    # Make CSRF token generation available to all templates and request handlers
    @app.context_processor
    def inject_csrf_token():
        """Generate or retrieve CSRF token for use in forms.
        
        Creates a new cryptographically-secure token on first access,
        then reuses it for the session duration.
        """
        def csrf_token():
            token = session.get("csrf_token")
            if not token:
                # Generate 32-byte URL-safe random token
                token = secrets.token_urlsafe(32)
                session["csrf_token"] = token
            return token

        return {"csrf_token": csrf_token}

    # Validate CSRF tokens on all state-modifying requests
    @app.before_request
    def protect_csrf():
        """Verify CSRF token on POST, PUT, PATCH, DELETE requests.
        
        Accepts token from form data or X-CSRFToken/X-CSRF-Token headers.
        Aborts with 400 Bad Request if token is missing or invalid.
        """
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            session_token = session.get("csrf_token")
            # Try multiple token locations: form data, standard header, or alternate header
            request_token = (
                request.form.get("csrf_token")
                or request.headers.get("X-CSRFToken")
                or request.headers.get("X-CSRF-Token")
            )
            # Token must exist in both session and request, and must match exactly
            if not session_token or not request_token or request_token != session_token:
                abort(400)

    # === Security Headers ===
    # Add HTTP response headers to defend against common web vulnerabilities
    @app.after_request
    def add_security_headers(response):
        """Inject security-focused HTTP headers into all responses.
        
        Prevents clickjacking, MIME-type sniffing, and restricts browser features.
        Use setdefault to allow specific routes to override if needed.
        """
        # Prevent clickjacking attacks: only allow embedding in same-origin documents
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        # Prevent MIME-type sniffing: enforce Content-Type header interpretation
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        # Control referrer information sent to external sites
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        # Disable camera, microphone, and geolocation API access
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response

    # === Error Handlers ===
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template("404.html"), 404

    # Return configured Flask application instance
    return app
