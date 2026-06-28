"""Public routes — home/search, business detail, and uploaded file serving."""

from flask import (
    current_app,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    send_from_directory,
)
from flask_login import current_user

from ..models import Business, Review
from .helpers import (
    views,
    CATEGORIES,
    filter_businesses,
    is_favorited,
    load_home_carousel_images,
    paginate_items,
)


@views.route("/uploads/<path:filename>")
def uploaded_file(filename):
    """Serve uploaded files from the upload directory.

    Provides secure access to user-uploaded images (logos, profile pictures).
    """
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename)


@views.route("/")
def home():
    """Main homepage with business search and filtering.

    Supports full-text search across business names, descriptions, tags, and categories.
    Includes rating filters, multiple sorting options, and favorite status display.
    Only shows approved businesses to regular users.
    """
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    sort = request.args.get("sort", "name_az")
    rating_min = request.args.get("rating_min", "")
    rating_max = request.args.get("rating_max", "")
    saved = request.args.get("saved", "")
    page = request.args.get("page", 1)

    # Shared filtering/sorting (q, category, rating, sort)
    businesses = filter_businesses(q, category, rating_min, rating_max, sort)

    # Get user's favorite business IDs for display
    fav_ids = set()
    if current_user.is_authenticated:
        fav_ids = {f.business_id for f in current_user.favorites}

    # "Saved only" view: limit to the current user's favorites
    if saved == "true" and current_user.is_authenticated:
        businesses = [b for b in businesses if b.id in fav_ids]
    elif saved == "false" and current_user.is_authenticated:
        businesses = [b for b in businesses if b.id not in fav_ids]

    pagination = paginate_items(businesses, page, per_page=12)
    businesses = pagination["items"]

    return render_template(
        "home.html",
        user=current_user,
        businesses=businesses,
        categories=CATEGORIES,
        q=q,
        category=category,
        sort=sort,
        fav_ids=fav_ids,
        rating_min=rating_min,
        rating_max=rating_max,
        saved=saved,
        business_total=pagination["total"],
        business_page=pagination["page"],
        business_total_pages=pagination["total_pages"],
        business_page_numbers=pagination["page_numbers"],
        business_has_prev=pagination["has_prev"],
        business_has_next=pagination["has_next"],
        business_start=pagination["start"],
        business_end=pagination["end"],
        carousel_images=load_home_carousel_images(),
    )


@views.route("/business/<int:biz_id>")
def business_detail(biz_id):
    """Display detailed business page with reviews, deals, and favorite status.

    Only shows approved businesses to regular users. Business owners and admins
    can view their own pending listings. Includes user's existing review if any.
    """
    biz = Business.query.get_or_404(biz_id)
    # Access control: only approved businesses visible to public
    if biz.status != "approved" and not (
        current_user.is_authenticated
        and (current_user.is_admin or current_user.id == biz.user_id)
    ):
        flash("This business listing is not available.", category="error")
        return redirect(url_for("views.home"))

    # Get user's existing review for this business (if any)
    user_review = None
    if current_user.is_authenticated:
        user_review = Review.query.filter_by(
            business_id=biz_id, user_id=current_user.id
        ).first()

    # Check if user has favorited this business
    favorited = is_favorited(biz_id)
    # Public-facing deals: everything not soft-deleted. The template groups
    # these by their temporal status (active / upcoming / expired) and lets
    # the visitor filter them, so we hand over the full enabled set here.
    public_deals = [d for d in biz.deals if d.active]

    return render_template(
        "business_detail.html",
        user=current_user,
        biz=biz,
        user_review=user_review,
        favorited=favorited,
        public_deals=public_deals,
    )
