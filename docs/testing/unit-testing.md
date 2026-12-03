**Project:** RentMatch AI
**Tested by:** Naitik Chavda & Ayush Donga

# Unit Testing

## What was tested

Two parts of the project:

- Backend: all Python code under `backend/app`, tests in `backend/unit_tests`
- Frontend: all TypeScript code under `frontend/src` and `frontend/lib`, tests in `frontend/unit-tests`

The aim was to run every line and every branch. We came close but did not reach 100% for either part.

# Backend

## White box method

We read the source code first and wrote tests from its structure, not from the requirements.

- Statement coverage: every line should run at least once.
- Branch coverage: every `if`, loop and `except` path should be taken both ways where possible.
- After each run, the coverage report showed the lines and branches not yet reached, and we added tests for them.
- Inputs at the edges of a condition were used where the code compares values, for example password length 7, 8 and 73.

Examples of how paths in the code map to test inputs:

| Code | Paths in the code | Inputs used | Test |
|---|---|---|---|
| `validate_password_policy` | too short, too long, accepted | 0, 7, 8, 72 and 73 characters | test_password_length_limits |
| `_format_inr` | up to 3 digits, longer numbers with Indian commas | 500, 15000, 12345678 | test_small_helpers |
| `_score_property`, budget part | within, slightly above, far above the maximum | rent 10000 with maximum 12000, 9000, 5000 | test_score_budget_and_rooms |
| `login` | success, wrong password, unknown email, inactive user | one request for each | test_login_and_logout |
| `format_history_metadata` | each time group and label | 5 seconds to 30 days old | test_history_labels |

## Tools and method

- pytest 9.1.1, pytest-cov 7.1.0, coverage 7.18.0, Python 3.13
- A local PostgreSQL database that is created again for each run. The tables come from the project's Alembic migrations.
- Email, Gemini, OpenAI, Google Maps and Google sign-in are replaced with stand-ins, so no outside service is called.
- Helper functions are called directly. Route code is tested through FastAPI's test client with the real local database, so those tests also cover how the route and the database work together.
- Application code was not changed.

## How to run

From the `backend` folder, with PostgreSQL running and no `.env.local` file:

```
pip install -r requirements.txt pytest pytest-cov
pytest -c unit_tests/pytest.ini unit_tests --cov=app --cov-branch --cov-config=unit_tests/.coveragerc --cov-report=term-missing
```

The default database is `rentmatch_unit_test` for user `rentmatch` with password `rentmatch` on `127.0.0.1:5432`. The user needs permission to create databases. Another database can be given in `UNIT_DATABASE_URL`. Its name must end with `_test` because it is deleted and created again.

## Results

370 tests: 363 passed, 7 expected failures (known defects), 0 unexpected failures.

| Test file | Area | Tests |
|---|---|---|
| test_core.py | Security, settings, database, app start, create_admin | 13 |
| test_services.py | Email, embeddings, images | 17 |
| test_auth_profile_admin.py | Sign up, login, Google sign-in, password reset, profile, admin | 23 |
| test_properties.py | Listings, photos, shortlist, saved visit questions | 10 |
| test_ai_search.py | Query reading, scoring, replies, search history | 51 |
| test_visit_questions.py | Visit question generation | 6 |
| test_account_and_location.py | Account removal, admin delete actions, location rules of the AI search | 36 |
| test_boundaries.py | Edge values for input rules and query words, who may call which route, known defects | 214 |

## Coverage

| Measure | Lines | Branches | Total |
|---|---|---|---|
| With the exclusions listed below | 2664 of 2665 | 861 of 864 | 99% |
| Without any exclusion | 2666 of 2670 | 862 of 872 | 99% |

Not covered even with exclusions: line 1221 and three branches (519, 652) in `services/ai_search.py`. Coverage is not 100%.

### Excluded code

We could not find any input that reaches the code below, so it is excluded in `unit_tests/.coveragerc`.

| File | Code | Why it cannot be reached |
|---|---|---|
| services/ai_search.py | `if rest:` (false side) | The number has more than 3 digits here, so `rest` is never empty |
| services/ai_search.py | `elif currency_match.group(3):` (false side) | A match always fills group 1 or group 3 |
| services/ai_search.py | `if not parsed.localities:` (false side) | The outer condition already needs the list to be empty |
| services/ai_search.py | `if not reasons:` (false side) | No reason is added when no filter was scored |
| services/images.py | quality loop ending normally, and the `raise ValueError(...)` after it | The last quality value always returns |
| services/visit_questions.py | `if key in seen:` | All built-in questions are different |
| services/visit_questions.py | `if len(questions) < 3:` | At least six built-in questions are always added |

These are small clean-up points for the developers. They are not user-facing faults.

### Note on admin.py

`app/api/admin.py` defines `delete_user` and `delete_property` twice. The routes use the first copy, so the second copy is never used by the app. The tests call it directly to run it. One copy should be removed.

### Note on create_admin.py

`app/create_admin.py` cannot be imported as it is (DEF-04). To test its own logic, the tests supply stand-ins for the missing names. Its 100% coverage does not mean the script works. It does not.

## Defects

| ID | Problem | Seen in | Status |
|---|---|---|---|
| DEF-04 | `create_admin.py` imports a module and a function that do not exist, so an admin cannot be created with it | test_create_admin_cannot_be_imported_as_it_is (passes while the defect is present) | Open |
| DEF-07 | Visitors can list and open draft and archived listings | test_def07_... (4 expected failures) | Open |
| DEF-08 | The token still works after logout | test_def08_token_stops_working_after_logout (expected failure) | Open |
| DEF-09 | The register reply has `role: null` | test_def09_register_reply_has_the_role (expected failure) | Open |
| DEF-10 | Searching "flat with ac" marks a property whose only amenity is "Terrace" as matching air conditioning, because the short word "ac" is found inside "terrace" | test_def10_air_conditioning_search_must_not_match_a_terrace (expected failure) | Open |

DEF-10 fix idea: match short words such as "ac" only as whole words, in amenity names as well as in the description.

## Limits

- Full coverage shows that the code was run. It does not show that there are no defects.
- Replies from real outside services were not checked.
- The older tests in `backend/tests` were not used or changed. Running them together fails because their `conftest.py` imports `hash_password`, which does not exist.

## Raw results

- `results/unit/unit-coverage.txt` (test list and coverage with exclusions)
- `results/unit/unit-coverage-without-exclusions.txt`
- `results/unit/unit-junit.xml`

# Frontend

## Tools and method

- Vitest 3, React Testing Library, jsdom, V8 coverage, Node 22
- White box: we read the components and wrote tests for their conditions, then used the coverage report to find what was not reached.
- The server (`fetch`), Next.js routing, links, images and fonts, the drawing canvas and the globe library are replaced with stand-ins.
- Application code was not changed. `package.json` got the test tools and two scripts, and the lock files were updated.

## How to run

From the `frontend` folder:

```
pnpm install
pnpm test:coverage
```

## Results

590 tests in 14 files: 590 passed. One of them is an expected failure for a known defect.

| Measure | Covered |
|---|---|
| Lines | 18435 of 18538 (99.44%) |
| Branches | 93.45% |
| Functions | 93.27% |

Coverage is not 100%.

## What is not covered

103 lines in 20 files were not run. The files with the most:

| File | Lines not run |
|---|---|
| src/app/dashboard/admin/page.tsx | 32 |
| src/app/settings/page.tsx | 13 |
| src/services/adminService.ts | 10 |
| src/app/dashboard/ai-search/page.tsx | 6 |
| src/context/AuthContext.tsx | 5 |
| src/hooks/use-toast.tsx | 5 |
| src/services/authService.ts | 5 |
| src/app/RootClientLayout.tsx | 4 |

Most of these are in screens that changed recently (admin, settings, delete window) and in small fallback paths. Many branches that were not taken are default values for missing data.

## Defects

| ID | Problem | Seen in | Status |
|---|---|---|---|
| DEF-11 | On the Explore page, if the amenity filter request fails, the page keeps sending the same request again and again until the server succeeds. In Chrome, one click led to 41 requests when we made the first 40 fail | flows2.test.tsx (expected failure) | Open |
| DEF-12 | Searching by pincode on the Explore page found nothing | flows5.test.tsx | Fixed. The test now passes normally |

DEF-11 was also reproduced in Chrome. In the test results its expected failure shows as passed because Vitest counts it as a pass.

## Limits

- Many screen tests only type into every field and click every control to check that nothing crashes. They run the code but check little. The behaviour checks are mainly in the service, form and search tests.
- Console errors and warnings are hidden in many screen tests.
- The landlord dashboard table view cannot be opened by a user because its view switch is never called. `forced.test.tsx` forces the state to draw it, and also draws a loading placeholder.
- jsdom reports a "missing isRowHeader column" error for the My Properties tables. This one message is filtered out. The page worked in Chrome.
- Some tests wait for page transition animations. On a slow or busy computer they can fail.
- `pnpm build` was not verified: our test machine could not download the Google Fonts. The type check passed.

## Raw results

- `results/unit/frontend-coverage.txt`
- `results/unit/frontend-junit.xml`
