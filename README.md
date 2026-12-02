# BookMark Management System

A personal website for saving useful links with notes, categories, and tags, so you can find them again later.

The project has two parts in one repository:

| Folder | What it holds |
|---|---|
| `backend/` | A Django REST API that speaks JSON, with JWT login. |
| `frontend/` | The app people use. It calls the API. `prototype/` holds the first designed layout. |
| `docs/design/` | The screen designs. Kept on the owner's computer only, so git ignores this folder. |

## Run the backend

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

`backend/.env` holds private settings like the secret key. Git ignores it, so it never reaches GitHub.

The admin is at http://127.0.0.1:8000/admin/.

## Run the backend tests

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py test
```
