# RentMatchAI

<div align="center">
  <img src="./frontend/public/logo/rentmatch-logo.svg" alt="RentMatchAI logo" width="120">

  **AI-powered personalized rental assistant**

  Describe the home you want in plain language. RentMatchAI finds it, ranks it, explains why it fits, and tells you what to ask the landlord.

  ![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=for-the-badge&logo=next.js&logoColor=white)
  ![React](https://img.shields.io/badge/React-19-149ECA?style=for-the-badge&logo=react&logoColor=white)
  ![FastAPI](https://img.shields.io/badge/FastAPI-0.162-009688?style=for-the-badge&logo=fastapi&logoColor=white)
  ![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
  ![Supabase](https://img.shields.io/badge/Supabase-hosted_DB-3FCF8E?style=for-the-badge&logo=supabase&logoColor=white)
  ![Gemini](https://img.shields.io/badge/Gemini-LLM_%2B_embeddings-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)

  **Live app:** <https://rentmatchai.vercel.app> · **API:** <https://rentmatchai.onrender.com/docs>
</div>

---

## Table of contents

1. [Overview](#overview)
2. [Features](#features)
3. [How the AI search works](#how-the-ai-search-works)
4. [Architecture](#architecture)
5. [Tech stack](#tech-stack)
6. [Project structure](#project-structure)
7. [Getting started](#getting-started)
8. [Environment variables](#environment-variables)
9. [API reference](#api-reference)
10. [Database](#database)
11. [Testing](#testing)
12. [Deployment](#deployment)
13. [Documentation](#documentation)
14. [Known limitations](#known-limitations)
15. [Team](#team)
16. [Contributing](#contributing)
17. [License](#license)

---

## Overview

Most rental sites make you tick filters. RentMatchAI lets a tenant type something like:

> *"Furnished 2 BHK near DA-IICT under ₹18,000 with parking"*

The backend turns that sentence into structured filters, scores every candidate listing against them, blends in semantic similarity from text embeddings, and returns ranked **match cards** with the reasons for each score. For any property, it can also generate a checklist of **questions to ask the landlord** during a visit, skipping anything the listing already answers.

The project serves three kinds of user:

| Role | What they do |
| :--- | :--- |
| **Tenant** | Searches in natural language, browses and filters listings, shortlists and compares properties, saves visit questions, contacts landlords on WhatsApp |
| **Landlord** (property lister) | Creates, edits and deletes listings with categorized photos, and manages their own inventory from a dashboard |
| **Admin** | Views and removes users and listings |

Built for **IT314 Software Engineering** (Dhirubhai Ambani University, Autumn 2026–27). The default locality data is tuned for **Gandhinagar, Gujarat**, but the listing and search logic is not tied to one city.

---

## Features

### Accounts and security
- Registration and login for tenants and landlords, with role-based access control (tenant / landlord / admin).
- **Google sign-in** (Google Identity Services ID token, verified server-side).
- JWT access tokens (60 min) and refresh tokens (7 days), bcrypt password hashing, and a password policy.
- **Email OTP verification** at signup, plus **forgot-password** and **reset-password** by OTP (hashed OTPs, expiry, attempt limit, resend cooldown). Emails are sent through Resend: welcome, OTP, and password-changed notices.
- Landlords must provide a valid 10-digit WhatsApp/phone number before they can create listings.
- Profile editing, password change, and self-service **account deletion**.

### Property listings (landlords)
- Full CRUD with ownership checks. Status lifecycle: `draft` → `published` → `rented` → `archived`.
- Rent, deposit, bedrooms, bathrooms, furnishing, property type, address, pincode, availability date, and amenities.
- **Categorized photo upload** (Washroom, Hall, Kitchen, Outdoor, plus a thumbnail). Images are validated, resized, compressed to WebP (target ≈350 KB, 15 MB raw cap) and stored in the database.
- Landlord dashboard with grid and table views.

### Discovery (tenants)
- Public browse feed with pagination and filters: city, property type, min/max budget, amenities.
- Property detail page with grouped photo gallery ("See all photos"), specs, and landlord contact.
- **Shortlist** (wishlist) synced to the server, and a **side-by-side comparison** of two properties.
- One-tap **WhatsApp enquiry** with a pre-filled message.

### AI features
- **Natural-language search chat** (`/dashboard/ai-search`) with saved search history and session management.
- LLM-based query parsing (Gemini, falling back to OpenAI) with a **deterministic rule-based fallback**, so search still works with no API keys.
- **Explainable match scoring** with per-property reasons, distance notes, and relaxation suggestions when nothing matches.
- **Hybrid ranking:** rule score blended with embedding similarity.
- **Landlord visit-question generator** that is aware of the specific listing, with the ability to save and manage questions.
- Locality statistics and commute/distance estimates using curated Gandhinagar coordinates, with optional Google geocoding.

### Admin
- Paginated user and property tables, with confirmation-gated deletion (self-delete is blocked).

### UI
- Responsive layout (checked down to 320 px), light/dark theme, skeleton loaders, toast feedback, animated landing page.

---

## How the AI search works

```text
 "Furnished 2 BHK near DA-IICT under ₹18,000"
                    │
                    ▼
        ┌───────────────────────┐
        │ 1. Parse to filters   │  Gemini → OpenAI → rule-based fallback
        │    budget, BHK, area, │  (8 s timeout, JSON-validated by Pydantic)
        │    furnishing, type…  │
        └───────────┬───────────┘
                    ▼
        ┌───────────────────────┐
        │ 2. Candidate lookup   │  published listings + amenities
        └───────────┬───────────┘
                    ▼
        ┌───────────────────────┐
        │ 3. Rule-based score   │  location/landmark proximity (highest weight)
        │    (0–100)            │  > budget fit > BHK > furnishing > type > amenities
        └───────────┬───────────┘
                    ▼
        ┌───────────────────────┐
        │ 4. Semantic score     │  cosine similarity of query embedding vs stored
        │                       │  property embedding (gemini-embedding-001)
        └───────────┬───────────┘
                    ▼
        ┌───────────────────────┐
        │ 5. Hybrid ranking     │  constraint queries: 70% rules + 30% semantic
        │                       │  descriptive queries: 80% semantic + 20% rules
        └───────────┬───────────┘
                    ▼
     Ranked match cards + reasons + commute notes + assistant reply
```

Property embeddings are generated when listings are saved and can be backfilled for existing rows with `backend/scripts/backfill_embeddings.py`.

---

## Architecture

```text
┌──────────────────────────────┐
│  Browser (Tenant / Landlord  │
│  / Admin)                    │
└──────────────┬───────────────┘
               │ HTTPS
               ▼
┌──────────────────────────────┐        ┌────────────────────────────┐
│  Next.js 16 frontend         │        │  Google Identity Services  │
│  App Router · React 19 · TS  │◄──────►│  (sign-in ID token)        │
│  Tailwind 4 · AuthContext    │        └────────────────────────────┘
└──────────────┬───────────────┘
               │ REST / JSON  (/api/v1, Bearer JWT)
               ▼
┌──────────────────────────────────────────────────────────────────┐
│  FastAPI backend                                                 │
│  api/       auth · profile · properties · ai_search · admin      │
│  services/  ai_search · embeddings · visit_questions · email ·   │
│             images · account                                     │
│  core/      config · security (JWT, bcrypt, OTP) · database      │
└───────┬───────────────────┬───────────────────┬──────────────────┘
        │ SQLAlchemy 2      │ HTTPS             │ HTTPS
        ▼                   ▼                   ▼
┌───────────────┐   ┌───────────────────┐  ┌──────────────────┐
│ PostgreSQL    │   │ Gemini / OpenAI   │  │ Resend (email)   │
│ (Supabase)    │   │ Google Geocoding  │  │ Google OAuth     │
│ Alembic       │   │ (optional)        │  │ verification     │
└───────────────┘   └───────────────────┘  └──────────────────┘
```

The full design is in [`docs/diagrams/`](docs/diagrams) (system design, class, sequence, state and object diagrams).

---

## Tech stack

### Frontend

| Area | Technology |
| :--- | :--- |
| Framework | Next.js 16 (App Router), React 19, TypeScript 5 |
| Styling | Tailwind CSS v4, `tw-animate-css`, `class-variance-authority`, `tailwind-merge`, `clsx` |
| Components | shadcn/ui, Radix UI, Base UI, React Aria Components, Untitled UI icons, Lucide, Lightswind, Magic UI–style effects (globe, marquee, border beam, etc.) |
| Motion | `motion`, Lenis smooth scrolling |
| Forms / auth UI | `input-otp`, Google Identity Services button |
| State | React Context (`AuthContext`, `PropertyContext`) |
| Theming | `next-themes` |
| Tooling | ESLint 9 (`eslint-config-next`), npm or pnpm |

### Backend

| Area | Technology |
| :--- | :--- |
| Language / runtime | Python 3.11+ (tested on 3.12 and 3.13), Uvicorn (ASGI) |
| Framework | FastAPI, Pydantic v2, `pydantic-settings` |
| Database access | SQLAlchemy 2.x, Alembic migrations, `psycopg2` driver |
| Auth and security | PyJWT / `python-jose`, PassLib (bcrypt), OAuth2 Bearer, `google-auth` |
| Images | Pillow (WebP compression) |
| HTTP clients | `httpx` (LLM, embeddings, Resend), `requests` |
| Email | Resend REST API (template-based) |
| Testing | pytest, FastAPI TestClient, Locust, mutmut, Playwright |

### Data and AI

| Area | Technology |
| :--- | :--- |
| Database | PostgreSQL 16 (Supabase in production) |
| LLM (query parsing, replies, visit questions) | Google Gemini (`gemini-2.5-flash` default), OpenAI (`gpt-4o-mini` default) as fallback, deterministic rule-based fallback |
| Embeddings | Gemini `gemini-embedding-001`, stored as JSON on `properties.embedding`, cosine similarity computed in Python |
| Geocoding | Curated Gandhinagar landmark coordinates + Haversine distance; optional Google Geocoding API |

### Hosting

| Part | Service |
| :--- | :--- |
| Frontend | Vercel |
| Backend | Render (free plan) |
| Database | Supabase (PostgreSQL, session pooler) |

> **Note on earlier docs:** previous versions of this README listed LangChain, PostGIS, pgvector and the Google Maps JavaScript API. None of these are used in the current code. Embeddings are plain JSON columns, the LLM is called directly over HTTP, and distance is computed with Haversine. They are reasonable future upgrades (see [Known limitations](#known-limitations)).

---

## Project structure

```text
rentmatchai/
├── backend/
│   ├── alembic/                   # Migrations (0001 … 0010 + preference table)
│   ├── app/
│   │   ├── api/                   # auth, profile, properties, ai_search, admin, deps
│   │   ├── core/                  # config, database, security
│   │   ├── db/                    # SQLAlchemy models, base, session
│   │   ├── schemas/               # Pydantic request/response models
│   │   ├── services/              # ai_search, embeddings, visit_questions,
│   │   │                          # email, images, account
│   │   ├── create_admin.py        # Admin bootstrap CLI (see Known limitations)
│   │   └── main.py                # FastAPI app, CORS, routers, /health
│   ├── scripts/
│   │   ├── seed_listings.py       # Sample listings
│   │   ├── backfill_embeddings.py # Generate embeddings for existing listings
│   │   ├── gui/seed_gui_data.py   # Seed data for GUI tests
│   │   ├── functional/            # Functional test runner
│   │   ├── nfr/                   # Non-functional checks, Locust load test
│   │   └── mutation/              # mutmut helpers
│   ├── tests/                     # pytest suites
│   ├── .env.example
│   ├── requirements.txt
│   └── alembic.ini
├── frontend/
│   ├── public/                    # Logos, images, web manifest
│   └── src/
│       ├── app/                   # Routes (see below)
│       ├── components/            # auth, dashboard, property, layout, ui, feedback
│       ├── context/               # AuthContext, PropertyContext
│       ├── hooks/                 # toast, breakpoint, resize observer
│       ├── services/              # apiClient, auth, property, aiSearch, admin
│       └── constants/
├── tests/gui/                     # Playwright + pytest GUI tests
├── docs/                          # SRS, sprints, use cases, diagrams, test reports,
│                                  # privacy and terms, schema reference
├── .agents/                       # AI-assistant workflow rules
├── CHANGELOG.md
├── CONTRIBUTING.md
└── README.md
```

### Frontend routes

| Route | Purpose |
| :--- | :--- |
| `/` | Landing page |
| `/login`, `/signup`, `/register` | Authentication |
| `/dashboard` | Role-aware dashboard entry |
| `/dashboard/ai-search` | Natural-language search chat and history |
| `/dashboard/explore` | Browse and filter listings |
| `/dashboard/shortlist` | Saved properties |
| `/dashboard/compare` | Side-by-side property comparison |
| `/dashboard/properties` | Landlord's own listings |
| `/dashboard/tenant`, `/dashboard/landlord` | Role dashboards |
| `/dashboard/admin` | User and listing administration |
| `/properties/[id]` | Property detail |
| `/settings` | Account details, password, delete account |
| `/terms`, `/privacy` | Legal pages |

---

## Getting started

### Prerequisites

- [Git](https://git-scm.com/)
- [Python 3.11+](https://www.python.org/)
- [Node.js 20.9+](https://nodejs.org/) with npm or pnpm (required by Next.js 16)
- PostgreSQL 16, either local, in Docker, or a [Supabase](https://supabase.com/) project

### 1. Clone

```bash
git clone https://github.com/NiranjanD0/rentmatchai.git
cd rentmatchai
```

### 2. Database

Quickest local option (Docker):

```bash
docker run -d --name rentmatch-db \
  -e POSTGRES_USER=rentmatch -e POSTGRES_PASSWORD=rentmatch -e POSTGRES_DB=rentmatch \
  -p 5432:5432 postgres:16
```

For **Supabase**, copy the *Session pooler* connection string from *Project Settings → Database*, change the scheme to `postgresql+psycopg2://`, and append `?sslmode=require`. URL-encode special characters in the password.

### 3. Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                 # Windows: copy .env.example .env
# Edit .env: set DATABASE_URL and a real SECRET_KEY (see below)

alembic upgrade head                 # create all tables
uvicorn app.main:app --reload --port 8000
```

Generate a secret key:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

The API is now at <http://localhost:8000>, with Swagger UI at `/docs` and ReDoc at `/redoc`.

**Optional data setup**

```bash
python scripts/backfill_embeddings.py   # needs GEMINI_API_KEY; adds embeddings to listings
python scripts/gui/seed_gui_data.py     # 3 accounts + 12 Gandhinagar listings into an EMPTY db
```

`scripts/gui/seed_gui_data.py` creates test accounts with the shared password `GuiTest-Pass-2026`
(`gui.landlord@example.com`, `gui.tenant.a@example.com`, `gui.tenant.b@example.com`). Use them for local testing only.
Set `DATABASE_URL` in the command to point it at a throwaway database.

### 4. Frontend

```bash
cd frontend
npm install                          # or: pnpm install
cp .env.example .env.local
npm run dev
```

Open <http://localhost:3000>.

### 5. Creating an admin

Admins cannot self-register. `backend/app/create_admin.py` is meant to create one, but it currently imports modules that no longer exist (see [Known limitations](#known-limitations)). Until it is fixed, promote a registered user directly in the database:

```sql
INSERT INTO user_roles (user_id, role)
SELECT id, 'admin' FROM users WHERE email = 'you@example.com';
```

The `user_roles` table has the columns `user_id` and `role` (`tenant`, `landlord` or `admin`).

---

## Environment variables

### Backend (`backend/.env`)

| Variable | Required | Description |
| :--- | :---: | :--- |
| `DATABASE_URL` | ✅ | `postgresql+psycopg2://user:pass@host:5432/db`. `postgres://` and `postgresql://` are auto-converted |
| `SECRET_KEY` | ✅ | JWT signing key. Use a long random value in any shared environment |
| `JWT_ALGORITHM` | | Default `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | | Default `60` |
| `REFRESH_TOKEN_EXPIRE_DAYS` | | Default `7` |
| `ENVIRONMENT` | | `development` or `production` |
| `CORS_ORIGINS` | | Comma-separated allowed origins. `https://*.vercel.app` is also allowed by regex |
| `TEST_DATABASE_URL` | for tests | Separate database that pytest drops and recreates. Never point at real data |
| `GOOGLE_CLIENT_ID` | for Google login | Google OAuth Web client ID |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | for AI | LLM and embeddings (default model `gemini-2.5-flash`) |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | optional | Fallback LLM (default `gpt-4o-mini`) |
| `LLM_TIMEOUT_SECONDS` | | Default `8.0` |
| `GOOGLE_MAPS_API_KEY` | optional | Enables Google geocoding for places outside the curated list |
| `RESEND_API_KEY` | for email | Resend API key |
| `RESEND_FROM_EMAIL` | | Sender address |
| `RESEND_FORGET_OTP_TEMPLATE_ID`, `RESEND_WELCOME_TEMPLATE_ID`, `RESEND_EMAIL_OTP_TEMPLATE_ID`, `RESEND_PASSWORD_CHANGED_TEMPLATE_ID` | for email | Resend template IDs |
| `OTP_EXPIRE_MINUTES` | | Default `10` |
| `OTP_MAX_ATTEMPTS` | | Default `5` |
| `OTP_RESEND_COOLDOWN_SECONDS` | | Default `60` |

AI keys are optional: with none set, search falls back to the deterministic parser and rule-based scoring.

### Frontend (`frontend/.env.local`)

| Variable | Description |
| :--- | :--- |
| `NEXT_PUBLIC_API_BASE_URL` | Backend API prefix, e.g. `http://localhost:8000/api/v1` |
| `NEXT_PUBLIC_GOOGLE_CLIENT_ID` | Same Google OAuth Web client ID as the backend. Add your local and deployed origins as authorized JavaScript origins in Google Cloud Console |

Never commit `.env` or `.env.local`.

---

## API reference

All routes are under `/api/v1`. Interactive docs: `/docs`. Role shorthand: 🔓 public, 🔑 any logged-in user, 🏠 landlord, 🛡️ admin.

### Auth (`/api/v1`)

| Method | Path | Access | Description |
| :--- | :--- | :---: | :--- |
| POST | `/register` | 🔓 | Register a tenant or landlord |
| POST | `/login` | 🔓 | Email and password login, returns tokens |
| POST | `/google` | 🔓 | Sign in or sign up with a Google ID token |
| POST | `/logout` | 🔑 | End session (client discards tokens) |
| POST | `/send-email-otp` | 🔓 | Send signup email verification OTP |
| POST | `/verify-email-otp` | 🔓 | Verify signup OTP |
| POST | `/forgot-password` | 🔓 | Email a password-reset OTP |
| POST | `/verify-otp` | 🔓 | Verify a password-reset OTP |
| POST | `/reset-password` | 🔓 | Set a new password using a verified OTP |

### Profile (`/api/v1/profile`)

| Method | Path | Access | Description |
| :--- | :--- | :---: | :--- |
| GET | `/` | 🔑 | Current user profile |
| PUT | `/` | 🔑 | Update profile (name, phone) |
| DELETE | `/` | 🔑 | Delete own account |
| POST | `/change-password` | 🔑 | Change password (requires current password) |
| GET / PUT | `/preferences` | 🔑 | Read or replace rental preferences |

### Properties (`/api/v1/properties`)

| Method | Path | Access | Description |
| :--- | :--- | :---: | :--- |
| GET | `/` | 🔓 | List listings. Query: `skip`, `limit`, `city`, `property_type`, `budget_min`, `budget_max`, `status`, `amenities` |
| GET | `/{id}` | 🔓 | Property detail |
| GET | `/mine` | 🏠 | Current landlord's listings |
| POST | `/` | 🏠 | Create listing |
| PUT / PATCH | `/{id}` | 🏠 owner | Update listing |
| DELETE | `/{id}` | 🏠 owner | Delete listing |
| POST | `/thumbnail/upload` | 🏠 | Upload thumbnail (compressed to WebP) |
| POST | `/photos/upload` | 🏠 | Upload categorized photo |
| GET | `/shortlist` | 🔑 | IDs of shortlisted properties |
| POST | `/shortlist/sync` | 🔑 | Merge client shortlist into server |
| POST / DELETE | `/{id}/shortlist` | 🔑 | Add or remove from shortlist |
| POST | `/{id}/visit-questions/generate` | 🔑 | Generate landlord questions for a property |
| GET / POST | `/{id}/visit-questions/saved` | 🔑 | List or save questions |
| DELETE | `/{id}/visit-questions/saved/{question_id}` | 🔑 | Remove a saved question |

### AI search (`/api/v1/ai-search`)

| Method | Path | Access | Description |
| :--- | :--- | :---: | :--- |
| POST | `/query` | 🔑 | Run a natural-language search, returns ranked matches and assistant reply |
| GET | `/history` | 🔑 | List saved search sessions |
| POST | `/history` | 🔑 | Save a session |
| GET | `/history/{session_id}` | 🔑 | Session with its messages |
| DELETE | `/history/{session_id}` | 🔑 | Delete one session |
| DELETE | `/history` | 🔑 | Clear all history |

### Admin (`/api/v1/admin`)

| Method | Path | Access | Description |
| :--- | :--- | :---: | :--- |
| GET | `/users` | 🛡️ | Paginated user list |
| DELETE | `/users/{user_id}` | 🛡️ | Delete a user (not yourself) |
| GET | `/properties` | 🛡️ | Paginated property list |
| DELETE | `/properties/{property_id}` | 🛡️ | Delete a listing |

### Meta

| Method | Path | Description |
| :--- | :--- | :--- |
| GET | `/` | Service name and links |
| GET | `/health` | Database connectivity check (outside `/api/v1`) |

---

## Database

PostgreSQL schema managed by Alembic (`backend/alembic/versions/`).

| Table | Purpose |
| :--- | :--- |
| `users`, `user_roles` | Accounts and roles |
| `rental_preferences` | Tenant budget, locality and bedroom preferences |
| `properties` | Listings, with `status`, `furnishing_status`, `embedding` (JSON) and `embedding_model` |
| `property_images`, `uploaded_images` | Image records; compressed WebP stored as data URIs, with category |
| `amenities`, `property_amenities` | Amenity catalogue and links |
| `saved_properties` | Tenant shortlist |
| `saved_visit_questions`, `saved_questions` | Saved landlord questions |
| `search_sessions`, `search_messages` | AI search chat history |
| `password_reset_otps`, `email_verification_otps` | Hashed OTPs with expiry and attempt counts |

Constraints enforce valid property types, listing types, statuses and furnishing values, positive rent, and non-empty titles. See [`docs/schema.png`](docs/schema.png) and [`docs/rentmatch_ai_schema_reference.sql`](docs/rentmatch_ai_schema_reference.sql).

Common Alembic commands (run from `backend/`):

```bash
alembic upgrade head          # apply all migrations
alembic current               # show current revision
alembic revision --autogenerate -m "describe the change"
alembic check                 # confirm models and database match
alembic downgrade -1          # roll back one step (careful)
```

---

## Testing

The project has several layers of testing, documented in [`docs/testing/`](docs/testing).

| Layer | Location | How to run |
| :--- | :--- | :--- |
| Backend unit/API tests | `backend/tests/` | `cd backend && pytest -q` |
| Functional tests | `backend/scripts/functional/run_functional_tests.py` | See [`functional-testing.md`](docs/testing/functional-testing.md) |
| Non-functional (performance, security) | `backend/scripts/nfr/` (`run_nfr_checks.py`, `locustfile.py`, `scale_check.py`) | See [`non-functional-testing.md`](docs/testing/non-functional-testing.md) |
| Mutation testing | `backend/scripts/mutation/` (mutmut, needs Linux/macOS/WSL/Docker) | See [`mutation-testing.md`](docs/testing/mutation-testing.md) |
| GUI tests | `tests/gui/` (Playwright + pytest) | See [`gui-testing.md`](docs/testing/gui-testing.md) |
| Frontend lint | `frontend/` | `npm run lint` |

Backend tests need a PostgreSQL instance and a separate `TEST_DATABASE_URL`. The test database is dropped and rebuilt from the Alembic migrations on each run, so **never point it at real data**.

GUI tests need the backend on `127.0.0.1:8001` using the `rentmatch_gui` database and the frontend on `localhost:3000` with `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8001/api/v1`. The setup is described at the top of `tests/gui/conftest.py`.

> ⚠️ The committed `backend/tests/conftest.py` still imports `hash_password` and `app.models.user`, which no longer exist, so `pytest` does not start until that is fixed. See [Known limitations](#known-limitations).

---

## Deployment

| Component | Platform | Notes |
| :--- | :--- | :--- |
| Frontend | **Vercel** | Set `NEXT_PUBLIC_API_BASE_URL` and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` in Project Settings |
| Backend | **Render** | Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Set all backend env vars. Run `alembic upgrade head` on release |
| Database | **Supabase** | Use the Session pooler URL with `?sslmode=require` |

Release checklist:

1. Set a strong, unique `SECRET_KEY` and set `ENVIRONMENT=production`.
2. Add the deployed frontend URL to `CORS_ORIGINS` and to the Google OAuth authorized origins.
3. Run `alembic upgrade head` against the production database.
4. Confirm `GET /health` returns `{"status": "ok", "database": "ok"}`.
5. Smoke test: register, log in, create a listing, run an AI search.

The free Render plan sleeps after inactivity, so the first request after an idle period can take around 12 seconds.

---

## Documentation

| Document | Description |
| :--- | :--- |
| [`docs/Requirements.md`](docs/Requirements.md) | Functional and non-functional requirements (FR-01…FR-25, NFR-01…NFR-18) |
| [`docs/Sprints.md`](docs/Sprints.md) | Six-sprint plan |
| [`docs/USE_CASES_AND_USER_STORIES.md`](docs/USE_CASES_AND_USER_STORIES.md) | Use cases and user stories |
| [`docs/diagrams/`](docs/diagrams) | System design, class, sequence, state and object diagrams (PDF) |
| [`docs/testing/`](docs/testing) | Backend, frontend, functional, GUI, mutation, non-functional and Google-login test reports |
| [`docs/PRIVACY.md`](docs/PRIVACY.md), [`docs/TERMS.md`](docs/TERMS.md) | Privacy policy and terms of service |
| [`CHANGELOG.md`](CHANGELOG.md) | Release history |
| [`CONTRIBUTING.md`](CONTRIBUTING.md) | Contribution workflow |

---

## Known limitations

These are documented honestly so that reviewers and contributors know what to expect.

- **`create_admin.py` and `backend/tests/conftest.py` are out of date.** Both import `hash_password` and `app.models.user`; the current names are `get_password_hash` and `app.db.models`. The fix is small, and until it lands the admin CLI and the repository's `pytest` suite fail on import.
- **`scripts/seed_listings.py` is stale.** It expects a `user@example.com` account and seeds US cities. Use `scripts/gui/seed_gui_data.py` for Gandhinagar demo data.
- **`backend/README.md` describes Sprint 1 only** (auth and users). This root README supersedes it.
- **Demo users in `frontend/src/constants/initialData.ts`** (`lister@rentmatch.ai`, `tenant@rentmatch.ai`) are front-end fixtures, not accounts created by any backend seed script.
- **Images are stored in PostgreSQL** as base64 WebP data URIs. This is simple but will not scale well; object storage (Supabase Storage or S3) is the natural next step.
- **Embeddings are JSON columns** with similarity computed in Python. This is fine for hundreds of listings; `pgvector` would be needed for large catalogs.
- **Validation gaps** noted in the test reports (for example rent of 0 or min budget above max budget can return a 500 instead of 422). See `docs/testing/non-functional-testing.md`.
- **CORS** allows every `https://*.vercel.app` origin. Tighten this for production.
- **Cold starts and backups:** the free Render tier sleeps when idle, and no backup/restore procedure is documented in the repo (NFR-17).
- **Distance and commute** use straight-line (Haversine) estimates and a curated Gandhinagar landmark list, not live routing.

---

## Team

**Group 7 · IT314 Software Engineering · Dhirubhai Ambani University**

| Student ID | Name |
| :--- | :--- |
| 202401011 | Akshay Das |
| 202401027 | Bhalani Tasvi Vijay |
| 202401034 | Bhuva Shyam Vikrambhai |
| 202401037 | Chavda Naitik Arjunbhai |
| 202401042 | Dangi Niranjan Rajubhai |
| 202401049 | Dharmesh Upadhyay |
| 202401052 | Donga Ayush Lalitbhai |
| 202401069 | Hitansh |
| 202401071 | Jadeja Yashrajsinh Dhvjvandansinh |

---

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md). In short:

- Never commit directly to `main`. Use `feat/…`, `fix/…`, `docs/…`, `chore/…` or `test/…` branches.
- Use [Conventional Commits](https://www.conventionalcommits.org/), for example `feat(property): add amenity filter`.
- Keep pull requests focused (ideally under 300 changed lines) and add or update tests.
- Use shadcn/ui components for new UI, and avoid mock data.

---

## License

Developed for academic purposes as part of the IT314 Software Engineering course. No open-source license has been applied; contact the team before reusing the code.
