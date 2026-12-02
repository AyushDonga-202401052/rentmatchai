# Non-Functional Testing

**Project:** RentMatch AI
**Tested by:** Naitik Chavda & Ayush Donga

## 1. What we tested

We tested the 18 non-functional requirements (NFR-01 to NFR-18) of the final RentMatchAI requirements list (functional and non-functional requirements, final version). Where a check is about a functional requirement (for example FR-04, role-based access), we say so.

Most checks run against the backend on our laptop. For HTTPS (NFR-05) and response time over the internet we also checked the deployed app with a few read-only requests. Usability and browser requirements need a person using the app, so they are left for GUI testing.

| Verdict | Meaning |
|---|---|
| **Pass** | measured or checked, and the requirement is met |
| **Partial** | part of the requirement is met, part is not or could not be checked |
| **Fail** | checked, and the requirement is not met |
| **Not verified** | we could not check it, and we say why |

## 2. Setup

| Item | Used |
|---|---|
| Backend | the project's FastAPI app under uvicorn (1 worker) on `http://127.0.0.1:8001` |
| Database | PostgreSQL 17 on the same laptop, separate database `rentmatch_nfr`, built with `alembic upgrade head` (all 7 migrations) |
| Test data | 4 users (2 landlords, 2 tenants) and 200 published properties in 10 Gandhinagar localities. For the scalability check we added more, up to 5,000 |
| AI / Maps / email | no Gemini, OpenAI, Google Maps or Resend key, so these run in their fallback mode |
| Machine | Windows 11, Python 3.12.10 |
| Deployed app | frontend `https://rentmatchai.vercel.app`, backend `https://rentmatchai.onrender.com` (the API address found in the frontend's JavaScript) |
| Scripts | [`run_nfr_checks.py`](../../backend/scripts/nfr/run_nfr_checks.py) (security, privacy, reliability, speed), [`scale_check.py`](../../backend/scripts/nfr/scale_check.py) (more listings), [`locustfile.py`](../../backend/scripts/nfr/locustfile.py) (load test, Locust 2.48.0) |

We used `127.0.0.1` and not `localhost`. On this Windows laptop the first request to `localhost` waits about 2 seconds while it tries IPv6 first (2,367 ms against 314 ms for `127.0.0.1`). That delay is on the client side, and at first it made our AI search timing look slow.

### How to run

```bash
cd backend
# backend/.env.local: DATABASE_URL of an EMPTY database, any SECRET_KEY, ENVIRONMENT=development
alembic upgrade head
uvicorn app.main:app --port 8001                                    # second terminal
python scripts/nfr/run_nfr_checks.py http://127.0.0.1:8001 ../docs/testing/results/nfr
python scripts/nfr/scale_check.py   http://127.0.0.1:8001 ../docs/testing/results/nfr
pip install locust==2.48.0
locust -f scripts/nfr/locustfile.py --host http://127.0.0.1:8001 --headless -u 20 -r 2 -t 2m --csv ../docs/testing/results/nfr/load-20 --html ../docs/testing/results/nfr/load-20.html
```

`run_nfr_checks.py` needs an empty database, because it adds its own users and listings. Delete `backend/.env.local` afterwards: Alembic reads it with priority, so `pytest` would otherwise build its schema in the NFR database.

## 3. Summary

| NFR | Requirement (short) | Verdict | Evidence |
|---|---|---|---|
| NFR-01 | API requests within 2 s | **Partial** | on our machine every endpoint p95 is under 0.5 s (5.1). On the deployed backend p95 is about 1.0–1.1 s, but the first request after the free Render server has been idle took **12.3 s** (5.4) |
| NFR-02 | recommendations within 5 s | **Partial** | AI search p95 24 ms with 200 listings and 420 ms with 5,000 listings, without an LLM (5.1, 5.3). With a real Gemini/OpenAI key: not measured |
| NFR-03 | passwords hashed securely | **Pass** | S-01 |
| NFR-04 | role-based authorization | **Pass** | protected routes refuse requests without a valid token (S-03 to S-05); only the owner can edit or delete a listing (S-06); OTP brute force is locked (S-11). In the app, listing pages and "add property" are shown only to landlords. Open item: the create-listing API itself does not check the role yet (S-07, issue #62) |
| NFR-05 | HTTPS / TLS | **Pass** | both frontend and backend use HTTPS with TLS 1.3, redirect `http://` to `https://`, and refuse TLS 1.0/1.1 on the backend. Only the frontend sends an HSTS header (5.4) |
| NFR-06 | validate and sanitize input | **Partial** | SQL injection has no effect (S-09); the frontend never renders user text as HTML (no `dangerouslySetInnerHTML` or `innerHTML`); user text is passed to the LLM as data (P-02). But listing values like rent 0 and min budget above max budget are not validated and give a 500 (S-12, DEF-02, DEF-03) |
| NFR-07 | failures do not corrupt data | **Pass** | requests refused by the database save nothing; a failed email rolls the OTP back; registration is one transaction; AI and question generation fall back instead of failing (R-01, R-02, and unit tests in section 4) |
| NFR-08 | 99% availability | **Partial** | within one session that does not go idle, the app stays available without any break. The backend runs on the free Render plan, which switches the backend off after a period of inactivity until the next request comes; that first request then takes about 12 s while the backend starts again (5.4) |
| NFR-09 | more users and listings without redesign | **Partial** | 50 users at once: 0 failures, p95 51 ms (5.2). Listing and filters stay at about 7 ms from 200 to 5,000 listings. AI search grows with the number of listings (20 ms to 420 ms) and returned **2,463 matches, about 1 MB, in one response** at 5,000 listings (5.3) |
| NFR-10 | easy-to-use interface | Pending GUI testing | will be updated after GUI testing |
| NFR-11 | clear feedback for success, validation errors and failures | **Partial** | backend messages are clear and specific (examples in 4.2). The DEF-02 and DEF-03 cases return only `Internal Server Error` (S-12, S-13); the team is fixing these and we will test them again after the fix. The UI part will be updated after GUI testing |
| NFR-12 | modular architecture | **Pass** | backend split into `api/`, `services/`, `schemas/`, `db/` and `core/`; all LLM calls in one module (C-03); 343 unit tests reach 93–98% coverage by testing each module on its own |
| NFR-13 | documentation of APIs, database and components | **Partial** | Swagger documents all 23 API paths (`/docs` returns 200); README has setup steps. `docs/rentmatch_ai_schema_reference.sql` describes only 8 of the 14 tables (missing: `rental_preferences`, `search_sessions`, `search_messages`, `password_reset_otps`, `email_verification_otps`, `saved_visit_questions`) |
| NFR-14 | works in modern browsers | Pending GUI testing | will be updated after GUI testing |
| NFR-15 | data consistency through constraints and transactions | **Pass** | foreign keys (a listing with an unknown owner is refused: `violates foreign key constraint "properties_owner_id_fkey"`), CHECK constraints (rent, type, budget), unique email (case-insensitive index), one commit per request |
| NFR-16 | access to personal information limited | **Partial** | each user sees only their own profile, saved questions and search history (S-08); tokens hold no personal data (S-03); no personal data is sent to the LLM (P-01); no keys in the code (C-01, C-02). But the shortlist is shared between accounts on the same browser (DEF-05, section 6) |
| NFR-17 | database backup and recovery | Not verified | the repository has no backup or restore procedure. The production database is on Supabase; whether its plan takes backups could not be checked from the code |
| NFR-18 | supports unit, integration and system testing | **Pass** | 343 backend tests (unit and API), mutation testing, and these NFR scripts all run on the code as it is |

**Totals (18):** 7 Pass, 8 Partial, 1 Not verified (NFR-17), 2 pending GUI testing (NFR-10, NFR-14).

## 4. Security, privacy and reliability checks

21 automated checks: 19 Pass, 1 Fail (S-12, being fixed by the team), and 1 open item (S-07, issue #62). Full output: [`results/nfr/nfr-checks.json`](results/nfr/nfr-checks.json).

### 4.1 Results

| ID | Requirement | Check | Result | What we saw |
|---|---|---|---|---|
| S-01 | NFR-03 | passwords stored as salted hashes | Pass | bcrypt (`$2b$`, cost 12); 4 users with the same password have 4 different hashes; the plain password is in none of them |
| S-02 | NFR-16 | login error does not tell if the email exists | Pass | wrong password and unknown email both give 400 "Incorrect email or password" |
| S-03 | NFR-04 | token expires and holds no personal data | Pass | token has only `sub` (user id) and `exp`; it expires after 60 min |
| S-04 | NFR-04 | changed or fake tokens refused | Pass | real token 200; changed signature, another user's id with the old signature, other secret, expired, `alg: none`, and HS512 with the real secret: all 401 |
| S-05 | NFR-04 | protected routes need a token | Pass | all 17 protected routes return 401 without a token |
| S-06 | NFR-04 | others cannot edit or delete a listing | Pass | other landlord: edit 403, delete 403; tenant: edit 403; listing unchanged |
| S-07 | NFR-04, FR-04 | only landlords create listings | Open item | in the app only landlords see the add-listing option; a direct `POST /properties/` with a tenant's token still returns 201 (DEF-01, issue #62) |
| S-08 | NFR-16 | saved questions and search history are private | Pass | tenant B sees 0 of A's saved questions and cannot delete them (404); A's search session gives 403 to B; B's "clear all" does not touch A's history |
| S-09 | NFR-06 | SQL injection has no effect | Pass | `' OR '1'='1`, `'; DROP TABLE users; --` and similar in the city filter, type filter, login email and history search: no 500, no extra rows, users table unchanged |
| S-10 | NFR-04 | CORS only for the frontend | Pass | `http://localhost:3000` allowed, `https://evil.example.com` gets no CORS header. Note: `main.py` also allows every `https://*.vercel.app` site, which includes other people's Vercel apps |
| S-11 | NFR-04 | OTP locked after wrong tries | Pass | after 5 wrong codes even the correct code is refused: "Too many failed verification attempts" |
| S-12 | NFR-06, NFR-11 | invalid input gives 422 | **Fail** | bad email and 7-character password: 422. Rent 0, type "castle", min budget above max budget: **500** (DEF-02, DEF-03) |
| S-13 | NFR-06, NFR-11 | a server error shows no internals | Pass | the 500 body is only `Internal Server Error`, no stack trace or SQL |
| C-01 | NFR-16 | no keys or passwords in the repository | Pass | 270 tracked files searched for Google, OpenAI and Resend keys, private keys and Supabase URLs with passwords: none; no `.env` file is tracked; `.env` is in `.gitignore` |
| C-02 | NFR-16 | frontend holds no secret key | Pass | the frontend uses only `NEXT_PUBLIC_API_BASE_URL` and `NEXT_PUBLIC_GOOGLE_CLIENT_ID`, which are public by design; no frontend file mentions Gemini, OpenAI or Resend |
| C-03 | NFR-12 | one AI module | Pass | only `services/ai_search.py` calls the Gemini/OpenAI URLs; `services/visit_questions.py` uses its `_call_llm` |
| R-01 | NFR-02, NFR-07 | AI search works without an LLM | Pass | 200 in 29 ms with 130 matches and a reply built from the data |
| R-02 | NFR-07, FR-22 | visit questions without an LLM | Pass | 200, 8 questions, all different |
| E-01 | FR-17 | same query, same ranking, with reasons | Pass | two runs of the same query gave the same 139 matches with the same scores; every match has at least one reason, e.g. 100% "Within ₹30,000 budget, 3 BHK match, Located near Kudasan, Matches: parking" |
| P-01 | NFR-16 | no personal details sent to the LLM | Pass | we captured the 3 prompts that would go to the LLM (understand query, write reply, visit questions) and searched them for the tenant's and owner's email, first name, phone and user id: none found |
| P-02 | NFR-06 | user text passed to the LLM as data | Pass | the query is wrapped in `<USER_QUERY>` tags and the prompt says to treat it only as data. We did not test whether a real model follows this |

### 4.2 Error messages (NFR-11)

Examples of what the backend returns: "Incorrect email or password", "New password must be at least 8 characters.", "Please wait 42s before requesting a new verification code.", "Too many failed verification attempts. Please request a new code.", "Not authorized to edit this property", "Could not reach Google to verify the sign-in. Please try again.". The only unclear case we found is the plain `Internal Server Error` for the inputs in DEF-02 and DEF-03.

### 4.3 Data safety on failure (NFR-07)

These come from the unit tests (see `unit-testing.md`) and were also seen in this run:

| Failure | Result |
|---|---|
| listing with rent 0, unknown type, latitude 95 (DEF-02) | 500, but nothing saved (`test_create_property_bad_values_never_get_saved`) |
| preferences with min budget above max (DEF-03) | 500, but nothing saved (`test_preferences_budget_min_above_max_is_not_saved`) |
| email service fails while sending a signup or reset code | 503, the new code is rolled back (`test_send_email_otp_when_email_fails_returns_503_and_saves_nothing`, `test_forgot_password_when_email_fails_returns_503`) |
| registration | user, role and "code used" are saved in one commit |
| no LLM, or the LLM times out (8 s) or returns bad data | rule-based fallback, 200 (R-01, R-02) |

## 5. Speed, load and scale

### 5.1 One user at a time (local)

Each endpoint was called 50 times in a row after one warm-up call (30 times for AI search). Full data: [`results/nfr/nfr-performance.json`](results/nfr/nfr-performance.json).

| Endpoint | NFR | Limit (ms) | p50 (ms) | p95 (ms) | max (ms) | Result |
|---|---|---:|---:|---:|---:|---|
| `POST /login` | 01 | 2,000 | 221.5 | 279.7 | 434.6 | Pass |
| `POST /register` (OTP already verified) | 01 | 2,000 | 262.7 | 402.6 | 429.2 | Pass |
| `GET /properties/?limit=100` | 01 | 2,000 | 5.0 | 7.8 | 8.7 | Pass |
| `GET /properties/` with city, type and budget filters | 01 | 2,000 | 3.6 | 7.0 | 10.5 | Pass |
| `GET /properties/{id}` | 01 | 2,000 | 1.9 | 2.6 | 3.0 | Pass |
| `GET /profile/` | 01 | 2,000 | 3.2 | 3.9 | 4.3 | Pass |
| `POST /ai-search/query` (recommendations, no LLM) | 02 | 5,000 | 20.1 | 23.6 | 25.7 | Pass |
| `GET /ai-search/history` | 01 | 2,000 | 3.7 | 4.4 | 4.9 | Pass |
| `POST /properties/{id}/visit-questions/generate` (no LLM) | 01 | 2,000 | 3.2 | 4.1 | 4.9 | Pass |

Login and registration take about 0.25 s because bcrypt is slow on purpose (cost 12).

### 5.2 Load test (local, Locust)

Simulated tenants log in once and then browse with 1–3 s between actions: listing page, filters, details, profile, AI search, history and visit questions. Each test ran for 2 minutes.

| Users | Requests | Failures | Requests/s | p50 (ms) | p95 (ms) | p99 (ms) | max (ms) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 20 | 1,197 | 0 | 10.1 | 7 | 41 | 240 | 267 |
| 50 | 2,989 | 0 | 25.0 | 9 | 51 | 230 | 370 |

Per endpoint at 50 users (p95 in ms): listing 19, filters 19, details 18, profile 19, history 24, visit questions 20, AI search 73, login 270. The p99 of about 230 ms in the totals comes from the login requests.

We did not load test the deployed backend: it is a shared free instance, and that would need the team's agreement first.

### 5.3 More listings (NFR-02, NFR-09)

We added listings in steps and timed the same requests at each step. Full data: [`results/nfr/nfr-scalability.json`](results/nfr/nfr-scalability.json).

| Listings | `GET /properties/?limit=100` p95 | filters p95 | AI search p95 |
|---:|---:|---:|---:|
| 200 | 11.3 ms | 4.9 ms | 20.5 ms |
| 1,000 | 7.9 ms | 6.5 ms | 120.2 ms |
| 5,000 | 6.8 ms | 7.6 ms | 420.4 ms |

The listing and filter endpoints stay flat because they page the results in the database. AI search loads and scores **every** published listing in Python, and since the "top 5" limit was removed it returns every match above 50%. At 5,000 listings one search returned 2,463 matches and a 1 MB response, and the same list is saved in `search_messages` for every search. It is still well within 5 s, but the time and the stored data grow with the number of listings. A limit on the number of returned matches, or paging, would fix this.

### 5.4 Deployed app (NFR-01, NFR-05, NFR-08)

Only read-only GET requests. Raw notes: [`results/nfr/deployed-checks.txt`](results/nfr/deployed-checks.txt).

| Check | Frontend (Vercel) | Backend (Render) |
|---|---|---|
| `http://` redirects to `https://` | yes (308) | yes (301) |
| TLS version | TLS 1.3 | TLS 1.3; TLS 1.0 and 1.1 refused |
| certificate | Google Trust Services, valid until 29 Jan 2027 | Google Trust Services, valid until 17 Feb 2027 |
| HSTS header | yes (`max-age=63072000; includeSubDomains; preload`) | no |
| response time | page 200 in 0.66 s | first request after idle: **12.3 s**; then 20 requests each: `/health` p95 1,145 ms, `/api/v1/properties/?limit=20` p95 1,035 ms |

The 12.3 s first response is the free Render instance waking up after being idle. While a session is active the backend stays up and answers in about 1 s; only the first request after an idle period is slow. This is why NFR-01 and NFR-08 are Partial.

## 6. Defect found

**DEF-05 – Shortlist is shared between accounts on the same browser (NFR-16, FR-21)**

- **Where:** `frontend/src/context/PropertyContext.tsx`
- **What:** the shortlist (wishlist) is saved in the browser under one fixed key, `localStorage['rentmatch-saved']`. The key does not include the user, and logging out does not clear it.
- **Effect:** if tenant A saves flats and logs out, and tenant B logs in on the same browser, B sees A's saved flats.
- **How found:** by reading the code. We have not reproduced it in a browser yet; that belongs to GUI testing.
- **Suggested fix:** save the shortlist per user (for example `rentmatch-saved-<userId>`) and clear it on logout, or keep it on the backend (the `saved_properties` table already exists).

Other open items, already reported from unit testing: DEF-01 (S-07, issue #62), and DEF-02 and DEF-03 (S-12, issue #64 for DEF-03), which the team is fixing. We will run the checks again after the fixes.

## 7. Not covered

- NFR-10, NFR-14 and the UI part of NFR-11: will be updated after GUI testing.
- NFR-08 (99% availability): we checked it within active sessions; a long-term uptime figure needs monitoring over days or weeks.
- NFR-17 (backup and recovery): depends on the Supabase settings, which we cannot see.
- Anything that needs a real Gemini/OpenAI key: real recommendation time, how a real model handles prompt injection, AI-written questions.
- Load testing of the deployed backend.

## 8. Raw results

| File | Contents |
|---|---|
| `results/nfr/nfr-checks.json` | the 21 checks with their evidence |
| `results/nfr/nfr-performance.json` | single-user timings for the 9 endpoints |
| `results/nfr/nfr-scalability.json` | timings at 200, 1,000 and 5,000 listings |
| `results/nfr/deployed-checks.txt` | HTTPS, TLS and response time checks on the deployed app |
| `results/nfr/load-20_stats.csv`, `load-50_stats.csv` | Locust results per endpoint |
| `results/nfr/load-20_stats_history.csv`, `load-50_stats_history.csv` | Locust results over time |
| `results/nfr/load-20.html`, `load-50.html` | Locust HTML reports with charts |
| `results/nfr/load-20-console.txt`, `load-50-console.txt` | Locust console summary |
