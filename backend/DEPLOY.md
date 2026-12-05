# Free portfolio deployment on alwaysdata

BookMark runs as a Python web application with one Gunicorn worker, SQLite in the account's home directory, and WhiteNoise for static files. Select the personal Free plan at €0/month and use the account's `.alwaysdata.net` address. [Live BookMark demo](https://zarish-nasir12.alwaysdata.net/) · [alwaysdata plans](https://www.alwaysdata.com/en/offers/)

## 1. Install and build on the server

Connect to the account's SSH host and clone the project into its home directory. [alwaysdata SSH](https://help.alwaysdata.com/en/docs/web-hosting/remote-access/ssh/)

```bash
git clone --branch proposal-completion https://github.com/zarishnasir123/bookmark-management-system.git
cd bookmark-management-system
PYTHON_VERSION=3.13 python -m venv backend/.venv
backend/.venv/bin/python -m pip install --no-cache-dir -r backend/requirements-production.txt
NODEJS_VERSION=22 npm ci --prefix frontend
NODEJS_VERSION=22 npm run build --prefix frontend
```

## 2. Set up Django

Create a server-side `backend/.env` with a new random secret and the real public hostname.

```dotenv
DJANGO_SECRET_KEY=replace-with-a-new-random-secret
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=yourname.alwaysdata.net
DJANGO_HTTPS=True
DJANGO_TRUST_PROXY_HTTPS=True
DJANGO_SERVE_STATIC=True
DJANGO_CORS_ALLOWED_ORIGINS=
```

Enable `DJANGO_TRUST_PROXY_HTTPS` when the app is reachable through the hosting proxy that replaces `X-Forwarded-Proto`. alwaysdata documents this proxy behavior. [alwaysdata HTTP stack](https://help.alwaysdata.com/en/docs/web-hosting/sites/http-stack/)

```bash
chmod 600 backend/.env
backend/.venv/bin/python backend/manage.py migrate --noinput
backend/.venv/bin/python backend/manage.py collectstatic --noinput
backend/.venv/bin/python backend/manage.py check --deploy
```

The migrations create a fresh server database. Updates in the same checkout retain that database and the server's `.env`.

## 3. Start and verify the site

In **Web → Sites**, select **User program**. Set **Working directory** to `bookmark-management-system/backend` when the form already shows the `/home/YOUR_ACCOUNT/` prefix. Use the virtual environment's full Gunicorn path and the assigned address and port from the site editor. IPv6 addresses use brackets. Django reads its settings from `backend/.env`, so the **Environment** field can be left blank. [alwaysdata User program setup](https://help.alwaysdata.com/en/docs/web-hosting/sites/http-servers/user-program/)

```text
/home/YOUR_ACCOUNT/bookmark-management-system/backend/.venv/bin/gunicorn --workers 1 --bind '[ASSIGNED_IPV6]:ASSIGNED_PORT' --access-logfile - config.wsgi:application
```

Use `DJANGO_TRUSTED_PROXY_NETWORKS` for the proxy address observed as the direct peer in the application logs. The hosted demo's proxy connected from `::1`, so its setting is `::1/128`. The address Gunicorn binds to in the site editor can be different. The free demo uses one worker and the in-memory limiter, so `core.W001` is expected and the counters reset when the worker restarts. Use a shared `DJANGO_RATE_LIMIT_REDIS_URL` and key prefix for multi-worker deployments.

Open `/api/health/` over HTTPS and confirm it returns `{"status":"ok"}`. Check signup, login, static assets, and bookmark creation. Verify that private bookmarks stay private and that saved bookmarks survive a site restart.

## 4. Update an existing deployment

Run `git pull --ff-only` from the server checkout to update its tracked branch. For app changes, install any requirement changes, rebuild the frontend when its source has changed, run migrations, and collect static files. Restart the site through **Web → Sites** to load new code or settings, then check the HTTPS health endpoint. Documentation-only updates can be pulled while the current worker runs.

## Token cleanup

To clean up expired token revocations, schedule the command below hourly in **Advanced → Scheduled tasks** using the real account path. [alwaysdata scheduled tasks](https://help.alwaysdata.com/en/docs/web-hosting/tasks/)

```text
/home/YOUR_ACCOUNT/bookmark-management-system/backend/.venv/bin/python /home/YOUR_ACCOUNT/bookmark-management-system/backend/manage.py prune_expired_tokens
```
