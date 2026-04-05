"""
Main views for Byte-Sized Business Boost.

Routes:
    /                   Home — search & browse approved businesses
    /business/<id>      Business detail page (reviews, deals, favorite toggle)
    /profile            My profile (customer or business owner view)
    /profile/edit       Edit business listing
    /admin              Admin panel — verify businesses, moderate reviews
    /favorite/<id>      Toggle favorite (AJAX-friendly)
    /review/<id>        POST a review
    /deal/add           Add a deal (business owners only)
"""

import os, uuid
from groq import Groq
from flask import Response
from datetime import datetime, date
from flask import (Blueprint, current_app, render_template, request,
                   redirect, url_for, flash, jsonify)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from sqlalchemy import or_

from . import db
from .models import Business, Review, Favorite, Deal, User

views = Blueprint("views", __name__)

CATEGORIES = ["Food & Drink", "Retail", "Services", "Health & Beauty",
              "Entertainment", "Education", "Home & Garden", "Other"]

# ─── helpers ────────────────────────────────────────────────────────────────

def save_upload(file_obj):
    """Save an uploaded file and return its filename, or None."""
    if not file_obj or file_obj.filename == "":
        return None
    ext      = os.path.splitext(secure_filename(file_obj.filename))[1]
    filename = f"{uuid.uuid4().hex[:10]}{ext}"
    file_obj.save(os.path.join(current_app.config["UPLOAD_FOLDER"], filename))
    return filename


def is_favorited(business_id):
    if not current_user.is_authenticated:
        return False
    return Favorite.query.filter_by(
        user_id=current_user.id, business_id=business_id).first() is not None


# ─── Home / Search ──────────────────────────────────────────────────────────

@views.route("/")
def home():
    q        = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    sort     = request.args.get("sort", "newest")

    query = Business.query.filter_by(status="approved")

    if q:
        like = f"%{q}%"
        query = query.join(User).filter(
            or_(Business.name.ilike(like),
                Business.description.ilike(like),
                Business.tags.ilike(like),
                Business.category.ilike(like))
        )

    if category:
        query = query.filter_by(category=category)

    businesses = query.all()

    # Python-side sorting (avg_rating is a property)
    if sort == "rating_high":
        businesses.sort(key=lambda b: b.avg_rating, reverse=True)
    elif sort == "rating_low":
        businesses.sort(key=lambda b: b.avg_rating)
    elif sort == "name_az":
        businesses.sort(key=lambda b: b.name.lower())
    elif sort == "name_za":
        businesses.sort(key=lambda b: b.name.lower(), reverse=True)
    else:  # newest
        businesses.sort(key=lambda b: b.created_at, reverse=True)

    fav_ids = set()
    if current_user.is_authenticated:
        fav_ids = {f.business_id for f in current_user.favorites}

    return render_template(
        "home.html", user=current_user,
        businesses=businesses, categories=CATEGORIES,
        q=q, category=category, sort=sort, fav_ids=fav_ids,
    )


# ─── Business Detail ────────────────────────────────────────────────────────

@views.route("/business/<int:biz_id>")
def business_detail(biz_id):
    biz = Business.query.get_or_404(biz_id)
    if biz.status != "approved" and not (
            current_user.is_authenticated and
            (current_user.is_admin or current_user.id == biz.user_id)):
        flash("This business listing is not available.", category="error")
        return redirect(url_for("views.home"))

    user_review = None
    if current_user.is_authenticated:
        user_review = Review.query.filter_by(
            business_id=biz_id, user_id=current_user.id).first()

    favorited = is_favorited(biz_id)
    active_deals = [d for d in biz.deals if d.active and
                    (d.expires_at is None or d.expires_at >= date.today())]

    return render_template(
        "business_detail.html", user=current_user,
        biz=biz, user_review=user_review,
        favorited=favorited, active_deals=active_deals,
    )


# ─── Favorite Toggle ────────────────────────────────────────────────────────

@views.route("/favorite/<int:biz_id>", methods=["POST"])
@login_required
def toggle_favorite(biz_id):
    biz = Business.query.get_or_404(biz_id)
    fav = Favorite.query.filter_by(user_id=current_user.id, business_id=biz_id).first()

    if fav:
        db.session.delete(fav)
        db.session.commit()
        added = False
    else:
        db.session.add(Favorite(user_id=current_user.id, business_id=biz_id))
        db.session.commit()
        added = True

    # Support both AJAX and normal form POST
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"favorited": added})

    return redirect(request.referrer or url_for("views.business_detail", biz_id=biz_id))


# ─── Review ─────────────────────────────────────────────────────────────────

@views.route("/review/<int:biz_id>", methods=["POST"])
@login_required
def post_review(biz_id):
    biz = Business.query.get_or_404(biz_id)

    rating = int(request.form.get("rating", 0))
    body   = request.form.get("body", "").strip()

    if rating < 1 or rating > 5:
        flash("Please select a rating between 1 and 5.", category="error")
        return redirect(url_for("views.business_detail", biz_id=biz_id))

    existing = Review.query.filter_by(
        business_id=biz_id, user_id=current_user.id).first()

    if existing:
        existing.rating = rating
        existing.body   = body
        flash("Review updated!", category="success")
    else:
        db.session.add(Review(
            business_id=biz_id,
            user_id=current_user.id,
            rating=rating,
            body=body,
        ))
        flash("Review posted!", category="success")

    db.session.commit()
    return redirect(url_for("views.business_detail", biz_id=biz_id))


@views.route("/review/delete/<int:review_id>", methods=["POST"])
@login_required
def delete_review(review_id):
    review = Review.query.get_or_404(review_id)
    biz_id = review.business_id
    if current_user.id != review.user_id and not current_user.is_admin:
        flash("Access denied.", category="error")
        return redirect(url_for("views.business_detail", biz_id=biz_id))
    db.session.delete(review)
    db.session.commit()
    flash("Review removed.", category="success")
    return redirect(url_for("views.business_detail", biz_id=biz_id))


@views.route("/api/ai_chat", methods=["POST"])
def ai_chat():
    """Proxy an AI prompt to the configured GROQ endpoint and stream back text.

    Expects JSON: {"prompt": "..."}
    Environment variables required: GROQ_API_KEY and GROQ_API_URL
    """
    data = request.get_json(silent=True) or {}
    prompt = (data.get("prompt") or "").strip()
    if not prompt:
        return jsonify({"error": "prompt is required"}), 400

    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    if not GROQ_API_KEY:
        return jsonify({"error": "GROQ provider not configured"}), 500

    client = Groq(api_key=GROQ_API_KEY)
    # System prompt injected at the head of every request to give the model
    # app-specific context about BizBoost. Keep this concise and high-level.
    system_prompt = (
        "You are the BizBoost Q&A assistant. BizBoost is a local-business discovery "
        "site where users can search businesses, read and leave reviews, save favorites, "
        "and business owners can manage listings and add deals. Answer user questions "
        "helpfully and concisely (2-5 sentences by default). When giving instructions, "
        "mention relevant site pages (for example: home, /profile, business detail pages), "
        "and do not reveal internal server details, API keys, or private user data."
    )

    try:
        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ],
            model=GROQ_MODEL,
            max_tokens=512,
        )
        reply = chat_completion.choices[0].message.content
    except Exception as e:
        print(f"[ai_chat] groq error: {e}")
        return jsonify({"error": "upstream error", "details": str(e)}), 502

    return Response(reply, mimetype="text/plain; charset=utf-8")


# ─── Profile ────────────────────────────────────────────────────────────────

@views.route("/profile")
@login_required
def profile():
    favorites = [f.business for f in current_user.favorites]
    return render_template(
        "profile.html", user=current_user,
        favorites=favorites, categories=CATEGORIES,
    )


@views.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_business():
    if current_user.account_type != "business":
        flash("Only business accounts can edit a listing.", category="error")
        return redirect(url_for("views.profile"))

    biz = current_user.business
    if not biz:
        flash("No business listing found.", category="error")
        return redirect(url_for("views.profile"))

    if request.method == "POST":
        biz.name        = request.form.get("name", biz.name).strip()
        biz.category    = request.form.get("category", biz.category)
        biz.description = request.form.get("description", "").strip()
        biz.address     = request.form.get("address", "").strip()
        biz.phone       = request.form.get("phone", "").strip()
        biz.website     = request.form.get("website", "").strip()
        biz.tags        = request.form.get("tags", "").strip()

        logo = request.files.get("logo")
        if logo and logo.filename:
            biz.logo_url = save_upload(logo)

        db.session.commit()
        flash("Business profile updated!", category="success")
        return redirect(url_for("views.profile"))

    return render_template(
        "edit_business.html", user=current_user,
        biz=biz, categories=CATEGORIES,
    )


# ─── Deals ──────────────────────────────────────────────────────────────────

@views.route("/deal/add", methods=["POST"])
@login_required
def add_deal():
    if current_user.account_type != "business" or not current_user.business:
        flash("Only business owners can add deals.", category="error")
        return redirect(url_for("views.profile"))

    biz         = current_user.business
    title       = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    code        = request.form.get("code", "").strip()
    expires_str = request.form.get("expires_at", "")

    if not title:
        flash("Deal title is required.", category="error")
        return redirect(url_for("views.profile"))

    expires = None
    if expires_str:
        try:
            expires = datetime.strptime(expires_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid expiry date.", category="error")
            return redirect(url_for("views.profile"))

    db.session.add(Deal(
        business_id=biz.id, title=title,
        description=description, code=code, expires_at=expires,
    ))
    db.session.commit()
    flash("Deal added!", category="success")
    return redirect(url_for("views.profile"))


@views.route("/deal/delete/<int:deal_id>", methods=["POST"])
@login_required
def delete_deal(deal_id):
    deal = Deal.query.get_or_404(deal_id)
    if current_user.id != deal.business.user_id and not current_user.is_admin:
        flash("Access denied.", category="error")
        return redirect(url_for("views.profile"))
    db.session.delete(deal)
    db.session.commit()
    flash("Deal removed.", category="success")
    return redirect(request.referrer or url_for("views.profile"))


# ─── Admin Panel ────────────────────────────────────────────────────────────

@views.route("/admin")
@login_required
def admin():
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))

    pending_biz   = Business.query.filter_by(status="pending").all()
    all_users     = User.query.order_by(User.joined_at.desc()).all()
    flagged_reviews = Review.query.order_by(Review.created_at.desc()).limit(30).all()

    return render_template(
        "admin.html", user=current_user,
        pending_biz=pending_biz, all_users=all_users,
        flagged_reviews=flagged_reviews,
    )


@views.route("/admin/approve_biz/<int:biz_id>", methods=["POST"])
@login_required
def approve_biz(biz_id):
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))
    biz = Business.query.get_or_404(biz_id)
    biz.status = "approved"
    biz.owner.is_verified = True
    db.session.commit()
    flash(f"'{biz.name}' approved!", category="success")
    return redirect(url_for("views.admin"))


@views.route("/admin/reject_biz/<int:biz_id>", methods=["POST"])
@login_required
def reject_biz(biz_id):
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
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))
    u = User.query.get_or_404(uid)
    u.is_active_acct = not u.is_active_acct
    db.session.commit()
    status = "activated" if u.is_active_acct else "suspended"
    flash(f"User {u.email} {status}.", category="success")
    return redirect(url_for("views.admin"))


@views.route("/admin/delete_review/<int:review_id>", methods=["POST"])
@login_required
def admin_delete_review(review_id):
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))
    review = Review.query.get_or_404(review_id)
    db.session.delete(review)
    db.session.commit()
    flash("Review removed.", category="success")
    return redirect(url_for("views.admin"))
