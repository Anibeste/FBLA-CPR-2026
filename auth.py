"""
BizBoost Authentication Blueprint

Handles user authentication, registration, and session management for the BizBoost
web application. Provides secure login/logout functionality with bot protection
via hCaptcha and supports both customer and business account types.

Features:
- User login with email/password authentication
- User registration with account type selection (customer/business)
- hCaptcha bot verification on signup
- Automatic admin account creation for specified email
- Business account approval workflow
- Secure password hashing with PBKDF2
- CSRF protection integration
- Session management with Flask-Login

Security Considerations:
- Passwords hashed with PBKDF2-SHA256
- Email normalization (lowercase, stripped)
- Account suspension checking
- CAPTCHA verification to prevent automated signups
- Admin accounts auto-verified, business accounts require approval
"""

import os, requests
from flask import Blueprint, render_template, request, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_user, logout_user, current_user
from . import db
from .models import User, Business

# ── Blueprint Configuration ──────────────────────────────────────────────────
# Create authentication blueprint for organizing auth-related routes
auth = Blueprint("auth", __name__)

# ── hCaptcha Integration ─────────────────────────────────────────────────────
# hCaptcha provides GDPR-friendly bot protection with self-hosting capability.
# Uses test keys by default for development (always passes verification).
# Set HCAPTCHA_SECRET and HCAPTCHA_SITE_KEY environment variables for production.

HCAPTCHA_SECRET   = os.getenv("HCAPTCHA_SECRET",  "0x0000000000000000000000000000000000000000")
HCAPTCHA_SITE_KEY = os.getenv("HCAPTCHA_SITE_KEY", "10000000-ffff-ffff-ffff-000000000001")
HCAPTCHA_VERIFY   = "https://hcaptcha.com/siteverify"

def verify_captcha(token: str) -> bool:
    """
    Verify hCaptcha token with hCaptcha service.

    Sends token to hCaptcha verification endpoint and returns success status.
    Includes timeout protection and graceful error handling.

    Args:
        token: hCaptcha response token from form submission

    Returns:
        bool: True if CAPTCHA verification succeeds, False otherwise
    """
    if not token:
        return False  # Empty token is invalid

    try:
        # Send verification request to hCaptcha API
        resp = requests.post(
            HCAPTCHA_VERIFY,
            data={"secret": HCAPTCHA_SECRET, "response": token},
            timeout=5,  # Prevent hanging on network issues
        )
        return resp.json().get("success", False)
    except Exception:
        # Network errors or JSON parsing failures
        return False  # Fail closed for security

# ── Login Route ──────────────────────────────────────────────────────────────
# Handles user authentication with email/password verification

@auth.route("/login", methods=["GET", "POST"])
def login():
    """
    User login endpoint.

    GET: Display login form
    POST: Process login credentials and authenticate user

    Redirects authenticated users to home page.
    Validates credentials and checks account status.
    """
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))  # Already logged in

    if request.method == "POST":
        # Normalize and validate input
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()

        # Check if account is suspended
        if user and not user.is_active_acct:
            flash("This account is suspended. Please contact support.", category="error")
            return redirect(url_for("auth.login"))

        # Verify credentials
        if user and check_password_hash(user.password, password):
            login_user(user, remember=True)  # Remember login across sessions
            flash("Welcome back!", category="success")
            return redirect(url_for("views.home"))

        # Invalid credentials
        flash("Invalid email or password.", category="error")
        return redirect(url_for("auth.login"))

    # Display login form for GET requests
    return render_template("login.html", user=current_user)

# ── Logout Route ─────────────────────────────────────────────────────────────
# Handles user session termination

@auth.route("/logout", methods=["POST"])
def logout():
    """
    User logout endpoint.

    Terminates user session and redirects to login page.
    Requires POST method for CSRF protection.
    """
    logout_user()
    flash("Logged out successfully.", category="success")
    return redirect(url_for("auth.login"))

# ── Signup Route ─────────────────────────────────────────────────────────────
# Multi-step registration process with account type selection and validation

@auth.route("/sign-up", methods=["GET", "POST"])
def sign_up():
    """
    User registration endpoint with account type selection.

    GET: Display signup form with account type selection
    POST: Process registration with validation and CAPTCHA verification

    Supports both customer and business account types.
    Business accounts require admin approval before becoming active.
    """
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))  # Already logged in

    if request.method == "POST":
        # ── Extract Form Data ────────────────────────────────────────────────
        email = request.form.get("email", "").strip().lower()
        first_name = request.form.get("firstname", "").strip()
        last_name = request.form.get("lastname", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        account_type = request.form.get("account_type", "customer")  # customer | business
        captcha_token = request.form.get("h-captcha-response", "")

        # ── CAPTCHA Verification ────────────────────────────────────────────
        # Prevent automated bot registrations
        if not verify_captcha(captcha_token):
            flash("CAPTCHA verification failed. Please try again.", category="error")
            return render_template(
                "signup.html", user=current_user,
                email=email, first_name=first_name, last_name=last_name,
                account_type=account_type, site_key=HCAPTCHA_SITE_KEY,
            )

        # ── Input Validation ─────────────────────────────────────────────────
        errors = []

        # Check for existing email
        if User.query.filter_by(email=email).first():
            errors.append("Email already registered — try logging in.")

        # Validate email length
        if len(email) < 4:
            errors.append("Email must be at least 4 characters.")

        # Validate name fields
        if len(first_name) < 2:
            errors.append("First name must be at least 2 characters.")
        if len(last_name) < 2:
            errors.append("Last name must be at least 2 characters.")

        # Validate password
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        # Validate account type
        if account_type not in ("customer", "business"):
            errors.append("Invalid account type selected.")

        # Display validation errors
        for msg in errors:
            flash(msg, category="error")

        if errors:
            return render_template(
                "signup.html", user=current_user,
                email=email, first_name=first_name, last_name=last_name,
                account_type=account_type, site_key=HCAPTCHA_SITE_KEY,
            )

        # ── User Account Creation ────────────────────────────────────────────
        # Check if this is an admin account (based on environment variable)
        is_admin = (email == os.getenv("ADMIN_EMAIL", "vedantdhingra7@gmail.com"))

        # Create new user with hashed password
        new_user = User(
            email=email,
            first_name=first_name,
            last_name=last_name,
            password=generate_password_hash(password, method="pbkdf2:sha256"),
            account_type=account_type,
            is_admin=is_admin,
            is_verified=is_admin,  # Admins auto-verified; businesses need approval
        )

        db.session.add(new_user)
        db.session.flush()  # Get user ID before commit

        # ── Business Account Setup ───────────────────────────────────────────
        if account_type == "business":
            # Get business details from form
            business_name = request.form.get("business_name", "").strip() or f"{first_name}'s Business"
            category = request.form.get("business_category", "Other")

            # Create business record with pending status
            new_business = Business(
                user_id=new_user.id,
                name=business_name,
                category=category,
                status="pending",  # Requires admin approval
            )
            db.session.add(new_business)

            flash(
                "Business account created! Your listing will appear after admin verification. Click on the 'My Profile' button to get started!",
                category="success",
            )
        else:
            flash("Account created! Welcome aboard.", category="success")

        # Commit transaction and log in user
        db.session.commit()
        login_user(new_user, remember=True)
        return redirect(url_for("views.home"))

    # ── GET Request Handling ────────────────────────────────────────────────
    # Display signup form with default values
    return render_template(
        "signup.html", user=current_user,
        account_type="customer", site_key=HCAPTCHA_SITE_KEY,
    )
