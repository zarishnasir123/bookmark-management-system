# BookMark Management System

A personal website for saving useful links with notes, categories, and tags, so you can find them again later.

The project has two parts in one repository:

| Folder | What it holds |
|---|---|
| `backend/` | A JSON API built with plain Django, with JWT login. |
| `frontend/` | The app people use. It calls the API. `prototype/` holds the first designed layout. |
| `docs/design/` | The screen designs. Kept on the owner's computer only, so git ignores this folder. |

## What the backend does

- **Accounts:** register, log in and out with JWT tokens, change your password, and edit your account.
- **Bookmarks:** save links with a title, notes, one category, and tags. Edit them, delete them, and mark favorites.
- **Categories and tags:** create, rename, and delete your own. Lists show how many bookmarks use each one.
- **Search and filters:** search the title, URL, and notes. Filter by category, tag, and visibility. Sort the list and choose the page size.
- **Dashboard:** your totals, your newest bookmarks, and your most used categories.
- **Public sharing:** make a bookmark public so anyone can read it on Explore, and make it private again at any time.
- **Privacy:** every user only ever sees and changes their own data.

[backend/API.md](backend/API.md) describes every endpoint. [backend/api.http](backend/api.http) has ready requests for the VS Code "REST Client" extension. [backend/TESTS.md](backend/TESTS.md) shows which test checks each rule of the SRS.

## Run the backend

You need Python 3.12 or newer. The project uses 3.13.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Private settings: copy the example, then paste a new secret key into .env
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(50))"

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

- The API answers at http://127.0.0.1:8000/api/. Try http://127.0.0.1:8000/api/health/ first.
- The admin is at http://127.0.0.1:8000/admin/.

## Settings in `backend/.env`

| Variable | What it does | Example |
|---|---|---|
| `DJANGO_SECRET_KEY` | Signs the login tokens. The project does not start without it | A long random text |
| `DJANGO_DEBUG` | `True` only on your own computer | `True` |
| `DJANGO_ALLOWED_HOSTS` | The addresses this server answers to | `localhost,127.0.0.1` |
| `DJANGO_CORS_ALLOWED_ORIGINS` | The frontend addresses that may call the API | `http://localhost:5173` |
| `DJANGO_HTTPS` | `True` only online with https://. It turns on secure cookies, the redirect to https://, and HSTS | `False` |

Git ignores `backend/.env`, so the secret key never reaches GitHub.

## Run the tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py test
```

To see which lines of code no test runs, install the dev tools once:

```powershell
pip install -r requirements-dev.txt
coverage run manage.py test
coverage report
```

## Before the site goes online

Put these values in the server's `.env`:
- `DJANGO_DEBUG=False`;
- `DJANGO_HTTPS=True`;
- your domain in `DJANGO_ALLOWED_HOSTS`;
- a new secret key.

Then Django's own checklist must find no problems:

```powershell
python manage.py check --deploy
```

A test runs this checklist with online settings too (`backend/config/tests.py`).

## How the backend is organized

```
backend/
  config/      settings and the main list of URLs
  core/        shared API helpers: JSON answers, pages, rate limits, and the health check
  accounts/    the User model, JWT tokens, register, login, logout, and password change
  bookmarks/   bookmarks, categories, tags, search, the dashboard, and public sharing
```

Each app has its own `urls.py`. Its tests are in its `tests` folder or `tests.py`.
