"""
Main views for Byte-Sized Business Boost.

Language choice — Python + Flask:
    Flask is a lightweight WSGI micro-framework ideal for projects that need
    rapid development, clear modular structure (Blueprints), and easy
    integration with SQLAlchemy ORM and Flask-Login. Python's readability
    and extensive standard library make it well-suited for a competition
    project where code clarity is judged alongside functionality.

Routes:
    /                       Home — full-text search & browse approved businesses
    /business/<id>          Business detail page (reviews, deals, favorite toggle)
    /profile                My profile (adapts to customer or business owner)
    /profile/edit           Edit business listing (business owners only)
    /admin                  Admin panel — verify businesses, moderate reviews
    /favorite/<id>          Toggle favorite bookmark (AJAX-friendly)
    /review/<id>            POST a new or updated star review
    /review/delete/<id>     DELETE a review (owner or admin)
    /deal/add               Add a promotional deal (business owners only)
    /deal/delete/<id>       Remove a deal
    /api/ai_chat            POST — proxy prompt to Groq LLM, stream plain-text reply
    /api/recommendations    GET  — personalised business suggestions (intelligent feature)
    /admin/approve_biz/<id> Approve a pending business listing
    /admin/reject_biz/<id>  Reject a pending business listing
    /admin/toggle_user/<id> Suspend or restore a user account
    /admin/delete_review/<id> Remove a review as admin
"""

# ================================ IMPORTS & CONSTANTS ================================
# Core Python libraries for file handling, UUID generation, and data processing
import os, uuid, io, csv, json
from math import ceil
from pathlib import Path
from groq import Groq
from flask import Response, send_file, make_response, send_from_directory
from datetime import datetime, date
from flask import (Blueprint, current_app, render_template, request,
                   redirect, url_for, flash, jsonify)
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from sqlalchemy import or_
import pandas as pd

from . import db
from .models import Business, Review, Favorite, Deal, User

views = Blueprint("views", __name__)

# Predefined business categories for dropdowns and filtering
CATEGORIES = ["Food & Drink", "Retail", "Services", "Health & Beauty",
              "Entertainment", "Education", "Home & Garden", "Other"]
# Path to AI system prompt file in project root
PROMPT_PATH = Path(__file__).resolve().parent.parent / "AI_SYSTEM_PROMPT.md"
# Allowed file extensions for image uploads (logos, profile pics)
ALLOWED_UPLOAD_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}

# ─── helpers ────────────────────────────────────────────────────────────────

def save_upload(file_obj):
    """Save an uploaded file and return its filename, or None.
    
    Generates a unique filename to prevent conflicts, validates file extension,
    and saves to the configured upload folder. Raises ValueError for invalid types.
    """
    if not file_obj or file_obj.filename == "":
        return None
    ext = os.path.splitext(secure_filename(file_obj.filename))[1].lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValueError("Unsupported image type")
    filename = f"{uuid.uuid4().hex[:10]}{ext}"
    file_obj.save(os.path.join(current_app.config["UPLOAD_FOLDER"], filename))
    return filename


@views.route("/uploads/<path:filename>")
def uploaded_file(filename):
    """Serve uploaded files from the upload directory.
    
    Provides secure access to user-uploaded images (logos, profile pictures).
    """
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename)


def is_favorited(business_id):
    """Check if the current user has favorited a specific business.
    
    Returns False for unauthenticated users or if no favorite record exists.
    """
    if not current_user.is_authenticated:
        return False
    return Favorite.query.filter_by(
        user_id=current_user.id, business_id=business_id).first() is not None


def load_home_carousel_images():
    """Return carousel image paths from the static carousel-images folder."""
    carousel_dir = Path(current_app.static_folder) / "carousel-images"
    if not carousel_dir.exists():
        return []

    allowed_exts = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
    images = [
        f"carousel-images/{path.name}"
        for path in sorted(carousel_dir.iterdir())
        if path.is_file() and path.suffix.lower() in allowed_exts
    ]
    return images


def load_ai_system_prompt():
    """Load the shared AI system prompt from the repo root.
    
    Falls back to a default prompt if the file cannot be read.
    Used to configure the AI assistant's behavior and context.
    """
    fallback_prompt = (
        "You are the BizBoost Q&A assistant. BizBoost is a local-business "
        "discovery site where users can search businesses, read and leave "
        "reviews, save favorites, and business owners can manage listings and "
        "add deals. Answer user questions helpfully and concisely (2-5 "
        "sentences by default). When giving instructions, mention relevant "
        "site pages (for example: home, /profile, business detail pages), "
        "and do not reveal internal server details, API keys, or private user data."
    )

    try:
        return PROMPT_PATH.read_text(encoding="utf-8")
    except OSError:
        return fallback_prompt


def paginate_items(items, page, per_page):
    """Return a simple pagination payload for in-memory item lists."""
    total = len(items)
    total_pages = max(1, ceil(total / per_page)) if total else 1

    try:
        page = int(page)
    except (TypeError, ValueError):
        page = 1

    page = max(1, min(page, total_pages))
    start = (page - 1) * per_page
    end = start + per_page

    return {
        "items": items[start:end],
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": total_pages,
        "page_numbers": list(range(1, total_pages + 1)),
        "has_prev": page > 1,
        "has_next": page < total_pages,
        "start": start + 1 if total else 0,
        "end": min(end, total),
    }


# ─── Home / Search ──────────────────────────────────────────────────────────

@views.route("/")
def home():
    """Main homepage with business search and filtering.
    
    Supports full-text search across business names, descriptions, tags, and categories.
    Includes rating filters, multiple sorting options, and favorite status display.
    Only shows approved businesses to regular users.
    """
    q        = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    sort     = request.args.get("sort", "newest")
    rating_min = request.args.get("rating_min", "")
    rating_max = request.args.get("rating_max", "")
    page = request.args.get("page", 1)

    # Start with approved businesses only
    query = Business.query.filter_by(status="approved")

    # Apply full-text search if query provided
    if q:
        like = f"%{q}%"
        query = query.join(User).filter(
            or_(Business.name.ilike(like),
                Business.description.ilike(like),
                Business.tags.ilike(like),
                Business.category.ilike(like))
        )

    # Filter by category if specified
    if category:
        query = query.filter_by(category=category)

    businesses = query.all()

    # Parse and apply rating filters
    def parse_rating(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    rmin = parse_rating(rating_min)
    rmax = parse_rating(rating_max)

    if rmin is not None:
        businesses = [b for b in businesses if b.avg_rating >= rmin]
    if rmax is not None:
        businesses = [b for b in businesses if b.avg_rating <= rmax]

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

    pagination = paginate_items(businesses, page, per_page=12)
    businesses = pagination["items"]

    # Get user's favorite business IDs for display
    fav_ids = set()
    if current_user.is_authenticated:
        fav_ids = {f.business_id for f in current_user.favorites}

    return render_template(
        "home.html", user=current_user,
        businesses=businesses, categories=CATEGORIES,
        q=q, category=category, sort=sort, fav_ids=fav_ids,
        rating_min=rating_min, rating_max=rating_max,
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


# ─── Business Detail ────────────────────────────────────────────────────────

@views.route("/business/<int:biz_id>")
def business_detail(biz_id):
    """Display detailed business page with reviews, deals, and favorite status.
    
    Only shows approved businesses to regular users. Business owners and admins
    can view their own pending listings. Includes user's existing review if any.
    """
    biz = Business.query.get_or_404(biz_id)
    # Access control: only approved businesses visible to public
    if biz.status != "approved" and not (
            current_user.is_authenticated and
            (current_user.is_admin or current_user.id == biz.user_id)):
        flash("This business listing is not available.", category="error")
        return redirect(url_for("views.home"))

    # Get user's existing review for this business (if any)
    user_review = None
    if current_user.is_authenticated:
        user_review = Review.query.filter_by(
            business_id=biz_id, user_id=current_user.id).first()

    # Check if user has favorited this business
    favorited = is_favorited(biz_id)
    # Get active deals (not expired and enabled)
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
    """Toggle favorite status for a business (add/remove bookmark).
    
    Supports both AJAX requests (returns JSON) and regular form posts (redirects).
    Creates or deletes Favorite record based on current state.
    """
    biz = Business.query.get_or_404(biz_id)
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


# ─── Review ─────────────────────────────────────────────────────────────────

@views.route("/review/<int:biz_id>", methods=["POST"])
@login_required
def post_review(biz_id):
    """Create or update a customer review for a business.
    
    Validates rating (1-5) and review length. Updates existing review if one exists,
    otherwise creates a new one. Only one review per user per business allowed.
    """
    biz = Business.query.get_or_404(biz_id)

    rating = int(request.form.get("rating", 0))
    body   = request.form.get("body", "").strip()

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
        business_id=biz_id, user_id=current_user.id).first()

    if existing:
        # Update existing review
        existing.rating = rating
        existing.body   = body
        flash("Review updated!", category="success")
    else:
        # Create new review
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
    if len(prompt) > 2000:
        return jsonify({"error": "prompt is too long"}), 400

    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
    if not GROQ_API_KEY:
        return jsonify({"error": "GROQ provider not configured"}), 500

    client = Groq(api_key=GROQ_API_KEY)

    try:
        # Send prompt to Groq with system prompt for context
        chat_completion = client.chat.completions.create(
            messages=[
                {"role": "system", "content": load_ai_system_prompt()},
                {"role": "user", "content": prompt},
            ],
            model=GROQ_MODEL,
            max_tokens=512,
        )
        reply = chat_completion.choices[0].message.content
    except Exception as e:
        print(f"[ai_chat] groq error: {e}")
        return jsonify({"error": "upstream error", "details": str(e)}), 502

    # Return plain text response (no JSON wrapper for streaming compatibility)
    return Response(reply, mimetype="text/plain; charset=utf-8")


# ─── Export ─────────────────────────────────────────────────────────────────

@views.route("/export")
def export():
    """Export filtered business data in CSV, Excel, or JSON format.
    
    Reuses the same filtering logic as the home page to ensure consistency.
    Supports multiple export formats with proper headers and filenames.
    """
    fmt = request.args.get("format", "json").lower()
    # Reuse same parameter parsing as home:
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    sort = request.args.get("sort", "newest")
    rating_min = request.args.get("rating_min", "")
    rating_max = request.args.get("rating_max", "")

    # Build base query of approved businesses and apply q/category filters (same as home)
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

    # Apply rating filters (same parse_rating from home)
    def parse_rating(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    rmin = parse_rating(rating_min)
    rmax = parse_rating(rating_max)

    if rmin is not None:
        businesses = [b for b in businesses if b.avg_rating >= rmin]
    if rmax is not None:
        businesses = [b for b in businesses if b.avg_rating <= rmax]

    # Apply sorting (same rules as home)
    if sort == "rating_high":
        businesses.sort(key=lambda b: b.avg_rating, reverse=True)
    elif sort == "rating_low":
        businesses.sort(key=lambda b: b.avg_rating)
    elif sort == "name_az":
        businesses.sort(key=lambda b: b.name.lower())
    elif sort == "name_za":
        businesses.sort(key=lambda b: b.name.lower(), reverse=True)
    else:
        businesses.sort(key=lambda b: b.created_at, reverse=True)

    # Build simple serializable rows
    rows = []
    for b in businesses:
        rows.append({
            "id": b.id,
            "name": b.name,
            "category": b.category,
            "description": b.description or "",
            "address": b.address or "",
            "phone": b.phone or "",
            "website": b.website or "",
            "avg_rating": b.avg_rating,
            "review_count": b.review_count,
            "tags": b.tags or "",
            "created_at": b.created_at.isoformat(),
        })

    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename_base = f"bizboost_export_{ts}"

    if fmt == "csv":
        # Generate CSV in memory
        si = io.StringIO()
        writer = csv.DictWriter(si, fieldnames=list(rows[0].keys()) if rows else ["id","name"])
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
        output = make_response(si.getvalue())
        output.headers["Content-Disposition"] = f"attachment; filename={filename_base}.csv"
        output.headers["Content-Type"] = "text/csv; charset=utf-8"
        return output

    elif fmt == "xlsx":
        # use pandas to create Excel in-memory
        df = pd.DataFrame(rows)
        bio = io.BytesIO()
        df.to_excel(bio, index=False)
        bio.seek(0)
        return send_file(
            bio,
            as_attachment=True,
            download_name=f"{filename_base}.xlsx",
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )

    else:  # json
        js = json.dumps(rows, default=str)
        output = make_response(js)
        output.headers["Content-Disposition"] = f"attachment; filename={filename_base}.json"
        output.headers["Content-Type"] = "application/json"
        return output

# ─── Smart Recommendations ───────────────────────────────────────────────────

@views.route("/api/recommendations")
@login_required
def recommendations():
    """
    Intelligent feature: return up to 6 personalised business recommendations
    for the current logged-in customer, based on their review history and
    saved categories.

    Algorithm (pure Python, no ML library required):
      1. Collect categories the user has engaged with (reviews + favorites).
      2. Score every approved business: +2 if category matches, +1 per review
         it already has (popularity signal), -99 if the user already reviewed it.
      3. Return the top-scored businesses as JSON so the home page widget can
         render them without a full page reload.

    Returns JSON: { "businesses": [ {id, name, category, avg_rating, logo_url} ] }
    """
    # Gather categories the user has shown interest in via reviews and saves
    reviewed_ids   = {r.business_id for r in current_user.reviews}
    favorited_cats = {f.business.category for f in current_user.favorites if f.business}
    reviewed_cats  = {r.business.category for r in current_user.reviews   if r.business}
    preferred_cats = favorited_cats | reviewed_cats  # union of both signals

    # Score every approved business not yet reviewed by this user
    candidates = Business.query.filter_by(status="approved").all()
    scored = []
    for biz in candidates:
        if biz.id in reviewed_ids:
            continue                         # skip already-reviewed businesses
        score = 0
        if biz.category in preferred_cats:
            score += 2                       # strong preference signal
        score += min(biz.review_count, 5)    # popularity (capped to avoid bias)
        scored.append((score, biz))

    # Sort descending by score, take top 6
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [biz for _, biz in scored[:6]]

    # If user has no history yet, fall back to highest-rated overall
    if not top:
        all_biz = Business.query.filter_by(status="approved").all()
        all_biz.sort(key=lambda b: b.avg_rating, reverse=True)
        top = all_biz[:6]

    return jsonify({
        "businesses": [
            {
                "id":         b.id,
                "name":       b.name,
                "category":   b.category,
                "avg_rating": b.avg_rating,
                "logo_url":   b.logo_url or "",
            }
            for b in top
        ]
    })


# ─── Profile ────────────────────────────────────────────────────────────────

@views.route("/profile")
@login_required
def profile():
    """Display user profile page with favorites and account management.
    
    Adapts content based on account type: customers see favorites,
    business owners see their business management options.
    """
    favorites = [f.business for f in current_user.favorites]
    return render_template(
        "profile.html", user=current_user,
        favorites=favorites, categories=CATEGORIES,
    )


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
        biz.name        = request.form.get("name", biz.name).strip()
        biz.category    = request.form.get("category", biz.category)
        biz.description = request.form.get("description", "").strip()
        biz.address     = request.form.get("address", "").strip()
        biz.phone       = request.form.get("phone", "").strip()
        biz.website     = request.form.get("website", "").strip()
        biz.email       = request.form.get("email", "").strip() or None
        biz.tags        = request.form.get("tags", "").strip()

        # Handle logo upload if provided
        logo = request.files.get("logo")
        if logo and logo.filename:
            try:
                biz.logo_url = save_upload(logo)
            except ValueError:
                flash("Please upload a PNG, JPG, JPEG, GIF, or WEBP image.", category="error")
                return redirect(url_for("views.edit_business"))

        db.session.commit()
        flash("Business profile updated!", category="success")
        return redirect(url_for("views.profile"))

    # GET request: display edit form
    return render_template(
        "edit_business.html", user=current_user,
        biz=biz, categories=CATEGORIES,
    )


# ─── Deals ──────────────────────────────────────────────────────────────────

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

    biz         = current_user.business
    title       = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    code        = request.form.get("code", "").strip()
    expires_str = request.form.get("expires_at", "")

    # Validation: title is required
    if not title:
        flash("Deal title is required.", category="error")
        return redirect(url_for("views.profile"))

    # Parse optional expiration date
    expires = None
    if expires_str:
        try:
            expires = datetime.strptime(expires_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid expiry date.", category="error")
            return redirect(url_for("views.profile"))

    # Create and save the deal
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


# ─── Admin Panel ────────────────────────────────────────────────────────────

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
    pending_biz_all = Business.query.filter_by(status="pending").all()
    all_users_all   = User.query.order_by(User.joined_at.desc()).all()
    flagged_reviews_all = Review.query.order_by(Review.created_at.desc()).all()

    pending_page = paginate_items(pending_biz_all, request.args.get("pending_page", 1), per_page=6)
    users_page = paginate_items(all_users_all, request.args.get("users_page", 1), per_page=10)
    reviews_page = paginate_items(flagged_reviews_all, request.args.get("reviews_page", 1), per_page=10)

    return render_template(
        "admin.html", user=current_user,
        pending_biz=pending_page["items"],
        all_users=users_page["items"],
        flagged_reviews=reviews_page["items"],
        pending_biz_total=pending_page["total"],
        all_users_total=users_page["total"],
        flagged_reviews_total=reviews_page["total"],
        pending_biz_page=pending_page["page"],
        pending_biz_total_pages=pending_page["total_pages"],
        pending_biz_page_numbers=pending_page["page_numbers"],
        pending_biz_has_prev=pending_page["has_prev"],
        pending_biz_has_next=pending_page["has_next"],
        pending_biz_start=pending_page["start"],
        pending_biz_end=pending_page["end"],
        all_users_page=users_page["page"],
        all_users_total_pages=users_page["total_pages"],
        all_users_page_numbers=users_page["page_numbers"],
        all_users_has_prev=users_page["has_prev"],
        all_users_has_next=users_page["has_next"],
        all_users_start=users_page["start"],
        all_users_end=users_page["end"],
        flagged_reviews_page=reviews_page["page"],
        flagged_reviews_total_pages=reviews_page["total_pages"],
        flagged_reviews_page_numbers=reviews_page["page_numbers"],
        flagged_reviews_has_prev=reviews_page["has_prev"],
        flagged_reviews_has_next=reviews_page["has_next"],
        flagged_reviews_start=reviews_page["start"],
        flagged_reviews_end=reviews_page["end"],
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
    flash(f"User {user_email} and all associated data permanently deleted.", category="success")
    return redirect(url_for("views.admin"))


# ─── Analysis Report ─────────────────────────────────────────────────────────

@views.route("/report")
def report():
    """Full analysis report page for the current filtered set of businesses.
    
    Computes summary stats, category breakdowns, rating distributions,
    top-ranked businesses, and review activity — all respecting the same
    search/filter params as the home page.
    """
    q          = request.args.get("q", "").strip()
    category   = request.args.get("category", "")
    sort       = request.args.get("sort", "newest")
    rating_min = request.args.get("rating_min", "")
    rating_max = request.args.get("rating_max", "")

    # ── Same filtering logic as home / export ──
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

    def parse_rating(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    rmin = parse_rating(rating_min)
    rmax = parse_rating(rating_max)
    if rmin is not None:
        businesses = [b for b in businesses if b.avg_rating >= rmin]
    if rmax is not None:
        businesses = [b for b in businesses if b.avg_rating <= rmax]

    # ── Summary stats ──
    total_businesses = len(businesses)
    all_reviews      = [r for b in businesses for r in b.reviews]
    total_reviews    = len(all_reviews)
    all_ratings      = [r.rating for r in all_reviews]
    avg_rating_global = round(sum(all_ratings) / len(all_ratings), 2) if all_ratings else 0
    total_deals      = sum(len(b.deals) for b in businesses)
    total_favorites  = sum(len(b.favorites) for b in businesses)

    # ── Category breakdown ──
    from collections import Counter, defaultdict
    cat_counts   = Counter(b.category for b in businesses)
    cat_ratings  = defaultdict(list)
    for b in businesses:
        if b.reviews:
            cat_ratings[b.category].append(b.avg_rating)
    cat_avg_ratings = {
        cat: round(sum(vals) / len(vals), 2)
        for cat, vals in cat_ratings.items()
    }

    # ── Rating distribution (1-5) ──
    rating_dist = Counter(r.rating for r in all_reviews)
    rating_dist_list = [rating_dist.get(i, 0) for i in range(1, 6)]

    # ── Top 5 by rating (min 1 review) ──
    top_rated = sorted(
        [b for b in businesses if b.review_count > 0],
        key=lambda b: (b.avg_rating, b.review_count), reverse=True
    )[:5]

    # ── Most reviewed ──
    most_reviewed = sorted(businesses, key=lambda b: b.review_count, reverse=True)[:5]

    # ── Most favorited ──
    most_favorited = sorted(businesses, key=lambda b: len(b.favorites), reverse=True)[:5]

    # ── Most active deals ──
    most_deals = sorted(businesses, key=lambda b: len(b.deals), reverse=True)[:5]

    # ── Review activity by rating bucket ──
    five_star   = sum(1 for r in all_ratings if r == 5)
    four_star   = sum(1 for r in all_ratings if r == 4)
    three_star  = sum(1 for r in all_ratings if r == 3)
    two_star    = sum(1 for r in all_ratings if r == 2)
    one_star    = sum(1 for r in all_ratings if r == 1)

    # ── Category labels + counts for charts (sorted by count) ──
    cat_sorted = sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)
    cat_labels = [c[0] for c in cat_sorted]
    cat_values = [c[1] for c in cat_sorted]
    cat_avg_list = [cat_avg_ratings.get(c, 0) for c in cat_labels]

    return render_template(
        "report.html",
        user=current_user,
        now=datetime.utcnow(),
        q=q, category=category, sort=sort,
        rating_min=rating_min, rating_max=rating_max,
        total_businesses=total_businesses,
        total_reviews=total_reviews,
        avg_rating_global=avg_rating_global,
        total_deals=total_deals,
        total_favorites=total_favorites,
        top_rated=top_rated,
        most_reviewed=most_reviewed,
        most_favorited=most_favorited,
        most_deals=most_deals,
        cat_labels=cat_labels,
        cat_values=cat_values,
        cat_avg_list=cat_avg_list,
        rating_dist_list=rating_dist_list,
        five_star=five_star, four_star=four_star,
        three_star=three_star, two_star=two_star, one_star=one_star,
    )


# ─── Bulk Business Import (Admin only) ───────────────────────────────────────

@views.route("/admin/import_businesses", methods=["POST"])
@login_required
def import_businesses():
    """Bulk-import businesses from a JSON file upload (admin only).

    Expected JSON format — an array of business objects:
    [
      {
        "name":        "Acme Bakery",          // required
        "category":    "Food & Drink",          // required; must match a known category
        "email":       "contact@acme.com",      // required; used as the business's public
                                                 // contact email AND the owner account's login email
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
      - Each business gets its own owner User account using the provided
        email as the login email (the account is created with an unusable
        password, so it can't actually log in — it exists to satisfy the
        one-business-per-owner schema).
      - email is REQUIRED and must look like a valid email address; records
        missing or with a malformed email are rejected as errors.
      - Businesses are set to 'approved' and owner marked verified immediately.
      - Duplicate detection: if a Business with the same name (case-insensitive)
        OR a User with the same email already exists, the record is rejected
        (name dupes are reported under skipped_names; email dupes are reported
        under error_details, since reusing someone else's login email is a
        data problem, not a simple duplicate-listing case).
      - Reviews in the payload are attached to a shared sentinel customer account
        (import_reviewer@bizboost.internal) so avg_rating is populated.
      - Returns a JSON summary: { imported, skipped, errors, skipped_names, error_details }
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

    # ── Simple email format check (not exhaustive RFC 5322, just sane-shape) ──
    import re
    EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

    # ── Ensure a shared sentinel reviewer account exists ──
    # All seed reviews are posted by this internal account so real customers
    # aren't fabricated and the user table stays clean.
    REVIEWER_EMAIL = "import_reviewer@bizboost.internal"
    reviewer = User.query.filter_by(email=REVIEWER_EMAIL).first()
    if not reviewer:
        reviewer = User(
            email        = REVIEWER_EMAIL,
            first_name   = "BizBoost",
            last_name    = "Reviewer",
            password     = "!unusable",       # cannot be used to log in
            account_type = "customer",
            is_verified  = True,
            is_active_acct = True,
        )
        db.session.add(reviewer)
        db.session.flush()

    # ── Build lookup sets for duplicate detection ──
    existing_names = {
        b.name.strip().lower()
        for b in Business.query.with_entities(Business.name).all()
    }
    existing_emails = {
        u.email.strip().lower()
        for u in User.query.with_entities(User.email).all()
    }

    imported      = 0
    skipped       = 0
    errors        = 0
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

        # Duplicate check (by business name)
        if name.lower() in existing_names:
            skipped += 1
            skipped_names.append(name)
            continue

        # ── Email is required ──
        email = (rec.get("email") or "").strip().lower()
        if not email:
            errors += 1
            error_details.append(f"Record {idx} ('{name}'): missing required 'email', skipped.")
            continue
        if not EMAIL_RE.match(email):
            errors += 1
            error_details.append(f"Record {idx} ('{name}'): '{email}' is not a valid email, skipped.")
            continue
        if email in existing_emails:
            errors += 1
            error_details.append(f"Record {idx} ('{name}'): email '{email}' is already in use, skipped.")
            continue

        # Category normalisation — accept loose casing
        raw_cat = (rec.get("category") or "Other").strip()
        category = valid_categories.get(raw_cat.lower(), "Other")

        # ── Create the owner User using the provided email ──
        owner = User(
            email        = email,
            first_name   = name,
            last_name    = "Business",
            password     = "!unusable",   # cannot be used to log in
            account_type = "business",
            is_verified  = True,
            is_active_acct = True,
        )
        db.session.add(owner)
        db.session.flush()

        # ── Create Business record ──
        biz = Business(
            user_id     = owner.id,
            name        = name,
            category    = category,
            email       = email,
            description = (rec.get("description") or "").strip() or None,
            address     = (rec.get("address") or "").strip() or None,
            phone       = (rec.get("phone") or "").strip() or None,
            website     = (rec.get("website") or "").strip() or None,
            tags        = (rec.get("tags") or "").strip() or None,
            status      = "approved",
        )
        db.session.add(biz)
        db.session.flush()   # get biz.id before adding reviews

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
                db.session.add(Review(
                    business_id = biz.id,
                    user_id     = reviewer.id,
                    rating      = rating,
                    body        = body or None,
                ))

        existing_names.add(name.lower())    # prevent intra-batch name dupes
        existing_emails.add(email)          # prevent intra-batch email dupes
        imported += 1

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        return jsonify({"error": f"Database error during commit: {exc}"}), 500

    return jsonify({
        "imported":      imported,
        "skipped":       skipped,
        "errors":        errors,
        "skipped_names": skipped_names,
        "error_details": error_details,
    })
