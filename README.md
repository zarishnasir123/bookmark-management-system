<div align="center">

# BookMark Management System

**A Django app and JSON API for saving, organizing and sharing links**

Save links with notes, categories and tags, keep them private or share them on a public Explore page, and use the same features from the browser or through a JWT-authenticated JSON API.

[Live demo](https://zarish-nasir12.alwaysdata.net/) · [Public Explore page](https://zarish-nasir12.alwaysdata.net/explore/) · [API health](https://zarish-nasir12.alwaysdata.net/api/health/) · [API reference](backend/API.md)

![Python](https://img.shields.io/badge/Python-1e293b?style=flat-square&logo=python&logoColor=FFD43B)
![Django](https://img.shields.io/badge/Django_6.1-1e293b?style=flat-square&logo=django&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-1e293b?style=flat-square&logo=sqlite&logoColor=7DB9E8)
![JWT](https://img.shields.io/badge/JWT-1e293b?style=flat-square&logo=jsonwebtokens&logoColor=white)
![Redis](https://img.shields.io/badge/Redis_%28optional%29-1e293b?style=flat-square&logo=redis&logoColor=FF6B6B)
![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-1e293b?style=flat-square&logo=tailwindcss&logoColor=38BDF8)

</div>

---

## Overview

Useful links end up scattered across browser bookmarks, chats and notes, and are hard to find again. BookMark gives each user a private, searchable collection, plus the option to share individual links publicly.

It is my first independent backend portfolio project. The focus is on doing the basics properly: owner-scoped data, a clean service layer, a predictable JSON API, secure token handling and thorough tests.

## Screenshots

The screenshots show the app with sample data from an isolated local database.

![Dashboard with collection totals, recent bookmarks and top categories](screenshots/dashboard.png)

![Dark-mode bookmark list with search, filters, and public and private bookmark cards](screenshots/bookmarks-dark.png)

![Public Explore page showing searchable shared bookmark cards](screenshots/explore.png)

## Key features

- Create, edit, delete and favorite bookmarks, each with a category, tags and notes.
- Search by title, URL or notes, filter by category, tag and visibility, then sort and paginate.
- Manage categories and tags separately. Deleting one keeps the bookmarks that used it.
- A dashboard with collection totals, recent bookmarks and top categories.
- Share single bookmarks on a public Explore page and make them private again at any time.
- Registration, sign-in, profile editing and password change, in the browser and through the API.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python, Django 6.1, plain Django JSON views, PyJWT |
| Database | SQLite through the Django ORM, with constraints and indexes |
| Rate limiting | In-memory by default, Redis-backed when configured |
| Frontend | Django templates, Tailwind CSS, vanilla JavaScript |
| Deployment | alwaysdata, Gunicorn, WhiteNoise |

## Architecture

BookMark is a Django monolith with two entry points, the browser UI and the JSON API. Both call the same service and queryset layer, so validation and ownership rules live in one place.

```mermaid
flowchart LR
    B["Browser<br/>session cookie + CSRF"] --> WV["Web views<br/>HTML forms"]
    C["API client<br/>Bearer access token"] --> AV["API views<br/>JSON"]
    WV --> S["Services and querysets<br/>ownership, search, atomic writes"]
    AV --> S
    S --> DB[("SQLite")]
    AV -.-> RL["Rate limiter<br/>memory or Redis"]
```

| App | Responsibility |
|---|---|
| `config` | Settings, middleware and routing |
| `core` | Landing page and shared API helpers for errors, pagination and rate limiting |
| `accounts` | Custom user model, registration, profile, browser sessions and API tokens |
| `bookmarks` | Bookmark, category and tag models, ownership filters, search, dashboard queries and atomic writes |

More detail is in [ARCHITECTURE.md](backend/ARCHITECTURE.md).

## Data model

```mermaid
erDiagram
    USER ||--o{ BOOKMARK : owns
    USER ||--o{ CATEGORY : owns
    USER ||--o{ TAG : owns
    CATEGORY o|--o{ BOOKMARK : groups
    BOOKMARK }o--o{ TAG : "tagged with"
    USER ||--o{ BLACKLISTED_TOKEN : has

    BOOKMARK {
        string title
        string url "http or https only"
        text notes
        bool is_public
        bool is_favorite
        datetime shared_at
    }
    CATEGORY {
        string name "unique per owner, case-insensitive"
    }
    TAG {
        string name "unique per owner, case-insensitive"
    }
```

Rules enforced by the database, not only by forms:

- A bookmark needs a non-empty title and an `http://` or `https://` URL (`CheckConstraint`).
- Category and tag names are unique per owner, ignoring case (`UniqueConstraint` on `Lower('name')`).
- Usernames, and email addresses when given, are unique ignoring case.
- Indexes support each user's newest-first list and the public feed.

## Authentication and data isolation

```mermaid
sequenceDiagram
    participant C as API client
    participant A as Django API
    participant D as Database
    C->>A: POST /api/auth/login/
    A-->>C: access token (5 min) + refresh token (1 day)
    C->>A: GET /api/bookmarks/ with Bearer token
    A->>D: token blacklisted? token version current?
    A->>D: bookmarks WHERE owner = this user
    A-->>C: 200 with only this user's data
    C->>A: POST /api/auth/refresh/
    A->>D: blacklist the used refresh token
    A-->>C: new token pair
    Note over A,D: A refresh token works once. A second use is rejected.
```

- Every token carries a unique ID (`jti`). Refresh tokens rotate, and the used one is blacklisted atomically, so two parallel refresh requests can't both succeed.
- Logout blacklists the pair. Changing the password bumps a per-user token version, which invalidates every existing token.
- Only HS256 is accepted, so unsigned or wrongly signed tokens are rejected.
- Every private query is filtered by owner. Another user's bookmark returns `404`, the same as one that doesn't exist.
- The browser side uses Django sessions with CSRF-protected forms.

## Consistency and performance

- Bookmark writes, including tag changes, run inside `transaction.atomic()`.
- Two requests creating the same category or tag name at the same moment are handled, and a test covers it.
- List endpoints load related data with `select_related` and `prefetch_related`. Tests assert a fixed number of queries whatever the list size, for example 5 queries for `GET /api/bookmarks/`.
- Login, registration, password change and public pages are rate-limited.

## API overview

Full details are in the [API reference](backend/API.md), with ready-to-run requests in [api.http](backend/api.http).

| Area | Endpoints |
|---|---|
| Health | `GET /api/health/` |
| Auth | `POST /api/auth/register/`, `login/`, `refresh/`, `logout/` · `GET /api/auth/me/` · password change |
| Bookmarks | `GET, POST /api/bookmarks/` · `GET, PUT, PATCH, DELETE /api/bookmarks/{id}/` |
| Categories and tags | `/api/categories/`, `/api/tags/` |
| Dashboard | `GET /api/dashboard/` |
| Public | `GET /api/public/bookmarks/`, `GET /api/public/bookmarks/{id}/` |

Lists are paginated, 10 items by default and at most 50 per page.

Try it from a terminal:

```bash
curl https://zarish-nasir12.alwaysdata.net/api/health/
curl https://zarish-nasir12.alwaysdata.net/api/public/bookmarks/
```

## Project structure

```text
bookmark-management-system/
├── backend/
│   ├── accounts/     # custom user, auth forms, JWT tokens
│   ├── bookmarks/    # models, services, querysets, views
│   ├── core/         # API helpers, pagination, rate limits
│   ├── config/       # settings and URLs
│   ├── API.md  ARCHITECTURE.md  TESTS.md  DEPLOY.md
│   └── api.http
├── frontend/         # templates, Tailwind source, static files
└── screenshots/
```

## Run locally

Use Python 3.12 or newer, plus Node.js and npm for the stylesheet. The project has been tested with Python 3.13 and Node.js 22.

From a Windows PowerShell terminal, clone the repository and build the stylesheet.

```powershell
git clone https://github.com/zarishnasir123/bookmark-management-system.git
cd bookmark-management-system
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

Create the virtual environment and local settings file.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(50))"
```

Paste the generated value into `DJANGO_SECRET_KEY` in `backend/.env`. Then set up the database and start Django.

```powershell
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

On macOS or Linux, use `npm`, `cp .env.example .env`, and `.venv/bin/python` in the corresponding commands.

- Open the [local app](http://127.0.0.1:8000/) and create an account.
- Use `manage.py createsuperuser` with the same virtual environment to access [Django admin](http://127.0.0.1:8000/admin/).
- Save a test bookmark, mark it public, and open it on Explore in a signed-out window. Mark it private again to check that the public link returns `404`.

## Configuration

Copy `backend/.env.example` to `backend/.env` and fill in your own values. Never commit `.env`.

```dotenv
DJANGO_SECRET_KEY=<generate-a-long-random-value>
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost
# Optional, not in .env.example: share rate limit counters between workers
DJANGO_RATE_LIMIT_REDIS_URL=redis://localhost:6379/0
```

## Tests

The suite has 280 test cases covering the browser app, the API, tokens, ownership, rate limits, query counts and deployment settings. Each requirement in the project's SRS is mapped to its tests in [TESTS.md](backend/TESTS.md).

```bash
cd backend
python manage.py test
```

For a coverage report, install `requirements-dev.txt` and run `coverage run manage.py test`, then `coverage report`. The Redis integration test runs when `DJANGO_TEST_RATE_LIMIT_REDIS_URL` points to a test Redis service.

## Deployment

The live demo runs on alwaysdata with Gunicorn and WhiteNoise. The [deployment guide](backend/DEPLOY.md) covers production settings, static files, migrations and HTTPS. The demo uses one worker with in-memory rate limits. Deployments with several workers can point the rate limiter at Redis.

## Design decisions

- **One service layer for two entry points.** The HTML views and the JSON API share the same services, so a rule can't be enforced in one and forgotten in the other.
- **404 instead of 403 for other users' data.** It avoids revealing which bookmark IDs exist.
- **Token blacklist plus token version.** The blacklist stops single tokens. The version invalidates them all at once after a password change.
- **Constraints in the database.** Invalid titles, URLs and duplicate names are rejected even by direct saves.

## Known limitations and next steps

- SQLite suits the demo. PostgreSQL would be the next step for concurrent production use.
- The tests are not yet run by CI on every push.
- There is no browser extension or import from existing browser bookmarks yet.

---

Built by [Zarish Nasir](https://github.com/zarishnasir123).
