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
from datetime import datetime


class User(db.Model, UserMixin):
    """
    User account — can be 'customer' or 'business'.
    Business accounts require admin verification before their listing goes live.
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
        return self.is_active_acct


class Business(db.Model):
    """
    Business listing — one per business-type user.
    status: 'pending' -> admin review -> 'approved' | 'rejected'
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
        if not self.reviews:
            return 0
        return round(sum(r.rating for r in self.reviews) / len(self.reviews), 1)

    @property
    def review_count(self):
        return len(self.reviews)


class Review(db.Model):
    """Star rating + text review left by a customer on a business."""
    id          = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False)
    user_id     = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    rating      = db.Column(db.Integer, nullable=False)   # 1-5
    body        = db.Column(db.String(1000))
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    business    = db.relationship("Business", back_populates="reviews")
    author      = db.relationship("User", back_populates="reviews")


class Favorite(db.Model):
    """Join table — user bookmarks a business."""
    id          = db.Column(db.Integer, primary_key=True)
    user_id     = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False)
    saved_at    = db.Column(db.DateTime, default=datetime.utcnow)

    user        = db.relationship("User", back_populates="favorites")
    business    = db.relationship("Business", back_populates="favorites")


class Deal(db.Model):
    """Special deals/coupons attached to a business."""
    id          = db.Column(db.Integer, primary_key=True)
    business_id = db.Column(db.Integer, db.ForeignKey("business.id"), nullable=False)
    title       = db.Column(db.String(200), nullable=False)
    description = db.Column(db.String(500))
    code        = db.Column(db.String(50))
    expires_at  = db.Column(db.Date, nullable=True)
    active      = db.Column(db.Boolean, default=True)

    business    = db.relationship("Business", back_populates="deals")
