"""API & data routes — AI chat, recommendations, data export, analysis report."""

import os
import io
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime

from groq import Groq
from flask import (
    Response,
    render_template,
    request,
    send_file,
    make_response,
    jsonify,
)
from flask_login import login_required, current_user
import pandas as pd

from ..models import Business
from .helpers import views, filter_businesses, load_ai_system_prompt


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
    reviewed_ids = {r.business_id for r in current_user.reviews}
    favorited_cats = {f.business.category for f in current_user.favorites if f.business}
    reviewed_cats = {r.business.category for r in current_user.reviews if r.business}
    preferred_cats = favorited_cats | reviewed_cats  # union of both signals

    # Score every approved business not yet reviewed by this user
    candidates = Business.query.filter_by(status="approved").all()
    scored = []
    for biz in candidates:
        if biz.id in reviewed_ids:
            continue  # skip already-reviewed businesses
        score = 0
        if biz.category in preferred_cats:
            score += 2  # strong preference signal
        score += min(biz.review_count, 5)  # popularity (capped to avoid bias)
        scored.append((score, biz))

    # Sort descending by score, take top 6
    scored.sort(key=lambda x: x[0], reverse=True)
    top = [biz for _, biz in scored[:6]]

    # If user has no history yet, fall back to highest-rated overall
    if not top:
        all_biz = Business.query.filter_by(status="approved").all()
        all_biz.sort(key=lambda b: b.avg_rating, reverse=True)
        top = all_biz[:6]

    return jsonify(
        {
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
        }
    )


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

    # Shared filtering/sorting (same rules as home)
    businesses = filter_businesses(q, category, rating_min, rating_max, sort)

    # Build simple serializable rows
    rows = []
    for b in businesses:
        rows.append(
            {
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
            }
        )

    ts = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename_base = f"bizboost_export_{ts}"

    if fmt == "csv":
        # Generate CSV in memory
        si = io.StringIO()
        writer = csv.DictWriter(
            si, fieldnames=list(rows[0].keys()) if rows else ["id", "name"]
        )
        writer.writeheader()
        for r in rows:
            writer.writerow(r)
        output = make_response(si.getvalue())
        output.headers["Content-Disposition"] = (
            f"attachment; filename={filename_base}.csv"
        )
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
            mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

    else:  # json
        js = json.dumps(rows, default=str)
        output = make_response(js)
        output.headers["Content-Disposition"] = (
            f"attachment; filename={filename_base}.json"
        )
        output.headers["Content-Type"] = "application/json"
        return output


@views.route("/report")
def report():
    """Full analysis report page for the current filtered set of businesses.

    Computes summary stats, category breakdowns, rating distributions,
    top-ranked businesses, and review activity — all respecting the same
    search/filter params as the home page. Section visibility is controlled
    by show_* boolean params (set via the in-page "Customize Report" form)
    so users can choose which parts of the report are displayed.
    """
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "")
    sort = request.args.get("sort", "newest")
    rating_min = request.args.get("rating_min", "")
    rating_max = request.args.get("rating_max", "")
    saved = request.args.get("saved", "")

    # ── Section visibility toggles ──
    # If this request didn't come from the customize form (no "customized"
    # marker), default every section to visible — covers first-time visits
    # and old bookmarked /report links that predate this feature.
    customized = request.args.get("customized") == "1"

    def show_flag(name):
        if not customized:
            return True
        return request.args.get(name) == "1"

    show_kpi = show_flag("show_kpi")
    show_charts = show_flag("show_charts")
    show_cat_table = show_flag("show_cat_table")
    show_rankings = show_flag("show_rankings")
    show_cat_chart = show_flag("show_cat_chart")

    # ── Same filtering logic as home / export ──
    businesses = filter_businesses(q, category, rating_min, rating_max, sort)

    if saved and current_user.is_authenticated:
        fav_ids = {f.business_id for f in current_user.favorites}
        businesses = [b for b in businesses if b.id in fav_ids]

    # ── Summary stats ──
    total_businesses = len(businesses)
    all_reviews = [r for b in businesses for r in b.reviews]
    total_reviews = len(all_reviews)
    all_ratings = [r.rating for r in all_reviews]
    avg_rating_global = (
        round(sum(all_ratings) / len(all_ratings), 2) if all_ratings else 0
    )
    total_deals = sum(len(b.deals) for b in businesses)
    total_favorites = sum(len(b.favorites) for b in businesses)

    # ── Category breakdown ──
    cat_counts = Counter(b.category for b in businesses)
    cat_ratings = defaultdict(list)
    for b in businesses:
        if b.reviews:
            cat_ratings[b.category].append(b.avg_rating)
    cat_avg_ratings = {
        cat: round(sum(vals) / len(vals), 2) for cat, vals in cat_ratings.items()
    }

    # ── Rating distribution (1-5) ──
    rating_dist = Counter(r.rating for r in all_reviews)
    rating_dist_list = [rating_dist.get(i, 0) for i in range(1, 6)]

    # ── Top 5 by rating (min 1 review) ──
    top_rated = sorted(
        [b for b in businesses if b.review_count > 0],
        key=lambda b: (b.avg_rating, b.review_count),
        reverse=True,
    )[:5]

    # ── Most reviewed ──
    most_reviewed = sorted(businesses, key=lambda b: b.review_count, reverse=True)[:5]

    # ── Most favorited ──
    most_favorited = sorted(businesses, key=lambda b: len(b.favorites), reverse=True)[
        :5
    ]

    # ── Most active deals ──
    most_deals = sorted(businesses, key=lambda b: len(b.deals), reverse=True)[:5]

    # ── Review activity by rating bucket ──
    five_star = sum(1 for r in all_ratings if r == 5)
    four_star = sum(1 for r in all_ratings if r == 4)
    three_star = sum(1 for r in all_ratings if r == 3)
    two_star = sum(1 for r in all_ratings if r == 2)
    one_star = sum(1 for r in all_ratings if r == 1)

    # ── Category labels + counts for charts (sorted by count) ──
    cat_sorted = sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)
    cat_labels = [c[0] for c in cat_sorted]
    cat_values = [c[1] for c in cat_sorted]
    cat_avg_list = [cat_avg_ratings.get(c, 0) for c in cat_labels]

    return render_template(
        "report.html",
        user=current_user,
        now=datetime.utcnow(),
        q=q,
        category=category,
        sort=sort,
        rating_min=rating_min,
        rating_max=rating_max,
        saved=saved,
        show_kpi=show_kpi,
        show_charts=show_charts,
        show_cat_table=show_cat_table,
        show_rankings=show_rankings,
        show_cat_chart=show_cat_chart,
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
        five_star=five_star,
        four_star=four_star,
        three_star=three_star,
        two_star=two_star,
        one_star=one_star,
    )
