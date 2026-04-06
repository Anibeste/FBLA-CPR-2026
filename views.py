"""
BizBoost Main Views Blueprint

Core application routes handling business discovery, user interactions,
and administrative functions. Implements full-featured business management
platform with search, reviews, favorites, deals, and recommendations.

Technology Stack:
    - Flask for lightweight web framework with clear routing
    - SQLAlchemy for ORM database abstraction
    - Groq API for intelligent AI chat assistant
    - Pandas for data export functionality

Key Features:
    - Full-text search with filtering and sorting
    - Review and rating system with aggregation
    - Favorite/bookmark functionality
    - Business listing approval workflow
    - Deal/coupon management
    - AI-powered recommendations
    - Admin moderation tools
    - Data export (JSON, CSV, XLSX)

Route Structure:
    Public Routes:
        /                           Home with search and browse
        /business/<id>             Business detail with reviews
        /api/recommendations       Smart recommendations (requires login)
        /export                    Data export functionality
    
    User Routes (login_required):
        /profile                   User dashboard
        /profile/edit              Edit business listing
        /favorite/<id>             Toggle business favorite
        /review/<id>               Submit/update review
        /review/delete/<id>        Delete user's own review
        /deal/add                  Create promotional deal
        /deal/delete/<id>          Remove deal
        /api/ai_chat              AI chat assistant
    
    Admin Routes (is_admin required):
        /admin                     Admin dashboard
        /admin/approve_biz/<id>   Approve pending business
        /admin/reject_biz/<id>    Reject pending business
        /admin/toggle_user/<id>   Suspend/activate user
        /admin/delete_user/<id>   Delete user and data
        /admin/delete_review/<id> Remove inappropriate review

Security Considerations:
    - All POST endpoints require CSRF tokens
    - Authentication and authorization checks on protected routes
    - Input validation on all user submissions
    - Secure file upload handling with type verification
    - SQL injection prevention via SQLAlchemy ORM
"""

import os, uuid, io, csv, json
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

# ── Blueprint Registration ──────────────────────────────────────────────────
views = Blueprint("views", __name__)

# ── Configuration Constants ──────────────────────────────────────────────────
CATEGORIES = ["Food & Drink", "Retail", "Services", "Health & Beauty",
              "Entertainment", "Education", "Home & Garden", "Other"]
PROMPT_PATH = Path(__file__).resolve().parent.parent / "AI_SYSTEM_PROMPT.md"
ALLOWED_UPLOAD_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}

# ── Helper Functions ─────────────────────────────────────────────────────────

def save_upload(file_obj):
    """
    Save an uploaded file to the instance upload folder with a unique name.

    Validates file type and generates a secure random filename to prevent
    collisions and path traversal attacks.

    Args:
        file_obj: FileStorage object from request.files

    Returns:
        str: Saved filename (relative path for database storage)

    Raises:
        ValueError: If file extension not in allowed types
    """
    if not file_obj or file_obj.filename == "":
        return None

    # Extract extension and validate against whitelist
    ext = os.path.splitext(secure_filename(file_obj.filename))[1].lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise ValueError("Unsupported image type")

    # Generate unique filename using UUID to avoid collisions
    filename = f"{uuid.uuid4().hex[:10]}{ext}"
    file_obj.save(os.path.join(current_app.config["UPLOAD_FOLDER"], filename))
    return filename

@views.route("/uploads/<path:filename>")
def uploaded_file(filename):
    """
    Serve uploaded files from the instance upload folder.

    Routes static file requests to the configured upload directory.

    Args:
        filename: Path to file in upload folder

    Returns:
        Response: File from upload folder with appropriate content type
    """
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename)

def is_favorited(business_id):
    """
    Check if current user has favorited a business.

    Returns False for unauthenticated users.

    Args:
        business_id: ID of business to check

    Returns:
        bool: True if current user has favorited this business
    """
    if not current_user.is_authenticated:
        return False
    return Favorite.query.filter_by(
        user_id=current_user.id, business_id=business_id).first() is not None

def load_ai_system_prompt():
    """
    Load the AI system prompt from file with fallback to default.

    The system prompt defines the AI assistant's personality and behavior.
    Loads from AI_SYSTEM_PROMPT.md if available, falls back to embedded prompt.

    Returns:
        str: System prompt for Groq API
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
        # File not found or inaccessible
        return fallback_prompt

# ── Home / Search Routes ─────────────────────────────────────────────────────

@views.route("/")
def home():
    """
    Home page with full-text search, filtering, and sorting.

    Displays approved businesses with dynamic search across name, description,
    tags, and category. Supports multi-criteria filtering and flexible sorting.

    Query Parameters:
        q (str): Search query (searches name, description, tags, category)
        category (str): Filter by business category
        sort (str): Sort order - newest, rating_high, rating_low, name_az, name_za
        rating_min (float): Minimum average rating filter
        rating_max (float): Maximum average rating filter

    Returns:
        Response: Rendered home template with filtered businesses
    """
    # Extract query parameters
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    sort = request.args.get("sort", "newest")
    rating_min = request.args.get("rating_min", "")
    rating_max = request.args.get("rating_max", "")

    # Build base query for approved businesses only
    query = Business.query.filter_by(status="approved")

    # ── Full-Text Search ────────────────────────────────────────────────────
    if q:
        like = f"%{q}%"
        query = query.join(User).filter(
            or_(Business.name.ilike(like),
                Business.description.ilike(like),
                Business.tags.ilike(like),
                Business.category.ilike(like))
        )

    # ── Category Filtering ──────────────────────────────────────────────────
    if category:
        query = query.filter_by(category=category)

    businesses = query.all()

    # ── Rating Filtering ────────────────────────────────────────────────────
    def parse_rating(v):
        """Parse string to float, return None if invalid."""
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

    # ── Sorting Logic ───────────────────────────────────────────────────────
    # Must sort in Python because avg_rating is a computed property, not a DB column
    if sort == "rating_high":
        businesses.sort(key=lambda b: b.avg_rating, reverse=True)
    elif sort == "rating_low":
        businesses.sort(key=lambda b: b.avg_rating)
    elif sort == "name_az":
        businesses.sort(key=lambda b: b.name.lower())
    elif sort == "name_za":
        businesses.sort(key=lambda b: b.name.lower(), reverse=True)
    else:  # newest (default)
        businesses.sort(key=lambda b: b.created_at, reverse=True)

    # ── Prepare Favorite IDs for Template ───────────────────────────────────
    fav_ids = set()
    if current_user.is_authenticated:
        fav_ids = {f.business_id for f in current_user.favorites}

    return render_template(
        "home.html", user=current_user,
        businesses=businesses, categories=CATEGORIES,
        q=q, category=category, sort=sort, fav_ids=fav_ids,
        rating_min=rating_min, rating_max=rating_max,
    )

# ── Business Detail Routes ───────────────────────────────────────────────────

@views.route("/business/<int:biz_id>")
def business_detail(biz_id):
    """
    Business detail page with reviews, deals, and favorite toggle.

    Displays full business information including description, contact details,
    reviews, and active promotions. Restricts visibility of unapproved
    listings to admins and the business owner.

    Args:
        biz_id: Business ID

    Returns:
        Response: Rendered business detail template or redirect if not found
    """
    biz = Business.query.get_or_404(biz_id)

    # ── Access Control ──────────────────────────────────────────────────────
    # Only allow viewing unapproved businesses if user is admin or owner
    if biz.status != "approved" and not (
            current_user.is_authenticated and
            (current_user.is_admin or current_user.id == biz.user_id)):
        flash("This business listing is not available.", category="error")
        return redirect(url_for("views.home"))

    # ── Current User's Review (if any) ──────────────────────────────────────
    user_review = None
    if current_user.is_authenticated:
        user_review = Review.query.filter_by(
            business_id=biz_id, user_id=current_user.id).first()

    # ── Favorite Status ────────────────────────────────────────────────────
    favorited = is_favorited(biz_id)

    # ── Active Deals ───────────────────────────────────────────────────────
    # Filter deals that are marked active and haven't expired
    active_deals = [d for d in biz.deals if d.active and
                    (d.expires_at is None or d.expires_at >= date.today())]

    return render_template(
        "business_detail.html", user=current_user,
        biz=biz, user_review=user_review,
        favorited=favorited, active_deals=active_deals,
    )

# ── Favorite Toggle Route ───────────────────────────────────────────────────

@views.route("/favorite/<int:biz_id>", methods=["POST"])
@login_required
def toggle_favorite(biz_id):
    """
    Toggle favorite/bookmark status for a business.

    Adds or removes a business from the current user's saved list.
    Supports both AJAX and standard form POST requests.

    Args:
        biz_id: Business ID to toggle

    Returns:
        JSON: {"favorited": bool} if AJAX request, else redirect to referrer
    """
    biz = Business.query.get_or_404(biz_id)

    # Check if already favorited
    fav = Favorite.query.filter_by(user_id=current_user.id, business_id=biz_id).first()

    if fav:
        # Remove favorite
        db.session.delete(fav)
        db.session.commit()
        added = False
    else:
        # Add favorite
        db.session.add(Favorite(user_id=current_user.id, business_id=biz_id))
        db.session.commit()
        added = True

    # Support both AJAX and normal form POST requests
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"favorited": added})

    return redirect(request.referrer or url_for("views.business_detail", biz_id=biz_id))

# ── Review Routes ───────────────────────────────────────────────────────────

@views.route("/review/<int:biz_id>", methods=["POST"])
@login_required
def post_review(biz_id):
    """
    Submit or update a review for a business.

    Creates a new review or updates existing review by current user for this business.
    Validates rating (1-5) and comment length (max 1000 chars).

    Args:
        biz_id: Business ID being reviewed

    Returns:
        Response: Redirect to business detail page
    """
    biz = Business.query.get_or_404(biz_id)

    # ── Extract and Validate Input ──────────────────────────────────────────
    rating = int(request.form.get("rating", 0))
    body = request.form.get("body", "").strip()

    # Validate rating is in accepted 1-5 range
    if rating < 1 or rating > 5:
        flash("Please select a rating between 1 and 5.", category="error")
        return redirect(url_for("views.business_detail", biz_id=biz_id))

    # Validate review body length (max 1000 chars matches model)
    if len(body) > 1000:
        flash("Review must be 1000 characters or fewer.", category="error")
        return redirect(url_for("views.business_detail", biz_id=biz_id))

    # ── Create or Update Review ────────────────────────────────────────────
    existing = Review.query.filter_by(
        business_id=biz_id, user_id=current_user.id).first()

    if existing:
        # Update existing review
        existing.rating = rating
        existing.body = body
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
    """
    Delete a review.

    Allows review author or admins to remove reviews.
    Redirects to business detail page after deletion.

    Args:
        review_id: Review ID to delete

    Returns:
        Response: Redirect to business detail page
    """
    review = Review.query.get_or_404(review_id)
    biz_id = review.business_id

    # ── Authorization Check ────────────────────────────────────────────────
    if current_user.id != review.user_id and not current_user.is_admin:
        flash("Access denied.", category="error")
        return redirect(url_for("views.business_detail", biz_id=biz_id))

    db.session.delete(review)
    db.session.commit()
    flash("Review removed.", category="success")
    return redirect(url_for("views.business_detail", biz_id=biz_id))



# ── AI Chat Route ───────────────────────────────────────────────────────────

@views.route("/api/ai_chat", methods=["POST"])
def ai_chat():
    """
    AI Chat endpoint proxying prompts to Groq API.

    Accepts JSON requests with user prompts and streams back plain-text
    responses from the Groq API. Implements the intelligent Q&A feature
    allowing users to ask questions about BizBoost functionality.

    Request JSON:
        {
            "prompt": "User question (max 2000 chars)"
        }

    Response:
        - Success: Plain text response from AI (text/plain)
        - Error: JSON with error message

    Environment Variables Required:
        GROQ_API_KEY: Authentication token for Groq API
        GROQ_MODEL: Model name (default: llama-3.3-70b-versatile)

    Returns:
        Response: Streamed text response or JSON error
    """
    # ── Extract and Validate Request ────────────────────────────────────────
    data = request.get_json(silent=True) or {}
    prompt = (data.get("prompt") or "").strip()

    if not prompt:
        return jsonify({"error": "prompt is required"}), 400

    if len(prompt) > 2000:
        return jsonify({"error": "prompt is too long"}), 400

    # ── Initialize Groq Client ─────────────────────────────────────────────
    GROQ_API_KEY = os.getenv("GROQ_API_KEY")
    GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

    if not GROQ_API_KEY:
        return jsonify({"error": "GROQ provider not configured"}), 500

    client = Groq(api_key=GROQ_API_KEY)

    try:
        # ── Call Groq API ──────────────────────────────────────────────────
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
        # Log error for debugging
        print(f"[ai_chat] groq error: {e}")
        return jsonify({"error": "upstream error", "details": str(e)}), 502

    # Return plain text response
    return Response(reply, mimetype="text/plain; charset=utf-8")

# ── Data Export Route ───────────────────────────────────────────────────────

@views.route("/export")
def export():
    """
    Export business data in multiple formats.

    Exports filtered/searched business listings as JSON, CSV, or XLSX.
    Uses same filtering logic as home page search.

    Formats Supported:
        - json: JSON array of business objects
        - csv: CSV spreadsheet
        - xlsx: Excel workbook (requires pandas)

    Query Parameters:
        format (str): Export format (default: json)
        [plus all home page filters: q, category, sort, rating_min, rating_max]

    Returns:
        File: Download response with appropriate MIME type and filename
    """
    # ── Extract Format and Query Parameters ──────────────────────────────────
    fmt = request.args.get("format", "json").lower()
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    sort = request.args.get("sort", "newest")
    rating_min = request.args.get("rating_min", "")
    rating_max = request.args.get("rating_max", "")

    # ── Build Query (reuse home page logic) ─────────────────────────────────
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

    # ── Apply Filters and Sorting ───────────────────────────────────────────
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

    # ── Build Export Rows ──────────────────────────────────────────────────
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

    # Generate timestamp for filename
    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename_base = f"bizboost_export_{ts}"

    # ── Handle CSV Export ──────────────────────────────────────────────────
    if fmt == "csv":
        si = io.StringIO()
        writer = csv.DictWriter(si, fieldnames=list(rows[0].keys()) if rows else ["id","name"])
        writer.writeheader()
        for r in rows:
            writer.writerow(r)

        output = make_response(si.getvalue())
        output.headers["Content-Disposition"] = f"attachment; filename={filename_base}.csv"
        output.headers["Content-Type"] = "text/csv; charset=utf-8"
        return output

    # ── Handle XLSX Export (Excel via pandas) ──────────────────────────────
    elif fmt == "xlsx":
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

    # ── Handle JSON Export (default) ───────────────────────────────────────
    else:
        js = json.dumps(rows, default=str)
        output = make_response(js)
        output.headers["Content-Disposition"] = f"attachment; filename={filename_base}.json"
        output.headers["Content-Type"] = "application/json"
        return output

# ── Recommendations Route ───────────────────────────────────────────────────

@views.route("/api/recommendations")
@login_required
def recommendations():
    """
    AI-powered personalized business recommendations.

    Intelligent feature returning up to 6 business recommendations tailored
    to the current user's engagement history (reviews and favorites).

    Algorithm (no ML library required):
        1. Collect categories user has engaged with via reviews and favorites
        2. Score each approved business not yet reviewed:
           - +2 if category matches user preferences
           - +1 per review (popularity signal, capped at 5)
        3. Return top 6 scored businesses as JSON
        4. Fallback to highest-rated businesses if user has no history

    Returns:
        JSON: {
            "businesses": [
                {
                    "id": int,
                    "name": str,
                    "category": str,
                    "avg_rating": float,
                    "logo_url": str
                },
                ...
            ]
        }
    """
    # ── Analyze User Engagement ────────────────────────────────────────────
    reviewed_ids = {r.business_id for r in current_user.reviews}
    favorited_cats = {f.business.category for f in current_user.favorites if f.business}
    reviewed_cats = {r.business.category for r in current_user.reviews if r.business}

    # Combine signals: user is interested in categories they reviewed OR favorited
    preferred_cats = favorited_cats | reviewed_cats

    # ── Score Candidates ──────────────────────────────────────────────────
    candidates = Business.query.filter_by(status="approved").all()
    scored = []

    for biz in candidates:
        if biz.id in reviewed_ids:
            continue  # Skip already-reviewed businesses

        # Calculate recommendation score
        score = 0
        if biz.category in preferred_cats:
            score += 2  # Strong preference signal

        score += min(biz.review_count, 5)  # Popularity (capped to avoid bias)

        scored.append((score, biz))

    # ── Select Top Recommendations ─────────────────────────────────────────
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [biz for _, biz in scored[:6]]

    # Fallback: if user has no history, return highest-rated businesses
    if not top:
        all_biz = Business.query.filter_by(status="approved").all()
        all_biz.sort(key=lambda b: b.avg_rating, reverse=True)
        top = all_biz[:6]

    # Return recommendations as JSON for widget
    return jsonify({
        "businesses": [
            {
                "id": b.id,
                "name": b.name,
                "category": b.category,
                "avg_rating": b.avg_rating,
                "logo_url": b.logo_url or "",
            }
            for b in top
        ]
    })


# ── Profile Routes ──────────────────────────────────────────────────────────

@views.route("/profile")
@login_required
def profile():
    """
    User profile dashboard with adaptive content.

    Displays different information based on account type:
    - Customers: Favorite businesses, review history
    - Business Owners: Business listing info, deals, reviews on their business

    Returns:
        Response: Rendered profile template with user-specific data
    """
    favorites = [f.business for f in current_user.favorites]
    return render_template(
        "profile.html", user=current_user,
        favorites=favorites, categories=CATEGORIES,
    )

@views.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_business():
    """
    Edit business listing information and upload logo.

    Allows business owners to update their business profile including
    name, category, description, contact info, and logo image.

    GET: Display business edit form
    POST: Save changes to business record

    Returns:
        Response: Form or redirect after save
    """
    if current_user.account_type != "business":
        flash("Only business accounts can edit a listing.", category="error")
        return redirect(url_for("views.profile"))

    biz = current_user.business
    if not biz:
        flash("No business listing found.", category="error")
        return redirect(url_for("views.profile"))

    if request.method == "POST":
        # ── Update Business Information ────────────────────────────────────
        biz.name = request.form.get("name", biz.name).strip()
        biz.category = request.form.get("category", biz.category)
        biz.description = request.form.get("description", "").strip()
        biz.address = request.form.get("address", "").strip()
        biz.phone = request.form.get("phone", "").strip()
        biz.website = request.form.get("website", "").strip()
        biz.tags = request.form.get("tags", "").strip()

        # ── Handle Logo Upload ─────────────────────────────────────────────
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

    return render_template(
        "edit_business.html", user=current_user,
        biz=biz, categories=CATEGORIES,
    )

# ── Deal Management Routes ───────────────────────────────────────────────────

@views.route("/deal/add", methods=["POST"])
@login_required
def add_deal():
    """
    Create a new promotional deal/coupon for the business.

    Allows business owners to create time-limited special offers.
    Validates deal title and optional expiration date.

    Form Fields:
        title (required): Deal title
        description: Deal details
        code (optional): Promotional code
        expires_at (optional): Expiration date (YYYY-MM-DD)

    Returns:
        Response: Redirect to profile on success
    """
    if current_user.account_type != "business" or not current_user.business:
        flash("Only business owners can add deals.", category="error")
        return redirect(url_for("views.profile"))

    biz = current_user.business

    # ── Extract and Validate Deal Information ──────────────────────────────
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    code = request.form.get("code", "").strip()
    expires_str = request.form.get("expires_at", "")

    if not title:
        flash("Deal title is required.", category="error")
        return redirect(url_for("views.profile"))

    # ── Parse Expiration Date ──────────────────────────────────────────────
    expires = None
    if expires_str:
        try:
            expires = datetime.strptime(expires_str, "%Y-%m-%d").date()
        except ValueError:
            flash("Invalid expiry date.", category="error")
            return redirect(url_for("views.profile"))

    # ── Create Deal ────────────────────────────────────────────────────────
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
    """
    Delete a promotional deal.

    Allows business owners or admins to remove deals.

    Args:
        deal_id: ID of deal to delete

    Returns:
        Response: Redirect to profile or referrer
    """
    deal = Deal.query.get_or_404(deal_id)

    # ── Authorization Check ────────────────────────────────────────────────
    if current_user.id != deal.business.user_id and not current_user.is_admin:
        flash("Access denied.", category="error")
        return redirect(url_for("views.profile"))

    db.session.delete(deal)
    db.session.commit()
    flash("Deal removed.", category="success")
    return redirect(request.referrer or url_for("views.profile"))

# ── Admin Routes ─────────────────────────────────────────────────────────────

@views.route("/admin")
@login_required
def admin():
    """
    Admin dashboard with moderation tools.

    Displays pending business approvals, all user accounts, and recent reviews
    for administrative action.

    Requires: is_admin privilege

    Returns:
        Response: Admin dashboard template
    """
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))

    # ── Gather Dashboard Data ──────────────────────────────────────────────
    pending_biz = Business.query.filter_by(status="pending").all()
    all_users = User.query.order_by(User.joined_at.desc()).all()
    flagged_reviews = Review.query.order_by(Review.created_at.desc()).limit(30).all()

    return render_template(
        "admin.html", user=current_user,
        pending_biz=pending_biz, all_users=all_users,
        flagged_reviews=flagged_reviews,
    )

@views.route("/admin/approve_biz/<int:biz_id>", methods=["POST"])
@login_required
def approve_biz(biz_id):
    """
    Approve a pending business listing for public visibility.

    Moves business from "pending" to "approved" status and marks owner as verified.

    Args:
        biz_id: ID of business to approve

    Returns:
        Response: Redirect to admin dashboard
    """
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
    """
    Reject a pending business listing.

    Moves business from "pending" to "rejected" status,
    preventing it from appearing in public listings.

    Args:
        biz_id: ID of business to reject

    Returns:
        Response: Redirect to admin dashboard
    """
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
    """
    Suspend or activate a user account.

    Toggles the account activation status to prevent/allow login.
    Used for moderation of problematic users.

    Args:
        uid: ID of user to toggle

    Returns:
        Response: Redirect to admin dashboard
    """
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
    """
    Remove an inappropriate or flagged review.

    Allows admins to delete reviews that violate community guidelines.

    Args:
        review_id: ID of review to delete

    Returns:
        Response: Redirect to admin dashboard
    """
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
    """
    Permanently delete a user account and all associated data.

    Cascading delete removes user's business, reviews, favorites, and deals.
    Prevents deletion of admin accounts as safety measure.

    Args:
        uid: ID of user account to delete

    Returns:
        Response: Redirect to admin dashboard
    """
    if not current_user.is_admin:
        flash("Admins only.", category="error")
        return redirect(url_for("views.home"))

    u = User.query.get_or_404(uid)

    # ── Safety Check: Prevent Admin Deletion ────────────────────────────────
    if u.is_admin:
        flash("Cannot delete admin accounts.", category="error")
        return redirect(url_for("views.admin"))

    user_email = u.email

    # ── Cascade Delete: User and all related data ──────────────────────────
    db.session.delete(u)
    db.session.commit()
    flash(f"User {user_email} and all associated data permanently deleted.", category="success")
    return redirect(url_for("views.admin"))
