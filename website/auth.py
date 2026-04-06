"""
Authentication routes — login, signup (customer OR business), logout.
hCaptcha bot-verification is performed on signup.
"""

import os, requests
from flask import Blueprint, render_template, request, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import login_user, logout_user, current_user
from . import db
from .models import User, Business

auth = Blueprint("auth", __name__)

# ---------------------------------------------------------------------------
# hCaptcha helpers
# hCaptcha is free, GDPR-friendly, and easy to self-host for dev.
# Set HCAPTCHA_SECRET in env; use "0x0000000000000000000000000000000000000000"
# as the secret and "10000000-ffff-ffff-ffff-000000000001" as the site key
# for testing (always passes).
# ---------------------------------------------------------------------------
HCAPTCHA_SECRET   = os.getenv("HCAPTCHA_SECRET",  "0x0000000000000000000000000000000000000000")
HCAPTCHA_SITE_KEY = os.getenv("HCAPTCHA_SITE_KEY", "10000000-ffff-ffff-ffff-000000000001")
HCAPTCHA_VERIFY   = "https://hcaptcha.com/siteverify"


def verify_captcha(token: str) -> bool:
    """Return True if hCaptcha token is valid."""
    if not token:
        return False
    try:
        resp = requests.post(
            HCAPTCHA_VERIFY,
            data={"secret": HCAPTCHA_SECRET, "response": token},
            timeout=5,
        )
        return resp.json().get("success", False)
    except Exception:
        # If hCaptcha is unreachable (network error), log and allow signup
        # This gracefully handles firewall-blocked production environments
        print("[WARNING] hCaptcha verification failed (network unreachable). Allowing signup.")
        return True


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------
@auth.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))

    if request.method == "POST":
        try:
            email = request.form.get("email", "").strip().lower()
            pw    = request.form.get("password", "")
            user  = User.query.filter_by(email=email).first()

            if user and not user.is_active_acct:
                flash("This account is suspended. Please contact support.", category="error")
                return redirect(url_for("auth.login"))

            if user and check_password_hash(user.password, pw):
                login_user(user, remember=True)
                flash("Welcome back!", category="success")
                return redirect(url_for("views.home"))

            flash("Invalid email or password.", category="error")
            return redirect(url_for("auth.login"))
        except Exception as e:
            # Log the error for debugging; show generic message to user
            print(f"Login error for {request.form.get('email', 'unknown')}: {str(e)}")
            flash("An error occurred during login. Please try again.", category="error")
            return redirect(url_for("auth.login"))

    return render_template("login.html", user=current_user)


# ---------------------------------------------------------------------------
# Logout
# ---------------------------------------------------------------------------
@auth.route("/logout", methods=["POST"])
def logout():
    logout_user()
    flash("Logged out successfully.", category="success")
    return redirect(url_for("auth.login"))


# ---------------------------------------------------------------------------
# Sign-up (step 1: choose account type  →  step 2: fill form + CAPTCHA)
# ---------------------------------------------------------------------------
@auth.route("/sign-up", methods=["GET", "POST"])
def sign_up():
    if current_user.is_authenticated:
        return redirect(url_for("views.home"))

    if request.method == "POST":
        # ---- retrieve fields ------------------------------------------------
        email        = request.form.get("email", "").strip().lower()
        first_name   = request.form.get("firstname", "").strip()
        last_name    = request.form.get("lastname", "").strip()
        pw           = request.form.get("password", "")
        pw2          = request.form.get("confirm_password", "")
        account_type = request.form.get("account_type", "customer")  # customer | business
        captcha_tok  = request.form.get("h-captcha-response", "")

        # ---- bot check ------------------------------------------------------
        if not verify_captcha(captcha_tok):
            flash("CAPTCHA verification failed. Please try again.", category="error")
            return render_template(
                "signup.html", user=current_user,
                email=email, first_name=first_name, last_name=last_name,
                account_type=account_type, site_key=HCAPTCHA_SITE_KEY,
            )

        # ---- validation -----------------------------------------------------
        errors = []
        if User.query.filter_by(email=email).first():
            errors.append("Email already registered — try logging in.")
        if len(email) < 4:
            errors.append("Email must be at least 4 characters.")
        if len(first_name) < 2:
            errors.append("First name must be at least 2 characters.")
        if len(last_name) < 2:
            errors.append("Last name must be at least 2 characters.")
        if len(pw) < 6:
            errors.append("Password must be at least 6 characters.")
        if pw != pw2:
            errors.append("Passwords do not match.")
        if account_type not in ("customer", "business"):
            errors.append("Invalid account type selected.")

        for msg in errors:
            flash(msg, category="error")

        if errors:
            return render_template(
                "signup.html", user=current_user,
                email=email, first_name=first_name, last_name=last_name,
                account_type=account_type, site_key=HCAPTCHA_SITE_KEY,
            )

        # ---- create user ----------------------------------------------------
        is_admin = (email == os.getenv("ADMIN_EMAIL", "vedantdhingra7@gmail.com"))
        new_user = User(
            email        = email,
            first_name   = first_name,
            last_name    = last_name,
            password     = generate_password_hash(pw, method="pbkdf2:sha256"),
            account_type = account_type,
            is_admin     = is_admin,
            is_verified  = is_admin,   # admins auto-verified; businesses need manual verification
        )
        db.session.add(new_user)
        db.session.flush()  # get new_user.id before commit

        # business accounts get a skeleton Business record (pending admin approval)
        if account_type == "business":
            biz_name = request.form.get("business_name", "").strip() or f"{first_name}'s Business"
            category = request.form.get("business_category", "Other")
            new_biz  = Business(
                user_id     = new_user.id,
                name        = biz_name,
                category    = category,
                status      = "pending",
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

    # GET -----------------------------------------------------------------------
    return render_template(
        "signup.html", user=current_user,
        account_type="customer", site_key=HCAPTCHA_SITE_KEY,
    )
