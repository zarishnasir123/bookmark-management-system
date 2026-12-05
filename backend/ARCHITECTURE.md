# BookMark architecture

BookMark is a Django monolith backed by SQLite. The browser pages and the JSON API use the same database, validation rules, and bookmark services.

| Component | Responsibility |
|---|---|
| `config` | Settings, middleware, and routing. |
| `core` | Browser URL configuration, the landing page, and shared API helpers for errors, pagination, and rate limiting. |
| `accounts` | The custom Django user, registration, profile and password forms, sessions for the browser, and token authentication for the API. |
| `bookmarks` | Bookmark, category, and tag models. Ownership filters, search, dashboard queries, and atomic bookmark writes live here. |
| `frontend/prototype` | Server-rendered Django templates and static assets. Tailwind builds the stylesheet from `frontend/assets/css/input.css`. |

The browser uses session cookies and CSRF-protected POST forms for changes. The API authenticates private requests with a bearer token. Both entry points scope private lookups to the requesting user. The public views use a separate queryset for explicitly shared bookmarks and display the owner’s username alongside the shared content.

## Database relationships

```mermaid
erDiagram
    USER ||--o{ BOOKMARK : owns
    USER ||--o{ CATEGORY : owns
    USER ||--o{ TAG : owns
    CATEGORY o|--o{ BOOKMARK : groups
    BOOKMARK ||--o{ BOOKMARK_TAG : has
    TAG ||--o{ BOOKMARK_TAG : labels
    USER ||--o{ BLACKLISTED_TOKEN : has

    USER {
        bigint id PK
        string username UK
        string email
        string password
        datetime date_joined
        boolean is_active
    }
    BOOKMARK {
        bigint id PK
        bigint owner_id FK
        bigint category_id FK
        string title
        string url
        text notes
        boolean is_public
        boolean is_favorite
        datetime shared_at
        datetime created_at
        datetime updated_at
    }
    CATEGORY {
        bigint id PK
        bigint owner_id FK
        string name
    }
    TAG {
        bigint id PK
        bigint owner_id FK
        string name
    }
    BOOKMARK_TAG {
        bigint bookmark_id FK
        bigint tag_id FK
    }
    BLACKLISTED_TOKEN {
        bigint user_id FK
        string jti UK
        datetime expires_at
    }
```

`category_id` is nullable. Deleting a category sets it to null on affected bookmarks. Deleting a tag removes its join rows, and deleting a bookmark preserves its category and tags. Category and tag names are unique per owner under the database’s case-insensitive name constraint. The bookmark-tag pair is unique.

The bookmark list loads categories with a join and tags with a batched lookup. The dashboard computes counts in the database and fetches only the six most recent bookmarks. The owner and creation-time index supports the default listing, while text search uses case-insensitive substring matching within the owner’s collection.

Normal bookmark saves validate category ownership. Tag additions through either side of the relationship validate the persisted owners. The model and admin keep ownership fixed after an object is created. Use the bookmark forms or call `full_clean()` for field-level validation in scripts. Bulk ORM operations and direct SQL bypass model save methods and relationship signals, so data migrations using them must check the same ownership rules. [Django model validation](https://docs.djangoproject.com/en/6.0/ref/models/instances/#validating-objects)

Registration, login, and profile edits compare usernames using Unicode normalization and case folding. A Django-managed SQLite function backs a unique expression index, which resolves concurrent claims to a username. A separate unique expression index checks optional email addresses after trimming and case folding. Existing username spelling is preserved. Use Django management commands for writes to the SQLite database so the connection registers these functions. An expiry index supports pruning token revocations. [SQLite expression indexes](https://www.sqlite.org/expridx.html)

Multi-worker deployments can share Redis rate-limit counters. Each increment and its initial expiry are set in a single atomic operation. The app accepts forwarded client addresses only through configured trusted network hops. Local development and the single-worker hosted demo use process-local counters. [Redis counter pattern](https://redis.io/docs/latest/commands/incr/#pattern-rate-limiter) · [Django cache behavior](https://docs.djangoproject.com/en/6.0/topics/cache/#local-memory-caching)
