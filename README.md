# ⚡ BizBoost — Byte-Sized Business Boost

Website: [https://cpr.wiz7.dev](https://cpr.wiz7.dev), [https://bizboost.wiz7.dev](https://bizboost.wiz7.dev)

Discover, review, and support local businesses in your community.

## Features

- **Two account types** — Customer or Business Owner
- **hCaptcha bot verification** on signup (free, GDPR-friendly), with an offline fallback
- **Business search** with text search, category filter, rating filter, and sort (Recently Added, Highest/Lowest Rated, Name A–Z/Z–A)
- **Star ratings & reviews** — customers can post/edit/delete their reviews
- **Favorite / bookmark** businesses (AJAX toggle, no page reload)
- **Special deals & coupons** — business owners add/remove deals, with optional start and expiry dates
- **AI assistant** — in-page chat widget powered by Groq
- **Personalized recommendations** for logged-in customers
- **Analytics report** — summary stats, category breakdowns, and rating distributions for any filtered set, with data export (CSV / Excel / JSON)
- **Self-service password reset** — emailed reset links (via Resend)
- **Profile pages** — adapts based on account type
  - _Customer_: saved businesses, review history
  - _Business_: listing status, stats, deal manager, reviews received
- **Admin panel** — verify businesses, manage users (suspend/restore), moderate reviews, and bulk-import businesses from JSON (binding listings and reviews to real owner/reviewer emails)

---

## Quick Start

```bash
cd FBLA-CPR-2026
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Open [http://localhost:5000](http://localhost:5000)

### Docker

```bash
docker compose up --build
```

A sample docker-compose.yml is included to help you add the service to an existing stack

The app stores its database and uploaded images under `instance/`, so mount
that directory on your server if you want data to persist across redeploys.

---

## Environment Variables

| Variable                 | Default                          | Purpose                       |
| ------------------------ | -------------------------------- | ----------------------------- |
| `SECRET_KEY`             | `dev-secret-biz`                 | Flask session secret          |
| `DATABASE_URL`           | `sqlite:///instance/bizboost.db` | SQLAlchemy DB URI             |
| `UPLOAD_FOLDER`          | `instance/uploads`               | Image upload directory        |
| `MAX_CONTENT_LENGTH`     | `5242880`                        | Max upload size in bytes      |
| `ADMIN_EMAIL`            | `admin@bizboost.com`             | Email that gets admin role    |
| `HCAPTCHA_SECRET`        | (test key — always passes)       | hCaptcha server-side secret   |
| `HCAPTCHA_SITE_KEY`      | (test site key)                  | hCaptcha client-side site key |
| `SESSION_COOKIE_SECURE`  | `false`                          | Secure cookies behind HTTPS   |
| `REMEMBER_COOKIE_SECURE` | `false`                          | Secure remember-me cookie     |
| `PORT`                   | `5000`                           | Listen port for the app       |
| `WEB_CONCURRENCY`        | `2`                              | Gunicorn worker count         |
| `GROQ_API_KEY`           | (unset)                          | Groq API key for the AI assistant (disabled if unset) |
| `GROQ_MODEL`             | `llama-3.3-70b-versatile`        | Groq model used by the AI assistant |
| `RESEND_API_KEY`         | (unset)                          | Resend API key for reset emails (links printed to console if unset) |
| `MAIL_FROM`              | `BizBoost <bizboost_noreply@wiz7.dev>` | From header for outgoing email |

### Setting up real hCaptcha

1. Register at [hcaptcha.com](https://hcaptcha.com) — it's free
2. Create a site, copy your **Site Key** and **Secret Key**
3. Set `HCAPTCHA_SITE_KEY` and `HCAPTCHA_SECRET` in your environment

> **Development**: The default test keys always pass, so you can develop without a real hCaptcha account.

### AI assistant & email (optional)

Both are off by default and degrade gracefully:

- Set `GROQ_API_KEY` to enable the AI chat assistant. Its behavior is driven by
  `AI_SYSTEM_PROMPT.md` in the project root — edit that file to change how it responds.
- Set `RESEND_API_KEY` (and optionally `MAIL_FROM`) to email password-reset links.
  When unset, reset links are printed to the server console so the flow still works locally.

---

## Admin Account

Register with the email set in `ADMIN_EMAIL` (default: `admin@bizboost.com`).  
That account will automatically receive admin privileges.

---

## Project Structure

```
bizboost/
├── main.py                         # Entry point
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
├── .env.example                    # Sample environment configuration
├── AI_SYSTEM_PROMPT.md             # System prompt for the AI assistant
└── website/
    ├── __init__.py                 # App factory, CSRF, security headers
    ├── models.py                   # DB models: User, Business, Review, Favorite, Deal
    ├── auth.py                     # Login, signup, logout, password reset
    ├── email.py                    # Transactional email via Resend
    ├── routes/                     # Route blueprint, split by concern
    │   ├── __init__.py
    │   ├── helpers.py              # Shared blueprint + utilities (filtering, uploads, …)
    │   ├── public.py               # Home, business detail, uploaded files
    │   ├── customer.py             # Favorites, reviews, customer profile
    │   ├── owner.py                # Edit listing, resubmit, deal management
    │   ├── admin.py                # Moderation + bulk import
    │   └── api.py                  # AI chat, recommendations, export, report
    ├── static/
    │   ├── css/style.css
    │   ├── js/main.js
    │   ├── js/home.js
    │   ├── js/widget.js
    │   ├── js/vendor/              # Bundled Chart.js & Lucide icons
    │   ├── carousel-images/
    │   └── favicon.ico
    └── templates/
        ├── base.html
        ├── home.html               # Search & browse
        ├── business_detail.html    # Business page + reviews + deals
        ├── profile.html            # My profile (adapts to account type)
        ├── edit_business.html
        ├── admin.html
        ├── report.html             # Analytics report
        ├── login.html
        ├── signup.html
        ├── forgot_password.html
        ├── reset_password.html
        └── 404.html
```
