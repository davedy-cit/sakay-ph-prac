# Sakay.ph — Fresh Install Setup Guide (Windows + VS Code)
>
> **Project**: Sakay.ph — Isang App, Lahat ng Sakyan
> **Course**: CCS670 Object-Oriented Software Development
> **Target**: Fresh Windows desktop, VS Code as IDE
> **Last verified**: 28 November 2026
>
---

## 1. Prerequisites — Install These First

| Tool | Version (tested) | Install Method | Verify |
|------|------------------|----------------|--------|
| **Git** | 2.47+ | `winget install Git.Git` | `git --version` |
| **Python** | 3.14.9 | `winget install Python.Python.3.14` | `python --version` |
| **Node.js** | 22.x LTS | `winget install OpenJS.NodeJS.LTS` | `node --version` |
| **npm** | 10.x | Comes with Node | `npm --version` |
| **Docker Desktop** | 29.9+ | <https://www.docker.com/products/docker-desktop/> | `docker --version` |
| **VS Code** | 1.95+ | `winget install Microsoft.VisualStudioCode` | `code --version` |
| **MySQL Client (optional)** | 8.4 | `winget install Oracle.MySQL` | `mysql --version` |

> **One-liner (PowerShell Admin)**:
> ```powershell
> winget install Git.Git Python.Python.3.14 OpenJS.NodeJS.LTS Microsoft.VisualStudioCode
> # Then install Docker Desktop manually from the website
> ```

---

## 2. VS Code Extensions — Install These

Open VS Code → Extensions (`Ctrl+Shift+X`) → search and install:

### Required (Backend — Python/Django)
| Extension | ID | Why |
|-----------|----|-----|
| **Python** | `ms-python.python` | Core Python support, debugging, venv |
| **Pylance** | `ms-python.vscode-pylance` | Fast type checking, IntelliSense |
| **Django** | `batisteo.vscode-django` | Template syntax, runserver commands |
| **DRF (REST Framework)** | `albertjensen.drf-snippets` | Serializer/ViewSet snippets |
| **Ruff** | `charliermarsh.ruff` | Fast linting/formatting (replaces flake8/black) |
| **MySQL** | `cweijan.vscode-mysql-client2` | Browse DB, run queries in-editor |

### Required (Frontend — Vue/TypeScript)
| Extension | ID | Why |
|-----------|----|-----|
| **Vue Official** | `Vue.volar` | Vue 3 SFC support, TS, template IntelliSense |
| **Tailwind CSS IntelliSense** | `bradlc.vscode-tailwindcss` | Class autocomplete, hover docs |
| **ESLint** | `dbaeumer.vscode-eslint` | Lint on save |
| **Prettier** | `esbenp.prettier-vscode` | Format on save |

### Helpful Extras
| Extension | ID | Use Case |
|-----------|----|----------|
| **Docker** | `ms-azuretools.vscode-docker` | Manage containers, compose up/down |
| **REST Client** | `humao.rest-client` | Test API via `.http` files |
| **GitLens** | `eamodio.gitlens` | Git history, blame, compare |
| **Error Lens** | `usernamehw.errorlens` | Inline errors/warnings |
| **Thunder Client** | `rangav.vscode-thunder-client` | GUI API tester (alt to REST Client) |

---

## 3. Clone & Open the Repository

```powershell
# Pick a clean folder (no spaces in path recommended)
cd C:\Dev
git clone https://github.com/davedy-cit/sakay-ph-prac.git
cd sakay-ph-prac

# Open in VS Code
code .
```

> **If the remote URL differs**, check `PROGRESS.md` — it mentions `davedy-cit/sakay-ph-prac` on branch `main`.

---

## 4. Backend Setup (Django + DRF)

### 4.1 Create & Activate Virtual Environment

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

> **VS Code**: `Ctrl+Shift+P` → "Python: Select Interpreter" → choose `./backend/.venv/Scripts/python.exe`

### 4.2 Install Python Dependencies

```powershell
# Upgrade pip first
python -m pip install --upgrade pip

# Install dev requirements (includes ruff, pytest, drf-spectacular, etc.)
pip install -r requirements/dev.txt
```

**Expected**: ~56 packages, **no compiler invoked** (PyMySQL is pure Python).

### 4.3 Configure Environment Variables

```powershell
# Copy the example
copy ..\.env.example .env
```

Edit `.env` (or `.env.example` → `.env`) with your values:

```ini
# Django
DEBUG=True
SECRET_KEY=your-generated-secret-key-here  # Run: python -c "import secrets; print(secrets.token_urlsafe(50))"
ALLOWED_HOSTS=localhost,127.0.0.1

# MySQL (Docker container)
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3307
MYSQL_DATABASE=sakayph
MYSQL_USER=sakayph
MYSQL_PASSWORD=your-secure-password-here

# Redis (Docker container)
REDIS_HOST=127.0.0.1
REDIS_PORT=6379
REDIS_DB_CACHE=1
REDIS_DB_CHANNELS=0
```

> **Critical**: No `$` in `MYSQL_PASSWORD` — Docker Compose interpolates `$VAR`. Use alphanumerics only.

### 4.4 Start Docker Services (MySQL + Redis)

```powershell
cd ..
docker compose up -d
```

Verify:
```powershell
docker compose ps
# Should show: mysql (healthy), redis (healthy)

# Test MySQL connection
docker exec -it sakay-ph-mysql mysql -u sakayph -p
# Enter password from .env
```

> **Port Note**: Host MySQL (if installed) uses 3306 → Docker maps **3307:3306**.

### 4.5 Run Migrations & Seed Data

```powershell
cd backend
.\.venv\Scripts\Activate.ps1

# Apply all migrations (27 tables)
python manage.py migrate

# Seed reference data (ride modes, LGUs, platform config)
python manage.py seed_lookups

# Verify schema
python manage.py check
# Should output: "System check identified no issues (0 silenced)."
```

### 4.6 Create Superuser (Optional)

```powershell
python manage.py createsuperuser
# Phone: 09170000000 (or any valid PH format)
# Password: your choice
```

### 4.7 Run Development Server

```powershell
python manage.py runserver
```

**Verify**:
- API root: <http://127.0.0.1:8000/api/>
- Swagger UI: <http://127.0.0.1:8000/api/docs/>
- OpenAPI Schema: <http://127.0.0.1:8000/api/schema/>
- Admin: <http://127.0.0.1:8000/admin/>

---

## 5. Frontend Setup (Vue 3 + Vite + Tailwind 4)

### 5.1 Install Dependencies

```powershell
cd ..\frontend
npm install
```

**Expected**: ~380 packages.

### 5.2 Verify Tailwind 4 + Vite Config

Ensure `vite.config.ts` has:
```ts
import tailwindcss from '@tailwindcss/vite'
export default defineConfig({
  plugins: [vue(), tailwindcss()],
  // ...
})
```

And `src/style.css` (or `main.css`) has:
```css
@import "tailwindcss";
```

### 5.3 Run Dev Server

```powershell
npm run dev
```

**Verify**: <http://localhost:5173> (binds IPv6 loopback — use `localhost`, not `127.0.0.1`)

### 5.4 Build for Production

```powershell
npm run build
# Output in dist/
```

---

## 6. Running Tests (Backend)

### 6.1 Full Test Suite

```powershell
cd backend
.\.venv\Scripts\Activate.ps1

# Quick run (no coverage)
pytest -q --no-cov

# Full run with coverage
pytest --cov=apps --cov-report=term-missing --cov-report=html:htmlcov
```

**Expected (per PROGRESS.md)**: **326 tests passing at 88% coverage**

### 6.2 Run Specific Test Modules

```powershell
# Auth & core API
pytest tests/test_auth_api.py tests/test_core_api.py -v

# Feature tests
pytest tests/test_fare_calculator.py -v
pytest tests/test_matching_engine.py -v
pytest tests/test_ride_service.py -v
pytest tests/test_ride_chain.py -v
pytest tests/test_pakyawan_group.py -v
pytest tests/test_bagyo_mode.py -v
pytest tests/test_sos_bantay.py -v
pytest tests/test_payment_wallet_receipt.py -v
pytest tests/test_driver_payout.py -v
pytest tests/test_channels_tracking.py -v

# Contract tests (schema vs design)
pytest tests/test_schema_contract.py -v -m contract
```

### 6.3 Linting (Ruff)

```powershell
# Check
.\.venv\Scripts\ruff.exe check apps tests

# Auto-fix
.\.venv\Scripts\ruff.exe check apps tests --fix

# Format
.\.venv\Scripts\ruff.exe format apps tests
```

---

## 7. VS Code Debug Configurations

Create `.vscode/launch.json` in project root:

```json
{
  "version": "0.2.0",
  "configurations": [
    {
      "name": "Django: RunServer",
      "type": "python",
      "request": "launch",
      "module": "django",
      "args": ["runserver", "--noreload"],
      "django": true,
      "cwd": "${workspaceFolder}/backend",
      "envFile": "${workspaceFolder}/backend/.env",
      "console": "integratedTerminal"
    },
    {
      "name": "Django: Test Current File",
      "type": "python",
      "request": "launch",
      "module": "pytest",
      "args": ["${file}", "-v", "--no-cov"],
      "cwd": "${workspaceFolder}/backend",
      "envFile": "${workspaceFolder}/backend/.env",
      "console": "integratedTerminal"
    },
    {
      "name": "Django: All Tests",
      "type": "python",
      "request": "launch",
      "module": "pytest",
      "args": ["-q", "--no-cov"],
      "cwd": "${workspaceFolder}/backend",
      "envFile": "${workspaceFolder}/backend/.env",
      "console": "integratedTerminal"
    }
  ]
}
```

---

## 8. Common Issues & Fixes

| Symptom | Cause | Fix |
|---------|-------|-----|
| `ERROR 1045: Access denied` | Docker Compose interpolated `$` in password | Regenerate password **without `$`**; `docker compose down -v && docker compose up -d` |
| `mysqladmin: Unknown command` | Space after `-p` | Use `-p<password>` (no space) or bare `-p` for prompt |
| `UNIQUE constraint: RIDE_MODE.mode_code` | Fixture tries to create seeded data | Use `get_or_create` or fetch from DB in tests |
| `information_schema` errors in tests | Tests written for MySQL, running on SQLite | Run contract tests against MySQL: `DJANGO_SETTINGS_MODULE=config.settings pytest -m contract` |
| Vite dev server not reachable | Binds IPv6 only | Use `http://localhost:5173` (not `127.0.0.1`) |
| `Driver matching query does not exist` | User has DRIVER role but no Driver row | Register via API (`POST /api/auth/register/` with `role: "DRIVER"`) |
| `is_valid` schema error | Model property not declared in serializer | Add `is_valid = serializers.BooleanField(read_only=True)` |
| Ruff not found | Not installed in venv | `pip install -r requirements/dev.txt` |

---

## 9. Project Structure Quick Reference

```
ride-hailingSystem/
├── backend/
│   ├── apps/
│   │   ├── accounts/    # User, Passenger, Driver, Vehicle, Accreditation, LGUUnit
│   │   ├── core/        # Enums, constants, abstract models (UUIDModel, MoneyField)
│   │   ├── payments/    # Wallet, Payment, Receipt, FareShare, DriverPayout
│   │   ├── rides/       # Location, Ride, RideLeg, SurgePeriod, PakyawanGroup, etc.
│   │   └── safety/      # TrustedContact, SOSAlert, SOSNotification
│   ├── config/          # settings.py, urls.py, asgi.py, wsgi.py
│   ├── tests/           # 20 test modules (see §6.2)
│   └── manage.py
├── frontend/
│   ├── src/
│   │   ├── views/       # Home, Tracking, Payment, Driver screens
│   │   ├── stores/      # Pinia stores (auth, ride)
│   │   ├── components/  # BaseButton, BaseCard, ModeChip, StatusPill, BottomSheet
│   │   └── router/      # Role-based guards (passenger/driver)
│   └── package.json
├── steps/               # Phase 0–6 implementation guides
│   └── PROGRESS.md      # Living progress log
├── database/            # Schema docs, EER diagrams (PlantUML)
├── docker-compose.yml   # MySQL 8.4 + Redis 7
└── .env.example         # Environment template
```

---

## 10. Key API Endpoints (for Testing)

| Feature | Endpoint | Method | Auth |
|---------|----------|--------|------|
| **Auth** | `/api/auth/register/` | POST | Public |
|  | `/api/auth/login/` | POST | Public |
|  | `/api/auth/refresh/` | POST | Public |
|  | `/api/auth/me/` | GET | Bearer |
|  | `/api/auth/otp/request/` | POST | Public |
|  | `/api/auth/otp/verify/` | POST | Public |
| **Locations** | `/api/locations/` | GET/POST | Bearer |
|  | `/api/locations/{id}/` | GET/PATCH/DELETE | Bearer |
| **Ride Modes** | `/api/modes/` | GET | Bearer |
|  | `/api/modes/{code}/` | GET | Bearer |
| **LGUs** | `/api/lgus/` | GET | Bearer |
| **Driver Vehicles** | `/api/driver/vehicles/` | GET/POST | Driver |
| **Driver Accreditations** | `/api/driver/accreditations/` | GET/POST | Driver |
| **Rides** | `/api/rides/` | POST | Passenger |
|  | `/api/rides/{id}/` | GET | Party |
| **Pakyawan** | `/api/pakyawan/` | POST | Passenger |
| **SOS** | `/api/sos/` | POST | Passenger |
| **Surge** | `/api/surge/` | POST | Admin |
| **Payments** | `/api/payments/` | POST | Passenger |
| **Receipts** | `/api/receipts/{id}/` | GET | Party |
| **Payouts** | `/api/payouts/my/` | GET | Driver |
| **Tracking** | `WS /ws/tracking/{ride_id}/` | WebSocket | Party |

---

## 11. Useful Commands Cheat Sheet

```powershell
# Backend
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py runserver                 # Start API
python manage.py migrate                   # Apply migrations
python manage.py seed_lookups              # Seed reference data
python manage.py createsuperuser           # Admin user
python manage.py simulate_driver <ride_id> # Simulate driver movement
pytest -q --no-cov                         # Quick tests
pytest --cov=apps                          # Full coverage
.\.venv\Scripts\ruff.exe check apps tests  # Lint
.\.venv\Scripts\ruff.exe format apps tests # Format

# Frontend
cd frontend
npm run dev                                # Dev server
npm run build                              # Production build
npm run lint                               # ESLint
npm run format                             # Prettier

# Docker
docker compose up -d                       # Start MySQL + Redis
docker compose down                        # Stop
docker compose down -v                     # Stop + wipe volumes
docker compose logs -f mysql               # View MySQL logs
docker compose logs -f redis               # View Redis logs

# Database (via Docker)
docker exec -it sakay-ph-mysql mysql -u sakayph -p
# Inside MySQL:
SHOW TABLES;
SELECT * FROM RIDE_MODE;
SELECT * FROM PLATFORM_CONFIG;
```

---

## 12. Verification Checklist (Fresh Install)

- [ ] Git, Python 3.14, Node 22, Docker Desktop installed
- [ ] VS Code extensions installed (see §2)
- [ ] Repository cloned, opened in VS Code
- [ ] Backend `.venv` created, activated
- [ ] `pip install -r requirements/dev.txt` succeeded
- [ ] `.env` configured (no `$` in passwords)
- [ ] `docker compose up -d` → both containers healthy
- [ ] `python manage.py migrate` → 27 tables created
- [ ] `python manage.py seed_lookups` → ride modes, LGUs, config seeded
- [ ] `python manage.py check` → 0 issues
- [ ] `python manage.py runserver` → HTTP 200 at <http://127.0.0.1:8000>
- [ ] Swagger UI loads at <http://127.0.0.1:8000/api/docs/>
- [ ] Frontend `npm install` succeeded
- [ ] `npm run dev` → HTTP 200 at <http://localhost:5173>
- [ ] `pytest -q --no-cov` → tests pass (target: 326 passed)
- [ ] `ruff check apps tests` → clean

---

## 13. Next Steps After Setup

1. **Explore the API** — Walk through Swagger UI with a JWT token
2. **Run the test suite** — Understand each feature's test coverage
3. **Read `PROGRESS.md`** — Current status, blockers, decision log
4. **Review `steps/phase-3-backend-api/`** — Implementation guides for each feature
5. **Check `database/schema_listing.md`** — 27-table reference
6. **View EER diagrams** — `database/diagrams/eer_development.png` (27 entities)

---

## 14. Support & References

- **Course**: CCS670 Object-Oriented Software Development
- **Repo**: `davedy-cit/sakay-ph-prac` (branch `main`)
- **Progress Log**: `steps/PROGRESS.md` (source of truth)
- **Design Freeze**: `docs/plan/design-freeze.md` (13 limitations, 3 open questions)
- **Consistency Report**: `database/consistency_report.md` (design decisions D-01…D-69)

---

*Generated 28 November 2026 — Sakay.ph Setup Guide v1.0*
