"""Admin routes — moderation dashboard, approvals, user management, bulk import."""

import json
from math import ceil
from datetime import datetime

from flask import (
    render_template,
    request,
    redirect,
    url_for,
    flash,
    jsonify,
    abort,
)
from flask_login import login_required, current_user

from .. import db
from ..models import Business, Deal, Review, User
from .helpers import views, CATEGORIES, save_upload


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
    all_businesses = Business.query.order_by(Business.name).all()

    pending_page_size = 6
    users_page_size = 10
    reviews_page_size = 10
    businesses_page_size = 10

    pending_total = len(pending_biz)
    users_total = len(all_users)
    reviews_total = len(flagged_reviews)
    businesses_total = len(all_businesses)

    pending_total_pages = (
        max(1, ceil(pending_total / pending_page_size)) if pending_total else 1
    )
    users_total_pages = (
        max(1, ceil(users_total / users_page_size)) if users_total else 1
    )
    reviews_total_pages = (
        max(1, ceil(reviews_total / reviews_page_size)) if reviews_total else 1
    )
    businesses_total_pages = (
        max(1, ceil(businesses_total / businesses_page_size)) if businesses_total else 1
    )
    pending_first_count = min(pending_page_size, pending_total) if pending_total else 0
    users_first_count = min(users_page_size, users_total) if users_total else 0
    reviews_first_count = min(reviews_page_size, reviews_total) if reviews_total else 0
    businesses_first_count = min(businesses_page_size, businesses_total) if businesses_total else 0

    return render_template(
        "admin.html",
        user=current_user,
        pending_biz=pending_biz,
        all_users=all_users,
        flagged_reviews=flagged_reviews,
        all_businesses=all_businesses,
        pending_biz_total=pending_total,
        all_users_total=users_total,
        flagged_reviews_total=reviews_total,
        all_businesses_total=businesses_total,
        pending_biz_page_size=pending_page_size,
        all_users_page_size=users_page_size,
        flagged_reviews_page_size=reviews_page_size,
        all_businesses_page_size=businesses_page_size,
        pending_biz_first_count=pending_first_count,
        all_users_first_count=users_first_count,
        flagged_reviews_first_count=reviews_first_count,
        all_businesses_first_count=businesses_first_count,
        pending_biz_total_pages=pending_total_pages,
        all_users_total_pages=users_total_pages,
        flagged_reviews_total_pages=reviews_total_pages,
        all_businesses_total_pages=businesses_total_pages,
        pending_biz_page_numbers=list(range(1, pending_total_pages + 1)),
        all_users_page_numbers=list(range(1, users_total_pages + 1)),
        flagged_reviews_page_numbers=list(range(1, reviews_total_pages + 1)),
        all_businesses_page_numbers=list(range(1, businesses_total_pages + 1)),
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
        "name":              "Acme Bakery",          // required
        "category":          "Food & Drink",         // required; must match a known category
        "owner_email":       "owner@acme.com",       // required; real owner account
        "owner_first_name":  "Ada",                  // required only when creating a new owner
        "owner_last_name":   "Lovelace",             // required only when creating a new owner
        "description":       "Great sourdough.",     // optional
        "address":           "123 Main St",          // optional
        "phone":             "555-123-4567",         // optional
        "website":           "https://acme.com",     // optional
        "tags":              "bakery, bread, coffee",// optional; comma-separated
        "reviews": [                                 // optional; list of seed reviews
          {
            "rating":              5,                // required; 1-5
            "body":                "Amazing!",       // optional
            "reviewer_email":      "sam@example.com",// required; real reviewer account
            "reviewer_first_name": "Sam",            // required only when creating a new reviewer
            "reviewer_last_name":  "Carter"          // required only when creating a new reviewer
          }
        ]
      },
      ...
    ]

    Behaviour:
      - Owners and reviewers are resolved by email. If an account already exists
        for that email it is reused; otherwise a new, claimable account is created
        (password "!unusable", not loginable — the real person can take it over via
        the forgot-password flow).
      - 'owner_email' is required on every record. Owner/reviewer first & last names
        are required only when the email does not match an existing account.
      - Conflicts are skipped and reported, never mutated:
          * owner email belongs to a non-business account              → business skipped
          * owner email belongs to a user who already owns a business  → business skipped
          * reviewer already has a review for that business            → review skipped
      - Businesses are set to 'approved' and a newly created owner is verified.
      - Duplicate detection: a Business with the same name (case-insensitive) that
        already exists is skipped and reported.
      - Returns a JSON summary:
        { imported, skipped, errors, skipped_names, error_details,
          reviews_imported, reviews_skipped, deals_imported, deals_skipped }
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

    # ── Find-or-create a customer account by email, cached within this batch ──
    # Returns (user, error_str_or_None). A new account is only created when the
    # email is unknown *and* first/last name are supplied; otherwise the missing
    # info is reported and no user is returned.
    user_cache = {}  # email -> User (already flushed)

    def get_or_create_customer(email, first, last):
        if email in user_cache:
            return user_cache[email], None
        existing = User.query.filter_by(email=email).first()
        if existing:
            user_cache[email] = existing
            return existing, None
        if not first or not last:
            return None, "missing reviewer_first_name/reviewer_last_name"
        new_user = User(
            email=email,
            first_name=first,
            last_name=last,
            password="!unusable",  # not loginable; claimable via forgot-password
            account_type="customer",
            is_verified=True,
            is_active_acct=True,
        )
        db.session.add(new_user)
        db.session.flush()
        user_cache[email] = new_user
        return new_user, None

    # ── Build a set of existing business names (lowercase) for dupe detection ──
    existing_names = {
        b.name.strip().lower()
        for b in Business.query.with_entities(Business.name).all()
    }

    imported = 0
    skipped = 0
    errors = 0
    reviews_imported = 0
    reviews_skipped = 0
    deals_imported = 0
    deals_skipped = 0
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

        # ── Resolve the owner account (required, by email) ──
        owner_email = (rec.get("owner_email") or "").strip().lower()
        if not owner_email:
            errors += 1
            error_details.append(f"{name}: missing 'owner_email', skipped.")
            continue

        owner = User.query.filter_by(email=owner_email).first()
        if owner:
            if owner.account_type != "business":
                errors += 1
                error_details.append(
                    f"{name}: owner email {owner_email} belongs to a "
                    f"non-business account, skipped."
                )
                continue
            if owner.business is not None:
                errors += 1
                error_details.append(
                    f"{name}: owner {owner_email} already owns a business, skipped."
                )
                continue
        else:
            owner_first = (rec.get("owner_first_name") or "").strip()
            owner_last = (rec.get("owner_last_name") or "").strip()
            if not owner_first or not owner_last:
                errors += 1
                error_details.append(
                    f"{name}: owner_email {owner_email} is new but "
                    f"owner_first_name/owner_last_name are missing, skipped."
                )
                continue
            owner = User(
                email=owner_email,
                first_name=owner_first,
                last_name=owner_last,
                password="!unusable",  # not loginable; claimable via forgot-password
                account_type="business",
                is_verified=True,
                is_active_acct=True,
            )
            db.session.add(owner)
            db.session.flush()

        # Category normalisation — accept loose casing
        raw_cat = (rec.get("category") or "Other").strip()
        category = valid_categories.get(raw_cat.lower(), "Other")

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
                    reviews_skipped += 1
                    continue
                try:
                    rating = int(rv.get("rating", 0))
                except (TypeError, ValueError):
                    reviews_skipped += 1
                    continue
                if rating < 1 or rating > 5:
                    reviews_skipped += 1
                    error_details.append(
                        f"{name}: review with invalid rating skipped."
                    )
                    continue

                reviewer_email = (rv.get("reviewer_email") or "").strip().lower()
                if not reviewer_email:
                    reviews_skipped += 1
                    error_details.append(
                        f"{name}: review missing 'reviewer_email', skipped."
                    )
                    continue

                reviewer, err = get_or_create_customer(
                    reviewer_email,
                    (rv.get("reviewer_first_name") or "").strip(),
                    (rv.get("reviewer_last_name") or "").strip(),
                )
                if reviewer is None:
                    reviews_skipped += 1
                    error_details.append(
                        f"{name}: review for {reviewer_email} skipped ({err})."
                    )
                    continue

                # Honour the one-review-per-user-per-business rule
                already = Review.query.filter_by(
                    business_id=biz.id, user_id=reviewer.id
                ).first()
                if already:
                    reviews_skipped += 1
                    error_details.append(
                        f"{name}: {reviewer_email} already reviewed this "
                        f"business, review skipped."
                    )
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
                db.session.flush()  # so the dup-check sees it within the batch
                reviews_imported += 1

        # ── Seed deals if provided ──
        seed_deals = rec.get("deals") or []
        if isinstance(seed_deals, list):
            for deal in seed_deals:
                if not isinstance(deal, dict):
                    deals_skipped += 1
                    continue
                title = (deal.get("title") or "").strip()
                if not title:
                    deals_skipped += 1
                    error_details.append(f"{name}: deal missing 'title', skipped.")
                    continue
                description = (deal.get("description") or "").strip()
                if not description:
                    deals_skipped += 1
                    error_details.append(f"{name}: deal missing 'description', skipped.")
                    continue
                if len(description) > 500:
                    deals_skipped += 1
                    error_details.append(f"{name}: deal description too long, skipped.")
                    continue
                code = (deal.get("code") or "").strip() or None

                starts = None
                starts_str = (deal.get("starts_at") or "").strip()
                if starts_str:
                    try:
                        starts = datetime.strptime(starts_str, "%Y-%m-%d").date()
                    except ValueError:
                        deals_skipped += 1
                        error_details.append(f"{name}: deal '{title}' has invalid starts_at, skipped.")
                        continue

                expires = None
                expires_str = (deal.get("expires_at") or "").strip()
                if expires_str:
                    try:
                        expires = datetime.strptime(expires_str, "%Y-%m-%d").date()
                    except ValueError:
                        deals_skipped += 1
                        error_details.append(f"{name}: deal '{title}' has invalid expires_at, skipped.")
                        continue

                if starts and expires and starts > expires:
                    deals_skipped += 1
                    error_details.append(f"{name}: deal '{title}' starts_at is after expires_at, skipped.")
                    continue

                db.session.add(Deal(
                    business_id=biz.id,
                    title=title,
                    description=description,
                    code=code,
                    starts_at=starts,
                    expires_at=expires,
                ))
                db.session.flush()
                deals_imported += 1
        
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
            "reviews_imported": reviews_imported,
            "reviews_skipped": reviews_skipped,
            "deals_imported": deals_imported,
            "deals_skipped": deals_skipped,
        }
    )


@views.route("/admin/set_logo/<int:biz_id>", methods=["POST"])
@login_required
def admin_set_logo(biz_id):
    if not current_user.is_admin:
        abort(403)
    biz = Business.query.get_or_404(biz_id)
    logo = request.files.get("logo")
    if logo and logo.filename:
        try:
            biz.logo_url = save_upload(logo)
            db.session.commit()
            flash(f"Logo updated for {biz.name}.", category="success")
        except ValueError:
            flash("Invalid file type. Use PNG, JPG, JPEG, GIF, or WEBP.", category="error")
    return redirect(url_for("views.admin") + "#manage-businesses")
