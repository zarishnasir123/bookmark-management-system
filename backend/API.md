# BookMark API

A JSON API built with plain Django. Every address starts with `/api/`.

## How requests and answers look

- Send data as JSON, with the header `Content-Type: application/json`.
- Every answer is JSON.
- Errors always look like this. `details` only appears when a form field was wrong:

```json
{"error": "Some fields are wrong.", "details": {"title": ["This field is required."]}}
```

| Status | Meaning |
|---|---|
| 200 OK | It worked |
| 201 Created | Something new was saved |
| 204 No Content | Deleted. There is nothing to send back |
| 400 Bad Request | The JSON or a field was wrong |
| 401 Unauthorized | Log in first, or your token is not valid |
| 404 Not Found | No such address, or no such item for you |
| 405 Method Not Allowed | Wrong method, like POST where only GET works |
| 429 Too Many Requests | Too many tries in one minute. Wait and try again |

## Logging in with tokens

Every endpoint needs an **access token**, except the ones marked "open to everyone". Send it in a header:

```
Authorization: Bearer <access token>
```

- An access token works for 5 minutes. A refresh token works for 1 day.
- When the access token expires, send the refresh token to `/auth/refresh/` to get a new pair.
- Login, register, and password change allow 10 tries per minute.

## Endpoints

### Health check

`GET /api/health/` is open to everyone. It shows that the API is running.

```json
{"status": "ok"}
```

### Register

`POST /api/auth/register/` is open to everyone. The email is optional.

```json
{"username": "ali", "email": "ali@example.com", "password1": "...", "password2": "..."}
```

Answer `201`: the new account, as in "Me" below.

### Log in

`POST /api/auth/login/` is open to everyone.

```json
{"username": "ali", "password": "..."}
```

Answer `200`:

```json
{"access": "eyJhbGciOi...", "refresh": "eyJhbGciOi..."}
```

A wrong username or password answers `401` with `{"error": "Wrong username or password."}`.

### Get new tokens

`POST /api/auth/refresh/` is open to everyone, but needs a valid refresh token. Each refresh token works only once.

```json
{"refresh": "eyJhbGciOi..."}
```

Answer `200`: a new `access` and `refresh`.

### Log out

`POST /api/auth/logout/` needs the access token in the header, and the refresh token in the body. Both tokens stop working at once.

```json
{"refresh": "eyJhbGciOi..."}
```

Answer `200`: `{"message": "You are logged out."}`

### Me

`GET /api/auth/me/` shows your account:

```json
{"id": 1, "username": "ali", "email": "ali@example.com", "date_joined": "2026-12-02T10:00:00+00:00"}
```

`PATCH /api/auth/me/` changes your `username` or `email`. Fields you leave out stay the same.

### Change password

`POST /api/auth/password/change/`

```json
{"old_password": "...", "new_password1": "...", "new_password2": "..."}
```

Answer `200`: a new `access` and `refresh` for this device. All your older tokens stop working, on every device.

### Bookmarks

All bookmark endpoints need the access token. You only ever see and change your own bookmarks. Someone else's bookmark id answers `404`, the same as an id that doesn't exist.

A bookmark looks like this:

```json
{
  "id": 12,
  "title": "Django Login Tutorial",
  "url": "https://docs.djangoproject.com/en/6.1/topics/auth/",
  "domain": "docs.djangoproject.com",
  "notes": "This explains Django login.",
  "category": {"id": 3, "name": "Django", "color": "#3d8466"},
  "is_favorite": false,
  "is_public": false,
  "shared_at": null,
  "created_at": "2026-12-03T10:00:00+00:00",
  "updated_at": "2026-12-03T10:00:00+00:00"
}
```

**`GET /api/bookmarks/`** lists your bookmarks: favorites first, then the newest, 10 per page. Add `?page=2` for the next page.

```json
{"count": 11, "page": 1, "pages": 2, "next": "http://127.0.0.1:8000/api/bookmarks/?page=2", "previous": null, "results": ["...10 bookmarks..."]}
```

**`POST /api/bookmarks/`** saves a new bookmark. `title` and `url` are required. `notes`, `category` (the id of one of your categories), and `is_favorite` are optional. The URL must start with `http://` or `https://`.

```json
{"title": "Django Login Tutorial", "url": "https://docs.djangoproject.com/en/6.1/topics/auth/", "notes": "This explains Django login."}
```

Answer `201`: the new bookmark plus `"already_saved"`. It is `true` when you had already saved the same link before. The bookmark is still saved.

**`GET /api/bookmarks/<id>/`** shows one bookmark.

**`PUT /api/bookmarks/<id>/`** replaces the whole bookmark. Fields you leave out become empty, so send at least `title` and `url`.

**`PATCH /api/bookmarks/<id>/`** changes only the fields you send, for example `{"is_favorite": true}`.

**`DELETE /api/bookmarks/<id>/`** deletes it. Answer `204` with no body.
