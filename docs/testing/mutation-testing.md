# Mutation Testing – Backend

**Project:** RentMatch AI
**Tested by:** Naitik Chavda & Ayush Donga

## 1. Why mutation testing

Coverage only says a line was run. It does not say a test would notice if that line were wrong. Mutation testing checks this: a tool makes one small change to the code (a *mutant*), for example `>=` to `>`, `True` to `False` or a removed argument, and runs the tests again.

| Result | Meaning |
|---|---|
| **Killed** | at least one test failed, so the tests noticed the change |
| **Survived** | all tests still passed, so either a test is missing, or the change makes no visible difference |

**Mutation score = (killed + timeout) / total × 100%.** There were no timeouts in the final run.

## 2. Setup

| Item | Used |
|---|---|
| Tool | mutmut 3.10.0 |
| Where | Docker Desktop on Windows, Linux container `python:3.12-slim`. mutmut 3 uses `fork()`, which native Windows does not have, so it has to run on Linux, macOS, WSL or in a container |
| Database | PostgreSQL 17 in a second container (`postgres:17`) on the same Docker network |
| Code mutated | `backend/app/` (`create_admin.py` left out because it cannot be imported: it still imports `hash_password` and `app.models.user`, which no longer exist (DEF-04)) |
| Parallel runs | 6 |
| Time | about 5.5 minutes for 2,098 mutants (6.45 mutants per second) |
| Config | [`backend/scripts/mutation/mutmut-setup.cfg`](../../backend/scripts/mutation/mutmut-setup.cfg) |

We copied the backend folder into the container, so the tool never changed the real project files.

Before mutating anything we ran the full test suite on the unmodified code inside the container: 334 passed, 9 xfailed, 0 failed, the same as on Windows.

**One database per test run.** mutmut runs several test processes at the same time. In our first try they all used the same test database (`rentmatch_test_<pid>`, where the pid was fixed once in the parent process) and broke each other's tables. Many mutants were counted as "killed" only because of database errors, not because a test caught them. The PostgreSQL log of that run showed errors such as `relation "users" does not exist`, `database "rentmatch_test_440" does not exist` and `duplicate key value violates unique constraint "pg_type_typname_nsp_index"`. That run reported 2,064 killed, 2 timeout and 32 survived (98.5%). We did not use it. Its raw output was not kept.

We changed `conftest.py` so the database name is worked out inside each test process when mutmut is running (`MUTANT_UNDER_TEST` is set), and the database is dropped at the end. In the two later runs the PostgreSQL log has no errors apart from the CHECK-constraint errors that the DEF-02 and DEF-03 tests cause on purpose. This tells us the killed mutants were not killed by database problems. We did not check each killed mutant's failing test one by one.

### How to run

From the `backend` folder of this branch:

```bash
docker network create mutnet
docker run -d --name mut-pg --network mutnet -e POSTGRES_USER=rentmatch -e POSTGRES_PASSWORD=rentmatch -e POSTGRES_DB=rentmatch_test postgres:17 -c max_connections=300
docker run -it --network mutnet -v "<full path to backend>:/src:ro" -e TEST_DATABASE_URL=postgresql+psycopg2://rentmatch:rentmatch@mut-pg:5432/rentmatch_test -e DATABASE_URL=postgresql+psycopg2://rentmatch:rentmatch@mut-pg:5432/rentmatch_test python:3.12-slim bash
```

Inside the container:

```bash
cp -r /src /work && cd /work
pip install -r requirements.txt pytest-cov==7.1.0 mutmut==3.10.0
python -m pytest -q                                      # baseline: must pass first
cp scripts/mutation/mutmut-setup.cfg setup.cfg
mutmut run --max-children 6
mutmut results --all true > all.txt
mutmut export-cicd-stats                                 # writes mutants/mutmut-cicd-stats.json
python scripts/mutation/mutmut_summary.py all.txt        # score per module
python scripts/mutation/route_mutants.py route.md        # the 34 hand-made route mutants
```

mutmut 3.10.0 prints a warning that `paths_to_mutate` and `tests_dir` in the config are old names (`source_paths` is the new one). They still work in this version.

## 3. Results (automated, mutmut)

**2,098 mutants: 1,622 killed, 476 survived, 0 timeout, 0 without tests.**
**Mutation score: 1,622 / 2,098 = 77.3%.**

| Module | Mutants | Killed | Survived | Score |
|---|---:|---:|---:|---:|
| `api/ai_search.py` | 63 | 63 | 0 | 100% |
| `core/database.py` | 1 | 1 | 0 | 100% |
| `db/session.py` | 1 | 1 | 0 | 100% |
| `api/auth.py` | 95 | 88 | 7 | 92.6% |
| `api/deps.py` | 42 | 38 | 4 | 90.5% |
| `core/security.py` | 58 | 52 | 6 | 89.7% |
| `services/email.py` | 240 | 204 | 36 | 85.0% |
| `services/ai_search.py` | 1,598 | 1,175 | 423 | 73.5% |
| **Total** | **2,098** | **1,622** | **476** | **77.3%** |

### 3.1 What mutmut does not mutate

In our run mutmut 3.10.0 made no mutants for functions with a decorator. We checked this in `all-mutants.txt`: it has no mutant from `api/profile.py` or `api/properties.py`, and in `api/auth.py` and `api/ai_search.py` only the undecorated helper functions appear (`_verify_active_otp_or_raise`, `_get_owned_session`, ...). In FastAPI every route is a decorated function (`@router.get`, `@router.post`, ...), so there are no automated mutants for:

- all of `api/profile.py` and `api/properties.py`
- the route functions in `api/auth.py` (register, login, Google, OTP and password routes) and `api/ai_search.py`
- `main.py` (`health`, `root`), the `lru_cache` function `_geocode_with_google` and the Pydantic validators in `schemas/`

To cover the route functions we made 34 mutants by hand (section 4). They are reported separately and are not part of the 77.3%.

## 4. Hand-made mutants in the route functions

Each one changes one important rule in a route. The script [`backend/scripts/mutation/route_mutants.py`](../../backend/scripts/mutation/route_mutants.py) applies the change, runs the test files for that module (`pytest -x`) and puts the file back. We ran it in the same container. Results: [`results/mutation/route-mutants.md`](results/mutation/route-mutants.md).

**Result: 34 / 34 killed.**

| ID | File | Change made | Caught by |
|---|---|---|---|
| RM-01 | properties | list: status filter inverted | `test_list_shows_only_published_by_default` |
| RM-02 | properties | list: city must match exactly | `test_list_city_filter_is_partial_and_case_insensitive` |
| RM-03 | properties | list: min budget `>=` to `>` | `test_list_type_and_budget_filters` |
| RM-04 | properties | list: max budget `<=` to `<` | `test_list_type_and_budget_filters` |
| RM-05 | properties | list: `skip` ignored | `test_list_pagination` |
| RM-06 | properties | my listings: returns other owners' listings | `test_mine_returns_all_my_listings_in_any_status` |
| RM-07 | properties | new listing saved as draft | `test_create_property_is_published_and_owned_by_me` |
| RM-08 | properties | details: 404 check removed | `test_get_unknown_property` |
| RM-09 | properties | edit: owner check removed | `test_update_by_someone_else_is_forbidden` |
| RM-10 | properties | delete: owner check removed | `test_delete_by_someone_else_is_forbidden` |
| RM-11 | profile | role not returned | `test_get_profile_includes_role` |
| RM-12 | profile | first name not saved | `test_update_profile_changes_only_given_fields` |
| RM-13 | profile | change password: current password check inverted | `test_change_password_success` |
| RM-14 | profile | change password: same-password check removed | `test_change_password_rejections` |
| RM-15 | profile | change password: old password hashed again | `test_change_password_success` |
| RM-16 | profile | change password: Google-only check removed | `test_change_password_google_only_account` |
| RM-17 | profile | preferences: city never saved | `test_preferences_create_then_partial_update` |
| RM-18 | profile | preferences: another user's row read | `test_preferences_create_then_partial_update` |
| RM-19 | auth | register: duplicate email check removed | `test_register_otp_cannot_be_reused` |
| RM-20 | auth | register: "OTP verified" check removed | `test_register_without_verified_otp` |
| RM-21 | auth | register: chosen role ignored | `test_register_full_flow_creates_user_role_and_consumes_otp` |
| RM-22 | auth | login: inactive check removed | `test_login_inactive_account` |
| RM-23 | auth | Google: other-account conflict check removed | `test_google_email_linked_to_another_google_account` |
| RM-24 | auth | Google: `email_verified` not checked | `test_google_token_without_verified_email_or_sub` |
| RM-25 | auth | Google: missing client id not checked | `test_google_without_client_id_configured` |
| RM-26 | auth | forgot password: inactive accounts get a code | `test_forgot_password_unknown_and_inactive_accounts_return_generic_200` |
| RM-27 | auth | reset password: new hash not saved | `test_forgot_password_full_flow` |
| RM-28 | auth | signup OTP: cooldown skipped | `test_send_email_otp_twice_quickly_hits_the_cooldown` |
| RM-29 | auth | register: old OTPs not used up | `test_register_full_flow_creates_user_role_and_consumes_otp` |
| RM-30 | ai_search | history lists other users' sessions | `test_ai_search_query_and_history_crud_end_to_end` |
| RM-31 | ai_search | clear history deletes everyone's sessions | `test_api_history_search_and_clear` |
| RM-32 | ai_search | user's min match score ignored | `test_min_match_score_defaults_to_50_and_supports_custom_threshold` |
| RM-33 | ai_search | history oldest first | `test_api_history_is_newest_first` |
| RM-34 | ai_search | history search only looks at the title | `test_api_history_search_and_clear` |

RM-33 survived in our first round (33 / 34). We added `test_api_history_is_newest_first` and it is killed now. We chose these 34 changes ourselves, so this result shows the main access and password rules are checked. It does not show that every possible change in the routes would be caught.

## 5. Tests added because of mutation testing

The first valid mutmut run gave **1,596 killed / 502 survived (76.1%)**. Raw files of that run: [`results/mutation/first-valid-run/`](results/mutation/first-valid-run/). Reading the survivors showed some gaps in our tests, and we added or changed these tests:

| Test | Gap it closes |
|---|---|
| `test_signup_code_of_one_email_does_not_work_for_another` | removing `model.email == normalized_email` from the OTP lookup survived. No test had two emails waiting for a code at the same time, so a broken lookup could have accepted a code sent to another email. The code is correct today; the test now protects it. |
| `test_cooldown_still_applies_one_second_before_it_ends` | `remaining > 0` changed to `remaining > 1` survived |
| `test_api_sessions_are_private` (now also checks the error text) | 403/404 messages for search sessions could be removed |
| `test_api_history_is_newest_first` | RM-33, history order |
| dev-log and Resend tests in `test_email.py` (now check email, name and OTP) | the email address or name could be dropped from the email or log line |

After these: **1,622 killed / 476 survived (77.3%)**. That is 26 more killed mutants, +1.24 percentage points (76.07% to 77.31%). `api/ai_search.py` went from 84.1% to 100% and `services/email.py` from 79.2% to 85.0%. No application code was changed between the two runs.

## 6. The 476 survivors

Every survivor's diff is in [`results/mutation/surviving-mutants.diff`](results/mutation/surviving-mutants.diff). We sorted them with a small script ([`categorise_survivors.py`](../../backend/scripts/mutation/categorise_survivors.py)) that reads each diff. The groups are rough, not a manual review of all 476:

| Group | Count | What the mutant changes |
|---|---:|---|
| A. Log message | 30 | text or arguments of a `logger.*` call |
| B. Text only | 262 | only the text inside a string: error wording, LLM prompt text, labels. 236 of these are in `services/ai_search.py`, mostly in the two long prompts sent to Gemini/OpenAI |
| C. Logic | 184 | an operator, number, condition or argument |

As an extra number only: leaving out groups A and B gives 1,622 / 1,806 = 89.8%. The official score stays **77.3%**. Groups A and B are not all harmless. A changed error message reaches the user, a changed prompt changes what the AI is asked, and a log line is what we would use to debug a problem. Our tests check status codes and behaviour more than exact wording, which is why many of them survive.

### 6.1 Logic survivors outside the AI search service (12)

| Mutant | Change | Type | Why it survives |
|---|---|---|---|
| `_get_latest_active_otp` ×3 | `.limit(1)` to `.limit(2)` / `.limit(None)`, `order_by(...)` removed | potentially equivalent | sending a new code marks the older open codes as used, so in normal use there is only one open code per email. Two requests at the same moment could still leave two open codes; we did not test that |
| `_verify_active_otp_or_raise` | `expires_at <= now` to `<` | test gap | only differs when expiry is exactly equal to "now". Testable by setting `expires_at` to a fixed time and mocking `datetime.now` in `auth.py`; we did not write that test |
| `_enforce_otp_resend_cooldown` | `expires_at > now` to `>=` | test gap | same exact-time boundary, same fix |
| `TimeoutHTTPAdapter.send` ×2 | `request` argument dropped | test gap | our test replaces the parent `send`, so it only checks the timeout. A test with a real request object would catch it |
| `get_current_user` ×2 | `algorithms=[ALGORITHM]` removed from `jwt.decode` | security-related test gap | the current code is correct. If someone removed the list, python-jose would accept a token signed with the same secret but another HMAC algorithm (for example HS512), and no test would fail. A test that sends such a token would protect this check |
| `create_access_token` | `algorithm=` removed from `jwt.encode` | potentially equivalent | python-jose's default is HS256, the same as our setting. It stops being equivalent if `JWT_ALGORITHM` is changed |
| `hash_otp` | `:` prefix always added, even without a purpose | potentially equivalent | hashing and checking use the same function, so new codes still match. Codes already stored before such a change would stop working |
| `_send_via_resend` | error message replaced by `None` | test gap | the test checks the error type, not this message, and the route sends `str(exc)` to the user |

### 6.2 Logic survivors in `services/ai_search.py` (172)

| Function | Survived | Typical change |
|---|---:|---|
| `_score_property` | 56 | exact weights (`+= 25.0` to `+= 26.0`), boundaries (`dist_km <= 0.6` to `< 0.6`, `<= 7.0` to `< 7.0`), `+=` to `=` where only one rule applies in the test |
| `search_and_score_properties` | 24 | fields of the result card (e.g. `locality=` dropped), `deep=True` copy, `> 0` to `> 1` |
| `generate_assistant_response` | 20 | arguments of the LLM call (prompt, `ensure_ascii`), wording conditions |
| `fallback_parse_query` | 14 | boundaries (`val <= 10` to `<= 11`), `suffix.lower() == "k"` to `suffix.upper() == "k"` |
| `_call_llm` | 13 | timeout and temperature values sent to Gemini/OpenAI, which our fake client does not check |
| `compute_locality_stats` | 13 | `or` to `and` in the locality match, `continue` to `break` |
| `parse_query_to_filters` | 9 | `expect_json=True` to `None`, follow-up keywords |
| `format_history_metadata` | 8 | day boundaries (`<= 7` to `<= 8`) |
| others | 15 | `_haversine_km` radius 6371 to 6372, title length 58 to 59, time format |

Two of these show that `.lower()` to `.upper()` is not always harmless:

- `fallback_parse_query`, `suffix.upper() == "k"`: **not equivalent.** For a query like "under 250k" the budget would become 250 instead of 250,000. Our tests only use amounts below 200k with "k", where the `num < 200` part hides the change. A test with "250k" would catch it.
- `_score_property`, `prop_loc = (...).upper()`: probably equivalent in practice. The same locality text is also in `prop_text` (lower case), and the check is `t in prop_loc or t in prop_text`, so the match still happens.

The scoring function gives a 0–100 score from many weights. Our tests check the final score for typical cases and the order of results, but not every weight on its own, so a change of one point in one weight is often not visible. We spent our time on the route functions instead, where a mistake changes who can see or change data.

## 7. Defects, security issues and test gaps

| Kind | What we found |
|---|---|
| Defects in the application | none new from mutation testing. The open defects (DEF-01 to DEF-04, BUG-GL-02) were found by unit testing: DEF-01 tenant can create listings (issue #62), DEF-02 invalid listing values give 500, DEF-03 min budget above max budget gives 500 (issue #64), DEF-04 `create_admin.py` cannot be imported, BUG-GL-02 Google error shows internal details (issue #44) |
| Security-related test gaps | `jwt.decode` algorithm list not protected by a test; OTP lookup by email was not tested with two emails (now tested) |
| Other test gaps | exact-time OTP boundaries, `TimeoutHTTPAdapter` request argument, "250k" budget parsing, single scoring weights, LLM call settings, most message and prompt texts |

## 8. Conclusion

We ran mutmut 3.10.0 on the backend in a Linux container with PostgreSQL. Our first run gave 98.5%, but the parallel test processes were sharing one database and many "kills" were database errors, so we threw it away. After giving each process its own database, the first valid run scored 76.1%. We read the survivors, added tests for the gaps that mattered (OTP lookup per email, cooldown boundary, session error texts, history order, email contents) and the final run scored **77.3%** (1,622 / 2,098). mutmut does not mutate the decorated FastAPI route functions, so we made 34 mutants by hand in the routes; all 34 are killed after one added test.

The security, auth and API helper modules score between 89.7% and 100%. The weakest part is `services/ai_search.py` at 73.5%, mostly exact scoring weights, boundaries and prompt text. A high score here does not mean the backend has no defects; it means the tests notice most small changes in the code that mutmut and we chose to mutate.

Tests we would add next:

- a token signed with HS512 and the server secret must be rejected
- OTP expiry and cooldown at exactly "now", with a mocked clock
- budget parsing for "250k" and other values above 200 with "k"
- each `_score_property` weight on its own, and the 0.6 km / 3.5 km / 7 km boundaries
- the timeout and temperature sent in the Gemini/OpenAI request body
- exact text of user-facing error messages where the frontend shows them

## 9. Raw results

| File | Contents |
|---|---|
| `results/mutation/mutmut-cicd-stats.json` | final counts from mutmut |
| `results/mutation/all-mutants.txt` | status of every one of the 2,098 mutants (final run) |
| `results/mutation/surviving-mutants.diff` | the code change of each of the 476 survivors (final run) |
| `results/mutation/survivors-by-category.json` | final survivors sorted into groups A, B, C |
| `results/mutation/first-valid-run/` | `all-mutants.txt` and `surviving-mutants.diff` of the first valid run (1,596 / 502) |
| `results/mutation/route-mutants.md` | the 34 hand-made route mutants and the test that caught each |
| `results/mutation/mutmut-setup.cfg` | mutmut settings used (same as `backend/scripts/mutation/mutmut-setup.cfg`) |
