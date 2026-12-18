# Carona Solidária

Aplicação acadêmica para oferecer, encontrar e reservar caronas entre pessoas do campus. Um usuário pode atuar como motorista e passageiro. O backend aplica as permissões, regras de vagas, conflitos de horário, privacidade e avaliações.

## Tecnologias e estrutura

- Serviço: Django, Django REST Framework, SimpleJWT, django-filter, CORS headers, drf-spectacular e Pillow.
- Cliente: React, Vite e React Router.

```text
backend/   API Django e dados SQLite locais
frontend/  aplicação React, CSS existente preservado
docs/      especificações acadêmicas
```

## Rodar localmente

Requer Python 3.11+ e Node.js 20+.

### Backend

```powershell
cd backend
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
py manage.py migrate
py manage.py createsuperuser
py manage.py runserver
```

Swagger: `http://localhost:8000/api/docs/`; admin: `http://localhost:8000/admin/`. Para os dados locais de demonstração, execute `py manage.py populate_demo`. As credenciais locais criadas pelo comando são `demo1@carona.local` e `admin@carona.local`, ambas com senha `CaronaDemo2026!`.

### Frontend

Em outro terminal:

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

Configure `VITE_API_URL=http://localhost:8000/api`. O cliente usa a API real por padrão. `VITE_USE_MOCK=true` habilita explicitamente os mocks locais.

## Variáveis de ambiente

Copie `backend/.env.example` para `backend/.env` e defina uma `SECRET_KEY` forte antes de publicar. `DEBUG`, `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS` e `CSRF_TRUSTED_ORIGINS` são configuráveis. Nunca publique segredos ou o banco com credenciais de demonstração.

## API

Todos os endpoints da aplicação ficam sob `/api/`.

- Autenticação: `auth/cadastro/`, `auth/login/`, `auth/renovar/`, `auth/eu/`, `auth/alterar-senha/`.
- Pontos: `pontos/`.
- Veículos: `veiculos/`.
- Caronas: `caronas/`, `caronas/minhas/`, `caronas/{id}/reservas/`, ações `cancelar/` e `realizar/`.
- Reservas: `reservas/`, ações `aceitar/`, `recusar/` e `cancelar/`.
- Avaliações: `avaliacoes/`.
- Usuários: `usuarios/`, perfil `usuarios/{id}/`, ações `bloquear/` e `desbloquear/`.
- OpenAPI: `/api/schema/`; Swagger: `/api/docs/`.

Listas usam paginação de 10 itens. Uploads de veículo aceitam `multipart/form-data`. Os status só mudam pelas ações específicas.

## Verificações

Backend: `py manage.py test`. Frontend: `npm test`, `npm run lint` e `npm run build`.

## Publicação

Configure HTTPS, `DEBUG=False`, `SECRET_KEY`, `ALLOWED_HOSTS`, CORS e CSRF no ambiente de hospedagem. Execute migrações e `collectstatic`; publique o cliente com `VITE_API_URL` apontando para a API HTTPS. Deploy e cadastro de contas/imagens de demonstração em serviço externo ainda precisam ser realizados na hospedagem.

## Comunicação dos serviços

- API oficial de agendamentos: `http://localhost:8000/api`.
- Backend Django do Carona Solidária: `http://localhost:8001/api`.
- Frontend Vite: `http://localhost:5173`.

O React aponta para o backend próprio pela variável `VITE_API_URL`. O backend próprio mantém os dados de caronas e reserva e usa `OFFICIAL_API_URL` apenas para comunicação com a API oficial de agendamentos.
