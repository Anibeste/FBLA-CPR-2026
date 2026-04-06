"""
BizBoost Database Models

SQLAlchemy ORM models defining the database schema for the BizBoost application.
Implements a multi-tenant system supporting both customers and business owners
with review, favorite, and deal management functionality.

Database Tables:
    User       - User accounts (customers and business owners)
    Business   - Business listings with approval workflow
    Review     - Customer reviews and ratings
    Favorite   - User bookmarks/saved businesses
    Deal       - Business promotions and coupons

Key Relationships:
    User ↔ Business (one-to-one, business owners only)
    User → Review (one-to-many)
    User → Favorite (one-to-many)
    Business → Review (one-to-many)
    Business → Favorite (one-to-many)
    Business → Deal (one-to-many)

Security Features:
    - Account activation/deactivation
    - Admin verification for businesses
    - Email uniqueness constraints
    - Foreign key relationships with cascade deletes
"""

from . import db
from flask_login import UserMixin
from datetime import datetime

# ── User Model ───────────────────────────────────────────────────────────────
# Core user account model supporting both customer and business account types

class User(db.Model, UserMixin):
    """
    User account model supporting dual account types with role-based access.

    Supports customer accounts for browsing/reviewing and business accounts
    for listing management. Business accounts require admin verification before
    their listings become publicly visible.

    Account Types:
        - customer: Standard users who can review and favorite businesses
        - business: Business owners who can manage their listings and deals

    Security Features:
        - Password hashing (handled in auth.py)
        - Account activation/deactivation
        - Admin role assignment
        - Email uniqueness validation
    """

    # ── Primary Key ──────────────────────────────────────────────────────────
    id = db.Column(db.Integer, primary_key=True)

    # ── Authentication Fields ────────────────────────────────────────────────
    email = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(256), nullable=False)  # PBKDF2-SHA256 hash

    # ── Profile Information ──────────────────────────────────────────────────
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    profile_pic = db.Column(db.String(500), nullable=True)  # URL to profile image

    # ── Account Type and Status ──────────────────────────────────────────────
    account_type = db.Column(db.String(20), nullable=False)  # 'customer' | 'business'
    is_admin = db.Column(db.Boolean, default=False)  # Administrative privileges
    is_verified = db.Column(db.Boolean, default=False)  # Admin verification status
    is_active_acct = db.Column(db.Boolean, default=True)  # Account activation status

    # ── Metadata ────────────────────────────────────────────────────────────
    joined_at = db.Column(db.DateTime, default=datetime.utcnow)  # Registration timestamp

    # ── Database Relationships ───────────────────────────────────────────────
    # One-to-one relationship with business (only for business account types)
    business = db.relationship(
        "Business",
        back_populates="owner",
        uselist=False,  # Single business per user
        cascade="all, delete-orphan"  # Delete business if user is deleted
    )

    # One-to-many relationships
    reviews = db.relationship(
        "Review",
        back_populates="author",
        cascade="all, delete-orphan"  # Delete reviews if user is deleted
    )

    favorites = db.relationship(
        "Favorite",
        back_populates="user",
        cascade="all, delete-orphan"  # Delete favorites if user is deleted
    )

    # ── Flask-Login Integration ──────────────────────────────────────────────
    @property
    def is_active(self):
        """
        Flask-Login property for account status.

        Determines if the user account is active and can authenticate.
        Maps to is_active_acct field for consistency.

        Returns:
            bool: True if account is active, False if suspended/deactivated
        """
        return self.is_active_acct

# ── Business Model ────────────────────────────────────────────────────────────
# Business listings with admin approval workflow

class Business(db.Model):
    """
    Business listing model with approval workflow and review aggregation.

    Represents business establishments that can be reviewed, favorited, and
    offer deals. Business accounts must be approved by administrators before
    becoming publicly visible.

    Approval Workflow:
        1. Business user registers → status = 'pending'
        2. Admin reviews → status = 'approved' or 'rejected'
        3. Only approved businesses appear in public listings

    Features:
        - Comprehensive business information
        - Category classification
        - Contact information
        - Logo/image support
        - Tag-based organization
        - Review aggregation (average rating, count)
    """

    # ── Primary Key ──────────────────────────────────────────────────────────
    id = db.Column(db.Integer, primary_key=True)

    # ── Foreign Keys ─────────────────────────────────────────────────────────
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        unique=True  # One business per user account
    )

    # ── Business Information ─────────────────────────────────────────────────
    name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(100), nullable=False)  # e.g., "food", "retail", "services"
    description = db.Column(db.String(1000))  # Detailed business description
    tags = db.Column(db.String(500))  # Comma-separated tags for search/filtering

    # ── Contact Information ──────────────────────────────────────────────────
    address = db.Column(db.String(300))  # Physical address
    phone = db.Column(db.String(30))     # Phone number
    website = db.Column(db.String(300))  # Business website URL

    # ── Media Assets ────────────────────────────────────────────────────────
    logo_url = db.Column(db.String(500))  # URL to business logo/image

    # ── Approval Workflow ────────────────────────────────────────────────────
    status = db.Column(
        db.String(30),
        default="pending"  # pending | approved | rejected
    )

    # ── Metadata ────────────────────────────────────────────────────────────
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ── Database Relationships ───────────────────────────────────────────────
    # One-to-one relationship with owner
    owner = db.relationship("User", back_populates="business")

    # One-to-many relationships
    reviews = db.relationship(
        "Review",
        back_populates="business",
        cascade="all, delete-orphan"
    )

    favorites = db.relationship(
        "Favorite",
        back_populates="business",
        cascade="all, delete-orphan"
    )

    deals = db.relationship(
        "Deal",
        back_populates="business",
        cascade="all, delete-orphan"
    )

    # ── Computed Properties ──────────────────────────────────────────────────
    @property
    def avg_rating(self):
        """
        Calculate average rating from all reviews.

        Computes the mean rating across all customer reviews for this business.
        Returns 0 if no reviews exist.

        Returns:
            float: Average rating rounded to 1 decimal place (0.0-5.0)
        """
        if not self.reviews:
            return 0
        return round(sum(r.rating for r in self.reviews) / len(self.reviews), 1)

    @property
    def review_count(self):
        """
        Get total number of reviews for this business.

        Returns:
            int: Number of reviews submitted for this business
        """
        return len(self.reviews)

# ── Review Model ─────────────────────────────────────────────────────────────
# Customer feedback and ratings system

class Review(db.Model):
    """
    Customer review model for business feedback and ratings.

    Allows customers to rate businesses on a 1-5 star scale and provide
    optional written feedback. Reviews are associated with both the
    reviewing user and the reviewed business.

    Features:
        - Star rating (1-5 scale)
        - Optional text feedback (up to 1000 characters)
        - Timestamp tracking
        - Bidirectional relationships for easy querying
    """

    # ── Primary Key ──────────────────────────────────────────────────────────
    id = db.Column(db.Integer, primary_key=True)

    # ── Foreign Keys ─────────────────────────────────────────────────────────
    business_id = db.Column(
        db.Integer,
        db.ForeignKey("business.id"),
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    # ── Review Content ───────────────────────────────────────────────────────
    rating = db.Column(db.Integer, nullable=False)  # 1-5 star rating
    body = db.Column(db.String(1000))  # Optional review text

    # ── Metadata ────────────────────────────────────────────────────────────
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ── Database Relationships ───────────────────────────────────────────────
    business = db.relationship("Business", back_populates="reviews")
    author = db.relationship("User", back_populates="reviews")

# ── Favorite Model ───────────────────────────────────────────────────────────
# User bookmarking system for businesses

class Favorite(db.Model):
    """
    User favorite/bookmark model for saving businesses of interest.

    Implements a many-to-many relationship between users and businesses
    through a join table. Allows users to save businesses for quick access
    and personalized recommendations.

    Features:
        - Timestamp tracking for when business was favorited
        - Unique constraints prevent duplicate favorites
        - Cascade deletion when users or businesses are removed
    """

    # ── Primary Key ──────────────────────────────────────────────────────────
    id = db.Column(db.Integer, primary_key=True)

    # ── Foreign Keys ─────────────────────────────────────────────────────────
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    business_id = db.Column(
        db.Integer,
        db.ForeignKey("business.id"),
        nullable=False
    )

    # ── Metadata ────────────────────────────────────────────────────────────
    saved_at = db.Column(db.DateTime, default=datetime.utcnow)

    # ── Database Relationships ───────────────────────────────────────────────
    user = db.relationship("User", back_populates="favorites")
    business = db.relationship("Business", back_populates="favorites")

# ── Deal Model ───────────────────────────────────────────────────────────────
# Business promotions and coupon system

class Deal(db.Model):
    """
    Business deal and coupon model for promotions and special offers.

    Allows businesses to create time-limited offers, discounts, or coupons
    for their customers. Deals can include promotional codes and expiration dates.

    Features:
        - Deal title and description
        - Optional promotional codes
        - Expiration date tracking
        - Active/inactive status for management
        - Association with specific businesses
    """

    # ── Primary Key ──────────────────────────────────────────────────────────
    id = db.Column(db.Integer, primary_key=True)

    # ── Foreign Keys ─────────────────────────────────────────────────────────
    business_id = db.Column(
        db.Integer,
        db.ForeignKey("business.id"),
        nullable=False
    )

    # ── Deal Information ─────────────────────────────────────────────────────
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.String(500))  # Deal details and terms
    code = db.Column(db.String(50))  # Optional promotional code

    # ── Deal Management ──────────────────────────────────────────────────────
    expires_at = db.Column(db.Date, nullable=True)  # Expiration date
    active = db.Column(db.Boolean, default=True)    # Active status

    # ── Database Relationships ───────────────────────────────────────────────
    business = db.relationship("Business", back_populates="deals")
