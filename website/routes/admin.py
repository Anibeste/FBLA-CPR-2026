"""Admin routes — moderation dashboard, approvals, user management, bulk import."""

import json
from math import ceil

from flask import (
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
)
from flask_login import login_required, current_user

from .. import db
from ..models import Business, Review, User
from .helpers import views, CATEGORIES


@views.route("/admin")
@login_required
def admin():
    """Admin dashboard for moderating the platform.

    Displays pending business approvals, user management, and recent reviews.
    Only accessible to users with admin privileges.
    """
    # Access control: admin only
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))

    # Gather admin data
    pending_biz = Business.query.filter_by(status="pending").all()
    all_users = User.query.order_by(User.joined_at.desc()).all()
    flagged_reviews = Review.query.order_by(Review.created_at.desc()).all()

    pending_page_size = 6
    users_page_size = 10
    reviews_page_size = 10

    pending_total = len(pending_biz)
    users_total = len(all_users)
    reviews_total = len(flagged_reviews)

    pending_total_pages = (
        max(1, ceil(pending_total / pending_page_size)) if pending_total else 1
    )
    users_total_pages = (
        max(1, ceil(users_total / users_page_size)) if users_total else 1
    )
    reviews_total_pages = (
        max(1, ceil(reviews_total / reviews_page_size)) if reviews_total else 1
    )
    pending_first_count = min(pending_page_size, pending_total) if pending_total else 0
    users_first_count = min(users_page_size, users_total) if users_total else 0
    reviews_first_count = min(reviews_page_size, reviews_total) if reviews_total else 0

    return render_template(
        "admin.html",
        user=current_user,
        pending_biz=pending_biz,
        all_users=all_users,
        flagged_reviews=flagged_reviews,
        pending_biz_total=pending_total,
        all_users_total=users_total,
        flagged_reviews_total=reviews_total,
        pending_biz_page_size=pending_page_size,
        all_users_page_size=users_page_size,
        flagged_reviews_page_size=reviews_page_size,
        pending_biz_first_count=pending_first_count,
        all_users_first_count=users_first_count,
        flagged_reviews_first_count=reviews_first_count,
        pending_biz_total_pages=pending_total_pages,
        all_users_total_pages=users_total_pages,
        flagged_reviews_total_pages=reviews_total_pages,
        pending_biz_page_numbers=list(range(1, pending_total_pages + 1)),
        all_users_page_numbers=list(range(1, users_total_pages + 1)),
        flagged_reviews_page_numbers=list(range(1, reviews_total_pages + 1)),
    )


@views.route("/admin/approve_biz/<int:biz_id>", methods=["POST"])
@login_required
def approve_biz(biz_id):
    """Approve a pending business listing (admin only).

    Changes status to 'approved' and marks business owner as verified.
    """
    # Access control: admin only
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))
    biz = Business.query.get_or_404(biz_id)
    biz.status = "approved"
    biz.owner.is_verified = True  # Mark owner as verified
    db.session.commit()
    flash(f"'{biz.name}' approved!", category="success")
    return redirect(url_for("views.admin"))


@views.route("/admin/reject_biz/<int:biz_id>", methods=["POST"])
@login_required
def reject_biz(biz_id):
    """Reject a pending business listing (admin only).

    Changes status to 'rejected' - business remains hidden from public.
    """
    # Access control: admin only
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))
    biz = Business.query.get_or_404(biz_id)
    biz.status = "rejected"
    db.session.commit()
    flash(f"'{biz.name}' rejected.", category="success")
    return redirect(url_for("views.admin"))


@views.route("/admin/toggle_user/<int:uid>", methods=["POST"])
@login_required
def toggle_user(uid):
    """Suspend or restore a user account (admin only).

    Toggles the is_active_acct flag to enable/disable login access.
    """
    # Access control: admin only
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))
    u = User.query.get_or_404(uid)
    u.is_active_acct = not u.is_active_acct  # Toggle suspension status
    db.session.commit()
    status = "activated" if u.is_active_acct else "suspended"
    flash(f"User {u.email} {status}.", category="success")
    return redirect(url_for("views.admin"))


@views.route("/admin/delete_review/<int:review_id>", methods=["POST"])
@login_required
def admin_delete_review(review_id):
    """Delete any review as admin (moderation tool).

    Allows admins to remove inappropriate or spam reviews.
    """
    # Access control: admin only
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))
    review = Review.query.get_or_404(review_id)
    db.session.delete(review)
    db.session.commit()
    flash("Review removed.", category="success")
    return redirect(url_for("views.admin"))


@views.route("/admin/delete_user/<int:uid>", methods=["POST"])
@login_required
def admin_delete_user(uid):
    """Permanently delete a user and all associated data (business, reviews, favorites, deals).

    Cascading delete operation - removes all user content from the platform.
    Cannot delete admin accounts for safety.
    """
    # Access control: admin only
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))
    u = User.query.get_or_404(uid)
    # Prevent deleting admin accounts
    if u.is_admin:
        flash("Cannot delete admin accounts.", category="error")
        return redirect(url_for("views.admin"))
    user_email = u.email
    # SQLAlchemy cascade will handle deleting related records
    db.session.delete(u)
    db.session.commit()
    flash(
        f"User {user_email} and all associated data permanently deleted.",
        category="success",
    )
    return redirect(url_for("views.admin"))


@views.route("/admin/import_businesses", methods=["POST"])
@login_required
def import_businesses():
    """Bulk-import businesses from a JSON file upload (admin only).

    Expected JSON format — an array of business objects:
    [
      {
        "name":        "Acme Bakery",          // required
        "category":    "Food & Drink",          // required; must match a known category
        "description": "Great sourdough.",      // optional
        "address":     "123 Main St",           // optional
        "phone":       "555-123-4567",          // optional
        "website":     "https://acme.com",      // optional
        "tags":        "bakery, bread, coffee", // optional; comma-separated
        "reviews": [                            // optional; list of seed reviews
          { "rating": 5, "body": "Amazing!" },
          { "rating": 4, "body": "Really good." }
        ]
      },
      ...
    ]

    Behaviour:
      - Each business gets its own auto-generated owner User account
        (email: import_<slug>@bizboost.internal, not loginable).
      - Businesses are set to 'approved' and owner marked verified immediately.
      - Duplicate detection: if a Business with the same name (case-insensitive)
        already exists it is skipped and reported.
      - Reviews in the payload are attached to a shared sentinel customer account
        (import_reviewer@bizboost.internal) so avg_rating is populated.
      - Returns a JSON summary: { imported, skipped, errors, skipped_names }
    """
    if not current_user.is_admin:
        return jsonify({"error": "Admins only."}), 403

    file = request.files.get("json_file")
    if not file or file.filename == "":
        return jsonify({"error": "No file uploaded."}), 400
    if not file.filename.lower().endswith(".json"):
        return jsonify({"error": "Only .json files are accepted."}), 400

    # ── Parse JSON ──
    try:
        raw = file.read().decode("utf-8")
        records = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        return jsonify({"error": f"Invalid JSON: {exc}"}), 400

    if not isinstance(records, list):
        return jsonify({"error": "JSON must be an array of business objects."}), 400

    # ── Valid categories (mirrors CATEGORIES constant) ──
    valid_categories = {c.lower(): c for c in CATEGORIES}

    # ── Ensure a shared sentinel reviewer account exists ──
    # All seed reviews are posted by this internal account so real customers
    # aren't fabricated and the user table stays clean.
    REVIEWER_EMAIL = "import_reviewer@bizboost.internal"
    reviewer = User.query.filter_by(email=REVIEWER_EMAIL).first()
    if not reviewer:
        reviewer = User(
            email=REVIEWER_EMAIL,
            first_name="BizBoost",
            last_name="Reviewer",
            password="!unusable",  # cannot be used to log in
            account_type="customer",
            is_verified=True,
            is_active_acct=True,
        )
        db.session.add(reviewer)
        db.session.flush()

    # ── Build a set of existing business names (lowercase) for dupe detection ──
    existing_names = {
        b.name.strip().lower()
        for b in Business.query.with_entities(Business.name).all()
    }

    imported = 0
    skipped = 0
    errors = 0
    skipped_names = []
    error_details = []

    for idx, rec in enumerate(records):
        if not isinstance(rec, dict):
            errors += 1
            error_details.append(f"Record {idx}: not an object, skipped.")
            continue

        name = (rec.get("name") or "").strip()
        if not name:
            errors += 1
            error_details.append(f"Record {idx}: missing 'name', skipped.")
            continue

        # Duplicate check
        if name.lower() in existing_names:
            skipped += 1
            skipped_names.append(name)
            continue

        # Category normalisation — accept loose casing
        raw_cat = (rec.get("category") or "Other").strip()
        category = valid_categories.get(raw_cat.lower(), "Other")

        # ── Create a stub owner User for this business ──
        # Email is deterministic so re-running the import won't create dupes.
        slug = "".join(c if c.isalnum() else "_" for c in name.lower())[:40]
        owner_email = f"import_{slug}@bizboost.internal"
        owner = User.query.filter_by(email=owner_email).first()
        if not owner:
            owner = User(
                email=owner_email,
                first_name=name,
                last_name="Business",
                password="!unusable",
                account_type="business",
                is_verified=True,
                is_active_acct=True,
            )
            db.session.add(owner)
            db.session.flush()

        # ── Create Business record ──
        biz = Business(
            user_id=owner.id,
            name=name,
            category=category,
            description=(rec.get("description") or "").strip() or None,
            address=(rec.get("address") or "").strip() or None,
            phone=(rec.get("phone") or "").strip() or None,
            website=(rec.get("website") or "").strip() or None,
            tags=(rec.get("tags") or "").strip() or None,
            status="approved",
        )
        db.session.add(biz)
        db.session.flush()  # get biz.id before adding reviews

        # ── Seed reviews if provided ──
        seed_reviews = rec.get("reviews") or []
        if isinstance(seed_reviews, list):
            for rv in seed_reviews:
                if not isinstance(rv, dict):
                    continue
                try:
                    rating = int(rv.get("rating", 0))
                except (TypeError, ValueError):
                    continue
                if rating < 1 or rating > 5:
                    continue
                body = (rv.get("body") or "").strip()[:1000]
                db.session.add(
                    Review(
                        business_id=biz.id,
                        user_id=reviewer.id,
                        rating=rating,
                        body=body or None,
                    )
                )

        existing_names.add(name.lower())  # prevent intra-batch dupes
        imported += 1

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": f"Database error during commit: {exc}"}), 500

    return jsonify(
        {
            "imported": imported,
            "skipped": skipped,
            "errors": errors,
            "skipped_names": skipped_names,
            "error_details": error_details,
        }
    )
