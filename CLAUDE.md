# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Running the App

```bash
source .venv/bin/activate
python main.py
```

`main.py` loads `.env` via `python-dotenv` before calling `create_app()`. Copy `.env.example` to `.env` to configure. The dev server runs on `http://localhost:5000` by default.

**Docker:**
```bash
docker compose up --build
```

There are no tests or a linter configured in this project.

## Architecture

### App factory
`website/__init__.py` exports a `db` (SQLAlchemy) instance and a `create_app()` factory. All blueprints, extensions, and middleware are registered inside `create_app()`. `main.py` is the sole entry point.

### Blueprints
| Blueprint | File | Prefix |
|-----------|------|--------|
| `views` | `website/routes/` | `/` |
| `auth` | `website/auth.py` | `/` |

All non-auth routes live under `website/routes/`, split by concern:

| File | Responsibility |
|------|---------------|
| `helpers.py` | Shared blueprint instance (`views`), utility functions (`save_upload`, `filter_businesses`, `paginate_items`, `load_ai_system_prompt`, etc.), and `CATEGORIES` constant |
| `public.py` | Public-facing routes: home (`/`), business detail (`/business/<id>`), and uploaded file serving (`/uploads/<filename>`) |
| `customer.py` | Logged-in customer actions: favorites, posting/deleting reviews, and the customer profile page |
| `owner.py` | Business owner actions: edit listing, resubmit for approval, and deal management |
| `admin.py` | Admin panel and moderation: approve/reject businesses, suspend users, delete reviews |
| `api.py` | API and data routes: AI chat (`/api/ai_chat`), recommendations, CSV export, and the analytics report |
| `__init__.py` | Imports the blueprint from `helpers` and registers all sub-modules so their routes are attached |

### Models (`website/models.py`)
- **User** — `account_type` is `'customer'` or `'business'`. Admin role is set automatically at signup when the email matches `ADMIN_EMAIL`. `is_active_acct` is the suspension flag; Flask-Login's `user_loader` returns `None` for inactive accounts.
- **Business** — one-to-one with User. `status` flows `pending → approved | rejected`; only `approved` listings are shown to the public. `avg_rating` and `review_count` are Python `@property` values computed from the `reviews` relationship — they are **not** database columns and cannot be used in SQL `ORDER BY` or `WHERE` clauses.
- **Favorite** — a simple join table between User and Business.
- **Deal** — promotions attached to a business; `active` is a soft-delete toggle.

### CSRF protection
CSRF is implemented manually (not Flask-WTF). A token is stored in the session and injected into every template via a context processor in `__init__.py`. Every mutating request (`POST`/`PUT`/`PATCH`/`DELETE`) must include the token as `csrf_token` in the form body, or as an `X-CSRFToken` / `X-CSRF-Token` header. AJAX requests use the header form.

### Filtering and pagination
Home page search (`/`) fetches all approved businesses from the DB, then applies rating filters and sorting **in Python** (because `avg_rating` is a property). The `paginate_items()` helper in `website/routes/helpers.py` slices the resulting list. This means adding SQL-level filters only works for fields that are actual columns (name, category, tags, status).

### File uploads
Uploaded images are saved with a random 10-hex-char prefix to `instance/uploads/` and served by the `/uploads/<filename>` route (`public.uploaded_file`). The `save_upload()` helper in `website/routes/helpers.py` validates extensions and returns the filename.

### Password reset
Self-service password recovery lives in `website/auth.py`: `/forgot-password`
(email entry) and `/reset-password/<token>` (new password). Reset tokens are
**stateless** — `itsdangerous.URLSafeTimedSerializer` signs the user's email
with `SECRET_KEY` (salt `"password-reset"`, 1-hour expiry); there is no DB
table for them. The forgot-password handler always returns the same generic
message whether or not the email exists, to prevent enumeration. Emails are
sent by `send_password_reset_email()` in `website/email.py`, which POSTs to the
Resend API (`RESEND_API_KEY`, `MAIL_FROM` env vars; from-address
`bizboost_noreply@wiz7.dev`). When `RESEND_API_KEY` is unset, the reset link is
printed to the server console instead of emailed, so the flow is testable
locally without Resend.

### AI assistant
`/api/ai_chat` proxies prompts to the Groq API (model: `llama-3.3-70b-versatile`). The system prompt is read from `AI_SYSTEM_PROMPT.md` in the project root at request time via `load_ai_system_prompt()`. Edit that file to change the assistant's behavior without touching Python code.

### Persistent data
The SQLite database and uploads both live under `instance/` (git-ignored). When deploying with Docker, mount `instance/` as a volume to persist data across redeploys.

### Do not commit or merge worktrees unless explicitly instructed to.
