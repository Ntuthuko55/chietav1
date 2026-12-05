# Development

Use Node.js 22.12 or later with npm and Python 3.11 or later. Run each service in a separate terminal from the repository root. Keep the specified ports so the development links and tests can use the same addresses.

## Windows PowerShell

```powershell
# Terminal 1
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip setuptools
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
# Copy .env.example to .env and set DATABASE_URL to a rotated development PostgreSQL credential.
# Set CHIETA_SEED_ENABLED=true in .env before running the one-time seed command.
# Generate a Fernet key and put it in CHIETA_MFA_ENCRYPTION_KEY in backend/.env:
.\.venv\Scripts\python.exe -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.scripts.seed_dev
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Keep `backend/.env` out of version control. `DATABASE_URL` must point to PostgreSQL. `CHIETA_MFA_ENCRYPTION_KEY` must be a stable Fernet key; changing it makes existing encrypted authenticator secrets unreadable. Do not use the database credential pasted into the chat: rotate it in Supabase first and enter the replacement only in the ignored local `.env` file. The application does not connect until this configuration is supplied.

The seed command creates synthetic accounts, role/permission rows, development draft onboarding policies, and reporting periods. It prompts for a unique password for each account unless run with the reference-only option. After seeding, set `CHIETA_SEED_ENABLED=false`. Development sign-in is disabled in staging and production. No account should use a real staff password.

Phase 3 also uses the same reference-only seed for catalogue categories and development mapping metadata. The seeded synthetic purpose is not permission to use operational data. Set `CHIETA_CLAMAV_HOST` to an approved ClamAV service before attempting an upload; scanner unavailability never marks a file as safe. Schedule `python -m app.scripts.cleanup_catalogue` daily to remove expired upload objects, expire authorisations and create in-app reminders. S3-compatible storage is optional; private local storage is the development default.

An optional local PostgreSQL service is defined in `backend/compose.yml`. Set a strong `LOCAL_POSTGRES_PASSWORD` in the process environment, start it from `backend` with `docker compose up -d`, and use its local PostgreSQL URL for `DATABASE_URL`. Do not commit or paste that password.

```powershell
# Terminal 2
cd frontend
npm.cmd ci
npm.cmd run dev
```

```powershell
# Terminal 3, after npm ci
cd frontend
npm.cmd run storybook
```

If `python` is missing from PATH, try `py -3.11 -m venv .venv` or use the installed executable’s full path. For Python 3.11 in the default per-user location, use the following command from `backend`. The virtual-environment commands above work without a PowerShell activation script.

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" -m venv .venv
```

## macOS and Linux

```bash
# Terminal 1
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip setuptools
.venv/bin/python -m pip install -r requirements-dev.txt
# Copy .env.example to .env; set DATABASE_URL to a rotated development PostgreSQL URL.
# Generate a key for CHIETA_MFA_ENCRYPTION_KEY:
.venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# Set CHIETA_SEED_ENABLED=true in .env before the one-time seed command.
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m app.scripts.seed_dev
# Set CHIETA_SEED_ENABLED=false after seeding.
.venv/bin/python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

```bash
# Terminal 2
cd frontend
npm ci
npm run dev
```

```bash
# Terminal 3, after npm ci
cd frontend
npm run storybook
```

Open the [Data Lab](http://localhost:5173), [API docs](http://localhost:8000/docs) and [Storybook](http://localhost:6006). The local API serves the identity screens and protected shell; OIDC requires CHIETA's provider settings. Public status and health do not require a database, while identity and application APIs do.

## Environment

The defaults support the local setup above. Copy the relevant `.env.example` to `.env` in the corresponding application directory when overriding settings. Run each application from its own directory so its tools load the intended file.

| Frontend variable    | Local value                  | Use                               |
| -------------------- | ---------------------------- | --------------------------------- |
| `VITE_API_BASE_URL`  | `/api/v1`                    | Base URL consumed by the browser  |
| `DEV_API_TARGET`     | `http://127.0.0.1:8000`      | FastAPI target for the Vite proxy |
| `VITE_API_DOCS_URL`  | `http://localhost:8000/docs` | Development API link              |
| `VITE_STORYBOOK_URL` | `http://localhost:6006`      | Development Storybook link        |

Vite exposes `VITE_` variables to browser code, so keep these values public. Configure backend settings using `backend/.env.example`. The Vite proxy is for local development. A build deployed elsewhere needs an API base URL or a host configured to pass `/api/v1` through to FastAPI.

## Troubleshooting

- If `/dev/status` shows **Backend unavailable**, open [API health](http://localhost:8000/api/v1/health) directly and check the FastAPI terminal. Start or restart FastAPI and retry from the page.
- If health succeeds directly but the browser still reports an error, check `DEV_API_TARGET` and restart Vite. For a cross-origin API URL, check the exact frontend origin in the backend CORS configuration.
- If a port is already in use, identify the process using it or configure the affected service, proxy, links and tests together.
- For verification commands, see [Testing](../testing/README.md). Update the generated API contract as described in the [API guide](../api/README.md).
