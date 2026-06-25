"""Route package for Byte-Sized Business Boost.

The routes that used to live in the single ``views.py`` module are now split
into focused sub-modules (``public``, ``customer``, ``owner``, ``admin``,
``api``). They all attach their handlers to the one shared ``views`` blueprint
defined in :mod:`website.routes.helpers`, which keeps every ``url_for("views.*")``
reference in the templates valid without any template changes.

Routes:
    /                       Home — full-text search & browse approved businesses
    /business/<id>          Business detail page (reviews, deals, favorite toggle)
    /profile                My profile (adapts to customer or business owner)
    /profile/edit           Edit business listing (business owners only)
    /profile/resubmit       Resubmit a rejected business listing for admin review
    /admin                  Admin panel — verify businesses, moderate reviews
    /favorite/<id>          Toggle favorite bookmark (AJAX-friendly)
    /review/<id>            POST a new or updated star review
    /review/delete/<id>     DELETE a review (owner or admin)
    /deal/add               Add a promotional deal (business owners only)
    /deal/delete/<id>       Remove a deal
    /api/ai_chat            POST — proxy prompt to Groq LLM, stream plain-text reply
    /api/recommendations    GET  — personalised business suggestions (intelligent feature)
    /export                 Export the filtered business set (CSV / XLSX / JSON)
    /report                 Analysis report over the filtered business set
    /admin/approve_biz/<id> Approve a pending business listing
    /admin/reject_biz/<id>  Reject a pending business listing
    /admin/toggle_user/<id> Suspend or restore a user account
    /admin/delete_review/<id> Remove a review as admin
    /admin/delete_user/<id> Permanently delete a user and their data
    /admin/import_businesses Bulk-import businesses from a JSON upload
    /uploads/<filename>     Serve an uploaded image
"""

from .helpers import views

# Importing each module registers its routes on the shared `views` blueprint.
from . import public, customer, owner, admin, api  # noqa: E402,F401

__all__ = ["views"]
