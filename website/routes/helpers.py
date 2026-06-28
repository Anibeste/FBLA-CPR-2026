"""Shared blueprint, constants, and helpers for the route modules.

The routes were split out of the original monolithic ``views.py`` into focused
modules (``public``, ``customer``, ``owner``, ``admin``, ``api``). Every one of
those modules attaches its handlers to the single shared ``views`` blueprint
defined here, so that the existing ``url_for("views.*")`` references throughout
the templates keep resolving without any template changes.
"""

import os
import uuid
from math import ceil
from pathlib import Path

from flask import Blueprint, current_app
from flask_login import current_user
from werkzeug.utils import secure_filename
from sqlalchemy import or_

from ..models import Business, Favorite, User

# Shared blueprint — imported and decorated by every route module.
views = Blueprint("views", __name__)

# Predefined business categories for dropdowns and filtering
CATEGORIES = [
    "Food & Drink",
    "Retail",
    "Services",
    "Health & Beauty",
    "Entertainment",
    "Education",
    "Home & Garden",
    "Other",
]
# Path to AI system prompt file in project root
PROMPT_PATH = Path(__file__).resolve().parent.parent.parent / "AI_SYSTEM_PROMPT.md"
# Allowed file extensions for image uploads (logos, profile pics)
ALLOWED_UPLOAD_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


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


def is_favorited(business_id):
    """Check if the current user has favorited a specific business.

    Returns False for unauthenticated users or if no favorite record exists.
    """
    if not current_user.is_authenticated:
        return False
    return (
        Favorite.query.filter_by(
            user_id=current_user.id, business_id=business_id
        ).first()
        is not None
    )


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


def parse_rating(v):
    """Parse a rating filter value into a float rounded to tenths, or None if invalid/blank."""
    try:
        return round(float(v), 1)
    except (TypeError, ValueError):
        return None


def filter_businesses(q, category, min_rating, max_rating, sort):
    """Return a sorted list of approved businesses matching the given filters.

    Shared by the home page, the data export, and the analysis report so the
    three views always agree on what "the current filtered set" means.

    - ``q`` runs a full-text search over name/description/tags/category.
    - ``category`` narrows to a single category when provided.
    - ``min_rating`` / ``max_rating`` are parsed leniently (blank/invalid is
      ignored) and applied in Python because ``avg_rating`` is a property.
    - ``sort`` is one of rating_high, rating_low, name_az, name_za; anything
      else (including "newest") falls back to newest-first by creation date.
    """
    # Start with approved businesses only
    query = Business.query.filter_by(status="approved")

    # Apply full-text search if query provided
    if q:
        like = f"%{q}%"
        query = query.join(User).filter(
            or_(
                Business.name.ilike(like),
                Business.description.ilike(like),
                Business.tags.ilike(like),
                Business.category.ilike(like),
            )
        )

    # Filter by category if specified
    if category:
        query = query.filter(Business.category == category)

    businesses = query.all()

    # Apply rating filters in Python (avg_rating is a property, not a column).
    # Skip filtering at the slider extremes (1.0 min / 5.0 max) so the default
    # position doesn't exclude unreviewed businesses.
    rmin = parse_rating(min_rating)
    rmax = parse_rating(max_rating)
    if rmin is not None and rmin > 1.0:
        businesses = [b for b in businesses if b.avg_rating >= rmin]
    if rmax is not None and rmax < 5.0:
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

    return businesses
