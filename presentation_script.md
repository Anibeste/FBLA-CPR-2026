# BizBoost — FBLA Coding & Programming Presentation Script
**Presenters:** Vedant Dhingra (V) · Sai Anirudh Teegapuram (S)  
**Total time:** 7 minutes | **Q&A:** 3 minutes  
**Format:** Alternating slides. V = odd slides, S = even slides.

> **BEFORE YOU BEGIN (Setup — 3 min)**  
> - Do NOT speak to judges during setup.  
> - Open the live app in the browser (offline-ready backup loaded).  
> - Open the slide deck on a second device or window.  
> - Place nothing on the judges' table; nothing will be left behind after the presentation.  
> - No external speakers — audio from the device only.  
> - If any QR codes or links appear on screen, do not ask judges to scan/click them.

---

## SLIDE 1 — Title `[V]` *(~25 sec)*

**[V advances to slide 1. Both stand, face judges. V speaks.]**

> "Good [morning/afternoon]. I'm Vedant Dhingra, and this is Sai Teegapuram. Together we built **BizBoost** — a full-stack web application for the 2025–2026 FBLA Coding & Programming topic: *Byte-Sized Business Boost*.
>
> BizBoost lets users discover, review, and support local businesses in their community. Our live demo is running — the slides narrate and label what we show you."

**[S advances slide.]**

---

## SLIDE 2 — Divider: Code Quality `[S]` *(~8 sec)*

**[S gestures to the slide.]**

> "We'll start with **Section One: Code Quality** — covering language selection, documentation and naming conventions, and modular architecture."

**[V advances slide.]**

---

## SLIDE 3 — Language Selection `[V]` *(~45 sec)*

**[V turns to the screen briefly, then back to judges.]**

> "Starting with language selection. Every technology in our stack was a deliberate, reasoned choice — not a default.
>
> The backend is **Python** — chosen for its readability and suitability for rapid web development. We selected **Flask** as our web framework specifically because its **WSGI micro-framework design** and **Blueprint architecture** enable modular routing without imposing unnecessary structure.
>
> For the data layer, we used **SQLAlchemy ORM** — it gives us type-safe queries, relationship modeling between User, Business, Favorite, Deal, and Review entities, and session management that prevents SQL injection by design.
>
> **Jinja2** handles server-side templating, bridging Python logic to the HTML frontend. And the entire frontend is **vanilla HTML, CSS, and JavaScript** — no external framework — keeping the program fully standalone and portable."

**[S advances slide.]**

---

## SLIDE 4 — Comments & Naming `[S]` *(~35 sec)*

**[S gestures toward the live app or code editor if open.]**

> "Every route, model, and helper function in BizBoost is documented with a **docstring** — you'll see these labeling intent throughout the live demo.
>
> Our naming conventions strictly follow **Python PEP 8**: snake_case for variables and functions, PascalCase for class names. There are no abbreviations, no ambiguous names.
>
> Critically — the comments are **logical, useful, and complete**. They explain the *why*, not the *what*: for example, explaining why `avg_rating` is a Python property rather than a database column, and why the CSRF token validation happens in middleware rather than per-route. These comments actively help a reader understand non-obvious decisions."

**[V advances slide.]**

---

## SLIDE 5 — Modular Architecture `[V]` *(~45 sec)*

**[V pulls up the file structure in the live app / code view briefly.]**

> "This is where BizBoost demonstrates **advanced programming knowledge**.
>
> We started with a single `views.py` — and refactored it into a **Blueprint package** split by concern: `public`, `customer`, `owner`, `admin`, `api`, and `helpers`. Each blueprint registers independently and handles exactly one responsibility.
>
> Shared utilities — filtering businesses, paginating results, saving uploads, loading the AI system prompt — are extracted into `helpers.py`, so no single route file exceeds its purpose.
>
> The result is: **no monolithic files, no tangled dependencies, and zero circular imports**. Each module is readable and testable in isolation. This is modular design that makes logical, readable sense — and exhibits advanced knowledge of software architecture."

**[S advances slide.]**

---

## SLIDE 6 — Divider: User Experience `[S]` *(~8 sec)*

> "Moving to **Section Two: User Experience** — the user journey and design rationale, accessibility features, intuitiveness, intelligent features, and input validation."

**[V advances slide.]**

---

## SLIDE 7 — UX Design `[V]` *(~50 sec)*

**[V opens the live app on the home page.]**

> "BizBoost was designed with a clear user journey: **discover → evaluate → engage**.
>
> **User Journey:** New users land on the home page and are immediately greeted by a dismissible onboarding guide card that walks them through searching, filtering, and saving businesses — without breaking the flow for returning users.
>
> **Design Rationale:** We chose a **navy and amber palette** deliberately — navy provides a high-contrast background that draws focus, and amber highlights interactive elements like buttons and ratings, creating a visual hierarchy that guides the eye without instruction.
>
> **Accessibility:** The application has full **keyboard navigation** — every interactive element is reachable via Tab. We've added **ARIA labels** on all buttons and form controls, **visible focus rings**, and a **skip-to-content link** for screen reader users. Accessibility was a first-class design requirement, not an afterthought."

**[S advances slide.]**

---

## SLIDE 8 — Intuitiveness `[S]` *(~30 sec)*

**[S demonstrates on the live app — no demo prep needed, just point to the home page.]**

> "The interface is designed to need no instructions by default.
>
> Search, filter, and sort controls are **immediately visible** on the home page — users know what to do without reading a manual. The layout uses standard affordances: input boxes search, dropdowns filter, star ratings are clickable.
>
> For users who do want guidance, the onboarding card provides **clear, embedded step-by-step instructions** that are contextually placed — not buried in a help modal. The program is intuitive *and* has clear instructions — satisfying both conditions of the rubric."

**[V advances slide.]**

---

## SLIDE 9 — Navigation & Intelligence `[V]` *(~45 sec)*

**[V navigates a few pages in the live app to show smooth nav, then opens the AI chat.]**

> "Navigation is clean — **no dead ends, no spelling errors, no broken paths**. Every page has a clear return route, and the nav bar is persistent.
>
> Now, the two intelligent features.
>
> **Intelligent Feature One:** the **AI-powered Q&A assistant** — powered by the Groq API running LLaMA 3.3. Users can ask natural-language questions about local businesses, get recommendations, or query the platform. This is the interactive Q&A that exceeds the navigation rubric criterion.
>
> **Intelligent Feature Two:** the **personalized recommendation engine** — it scores businesses by a user's review history and stated category preference, then surfaces personalized suggestions. It's not just a sort — it reasons about user behavior."

**[S advances slide.]**

---

## SLIDE 10 — Input Validation `[S]` *(~40 sec)*

**[S attempts to submit a bad review in the live app — type letters in a numeric field, or submit empty.]**

> "User input is validated on **two levels** — syntactic and semantic.
>
> **Syntactic validation** enforces format, type, and length: a rating must be an integer between 1 and 5, a review body is capped at 1,000 characters, email fields are validated by format. The form will not submit with invalid data, and the error message tells you *specifically* what's wrong.
>
> **Semantic validation** checks meaning beyond format: you cannot leave a second review for the same business, business owners cannot review their own listing, and every account registration is protected by **hCaptcha** — a bot-prevention verification that satisfies the topic's verification requirement.
>
> Zero crashes on bad input. Every edge case is handled."

**[V advances slide.]**

---

## SLIDE 11 — Divider: Functionality `[V]` *(~8 sec)*

> "**Section Three: Functionality** — full prompt coverage, data analysis output, and data structures and scope."

**[S advances slide.]**

---

## SLIDE 12 — Prompt Coverage `[S]` *(~40 sec)*

**[S walks through each checkmark on the slide, pointing to the live app for each feature.]**

> "BizBoost fully addresses every element of the Byte-Sized Business Boost prompt:
>
> ✓ **Sorting by category** — dropdown filter on the home page, six categories.  
> ✓ **Reviews and ratings** — customers post star-rated text reviews.  
> ✓ **Sorting by reviews and ratings** — home page sort controls, sort by average rating or review count.  
> ✓ **Favorites** — heart button on every listing saves to the user's profile.  
> ✓ **Special deals and coupons** — business owners post active deals that display on the listing page.  
> ✓ **Bot-prevention** — hCaptcha on registration.
>
> Critically — the correlation between our program and the topic **is explained throughout the interface**: every feature is labeled, contextualized, and described in the onboarding guide. The program doesn't just fulfill the prompt — it communicates that it fulfills the prompt."

**[V advances slide.]**

---

## SLIDE 13 — Output & Report `[V]` *(~40 sec)*

**[V opens the analytics report from the home page.]**

> "BizBoost generates a fully **customizable analytics report** accessible directly from the home page — and it respects whatever search and filter parameters are currently active, so the output is context-aware.
>
> The report includes: a **KPI strip** with totals, an **average rating distribution chart**, a **category breakdown**, and ranked tables for top businesses by rating, review count, favorites, and active deals.
>
> Every section is individually **toggleable** — users customize what they see — and preferences persist to localStorage so the layout is remembered across sessions.
>
> The report is **exportable in three formats: JSON, CSV, and Excel** — enabling downstream data analysis. The output is error-free, user-customizable, and analytically meaningful."

**[S advances slide.]**

---

## SLIDE 14 — Data Structures `[S]` *(~35 sec)*

> "On data storage and scope.
>
> Variable names are **clear and descriptive** throughout — PEP 8 compliant. Every variable performs exactly **one job**, with the correct data type enforced by SQLAlchemy's column type system.
>
> Data updates **dynamically** — SQLAlchemy sessions commit on every write, and computed properties like `avg_rating` and `review_count` recalculate from the live relationship graph on each access.
>
> We use **genuinely complex data structures where they're appropriate**: Python `set` objects for collecting user category preferences without duplicates, `sorted()` with custom key functions for ranking recommendation candidates, and Python lists for paginated results.
>
> Variable scope is intentional — local to functions by default, promoted to module-level only for genuinely shared constants like `CATEGORIES`."

**[V advances slide.]**

---

## SLIDE 15 — Thank You `[V]` *(~10 sec)*

> "That covers BizBoost — a full-stack local business discovery platform that addresses every element of the Byte-Sized Business Boost prompt. Thank you."

**[Both face the judges. S can add:]**  
*(S):* "We're happy to take your questions."

---

## Q&A — 3 Minutes

**Preparation — likely judge questions and answers:**

| Question | Who answers | Key points |
|---|---|---|
| Why Flask over Django? | V | Flask is a micro-framework — we only add what we need. Django's ORM and admin panel are opinionated; Flask + SQLAlchemy gave us equivalent power with explicit control. WSGI compliance means it can be deployed anywhere. |
| How does the recommendation engine work? | S | Users' review history and favorited businesses are analyzed for category patterns. A scoring function weights businesses by match to those categories, recency of user activity, and average rating. It's computed at request time — no ML, pure algorithmic scoring. |
| What happens if the AI API goes down? | V | The `/api/ai_chat` endpoint handles API errors gracefully with a try/except block — users see a friendly error message, the rest of the app remains fully functional since the AI is an add-on feature. |
| How is CSRF protection implemented? | S | We implemented it manually — a token is generated and stored in the Flask session at login, injected into every template via a context processor, and validated on every mutating request (POST/PUT/PATCH/DELETE) either from a form field or an `X-CSRFToken` header for AJAX. |
| How does hCaptcha work? | S | On registration, the form includes an hCaptcha widget. The server-side handler verifies the captcha token with hCaptcha's API before creating the account. If verification fails, registration is rejected with an error — bots can't pass the challenge. |
| How is data stored? | S | SQLite via SQLAlchemy ORM in the `instance/` directory. Models: User, Business, Favorite, Deal, Review. avg_rating and review_count are Python properties computed from the reviews relationship — not stored columns. |
| What does the admin panel do? | V | Admins can approve or reject business listings — only approved listings appear publicly. They can suspend user accounts, which triggers a Flask-Login user_loader returning None for that user. They can also delete reviews. Admin access is granted automatically at signup when the email matches the ADMIN_EMAIL environment variable. |

---

## Proposed Slide Text Revisions

The following changes will push each slide from "meets" to "exceeds" the rubric language:

### Slide 3 — Language Selection
**Add to bottom of slide:**
> *"Language choices were made using industry-standard selection criteria: scalability, ecosystem maturity, and fit for a WSGI-based web deployment target."*

*Rationale: The rubric's "exceeds" criterion requires "detailed explanation of selection process using industry terminology." Adding this sentence explicitly frames the choices as a deliberate selection *process*.*

---

### Slide 5 — Modular Architecture
**Change last bullet from:**
> "Exhibits advanced programming knowledge — no monolithic files, no tangled dependencies"

**To:**
> "Exhibits **advanced programming knowledge**: modular design, clean logic, and effective use of data types — all three criteria for exceeding expectations."

*Rationale: The rubric's "exceeds" descriptor verbatim is "Program exhibits an advanced knowledge of programming." Echoing this language signals direct awareness of the criterion.*

---

### Slide 7 — UX Design
**Add a fourth bullet:**
> "User flow: Home → Browse/Search → Business Detail → Review/Favorite/Deal — every transition is intentional and reversible."

*Rationale: The rubric requires "user journey" to be highlighted. The current slide mentions it but doesn't make the specific flow explicit.*

---

### Slide 12 — Prompt Coverage
**Change the last line from:**
> "Correlation explained throughout the interface — each feature labeled and contextualized for the user."

**To:**
> "**Full correlation explained in the interface instructions** — each feature is labeled, described, and tied directly to the Byte-Sized Business Boost prompt requirements."

*Rationale: The rubric's "exceeds" for Functionality reads "the correlation is explained in the instructions." This revision mirrors that exact language.*

---

### Slide 13 — Output & Report
**Add one bullet:**
> "Report is filter-aware — results update to match active search and category selections, enabling targeted data analysis."

*Rationale: "Customizable reports or output allow for meaningful data analysis" is the "exceeds" criterion. Filter-awareness is the strongest demonstration of meaningful customization.*

---

### Slide 15 — Thank You
**Add a line below the names:**
> "Documentation: README · Source code · Libraries & licenses · Open-source attribution"

*Rationale: The guidelines explicitly require competitors to provide "comprehensive documentation including a readme file, source code, templates/libraries used, and documentation of any copyrighted or open-source material used." Stating this on the closing slide shows the judges you know the requirement.*

---

## Timing Summary

| Slide | Presenter | Est. Time |
|---|---|---|
| 1 Title | V | 25s |
| 2 Divider: Code | S | 8s |
| 3 Language Selection | V | 45s |
| 4 Comments & Naming | S | 35s |
| 5 Modular Architecture | V | 45s |
| 6 Divider: UX | S | 8s |
| 7 UX Design | V | 50s |
| 8 Intuitiveness | S | 30s |
| 9 Navigation & Intelligence | V | 45s |
| 10 Input Validation | S | 40s |
| 11 Divider: Functionality | V | 8s |
| 12 Prompt Coverage | S | 40s |
| 13 Output & Report | V | 40s |
| 14 Data Structures | S | 35s |
| 15 Thank You | V | 10s |
| **Total** | | **~6:44** |

*~16 seconds of buffer before the 7-minute mark.*

