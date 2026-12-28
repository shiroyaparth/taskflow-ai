# TaskFlow AI

[![Live App](https://img.shields.io/badge/live_app-Vercel-black?logo=vercel)](https://taskflowaiweb.vercel.app/)
[![Backend API](https://img.shields.io/badge/backend-Render-46E3B7?logo=render&logoColor=white)](https://smart-task-manager-yqov.onrender.com)
[![API Docs](https://img.shields.io/badge/API_docs-Swagger-85EA2D?logo=swagger&logoColor=black)](https://smart-task-manager-yqov.onrender.com/docs)
[![Database](https://img.shields.io/badge/database-Neon_Postgres-00E599?logo=postgresql&logoColor=white)](https://neon.tech)
[![Repo](https://img.shields.io/badge/github-repo-181717?logo=github)](https://github.com/shiroyaparth/smart-task-manager)

> **Demo note:** the backend runs on Render's free tier, so the first request after inactivity can take ~30s to wake the instance. If the live app seems stuck, open the backend link once, wait for it to respond, then reload the app.


A full-stack task management application with an LLM-assisted productivity layer, built on FastAPI, PostgreSQL, and a vanilla JavaScript dashboard. Every AI feature is grounded in a server-built context of the user's real tasks (not free-floating chat) and degrades to a deterministic, rule-based response when no LLM provider key is configured — the app is fully usable with zero AI spend.

> **Demo note:** the backend is hosted on Render's free tier, so the first request after inactivity can take ~20–30s to wake the instance. Subsequent requests are fast.


## Table of Contents
 
- [Project Overview](#project-overview)
- [Key Features](#key-features)
- [Screenshots](#screenshots)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Installation and Setup](#installation-and-setup)
- [Environment Variables](#environment-variables)
- [Running the Project](#running-the-project)
- [API Documentation](#api-documentation)
- [Database Setup](#database-setup)
- [Usage Guide](#usage-guide)
- [Available Scripts](#available-scripts)
- [Troubleshooting](#troubleshooting)
- [Known Limitations](#known-limitations)
- [Future Improvements](#future-improvements)
- [Contributing](#contributing)
- [License](#license)
- [Author](#author)
 
## Project Overview
 
TaskFlow AI helps one person keep track of their work and decide what to do next. It combines ordinary task management (create, prioritise, complete, search) with AI tools that read your tasks to give advice, break large tasks into steps, turn plain sentences into tasks and summarise progress.
 
The project has two parts:
 
- A **FastAPI backend** that handles accounts, task storage, password reset and AI requests.
- A **static frontend** in plain HTML, CSS and JavaScript, with no build step, that talks to the backend over REST.
 
Task management works without any AI configuration. The AI endpoints need an OpenRouter API key and return `503` without one.
 
## Key Features
 
**Accounts and security**
 
- Registration and sign-in with bcrypt password hashing and JWT bearer tokens (7-day expiry).
- Password reset by email through Brevo, SMTP or Resend. Links expire after 30 minutes and work once.
- Changing the password through a reset invalidates previously issued tokens.
- Each user can read and change only their own tasks, and AI requests use only that user's tasks.
- Rate limits on sign-in, password reset requests and AI endpoints.
 
**Task management**
 
- Create, view, edit, complete, reopen and delete tasks, with low, medium or high priority.
- List view and a two-column board (Pending and Completed).
- Text search, plus priority and status filters.
- Overview and analytics panels showing counts, completion rate and priority distribution.
- Light and dark themes, keyboard shortcuts and a responsive layout.
 
**AI tools**
 
- Chat about your tasks, and a coach that suggests what to work on.
- Task breakdown into subtasks that you can add individually.
- Task creation from a plain sentence.
- Natural-language search that sets the dashboard filters.
- Daily briefing and a productivity report.
 
## Screenshots
 
The repository does not include screenshots yet.
 
| View | Screenshot |
|---|---|
| Dashboard overview | _To be added_ |
| Task list and board | _To be added_ |
| AI assistant panel | _To be added_ |
 
To see the interface now, use the [live app](https://taskflowaiweb.vercel.app/).
 
## Tech Stack
 
| Category | Technology |
|---|---|
| Frontend | HTML5, CSS3 (custom design tokens), vanilla JavaScript, Google Fonts (Inter, JetBrains Mono) |
| Backend | Python 3.11, FastAPI 0.125, Uvicorn, Pydantic 1.10 |
| Database | PostgreSQL 16, SQLAlchemy 2.0, psycopg2 |
| Authentication | PyJWT (HS256), Passlib with bcrypt |
| AI | OpenRouter chat completions (default model `openai/gpt-4o-mini`) |
| Email | Brevo API, SMTP or Resend API |
| Testing and CI | pytest, HTTPX, GitHub Actions |
| Containers | Docker, Docker Compose |
 
Exact Python package versions are pinned in `requirements.txt`.
 
## Architecture
 
```mermaid
flowchart LR
    UI["Static frontend<br/>HTML, CSS, JavaScript"]
 
    subgraph API["FastAPI backend"]
        Routes["Routes<br/>app/main.py, app/reset.py"]
        Guard["JWT check and rate limits<br/>app/main.py, app/limits.py"]
        ORM["SQLAlchemy models<br/>app/models.py"]
        AI["AI services<br/>services/ai/"]
        Mail["Reset email<br/>app/reset.py, app/brevo.py"]
    end
 
    DB[("PostgreSQL")]
    LLM["OpenRouter"]
    Email["Brevo, SMTP or Resend"]
 
    UI -->|"JSON over HTTP"| Routes
    Routes --> Guard
    Routes --> ORM --> DB
    Routes --> AI --> LLM
    AI --> ORM
    Routes --> Mail --> Email
```
 
### Request flow
 
1. The user signs in. The API returns a JWT, which the frontend keeps in `localStorage`.
2. `authFetch()` sends it as `Authorization: Bearer <token>`. A `401` response signs the user out.
3. Protected routes validate the token and filter task queries by the user's ID.
 
### AI flow
 
1. `services/ai/context.py` loads the signed-in user's tasks and counts.
2. `assistant.py` combines that context with the feature's prompt from `prompts.py`.
3. `provider.py` sends the request to OpenRouter with a 30-second timeout.
4. For breakdown, task parsing and search, `parser.py` reads the JSON reply.
 
> **Data sent to the AI provider:** the user's name, email address, task titles and task descriptions are included in AI requests, along with what the user types.
 
## Project Structure
 
```text
.
├── .github/
│   └── workflows/
│       └── tests.yml
├── app/
│   ├── __init__.py
│   ├── brevo.py          # Reset email through Brevo
│   ├── database.py       # Engine and sessions
│   ├── limits.py         # In-memory rate limiting
│   ├── main.py           # FastAPI app, task, auth and AI routes
│   ├── models.py         # Database models
│   ├── reset.py          # Password reset routes, SMTP and Resend
│   ├── schemas.py        # Request and response schemas
│   └── security.py       # Password hashing and JWT
├── frontend/
│   ├── css/
│   │   ├── components/
│   │   │   ├── ai.css
│   │   │   └── components.css
│   │   ├── layout.css
│   │   ├── style.css
│   │   ├── theme.css
│   │   └── tokens.css
│   ├── js/
│   │   ├── ai.js
│   │   ├── api.js        # Backend URL and authenticated requests
│   │   ├── dashboard.js
│   │   ├── login.js
│   │   ├── register.js
│   │   ├── reset.js
│   │   ├── theme.js
│   │   └── ui.js
│   ├── dashboard.html
│   ├── forgot.html
│   ├── index.html
│   ├── login.html
│   ├── register.html
│   └── reset.html
├── services/
│   └── ai/
│       ├── __init__.py
│       ├── assistant.py
│       ├── context.py
│       ├── parser.py
│       ├── prompts.py
│       └── provider.py
├── tests/
│   ├── conftest.py
│   ├── test_app.py
│   └── test_brevo.py
├── .dockerignore
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile
├── package-lock.json
├── package.json
├── README.md
├── requirements-dev.txt
└── requirements.txt
```
 
## Prerequisites
 
| Requirement | Version | Notes |
|---|---|---|
| Git | Any recent | To clone the repository |
| Python | 3.11 | Used by the Dockerfile and CI |
| PostgreSQL | 16 | Or run it through Docker Compose |
| Docker with Compose | Not specified | Optional |
| OpenRouter API key | | Optional, required for AI features |
| Brevo, SMTP or Resend account | | Optional, required for password reset |
 
Node.js is not needed to run the application.
 
## Installation and Setup
 
### 1. Clone the repository
 
```bash
git clone https://github.com/shiroyaparth/smart-task-manager.git
cd smart-task-manager
```
 
### 2. Create the environment file
 
```bash
cp .env.example .env
```
 
On Windows PowerShell, use `Copy-Item .env.example .env`.
 
Then edit `.env`:
 
- Set `SECRET_KEY` to a long random value. You can generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Set `DB_PASSWORD`, and use the same password in `DATABASE_URL`.
- Set `OPENROUTER_API_KEY` to a real key, or **leave it empty**. Do not keep the placeholder.
 
If you plan to use Docker Compose for everything, continue with [Option A](#option-a-docker-compose).
 
### 3. Install Python dependencies
 
macOS or Linux:
 
```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```
 
Windows PowerShell:
 
```powershell
py -3.11 -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```
 
### 4. Prepare PostgreSQL
 
With a local PostgreSQL server:
 
```bash
createdb -h localhost -U postgres smart_task_manager
```
 
Or start only the database container:
 
```bash
docker compose up -d db
```
 
The container listens on host port `5433`, so change the port in `DATABASE_URL` from `5432` to `5433`.
 
## Environment Variables
 
| Variable | Required | Description | Example placeholder |
|---|---|---|---|
| `DATABASE_URL` | Yes | SQLAlchemy connection string | `postgresql://postgres:<password>@localhost:5432/smart_task_manager` |
| `SECRET_KEY` | Yes | Signs JWTs | `<long-random-string>` |
| `DB_PASSWORD` | Docker Compose | Password for the PostgreSQL container | `<password>` |
| `OPENROUTER_API_KEY` | AI features | OpenRouter key | `<openrouter-key>` |
| `OPENROUTER_MODEL` | No | Model ID. Default: `openai/gpt-4o-mini` | `openai/gpt-4o-mini` |
| `CORS_ORIGINS` | No | Comma-separated frontend origins. Default: ports 5500 on `127.0.0.1` and `localhost` | `https://app.example.com` |
| `FRONTEND_URL` | Password reset | Base URL used in reset links | `http://127.0.0.1:5500` |
| `BREVO_API_KEY` | Brevo | Brevo API key (not the SMTP key) | `<brevo-api-key>` |
| `BREVO_SENDER_EMAIL` | Brevo | Sender address verified in Brevo | `noreply@example.com` |
| `BREVO_SENDER_NAME` | Brevo | Sender display name | `TaskFlow AI` |
| `SMTP_HOST` | SMTP | Mail server. Setting it selects SMTP over Resend | `smtp.example.com` |
| `SMTP_PORT` | No | STARTTLS port. Default: `587` | `587` |
| `SMTP_USER` | SMTP | SMTP username | `user@example.com` |
| `SMTP_PASSWORD` | SMTP | SMTP or app password | `<smtp-password>` |
| `SMTP_FROM` | SMTP | From address | `user@example.com` |
| `RESEND_API_KEY` | Resend | Resend API key | `<resend-key>` |
| `RESEND_FROM` | Resend | From address | `TaskFlow AI <noreply@example.com>` |
 
**Email provider selection:** Brevo is used if any `BREVO_*` variable is set, and then all three are required. Otherwise SMTP is used if `SMTP_HOST` is set. Otherwise Resend is used. All three options need `FRONTEND_URL`.
 
Keep `.env` out of version control. It is already listed in `.gitignore`.
 
## Running the Project
 
### Option A: Docker Compose
 
Starts PostgreSQL and the API, using the values in `.env`:
 
```bash
docker compose up --build
```
 
Compose overrides `DATABASE_URL` so the API reaches the database container. Avoid characters such as `@`, `:` or `/` in `DB_PASSWORD`, because it is inserted into that URL unescaped.
 
### Option B: Local development
 
With the virtual environment active and PostgreSQL running:
 
```bash
uvicorn app.main:app --reload
```
 
### Start the frontend
 
Neither option serves the frontend. In a second terminal, from the repository root:
 
```bash
python -m http.server 5500 --bind 127.0.0.1 --directory frontend
```
 
| Service | URL |
|---|---|
| Frontend | <http://127.0.0.1:5500> |
| API | <http://127.0.0.1:8000> |
| Swagger UI | <http://127.0.0.1:8000/docs> |
| ReDoc | <http://127.0.0.1:8000/redoc> |
 
### Production
 
The Dockerfile runs the API with:
 
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```
 
To build and run the image by itself:
 
```bash
docker build -t taskflow-ai .
docker run --env-file .env -p 8000:8000 taskflow-ai
```
 
`DATABASE_URL` must point to a database the container can reach. Inside a container, `localhost` refers to the container itself.
 
To deploy your own copy:
 
1. Change the production URL in `frontend/js/api.js`. It currently points to the author's Render service for any hostname other than `localhost` or `127.0.0.1`.
2. Host the contents of `frontend/` on a static host.
3. Set `CORS_ORIGINS` and `FRONTEND_URL` on the backend to your frontend's address.
 
The repository contains no Render or Vercel configuration files, and the CI workflow runs tests only.
 
## API Documentation
 
Requests and responses use JSON. Routes marked **Auth** require `Authorization: Bearer <token>`.
 
### Authentication
 
| Method | Endpoint | Auth | Request | Success response |
|---|---|---|---|---|
| `GET` | `/` | No | None | `200` welcome message |
| `POST` | `/register` | No | `name`, `email`, `password` | `201` user |
| `POST` | `/login` | No | `email`, `password` | `200` `access_token`, `token_type` |
| `GET` | `/me` | Yes | None | `200` user |
| `POST` | `/forgot-password` | No | `email` | `200` `message`, the same whether or not the account exists |
| `POST` | `/reset-password` | No | `token`, `password` | `200` `message` |
 
Passwords must be at least 8 characters and at most 72 bytes. A user object contains `id`, `name`, `email` and `created_at`.
 
### Tasks
 
| Method | Endpoint | Auth | Request | Success response |
|---|---|---|---|---|
| `GET` | `/tasks` | Yes | Query: `priority` (optional) | `200` array of tasks |
| `GET` | `/tasks/{task_id}` | Yes | None | `200` task |
| `POST` | `/tasks` | Yes | `title`, `priority`, `description` | `201` task |
| `PUT` | `/tasks/{task_id}` | Yes | `title`, `priority`, `description` | `200` task |
| `PATCH` | `/tasks/{task_id}/complete` | Yes | None | `200` task |
| `PATCH` | `/tasks/{task_id}/reopen` | Yes | None | `200` task |
| `DELETE` | `/tasks/{task_id}` | Yes | None | `204` no content |
 
`title` is required (1 to 255 characters). `priority` is `low`, `medium` (default) or `high`. `description` is optional. `PUT` replaces all three fields, so an omitted `priority` or `description` is reset to its default.
 
```json
{
  "id": 1,
  "title": "Write docs",
  "description": null,
  "priority": "high",
  "status": "pending",
  "created_at": "2026-01-15T10:30:00",
  "updated_at": "2026-01-15T10:30:00"
}
```
 
### AI
 
All AI routes require authentication and share a limit of 20 requests per user per minute.
 
| Method | Endpoint | Request | Success response |
|---|---|---|---|
| `POST` | `/ai/chat` | `{"prompt": "..."}` | `{"response": "..."}` |
| `POST` | `/ai/coach` | Optional `{"query": "..."}` | `{"response": "..."}` |
| `POST` | `/ai/breakdown` | `{"title": "..."}` | `task_title`, `subtasks[]` |
| `POST` | `/ai/parse-task` | `{"text": "..."}` | `title`, `priority`, `description` |
| `GET` | `/ai/daily-summary` | Query: `force_refresh` (default `false`) | `{"response": "..."}` |
| `GET` | `/ai/weekly-report` | None | `{"response": "..."}` |
| `POST` | `/ai/search-intent` | `{"query": "..."}` | `priority`, `status`, `query` |
 
`/ai/parse-task` and `/ai/breakdown` return suggestions and do not save tasks. Each subtask has `title`, `priority` and `description`.
 
Example response from `/ai/breakdown` (content varies with the model):
 
```json
{
  "task_title": "Prepare for job interview",
  "subtasks": [
    {
      "title": "Research the company",
      "priority": "high",
      "description": "Review its products and recent news."
    }
  ]
}
```
 
### Errors
 
Errors return a `detail` field.
 
| Status | Meaning |
|---|---|
| `400` | Duplicate email, missing AI input, or invalid or expired reset request |
| `401` | Missing, invalid or expired token, or wrong sign-in details |
| `404` | Task not found, or owned by another user |
| `422` | Request validation failed |
| `429` | Rate limit reached, here or at the AI provider |
| `502` | AI provider failed or returned invalid breakdown or task data |
| `503` | AI or password reset email is not configured |
| `504` | AI provider timed out |
 
| Rate limit | Per |
|---|---|
| 5 sign-in attempts per minute | Email address |
| 3 reset requests per minute | Email address |
| 20 AI requests per minute | User |
 
## Database Setup
 
The API creates missing tables at startup. The database itself must already exist, except with Docker Compose, which creates it.
 
```mermaid
erDiagram
    users ||--o{ tasks : owns
    users ||--o{ password_reset_tokens : requests
    users {
        int id PK
        string name
        string email UK
        string hashed_password
        timestamp created_at
    }
    tasks {
        int id PK
        string title
        text description
        string priority
        string status
        timestamp created_at
        timestamp updated_at
        int user_id FK
    }
    password_reset_tokens {
        int id PK
        int user_id FK
        string token_hash UK
        timestamp created_at
        timestamp expires_at
        timestamp used_at
    }
```
 
Only a SHA-256 hash of each reset token is stored.
 
There is no migration tool. Startup does not alter existing tables, so schema changes to a populated database must be applied manually.
 
## Usage Guide
 
1. Open the frontend and create an account, then sign in.
2. Add a task with **+ New Task**, or use the quick-add field on the Task Board.
3. Switch between list and board views. Reopen completed tasks from the board.
4. Use the search box and filters to narrow the list.
5. Open the AI assistant with the sparkle button.
 
### Assistant commands
 
| Type this | Result |
|---|---|
| `breakdown: prepare for my job interview` | Suggests subtasks, each with an add button |
| `add task: finish the quarterly report` | Creates the task immediately |
| `create task: book the dentist` | Same as `add task:` |
| `search: unfinished high priority tasks` | Sets the dashboard filters |
| Any other message | Chat about your tasks |
 
The **Coach**, **Briefing** and **Report** buttons run the other AI tools. Each chat message is handled on its own, without earlier messages.
 
### Keyboard shortcuts
 
| Key | Action |
|---|---|
| `N` | New task |
| `/` | Focus search |
| `Esc` | Close dialogs, or leave a text field |
 
## Available Scripts
 
`package.json` defines no scripts. It lists `jsdom` as a dependency, but no file in the application or test suite uses it.
 
| Task | Command |
|---|---|
| Run the API with auto-reload | `uvicorn app.main:app --reload` |
| Serve the frontend | `python -m http.server 5500 --bind 127.0.0.1 --directory frontend` |
| Install test dependencies | `pip install -r requirements.txt -r requirements-dev.txt` |
| Run tests | `python -m pytest -q` |
| Run with Docker Compose | `docker compose up --build` |
| Stop Docker Compose | `docker compose down` |
 
Tests use a temporary SQLite database and do not need PostgreSQL. GitHub Actions runs them on every push and pull request.
 
## Troubleshooting
 
| Problem | Likely cause and fix |
|---|---|
| `DATABASE_URL environment variable is not set` | Create `.env` in the repository root and start the API from there |
| `SECRET_KEY environment variable is not set` | Add `SECRET_KEY` to `.env` |
| Database connection refused | Check that PostgreSQL is running and that the port is right (`5432` local, `5433` for the Compose database) |
| API exits when Compose first starts | The database may not be ready yet. The service is set to restart automatically |
| Database password rejected after changing `DB_PASSWORD` | The existing volume keeps the old password. Change it in PostgreSQL, or run `docker compose down -v`, which **deletes all data** |
| AI returns `503` | `OPENROUTER_API_KEY` is empty. Set it and restart |
| AI returns `502` | Check the key, the model ID and the API logs |
| Password reset returns `503` | Email settings are incomplete. The log names the missing variables |
| Reset email never arrives | Check the API logs, spam folder and sender verification. Only one link per account is created each minute |
| Browser reports a CORS error | Add the frontend's exact origin to `CORS_ORIGINS` and restart |
| Local frontend cannot reach the API | Open it through `localhost` or `127.0.0.1`, with the API on port `8000` |
 
## Known Limitations
 
- Rate limits and the daily briefing cache are held in memory. They reset on restart and are not shared between instances.
- The daily briefing is cached for the current UTC day. The app's Briefing button does not force a refresh after tasks change.
- The "weekly" report covers all of a user's tasks, not only the past seven days.
- Choosing a priority filter also limits the overview and analytics figures to that priority.
- After sign-in, the dashboard shows a display name taken from the email address, not the registered name.
- The notifications menu is a static placeholder.
- There are no refresh tokens or server-side sign-out. Signing out only removes the token from the browser.
 
## Future Improvements
 
These are suggestions and are **not implemented**.
 
- Add database migrations with Alembic.
- Move rate limits and caching to a shared store such as Redis.
- Limit the weekly report to a real seven-day window.
- Use `/me` to show the registered name.
- Add due dates, so that dates in task text become structured data.
- Add refresh tokens and token revocation.
- Add frontend tests.
 
## Contributing
 
1. Fork the repository and create a feature branch.
2. Follow [Installation and Setup](#installation-and-setup).
3. Keep AI logic in `services/ai/`.
4. Add tests for changed behaviour and run `python -m pytest -q`.
5. Open a pull request that explains the change and how you tested it.
 
## License
 
No license is specified. Without one, default copyright applies, so contact the author before reusing or redistributing the code.
 
## Author
 
**Parth Shiroya** · GitHub: [@shiroyaparth](https://github.com/shiroyaparth)
 
For questions or bug reports, [open an issue](https://github.com/shiroyaparth/smart-task-manager/issues).
