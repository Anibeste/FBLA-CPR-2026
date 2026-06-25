"""Business-owner routes — listing edits, resubmission, and deal management."""

from datetime import datetime

from flask import (
    render_template,
    request,
    redirect,
    url_for,
    flash,
)
from flask_login import login_required, current_user

from .. import db
from ..models import Deal
from .helpers import views, CATEGORIES, save_upload


@views.route("/profile/resubmit", methods=["POST"])
@login_required
def resubmit_business():
    """Resubmit a rejected business listing for admin review."""
    biz = current_user.business
    if not biz or current_user.account_type != "business":
        flash("No business listing found.", category="error")
        return redirect(url_for("views.profile"))
    if biz.status != "rejected":
        flash("Only rejected listings can be resubmitted.", category="error")
        return redirect(url_for("views.profile"))
    biz.status = "pending"
    db.session.commit()
    flash("Your listing has been resubmitted for review.", category="success")
    return redirect(url_for("views.profile"))


@views.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_business():
    """Edit business listing details (business owners only).

    Handles both displaying the edit form and processing updates.
    Validates business ownership and handles logo uploads.
    """
    # Access control: only business accounts can edit listings
    if current_user.account_type != "business":
        flash("Only business accounts can edit a listing.", category="error")
        return redirect(url_for("views.profile"))

    biz = current_user.business
    if not biz:
        flash("No business listing found.", category="error")
        return redirect(url_for("views.profile"))

    if request.method == "POST":
        # Update business fields from form data
        biz.name = request.form.get("name", biz.name).strip()
        biz.category = request.form.get("category", biz.category)
        biz.description = request.form.get("description", "").strip()
        biz.address = request.form.get("address", "").strip()
        biz.phone = request.form.get("phone", "").strip()
        biz.website = request.form.get("website", "").strip()
        biz.tags = request.form.get("tags", "").strip()

        # Handle logo upload if provided
        logo = request.files.get("logo")
        if logo and logo.filename:
            try:
                biz.logo_url = save_upload(logo)
            except ValueError:
                flash(
                    "Please upload a PNG, JPG, JPEG, GIF, or WEBP image.",
                    category="error",
                )
                return redirect(url_for("views.edit_business"))

        db.session.commit()
        flash("Business profile updated!", category="success")
        return redirect(url_for("views.profile"))

    # GET request: display edit form
    return render_template(
        "edit_business.html",
        user=current_user,
        biz=biz,
        categories=CATEGORIES,
    )


@views.route("/deal/add", methods=["POST"])
@login_required
def add_deal():
    """Add a new promotional deal to a business listing (business owners only).

    Validates ownership, required fields, and optional expiration date format.
    Deals are created as active by default.
    """
    # Access control: only business owners can add deals
    if current_user.account_type != "business" or not current_user.business:
        flash("Only business owners can add deals.", category="error")
        return redirect(url_for("views.profile"))

    biz = current_user.business
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    code = request.form.get("code", "").strip()
    starts_str = request.form.get("starts_at", "")
    expires_str = request.form.get("expires_at", "")

    deals_anchor = url_for("views.profile") + "#manage-deals"

    # Validation: title and short description are required
    if not title:
        flash("Deal title is required.", category="error")
        return redirect(deals_anchor)
    if not description:
        flash("A short description is required.", category="error")
        return redirect(deals_anchor)
    if len(description) > 500:
        flash("Description must be 500 characters or fewer.", category="error")
        return redirect(deals_anchor)

    # Parse optional start date
    starts = None
    if starts_str:
        try:
            starts = datetime.strptime(starts_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid start date.", category="error")
            return redirect(deals_anchor)

    # Parse optional expiration date
    expires = None
    if expires_str:
        try:
            expires = datetime.strptime(expires_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid expiry date.", category="error")
            return redirect(deals_anchor)

    # Start date cannot fall after the expiry date
    if starts and expires and starts > expires:
        flash("Start date must be on or before the expiry date.", category="error")
        return redirect(deals_anchor)

    # Create and save the deal
    db.session.add(
        Deal(
            business_id=biz.id,
            title=title,
            description=description,
            code=code,
            starts_at=starts,
            expires_at=expires,
        )
    )
    db.session.commit()
    flash("Deal added!", category="success")
    return redirect(deals_anchor)


@views.route("/deal/delete/<int:deal_id>", methods=["POST"])
@login_required
def delete_deal(deal_id):
    """Delete a promotional deal (business owner or admin only).

    Validates ownership before allowing deletion.
    """
    deal = Deal.query.get_or_404(deal_id)
    # Permission check: business owner or admin
    if current_user.id != deal.business.user_id and not current_user.is_admin:
        flash("Access denied.", category="error")
        return redirect(url_for("views.profile"))
    db.session.delete(deal)
    db.session.commit()
    flash("Deal removed.", category="success")
    return redirect(request.referrer or url_for("views.profile"))
