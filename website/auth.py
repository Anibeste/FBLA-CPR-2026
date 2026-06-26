"""
Authentication routes — login, signup (customer OR business), logout.
hCaptcha bot-verification is performed on signup.
"""

import os, requests
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_user, logout_user, current_user
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from . import db
from .models import User, Business
from .email import send_password_reset_email

auth = Blueprint("auth", __name__)

# ========================= PASSWORD RESET TOKENS ==============================
# Stateless, signed tokens via itsdangerous (bundled with Flask). The token
# carries the user's email, signed with the app SECRET_KEY, and expires after
# RESET_TOKEN_MAX_AGE seconds. No database row is needed.
RESET_TOKEN_SALT    = "password-reset"
RESET_TOKEN_MAX_AGE = 3600  # 1 hour


def _reset_serializer() -> URLSafeTimedSerializer:
    """Build a serializer bound to the app's SECRET_KEY for reset tokens."""
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=RESET_TOKEN_SALT)


def generate_reset_token(email: str) -> str:
    """Return a signed, time-limited token encoding ``email``."""
    return _reset_serializer().dumps(email)


def verify_reset_token(token: str):
    """Return the email encoded in ``token``, or None if invalid/expired."""
    try:
        return _reset_serializer().loads(token, max_age=RESET_TOKEN_MAX_AGE)
    except (SignatureExpired, BadSignature):
        return None

# ============================= CAPTCHA VERIFICATION =============================
# hCaptcha: Free, GDPR-compliant bot protection service
# For development/testing, use predefined test keys that always pass verification.
# For production, set real HCAPTCHA_SECRET and HCAPTCHA_SITE_KEY in environment.
# 
# Test credentials:
#   Secret: 0x0000000000000000000000000000000000000000
#   Site Key: 10000000-ffff-ffff-ffff-000000000001 (always passes)
# ==============================================================================
HCAPTCHA_SECRET   = os.getenv("HCAPTCHA_SECRET",  "0x0000000000000000000000000000000000000000")
HCAPTCHA_SITE_KEY = os.getenv("HCAPTCHA_SITE_KEY", "10000000-ffff-ffff-ffff-000000000001")
HCAPTCHA_VERIFY   = "https://hcaptcha.com/siteverify"


def verify_captcha(token: str) -> bool:
    """Validate hCaptcha token by verifying with hCaptcha service.
    
    Args:
        token: CAPTCHA response token from client
        
    Returns:
        True if verification succeeds or network fails (graceful degradation)
        False if token is empty or verification explicitly fails
        
    Note:
        Network failures allow signup to proceed (fail-open strategy) to avoid
        blocking users due to network issues or firewalled environments.
    """
    if not token:
        return False
    try:
        # Post token to hCaptcha's verification endpoint
        resp = requests.post(
            HCAPTCHA_VERIFY,
            data={"secret": HCAPTCHA_SECRET, "response": token},
            timeout=5,
        )
        return resp.json().get("success", False)
    except Exception:
        # Network error: allow signup (fail-open to prevent lockout)
        # This handles firewall-blocked environments or temporary outages
        print("[WARNING] hCaptcha verification failed (network unreachable). Allowing signup.")
        return True


# ================================ USER LOGIN ==================================
@auth.route("/login", methods=["GET", "POST"])
def login():
    """Handle user login with email and password authentication.
    
    Flow:
    1. Redirect already-logged-in users to home
    2. On POST: retrieve credentials, verify password, create session
    3. Check account suspension status before allowing login
    4. Return login form on GET or after failed attempt
    """
    # Already logged in: skip login form
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))

    if request.method == "POST":
        try:
            # Normalize email: trim whitespace, convert to lowercase for consistency
            email = request.form.get("email", "").strip().lower()
            pw    = request.form.get("password", "")
            user  = User.query.filter_by(email=email).first()

            # Check if account has been suspended by admin
            if user and not user.is_active_acct:
                return render_template("login.html", user=current_user, email=email,
                                       login_error="This account is suspended. Please contact support.")

            # Verify user exists and password is correct
            if user and check_password_hash(user.password, pw):
                # Create session with "remember me" enabled (persistent login)
                login_user(user, remember=True)
                flash("Welcome back!", category="success")
                return redirect(url_for("views.home"))

            # Generic error to prevent email enumeration attacks
            return render_template("login.html", user=current_user, email=email,
                                   login_error="Invalid email or password.")
        except Exception as e:
            # Unexpected database/system error: log details, show generic message
            print(f"Login error for {request.form.get('email', 'unknown')}: {str(e)}")
            return render_template("login.html", user=current_user,
                                   login_error="An error occurred during login. Please try again.")

    # GET request: display blank login form
    return render_template("login.html", user=current_user)


# ================================ USER LOGOUT ==================================
@auth.route("/logout", methods=["POST"])
def logout():
    """Destroy user session and redirect to login page.
    
    POST-only to prevent accidental session termination via GET requests.
    """
    # Destroy session cookie and internal session state
    logout_user()
    flash("Logged out successfully.", category="success")
    return redirect(url_for("auth.login"))


# ============================ FORGOT PASSWORD =================================
@auth.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Request a password-reset link by email.

    On POST we always show the same generic confirmation regardless of whether
    the email belongs to a real account — this prevents email enumeration,
    consistent with the login handler.
    """
    # Already logged in: no reason to reset via email.
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user  = User.query.filter_by(email=email).first()

        # Only actually send mail when the account exists; the response is
        # identical either way.
        if user:
            token = generate_reset_token(user.email)
            reset_url = url_for("auth.reset_password", token=token, _external=True)
            send_password_reset_email(user.email, reset_url)

        flash(
            "If an account exists for that email, a password reset link has been sent.",
            category="success",
        )
        return redirect(url_for("auth.login"))

    # GET request: display the email entry form.
    return render_template("forgot_password.html", user=current_user)


# ============================ RESET PASSWORD ==================================
@auth.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    """Set a new password using a valid reset token.

    The token is validated on both GET and POST. Invalid or expired tokens
    bounce the user back to the forgot-password page with an explanation.
    """
    # Already logged in: no reason to reset via email.
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))

    email = verify_reset_token(token)
    if email is None:
        flash("That password reset link is invalid or has expired. Please request a new one.",
              category="error")
        return redirect(url_for("auth.forgot_password"))

    user = User.query.filter_by(email=email).first()
    if not user:
        # Account was deleted after the token was issued.
        flash("That password reset link is no longer valid. Please request a new one.",
              category="error")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        pw  = request.form.get("password", "")
        pw2 = request.form.get("confirm_password", "")

        # Mirror the password rules used at signup.
        error = None
        if len(pw) < 6:
            error = "Password must be at least 6 characters."
        elif pw != pw2:
            error = "Passwords do not match."

        if error:
            return render_template("reset_password.html", user=current_user,
                                   token=token, reset_error=error)

        user.password = generate_password_hash(pw, method="pbkdf2:sha256")
        db.session.commit()
        flash("Your password has been reset. Please log in with your new password.",
              category="success")
        return redirect(url_for("auth.login"))

    # GET request: display the new-password form.
    return render_template("reset_password.html", user=current_user, token=token)


# ============================== USER REGISTRATION ==============================
# Two-step process: Account type selection → Form fill with CAPTCHA protection
@auth.route("/sign-up", methods=["GET", "POST"])
def sign_up():
    """Register new customer or business account with validation and bot protection.
    
    Two account types:
    - customer: Individual user account (immediately active)
    - business: Business listing account (pending admin approval)
    
    Flow:
    1. Redirect logged-in users to home
    2. On POST: Verify CAPTCHA, validate all fields, create user account
    3. For business accounts: create skeleton Business record + notify admin
    4. For customer accounts: immediately activate and redirect to home
    5. Return signup form on GET or after validation errors
    """
    # Already logged in: skip signup form
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))

    if request.method == "POST":
        # ===== Extract and sanitize form inputs =====
        email        = request.form.get("email", "").strip().lower()  # Normalize email
        first_name   = request.form.get("firstname", "").strip()
        last_name    = request.form.get("lastname", "").strip()
        pw           = request.form.get("password", "")
        pw2          = request.form.get("confirm_password", "")
        account_type = request.form.get("account_type", "customer")  # customer or business
        captcha_tok  = request.form.get("h-captcha-response", "")

        # ===== Bot Protection: Verify CAPTCHA Token =====
        if not verify_captcha(captcha_tok):
            flash("CAPTCHA verification failed. Please try again.", category="error")
            # Re-render form with user's input preserved
            return render_template(
                "signup.html", user=current_user,
                email=email, first_name=first_name, last_name=last_name,
                account_type=account_type, site_key=HCAPTCHA_SITE_KEY,
            )

        # ===== Form Validation =====
        errors = []
        # Email uniqueness check
        if User.query.filter_by(email=email).first():
            errors.append("Email already registered — try logging in.")
        # Email minimum length
        if len(email) < 4:
            errors.append("Email must be at least 4 characters.")
        # First name: prevent empty/single-char names
        if len(first_name) < 2:
            errors.append("First name must be at least 2 characters.")
        # Last name: prevent empty/single-char names
        if len(last_name) < 2:
            errors.append("Last name must be at least 2 characters.")
        # Password strength: minimum 6 characters
        if len(pw) < 6:
            errors.append("Password must be at least 6 characters.")
        # Password confirmation: exact match required
        if pw != pw2:
            errors.append("Passwords do not match.")
        # Account type must be one of two allowed values
        if account_type not in ("customer", "business"):
            errors.append("Invalid account type selected.")

        # Report all validation errors
        for msg in errors:
            flash(msg, category="error")

        # Validation failed: re-render form with inputs preserved
        if errors:
            return render_template(
                "signup.html", user=current_user,
                email=email, first_name=first_name, last_name=last_name,
                account_type=account_type, site_key=HCAPTCHA_SITE_KEY,
            )

        # ===== Create User Account =====
        # Check if registering email matches admin preset (auto-elevate to admin)
        is_admin = (email == os.getenv("ADMIN_EMAIL", "vedantdhingra7@gmail.com"))
        
        # Create User instance (password hashed with PBKDF2-SHA256)
        new_user = User(
            email        = email,
            first_name   = first_name,
            last_name    = last_name,
            password     = generate_password_hash(pw, method="pbkdf2:sha256"),
            account_type = account_type,
            is_admin     = is_admin,
            is_verified  = is_admin,   # Admins auto-verified; businesses need manual verification
        )
        db.session.add(new_user)
        db.session.flush()  # Commit to DB to get new_user.id for Business record

        # ===== Business Account Setup (if applicable) =====
        # business accounts get a skeleton Business record (pending admin approval)
        if account_type == "business":
            # Create skeleton Business record (status: pending admin approval)
            biz_name = request.form.get("business_name", "").strip() or f"{first_name}'s Business"
            category = request.form.get("business_category", "Other")
            new_biz  = Business(
                user_id     = new_user.id,
                name        = biz_name,
                category    = category,
                status      = "pending",  # Hidden from public until admin verifies
            )
            db.session.add(new_biz)
            flash(
                "Business account created! Your listing will appear after admin verification. In the meantime, fill in your business details!",
                category="success",
            )
        else:
            flash("Account created! Welcome aboard.", category="success")

        db.session.commit()
        login_user(new_user, remember=True)
        if(account_type == "business"):
            return redirect(url_for("views.edit_business"))
        return redirect(url_for("views.home"))

    # ===== GET Request: Display Signup Form =====
    return render_template(
        "signup.html", user=current_user,
        account_type="customer", site_key=HCAPTCHA_SITE_KEY,
    )
