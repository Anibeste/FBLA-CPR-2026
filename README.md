# ⚡ BizBoost — Byte-Sized Business Boost

Discover, review, and support local businesses in your community.

## Features
- **Two account types** — Customer or Business Owner
- **hCaptcha bot verification** on signup (free, GDPR-friendly)
- **Business search** with text search, category filter, and sort (rating, A-Z, newest)
- **Star ratings & reviews** — customers can post/edit/delete their reviews
- **Favorite / bookmark** businesses (AJAX toggle, no page reload)
- **Special deals & coupons** — business owners add/remove deals on their profile
- **Profile pages** — adapts based on account type
  - *Customer*: saved businesses, review history
  - *Business*: listing status, stats, deal manager, reviews received
- **Admin panel** — verify businesses, manage users (suspend/restore), moderate reviews

---

## Quick Start

```bash
cd bizboost
pip install -r requirements.txt
python run.py
```

Open [http://localhost:5000](http://localhost:5000)

---

## Environment Variables

| Variable           | Default                              | Purpose                        |
|--------------------|--------------------------------------|--------------------------------|
| `SECRET_KEY`       | `dev-secret-biz`                     | Flask session secret           |
| `DATABASE_URL`     | `sqlite:///instance/bizboost.db`     | SQLAlchemy DB URI              |
| `UPLOAD_FOLDER`    | `website/static/uploads`             | Image upload directory         |
| `ADMIN_EMAIL`      | `admin@bizboost.com`                 | Email that gets admin role     |
| `HCAPTCHA_SECRET`  | (test key — always passes)           | hCaptcha server-side secret    |
| `HCAPTCHA_SITE_KEY`| (test site key)                      | hCaptcha client-side site key  |

### Setting up real hCaptcha
1. Register at [hcaptcha.com](https://hcaptcha.com) — it's free
2. Create a site, copy your **Site Key** and **Secret Key**
3. Set `HCAPTCHA_SITE_KEY` and `HCAPTCHA_SECRET` in your environment

> **Development**: The default test keys always pass, so you can develop without a real hCaptcha account.

---

## Admin Account
Register with the email set in `ADMIN_EMAIL` (default: `admin@bizboost.com`).  
That account will automatically receive admin privileges.

---

## Project Structure

```
bizboost/
├── run.py                          # Entry point
├── requirements.txt
└── website/
    ├── __init__.py                 # App factory
    ├── models.py                   # DB models: User, Business, Review, Favorite, Deal
    ├── auth.py                     # Login, signup, logout
    ├── views.py                    # All main routes
    ├── static/
    │   ├── css/style.css
    │   ├── js/main.js
    │   └── uploads/                # User-uploaded images
    └── templates/
        ├── base.html
        ├── home.html               # Search & browse
        ├── business_detail.html    # Business page + reviews + deals
        ├── profile.html            # My profile (adapts to account type)
        ├── edit_business.html
        ├── admin.html
        ├── login.html
        └── signup.html
```
