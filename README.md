# BookMark Management System

BookMark is a Django app for saving useful links with notes, categories, and tags. Keep bookmarks in a private collection or share individual links on the public Explore page.

**[Live demo on alwaysdata](https://zarish-nasir12.alwaysdata.net/)** · [Explore public bookmarks](https://zarish-nasir12.alwaysdata.net/explore/) · [API health](https://zarish-nasir12.alwaysdata.net/api/health/)

## Screenshots

The screenshots show the app with sample data from an isolated local database.

### Dashboard

![BookMark dashboard with collection totals, recent bookmarks, and top categories](screenshots/dashboard.png)

### My bookmarks

![Dark-mode bookmark list with search, filters, and public and private bookmark cards](screenshots/bookmarks-dark.png)

### Public Explore

![Public Explore page showing searchable shared bookmark cards](screenshots/explore.png)

## Features

- Save, edit, delete, and favorite bookmarks. Add a category, tags, and notes to each link.
- Search by title, URL, or notes. Filter by category, tag, and visibility, then sort or paginate the results.
- Manage categories and tags independently. Deleting either keeps the bookmarks that used it.
- Browse a dashboard with collection totals, recent bookmarks, and top categories.
- Share individual bookmarks publicly and switch them back to private at any time.
- Register, sign in, edit your profile, and change your password. The browser confirms sign-out and remembers your light or dark theme.

## How it works

**Stack** · Python, Django, SQLite, Django templates, Tailwind CSS, and vanilla JavaScript. The hosted demo runs on alwaysdata with Gunicorn and WhiteNoise.

| Entry point | Request and response | Authentication |
|---|---|---|
| Browser UI | Django renders HTML pages. Bookmark changes use CSRF-protected HTML forms, such as `POST /bookmarks/42/edit/`. | Django session cookie |
| JSON API | Clients send HTTP requests under `/api/`, such as `PATCH /api/bookmarks/42/`, and receive JSON or an empty success response. | JWT bearer access token for private routes |

Both entry points use the same SQLite database and bookmark services. Private queries are scoped to the authenticated owner. The registration and profile flows enforce case-insensitive uniqueness for usernames and for supplied email addresses. The API rotates refresh tokens and supports token revocation on logout.

| Folder | Contents |
|---|---|
| `backend/` | Django settings, models and migrations, browser views, JSON views, and tests |
| `frontend/` | Django templates, Tailwind source, and static assets |
| `screenshots/` | Images of the running app used in this README |

[Architecture and database diagram](backend/ARCHITECTURE.md) · [API reference](backend/API.md) · [Sample API requests](backend/api.http) · [Test coverage by requirement](backend/TESTS.md)

## Try the API

Use these public endpoints from a browser, Postman, or a terminal.

```bash
curl https://zarish-nasir12.alwaysdata.net/api/health/
curl https://zarish-nasir12.alwaysdata.net/api/public/bookmarks/
```

For private endpoints, send your credentials as JSON to `POST /api/auth/login/`, then add `Authorization: Bearer <access_token>` to your bookmark requests.

| Method and path | Action |
|---|---|
| `GET /api/bookmarks/` | List your saved bookmarks |
| `POST /api/bookmarks/` | Create a bookmark |
| `GET /api/bookmarks/{id}/` | Read a bookmark |
| `PUT /api/bookmarks/{id}/` | Replace the editable fields |
| `PATCH /api/bookmarks/{id}/` | Update selected fields |
| `DELETE /api/bookmarks/{id}/` | Delete a bookmark |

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

## Tests

From `backend/`, run the test suite with the local virtual environment.

```powershell
.\.venv\Scripts\python.exe manage.py test
```

The Redis integration test runs when `DJANGO_TEST_RATE_LIMIT_REDIS_URL` points to a test Redis service. See the [test and coverage guide](backend/TESTS.md) for details.

## Deployment

The [alwaysdata deployment guide](backend/DEPLOY.md) covers the free tier, production settings, static assets, migrations, and HTTPS. The portfolio demo uses one Gunicorn worker with in-memory rate limits. Deployments with multiple workers can configure Redis to share the counters.

`backend/.env` and the local SQLite database are ignored by Git. Each deployment uses its own secret key and database.
