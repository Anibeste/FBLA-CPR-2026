"""Customer routes — favorites, reviews, and the shared profile page."""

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
from ..models import Business, Review, Favorite
from .helpers import views, CATEGORIES


@views.route("/favorite/<int:biz_id>", methods=["POST"])
@login_required
def toggle_favorite(biz_id):
    """Toggle favorite status for a business (add/remove bookmark).

    Supports both AJAX requests (returns JSON) and regular form posts (redirects).
    Creates or deletes Favorite record based on current state.
    """
    Business.query.get_or_404(biz_id)
    # Check if favorite already exists
    fav = Favorite.query.filter_by(user_id=current_user.id, business_id=biz_id).first()

    if fav:
        # Remove existing favorite
        db.session.delete(fav)
        db.session.commit()
        added = False
    else:
        # Add new favorite
        db.session.add(Favorite(user_id=current_user.id, business_id=biz_id))
        db.session.commit()
        added = True

    # Support both AJAX and normal form POST
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"favorited": added})

    return redirect(request.referrer or url_for("views.business_detail", biz_id=biz_id))


@views.route("/review/<int:biz_id>", methods=["POST"])
@login_required
def post_review(biz_id):
    """Create or update a customer review for a business.

    Validates rating (1-5) and review length. Updates existing review if one exists,
    otherwise creates a new one. Only one review per user per business allowed.
    """
    Business.query.get_or_404(biz_id)

    rating = int(request.form.get("rating", 0))
    body = request.form.get("body", "").strip()

    # Validate rating is in the accepted 1–5 range
    if rating < 1 or rating > 5:
        flash("Please select a rating between 1 and 5.", category="error")
        return redirect(url_for("views.business_detail", biz_id=biz_id))

    # Validate review body length (max 1000 chars matches the model column)
    if len(body) > 1000:
        flash("Review must be 1000 characters or fewer.", category="error")
        return redirect(url_for("views.business_detail", biz_id=biz_id))

    # Check if user already has a review for this business
    existing = Review.query.filter_by(
        business_id=biz_id, user_id=current_user.id
    ).first()

    if existing:
        # Update existing review
        existing.rating = rating
        existing.body = body
        flash("Review updated!", category="success")
    else:
        # Create new review
        db.session.add(
            Review(
                business_id=biz_id,
                user_id=current_user.id,
                rating=rating,
                body=body,
            )
        )
        flash("Review posted!", category="success")

    db.session.commit()
    return redirect(url_for("views.business_detail", biz_id=biz_id))


@views.route("/review/delete/<int:review_id>", methods=["POST"])
@login_required
def delete_review(review_id):
    """Delete a review (user can delete their own, admin can delete any).

    Access control: users can only delete their own reviews unless they're admin.
    """
    review = Review.query.get_or_404(review_id)
    biz_id = review.business_id
    # Permission check: own review or admin
    if current_user.id != review.user_id and not current_user.is_admin:
        flash("Access denied.", category="error")
        return redirect(url_for("views.business_detail", biz_id=biz_id))
    db.session.delete(review)
    db.session.commit()
    flash("Review removed.", category="success")
    return redirect(url_for("views.business_detail", biz_id=biz_id))


@views.route("/profile")
@login_required
def profile():
    """Display user profile page with favorites and account management.

    Adapts content based on account type: customers see favorites,
    business owners see their business management options.
    """
    favorites = [f.business for f in current_user.favorites]
    return render_template(
        "profile.html",
        user=current_user,
        favorites=favorites,
        categories=CATEGORIES,
    )
