# Backend Carona Solidária

API Django REST Framework. Consulte o README da raiz para endpoints e configuração completa.

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
py manage.py migrate
py manage.py runserver
```

Swagger: `/api/docs/`. Migrações: `py manage.py makemigrations` e `py manage.py migrate`. Dados locais: `py manage.py populate_demo`.
