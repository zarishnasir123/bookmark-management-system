# Free portfolio deployment on alwaysdata

BookMark runs as a Python web application with one Gunicorn worker, SQLite in the account's home directory, and WhiteNoise for static files. Select the personal Free plan at €0/month and use the account's `.alwaysdata.net` address. [alwaysdata plans](https://www.alwaysdata.com/en/offers/)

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

In **Web → Sites**, select **User program**. Set the working directory to the checkout's `backend` directory. Use the assigned address and port from the site editor in the start command. IPv6 addresses use brackets. [alwaysdata User program setup](https://help.alwaysdata.com/en/docs/web-hosting/sites/http-servers/user-program/)

```text
.venv/bin/gunicorn --workers 1 --bind '[ASSIGNED_IPV6]:ASSIGNED_PORT' --access-logfile - config.wsgi:application
```

Use the assigned proxy address in `DJANGO_TRUSTED_PROXY_NETWORKS` if Django sees the proxy as the peer. Check the server logs and verify that clients use their own rate-limit counters. The free demo uses one worker and the in-memory limiter, so `core.W001` is expected and the counters reset when the worker restarts.

Open `/api/health/` over HTTPS. Check signup, login, static assets, and bookmark creation. Verify that private bookmarks stay private and that saved bookmarks survive a site restart. Add sample public bookmarks for the résumé demo.

To clean up expired token revocations, schedule the command below hourly in **Advanced → Scheduled tasks** using the real account path. [alwaysdata scheduled tasks](https://help.alwaysdata.com/en/docs/web-hosting/tasks/)

```text
/home/YOUR_ACCOUNT/bookmark-management-system/backend/.venv/bin/python /home/YOUR_ACCOUNT/bookmark-management-system/backend/manage.py prune_expired_tokens
```
