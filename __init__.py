"""
BizBoost Flask Application Factory

This module implements the Flask application factory pattern for the BizBoost
(Byte-Sized Business Boost) web application. It provides a centralized location
for configuring the Flask app, database, authentication, security, and routing.

The application factory pattern allows for:
- Multiple app instances with different configurations
- Easier testing with isolated app contexts
- Better separation of concerns
- Environment-specific configuration

Key Features:
- SQLite database with SQLAlchemy ORM
- Flask-Login for user authentication
- CSRF protection for form security
- File upload handling with size limits
- Security headers for production deployment
- Proxy support for reverse proxy deployments
"""
from __future__ import annotations

import os
import secrets

from flask import Flask, abort, request, session
from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from werkzeug.middleware.proxy_fix import ProxyFix

# ── Database Configuration ──────────────────────────────────────────────────
# Module-level SQLAlchemy instance shared across the application.
# This allows models.py and views.py to import and use the same db instance.
db = SQLAlchemy()
DB_NAME = "bizboost.db"


# ── Environment Variable Helpers ────────────────────────────────────────────

def _env_bool(name: str, default: bool = False) -> bool:
    """
    Parse boolean environment variables with flexible string values.

    Accepts common boolean representations: "1", "true", "yes", "on"
    Case-insensitive and whitespace-tolerant.

    Args:
        name: Environment variable name
        default: Default value if variable not set

    Returns:
        bool: Parsed boolean value
    """
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


# ── Application Factory ─────────────────────────────────────────────────────

def create_app():
    """
    Flask application factory function.

    Creates and configures a Flask application instance with all necessary
    components: database, authentication, security, blueprints, and middleware.

    Returns:
        Flask: Configured Flask application instance
    """
    # Create Flask app with instance-relative configuration
    # This allows config files to be stored outside the package
    app = Flask(__name__, instance_relative_config=True)

    # Ensure instance directory exists for persistent data
    os.makedirs(app.instance_path, exist_ok=True)

    # ── Path Configuration ──────────────────────────────────────────────────
    # Default paths resolved relative to instance folder for data persistence
    # across deployments and container restarts
    default_db_path = os.path.join(app.instance_path, DB_NAME)
    default_upload_folder = os.path.join(app.instance_path, "uploads")

    # ── Flask Configuration ─────────────────────────────────────────────────
    # Core Flask settings with environment variable overrides

    # Secret key for session signing and security tokens
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret-biz")

    # Database connection string with SQLite default
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL", f"sqlite:///{default_db_path}")

    # Disable SQLAlchemy event tracking for performance
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

    # Database connection pool settings for reliability
    app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
        "pool_pre_ping": True,  # Test connections before use
    }

    # File upload configuration
    app.config["UPLOAD_FOLDER"] = os.getenv("UPLOAD_FOLDER", default_upload_folder)
    app.config["MAX_CONTENT_LENGTH"] = int(os.getenv("MAX_CONTENT_LENGTH", str(5 * 1024 * 1024)))  # 5MB limit
    # ── Session Security Configuration ──────────────────────────────────────
    # Secure cookie settings for production deployment

    app.config["SESSION_COOKIE_HTTPONLY"] = True  # Prevent JavaScript access
    app.config["SESSION_COOKIE_SAMESITE"] = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")  # CSRF protection
    app.config["SESSION_COOKIE_SECURE"] = _env_bool("SESSION_COOKIE_SECURE", False)  # HTTPS only in production
    app.config["REMEMBER_COOKIE_HTTPONLY"] = True  # Secure remember-me cookies
    app.config["REMEMBER_COOKIE_SECURE"] = _env_bool("REMEMBER_COOKIE_SECURE", False)  # HTTPS only

    # URL scheme preference based on security settings
    app.config["PREFERRED_URL_SCHEME"] = "https" if app.config["SESSION_COOKIE_SECURE"] else "http"
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # ── Proxy Support ──────────────────────────────────────────────────────
    # Middleware to handle reverse proxy headers correctly
    # Essential for proper IP addresses, protocol detection, and host headers
    # when deployed behind load balancers or reverse proxies
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    # ── Database Initialization ─────────────────────────────────────────────
    # Initialize SQLAlchemy with the Flask app
    db.init_app(app)

    # ── Blueprint Registration ──────────────────────────────────────────────
    # Register URL routing blueprints for different application sections
    # Blueprints organize routes by functionality (views, auth, etc.)

    from .views import views  # Main application routes
    from .auth import auth    # Authentication routes

    app.register_blueprint(views, url_prefix="/")  # Root-level routes
    app.register_blueprint(auth, url_prefix="/")   # Auth routes at root level

    # ── Database Schema Creation ────────────────────────────────────────────
    # Create all database tables defined in models.py
    # Uses application context to ensure proper database connection

    from .models import User
    with app.app_context():
        db.create_all()

    # ── Authentication Setup ────────────────────────────────────────────────
    # Configure Flask-Login for user session management

    login_manager = LoginManager()
    login_manager.login_view = "auth.login"  # Redirect destination for login_required
    login_manager.init_app(app)

    @login_manager.user_loader
    def load_user(user_id):
        """
        Flask-Login user loader callback.

        Retrieves user from database by ID for session restoration.
        Also checks account status to prevent deactivated users from staying logged in.

        Args:
            user_id: String user ID from session

        Returns:
            User or None: User object if valid and active, None otherwise
        """
        user = User.query.get(int(user_id))
        if not user or not user.is_active_acct:
            return None  # Invalid or deactivated user
        return user

    # ── CSRF Protection System ──────────────────────────────────────────────
    # Cross-Site Request Forgery protection using session-based tokens

    @app.context_processor
    def inject_csrf_token():
        """
        Template context processor to make CSRF token available in all templates.

        Generates and caches a secure random token in the session.
        Templates can access {{ csrf_token() }} to get the current token.

        Returns:
            dict: Context dictionary with csrf_token function
        """
        def csrf_token():
            token = session.get("csrf_token")
            if not token:
                # Generate cryptographically secure random token
                token = secrets.token_urlsafe(32)
                session["csrf_token"] = token
            return token

        return {"csrf_token": csrf_token}

    @app.before_request
    def protect_csrf():
        """
        Request preprocessor to validate CSRF tokens on state-changing requests.

        Checks that POST/PUT/PATCH/DELETE requests include a valid CSRF token
        to prevent cross-site request forgery attacks.

        Accepts tokens from:
        - Form field: csrf_token
        - Headers: X-CSRFToken or X-CSRF-Token (for AJAX requests)
        """
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            session_token = session.get("csrf_token")
            request_token = (
                request.form.get("csrf_token")
                or request.headers.get("X-CSRFToken")
                or request.headers.get("X-CSRF-Token")
            )
            if not session_token or not request_token or request_token != session_token:
                abort(400)  # Bad Request - invalid or missing CSRF token

    # ── Security Headers ────────────────────────────────────────────────────
    # Add security headers to all responses for production hardening

    @app.after_request
    def add_security_headers(response):
        """
        Response postprocessor to add security headers.

        Implements OWASP security headers to protect against common web vulnerabilities:
        - X-Frame-Options: Prevents clickjacking attacks
        - X-Content-Type-Options: Prevents MIME type sniffing
        - Referrer-Policy: Controls referrer information leakage
        - Permissions-Policy: Restricts browser features (camera, microphone, geolocation)

        Args:
            response: Flask response object

        Returns:
            response: Modified response with security headers
        """
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response

    # Return the fully configured Flask application
    return app
