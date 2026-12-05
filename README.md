# BookMark Management System

A personal website for saving useful links with notes, categories, and tags, so you can find them again later.

The project has two parts in one repository:

| Folder | What it holds |
|---|---|
| `backend/` | Django views, SQLite models and migrations, session authentication, and the JSON API. |
| `frontend/` | Django templates and Tailwind assets for the browser interface. |
| `docs/design/` | The screen designs. Kept on the owner's computer only, so git ignores this folder. |

## What the backend does

- **Accounts:** register, sign in, sign out, change your password, and edit your profile. The browser uses Django sessions and form CSRF tokens. API clients use JWT bearer tokens.
- **Bookmarks:** save links with a title, notes, one category, and tags. Edit them, delete them, and mark favorites.
- **Categories and tags:** create, rename, and delete your own. Lists show how many bookmarks use each one.
- **Search and filters:** search the title, URL, and notes. Combine category, tag, and visibility filters. Sort by newest, oldest, recently updated, or title. The browser shows six bookmarks per page.
- **Dashboard:** your totals, your newest bookmarks, and your most used categories.
- **Public sharing:** make a bookmark public so anyone can read it on Explore, and make it private again at any time.
- **Privacy:** personal collections and management actions are scoped to the signed-in user. Guests can view bookmarks their owners share.
- **Appearance:** the browser starts in the device's light or dark mode and remembers your choice when you use the theme button.

[API reference](backend/API.md) · [Example API requests](backend/api.http) · [Architecture and database diagram](backend/ARCHITECTURE.md) · [Test coverage by requirement](backend/TESTS.md)

## Run locally

Use Python 3.12 or newer. Building the browser stylesheet also requires Node.js and npm. The setup was verified with Python 3.13 and Node.js 22.

From the repository root, build the stylesheet.

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

Set up Django.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Private settings: copy the example, then paste a new secret key into .env
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(50))"

python manage.py migrate
python manage.py runserver
```

- Open [BookMark](http://127.0.0.1:8000/) to register and sign in.
- Check the [API health endpoint](http://127.0.0.1:8000/api/health/).
- To use the [Django admin](http://127.0.0.1:8000/admin/), run `python manage.py createsuperuser` in a separate terminal with the same virtual environment active.

## Try a sample workflow

1. Create an account, add a category named `Django`, and create tags named `authentication` and `reference`.
2. Save [Django's authentication guide](https://docs.djangoproject.com/en/6.1/topics/auth/) with the title `Django authentication` and a note such as `How login sessions work`. Assign the category and both tags.
3. In **My bookmarks**, search for `sessions` and filter by `Django` and `authentication`. Open the result and verify the notes and tags.
4. Edit the bookmark and select **Public**. Open its public link in a signed-out window. Uncheck **Public** and reload that link to verify it returns 404.
5. Delete the category and confirm that the bookmark is still in **My bookmarks**. Use the bookmark's own **Delete** action to remove it.

## Settings in `backend/.env`

| Variable | What it does | Example |
|---|---|---|
| `DJANGO_SECRET_KEY` | Signs the login tokens. The project does not start without it | A long random text |
| `DJANGO_DEBUG` | `True` only on your own computer | `True` |
| `DJANGO_ALLOWED_HOSTS` | The addresses this server answers to | `localhost,127.0.0.1` |
| `DJANGO_CORS_ALLOWED_ORIGINS` | The frontend addresses that may call the API | `http://localhost:5173` |
| `DJANGO_HTTPS` | `True` only online with https://. It turns on secure cookies, the redirect to https://, and HSTS | `False` |
| `DJANGO_TRUST_PROXY_HTTPS` | Accepts the HTTPS scheme reported by a proxy that replaces `X-Forwarded-Proto` | `True` on alwaysdata |
| `DJANGO_SERVE_STATIC` | Serves collected assets with WhiteNoise after installing the production requirements | `True` on the hosted demo |
| `DJANGO_RATE_LIMIT_REDIS_URL` | Redis primary used by every production worker to share rate limits | `rediss://redis.example.com:6379/0` |
| `DJANGO_RATE_LIMIT_KEY_PREFIX` | Rate-limit key prefix shared by workers in one environment | `bookmark:rate` |
| `DJANGO_TRUSTED_PROXY_NETWORKS` | Comma-separated addresses or CIDRs of controlled proxies that supply `X-Forwarded-For` | `10.10.0.2/32` |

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

For the free portfolio deployment, follow the [alwaysdata setup](backend/DEPLOY.md).

Put these values in the server's `.env`:
- `DJANGO_DEBUG=False`;
- `DJANGO_HTTPS=True`;
- your domain in `DJANGO_ALLOWED_HOSTS`;
- a new secret key.

Set `DJANGO_RATE_LIMIT_REDIS_URL` on all workers. Use the same prefix within one environment and a different prefix for staging. Set `DJANGO_TRUSTED_PROXY_NETWORKS` to the addresses of the proxies you control. Configure the edge proxy to overwrite incoming `X-Forwarded-For` with the client address and subsequent trusted proxies to append their previous hop. Restrict direct access to the application workers. With an empty proxy list, the app uses the direct connection's address.

Run the migrations and deployment checks.

```powershell
python manage.py migrate
python manage.py check --deploy --fail-level WARNING
```

The account migrations report account IDs with conflicting usernames or emails so they can be resolved before a unique index is installed. The label migration detaches relationships that link a bookmark to another user's labels while keeping the bookmarks and labels.

Build the stylesheet, run `python manage.py collectstatic --noinput`, and configure the server to serve the collected files under `/static/`.

### Verify rate limiting in staging

Set `DJANGO_TEST_RATE_LIMIT_REDIS_URL` to a test Redis service and run `python manage.py test core.test_rate_limits.RedisRateLimitIntegrationTests`. The test uses two independent connections and checks that the counter is shared and expires. Through the deployed staging proxy, route requests from one test client across two workers and verify that the eleventh login attempt within a minute returns `429`. Verify that another test client has its own limit. With Redis unreachable, the rate-limited routes return `503`.

### Prune expired token revocations

From `backend`, schedule `python manage.py prune_expired_tokens` hourly using your deployment scheduler. Use the application's Python environment and database configuration. The command removes only rows whose tokens have expired and can be run repeatedly.
