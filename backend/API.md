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
- Login, register, and password change allow 10 tries per minute. The public pages allow 60 requests per minute from one address. After that, the answer is `429` until the minute is over.

## Endpoints

### Health check

`GET /api/health/` is open to everyone. It shows that the API is running.

```json
{"status": "ok"}
```

### Register

`POST /api/auth/register/` is open to everyone. The email is optional. When supplied, an address is unique across accounts, with case-insensitive matching.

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

`POST /api/auth/logout/` needs the access token in the header and its paired refresh token in the body. Use the two tokens returned by the same login, refresh, or password-change response.

```json
{"refresh": "eyJhbGciOi..."}
```

The endpoint returns `200` with `{"message": "You are logged out."}` after both tokens are revoked. A missing refresh token returns `400`. An invalid, expired, already used, or mismatched token returns `401` and leaves any valid credentials in the request active.

If the access token expired or was issued before token pairing was added, call `POST /api/auth/refresh/` with the current refresh token, then send the replacement pair to logout. Refresh consumes the old refresh token. If the refresh token has expired too, clear the saved credentials on the client.

### Me

`GET /api/auth/me/` shows your account:

```json
{"id": 1, "username": "ali", "email": "ali@example.com", "date_joined": "2026-12-02T10:00:00+00:00"}
```

`PATCH /api/auth/me/` changes your `username` or `email`. Fields you leave out stay the same. The email uniqueness rule also applies to profile changes.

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
  "tags": ["authentication", "reference"],
  "is_favorite": false,
  "is_public": false,
  "shared_at": null,
  "created_at": "2026-12-03T10:00:00+00:00",
  "updated_at": "2026-12-03T10:00:00+00:00"
}
```

**`GET /api/bookmarks/`** lists your bookmarks: favorites first, then the newest, 10 per page.

```json
{"count": 11, "page": 1, "pages": 2, "next": "http://127.0.0.1:8000/api/bookmarks/?page=2", "previous": null, "results": ["...10 bookmarks..."]}
```

You can add these to the address, alone or together, like `/api/bookmarks/?q=django+login&tag=video&sort=title`:

| Value | What it does | A wrong value |
|---|---|---|
| `q` | Searches the title, the URL, and the notes, in any case. Every word must be found | Over 100 characters answers `400` |
| `category` | Only bookmarks in this category (its id) | Someone else's or an unknown id answers `400` |
| `tag` | Only bookmarks with this tag (its name, in any case) | An unknown name gives an empty list |
| `sort` | `newest` (the default), `oldest`, `updated` (most recently updated), or `title` (A to Z). Favorites always come first | Anything else answers `400` |
| `visibility` | `all` (the default), `private`, or `public` | Anything else answers `400` |
| `page_size` | How many per page, from 1 to 50. The default is 10 | `0`, `51`, or `abc` answers `400` |
| `page` | Which page | A wrong number gives page 1 |

The `next` and `previous` links keep all your values, so the next page has the same filters.

**`POST /api/bookmarks/`** saves a new bookmark. `title` (at most 200 characters) and `url` are required. `notes` (at most 5,000 characters), `category` (the id of one of your categories), `tags`, `is_favorite`, and `is_public` are optional. The URL must start with `http://` or `https://`. A new bookmark is private unless you send `"is_public": true`.

`is_favorite` and `is_public` take only JSON `true` or `false`. Text like `"0"`, `"false"`, or `"no"` answers `400`, so a bookmark never becomes public by mistake.

```json
{"title": "Django Login Tutorial", "url": "https://docs.djangoproject.com/en/6.1/topics/auth/", "notes": "This explains Django login.", "tags": ["authentication", "Reference"]}
```

Answer `201`: the new bookmark plus `"already_saved"`. It is `true` when you had already saved the same link before. The bookmark is still saved.

Tag rules:

- `tags` is a list of names. Spaces at the start and end are removed, and empty names and repeated names (in any case) are left out.
- At most 10 tags, each with at most 50 characters. A string like `"django, login"` answers `400`.
- A name you already have is reused in any case: `"REFERENCE"` adds your tag "reference". A new name makes a new tag.
- The bookmark and its tags are saved together. If something is wrong, nothing is saved.

**`GET /api/bookmarks/<id>/`** shows one bookmark.

**`PUT /api/bookmarks/<id>/`** replaces the whole bookmark. Fields you leave out become empty, and `tags` becomes `[]`, so send at least `title` and `url`.

**`PATCH /api/bookmarks/<id>/`** changes only the fields you send, for example `{"is_favorite": true}`. Leave out `tags` to keep them, send `"tags": ["django"]` to replace them, or send `"tags": []` to take them all off. Taking a tag off a bookmark never deletes the tag itself.

**`DELETE /api/bookmarks/<id>/`** deletes it. Answer `204` with no body.

### Categories and tags

A **category** is a bookmark's main group, like "Django". A bookmark has one category or none. A **tag** is an extra label, like "beginner". Categories and tags work the same way. All their endpoints need the access token. You only ever see your own, and someone else's id answers `404`.

A category looks like this. `bookmark_count` is how many of your bookmarks use it:

```json
{"id": 3, "name": "Django", "color": "#3d8466", "bookmark_count": 5}
```

A tag looks the same, without `color`:

```json
{"id": 7, "name": "beginner", "bookmark_count": 2}
```

| Request | What it does |
|---|---|
| `GET /api/categories/` | Your categories, A to Z, 10 per page. See "Lists of categories and tags" below |
| `POST /api/categories/` | Makes a category from `{"name": "Django"}`. Answer `201` |
| `GET /api/categories/<id>/` | One category |
| `PATCH /api/categories/<id>/` | Renames it, for example `{"name": "Python"}` |
| `DELETE /api/categories/<id>/` | Deletes it. Its bookmarks stay, with `"category": null`. Answer `204` |

Tags use the same requests at `/api/tags/` and `/api/tags/<id>/`. Deleting a tag only takes it off its bookmarks. The bookmarks stay.

Name rules:

- A name is required, with at most 50 characters. Spaces at the start and end are removed.
- Your names must differ in more than capital letters. If you have "Django", then "django" answers `400` with `{"name": ["You already have one with this name."]}`. Another user can still have their own "Django".
- A rename may change only the capital letters, like "django" to "Django".
- There is no `PUT`, because the name is the only field. `PUT` answers `405`.

#### Lists of categories and tags

Both lists take these values, like `/api/tags/?q=auth&sort=most_used`:

| Value | What it does |
|---|---|
| `q` | Searches the names, in any case |
| `sort` | `name` (A to Z, the default), `most_used` (most bookmarks first), or `newest` |
| `unused` | `1` or `true` shows only the ones with no bookmarks. `0` or `false` shows all |
| `page_size`, `page` | The same as for bookmarks |

A wrong `sort`, `page_size`, or a `q` over 100 characters answers `400`.

In the tags list, each tag also has `used_in`: the categories of the bookmarks that have this tag, A to Z.

```json
{"id": 7, "name": "reference", "bookmark_count": 5, "used_in": ["Django", "Frontend"]}
```

#### Delete unused tags

**`DELETE /api/tags/unused/`** deletes all your tags that are on no bookmark, in one request. It never touches another user's tags.

```json
{"deleted": 3}
```

### Dashboard

**`GET /api/dashboard/`** shows numbers about your own collection. Every number counts only your own things.

```json
{
  "totals": {
    "bookmarks": 12,
    "private": 8,
    "public": 4,
    "categories": 6,
    "tags": 12,
    "bookmarks_with_tags": 12,
    "categories_with_tags": 6
  },
  "recent": ["...your 6 newest bookmarks, like in the bookmarks list..."],
  "top_categories": [{"id": 3, "name": "Django", "color": "#3d8466", "bookmark_count": 5}]
}
```

- `recent`: your 6 newest bookmarks, newest first. Favorites do not jump ahead here.
- `top_categories`: up to 6 of your categories, the most used first. The full list is at `/api/categories/`.
- `bookmarks_with_tags`: bookmarks with at least one tag. `categories_with_tags`: categories with at least one tagged bookmark.

### Public sharing

An owner can make one bookmark public with `PATCH /api/bookmarks/<id>/` and `{"is_public": true}`. Its `shared_at` then gets the date and time. `{"is_public": false}` makes it private again at once.

These two endpoints are **open to everyone**: no token is needed.

**`GET /api/public/bookmarks/`** lists the public bookmarks of every user, the most recently shared first, 10 per page. It takes `q` (searches the title, the URL, and the notes), `sort` (`newest`, `oldest`, or `title`), `page_size`, and `page`.

**`GET /api/public/bookmarks/<id>/`** shows one public bookmark. A private bookmark answers `404`, the same as one that doesn't exist.

A public bookmark shows only these fields:

```json
{
  "id": 12,
  "title": "Understanding Django authentication",
  "url": "https://docs.djangoproject.com/en/6.1/topics/auth/",
  "domain": "docs.djangoproject.com",
  "notes": "A clear reference for login and logout.",
  "owner": "learner_dev",
  "shared_at": "2026-12-03T10:00:00+00:00"
}
```

- The owner's email, category, and tags are never shown (SRS FR-13).
- Public pages are read-only: `POST`, `PUT`, `PATCH`, and `DELETE` answer `405`.
- The notes are shared too. Before making a bookmark public, the frontend must say so.
- The notes are plain text. The frontend must show them as text, never as HTML.
