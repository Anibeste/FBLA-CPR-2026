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
| `views` | `website/views.py` | `/` |
| `auth` | `website/auth.py` | `/` |

All non-auth routes live in `views.py`. The full route list is documented in the module docstring at the top of that file.

### Models (`website/models.py`)
- **User** — `account_type` is `'customer'` or `'business'`. Admin role is set automatically at signup when the email matches `ADMIN_EMAIL`. `is_active_acct` is the suspension flag; Flask-Login's `user_loader` returns `None` for inactive accounts.
- **Business** — one-to-one with User. `status` flows `pending → approved | rejected`; only `approved` listings are shown to the public. `avg_rating` and `review_count` are Python `@property` values computed from the `reviews` relationship — they are **not** database columns and cannot be used in SQL `ORDER BY` or `WHERE` clauses.
- **Favorite** — a simple join table between User and Business.
- **Deal** — promotions attached to a business; `active` is a soft-delete toggle.

### CSRF protection
CSRF is implemented manually (not Flask-WTF). A token is stored in the session and injected into every template via a context processor in `__init__.py`. Every mutating request (`POST`/`PUT`/`PATCH`/`DELETE`) must include the token as `csrf_token` in the form body, or as an `X-CSRFToken` / `X-CSRF-Token` header. AJAX requests use the header form.

### Filtering and pagination
Home page search (`/`) fetches all approved businesses from the DB, then applies rating filters and sorting **in Python** (because `avg_rating` is a property). The `paginate_items()` helper in `views.py` slices the resulting list. This means adding SQL-level filters only works for fields that are actual columns (name, category, tags, status).

### File uploads
Uploaded images are saved with a random 10-hex-char prefix to `instance/uploads/` and served by the `/uploads/<filename>` route (`views.uploaded_file`). The `save_upload()` helper validates extensions and returns the filename.

### AI assistant
`/api/ai_chat` proxies prompts to the Groq API (model: `llama-3.3-70b-versatile`). The system prompt is read from `AI_SYSTEM_PROMPT.md` in the project root at request time via `load_ai_system_prompt()`. Edit that file to change the assistant's behavior without touching Python code.

### Persistent data
The SQLite database and uploads both live under `instance/` (git-ignored). When deploying with Docker, mount `instance/` as a volume to persist data across redeploys.
