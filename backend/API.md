# BookMark API

A JSON API built with plain Django. Every address starts with `/api/v1/`.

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
| 400 Bad Request | The JSON or a field was wrong |
| 401 Unauthorized | Log in first |
| 404 Not Found | No such address, or no such item for you |
| 405 Method Not Allowed | Wrong method, like POST where only GET works |

## Endpoints

### Health check

`GET /api/v1/health/` is open to everyone. It shows that the API is running.

```json
{"status": "ok"}
```
