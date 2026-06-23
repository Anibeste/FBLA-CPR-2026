"""
Database models for Byte-Sized Business Boost.

Tables:
    User       - customers and business owners
    Business   - business listings
    Review     - user reviews/ratings
    Favorite   - saved businesses per user
    Deal       - special deals/coupons per business
"""

from . import db
from flask_login import UserMixin
from datetime import datetime, date


class User(db.Model, UserMixin):
    """
    User account — can be 'customer' or 'business'.
    Business accounts require admin verification before their listing goes live.
    
    Fields:
        - account_type: 'customer' (individual user) or 'business' (business owner)
        - is_admin: Whether user has administrative privileges
        - is_verified: Admin approval flag (auto-True for admin users)
        - is_active_acct: Account suspension flag (False blocks login)
        - joined_at: Account creation timestamp
        - profile_pic: Optional user profile picture URL
        
    Relationships:
        - business: One-to-one relationship (business owner has one Business record)
        - reviews: User's submitted reviews (cascade delete)
        - favorites: User's bookmarked businesses (cascade delete)
    """
    id            = db.Column(db.Integer, primary_key=True)
    email         = db.Column(db.String(150), unique=True, nullable=False)
    password      = db.Column(db.String(256), nullable=False)
    first_name    = db.Column(db.String(100), nullable=False)
    last_name     = db.Column(db.String(100), nullable=False)
    account_type  = db.Column(db.String(20), nullable=False)   # 'customer' | 'business'
    is_admin      = db.Column(db.Boolean, default=False)
    is_verified   = db.Column(db.Boolean, default=False)       # admin-verified flag
    is_active_acct = db.Column(db.Boolean, default=True)
    joined_at     = db.Column(db.DateTime, default=datetime.utcnow)
    profile_pic   = db.Column(db.String(500), nullable=True)

    # Relationships
    business      = db.relationship("Business", back_populates="owner", uselist=False, cascade="all, delete-orphan")
    reviews       = db.relationship("Review", back_populates="author", cascade="all, delete-orphan")
    favorites     = db.relationship("Favorite", back_populates="user", cascade="all, delete-orphan")

    @property
    def is_active(self):
        # Flask-Login compatibility: checks if account is active (not suspended)
        return self.is_active_acct


class Business(db.Model):
    """
    Business listing — one per business-type user.
    
    Status workflow:
        'pending' -> Admin review -> 'approved' (visible to customers) or 'rejected'
        
    Fields:
        - user_id: Foreign key to owner (unique: one business per owner)
        - category: Business type (food, retail, services, etc.)
        - status: Approval status; only 'approved' listings are visible to customers
        - tags: Comma-separated searchable keywords
        - created_at: Listing creation timestamp
        
    Relationships:
        - owner: Back-reference to User (business owner)
        - reviews: Customer reviews and ratings (cascade delete)
        - favorites: User bookmarks (cascade delete)
        - deals: Special offers/coupons (cascade delete)
        
    Properties:
        - avg_rating: Calculated average of all review ratings
        - review_count: Total number of reviews
    """
    id            = db.Column(db.Integer, primary_key=True)
    user_id       = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, unique=True)

    name          = db.Column(db.String(200), nullable=False)
    category      = db.Column(db.String(100), nullable=False)   # food, retail, services, etc.
    description   = db.Column(db.String(1000))
    address       = db.Column(db.String(300))
    phone         = db.Column(db.String(30))
    website       = db.Column(db.String(300))
    logo_url      = db.Column(db.String(500))
    status        = db.Column(db.String(30), default="pending")  # pending | approved | rejected
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    tags          = db.Column(db.String(500))  # comma-separated tags

    # Relationships
    owner         = db.relationship("User", back_populates="business")
    reviews       = db.relationship("Review", back_populates="business", cascade="all, delete-orphan")
    favorites     = db.relationship("Favorite", back_populates="business", cascade="all, delete-orphan")
    deals         = db.relationship("Deal", back_populates="business", cascade="all, delete-orphan")

    @property
    def avg_rating(self):
        # Calculate mean rating across all reviews; returns 0 if no reviews exist
        if not self.reviews:
            return 0
        return round(sum(r.rating for r in self.reviews) / len(self.reviews), 1)

    @property
    def review_count(self):
        # Return total number of reviews for this business
        return len(self.reviews)


class Review(db.Model):
    """Customer review: star rating (1-5) + text feedback on a business.
    
    Fields:
        - rating: Integer score from 1 to 5 stars
        - body: Optional written review text
        - created_at: Review submission timestamp
        
    Relationships:
        - business: Reviewed business (many reviews per business)
        - author: User who submitted the review
    """
    id          = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False)
    user_id     = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    rating      = db.Column(db.Integer, nullable=False)   # 1-5
    body        = db.Column(db.String(1000))
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    business    = db.relationship("Business", back_populates="reviews")
    author      = db.relationship("User", back_populates="reviews")


class Favorite(db.Model):
    """Join table — user bookmarks/saves a business for later.
    
    Tracks which customers have favorited which businesses.
    Enables customers to quickly retrieve their saved businesses.
    
    Fields:
        - saved_at: Timestamp when business was added to favorites
        
    Relationships:
        - user: User who saved the business
        - business: Business that was saved
    """
    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False)
    saved_at    = db.Column(db.DateTime, default=datetime.utcnow)

    user        = db.relationship("User", back_populates="favorites")
    business    = db.relationship("Business", back_populates="favorites")


class Deal(db.Model):
    """Special deals, coupons, or promotions offered by a business.
    
    Businesses can create deals to attract customers.
    Deals can be time-limited and toggled on/off without deletion.
    
    Fields:
        - code: Optional promotional code (email/SMS distribution)
        - starts_at: Deal start date (null = no scheduled start; cannot be upcoming)
        - expires_at: Deal expiration date (null = no expiration)
        - active: Toggle to enable/disable deal visibility (soft delete)

    Relationships:
        - business: Business offering the deal (one business, many deals)

    Properties:
        - status: Temporal state ('expired', 'upcoming', or 'active')
    """
    id          = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False)
    title       = db.Column(db.String(200), nullable=False)
    description = db.Column(db.String(500))
    code        = db.Column(db.String(50))
    starts_at   = db.Column(db.Date, nullable=True)
    expires_at  = db.Column(db.Date, nullable=True)
    active      = db.Column(db.Boolean, default=True)

    business    = db.relationship("Business", back_populates="deals")

    @property
    def status(self):
        """Temporal status used for display tinting and filtering.

        A deal is 'expired' once its expiry date has passed, 'upcoming' if it
        has a start date that is still in the future, otherwise 'active'.
        A deal with no start date can never be 'upcoming'.
        """
        today = date.today()
        if self.expires_at is not None and self.expires_at < today:
            return "expired"
        if self.starts_at is not None and self.starts_at > today:
            return "upcoming"
        return "active"
