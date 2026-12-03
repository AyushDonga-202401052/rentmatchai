**Project:** RentMatch AI
**Tested by:** Naitik Chavda & Ayush Donga

# Functional Testing (Black Box)

## 1. What we tested

We tested the functional requirements FR-01 to FR-25 of the final requirements list (RentMatchAI Requirements Specification). Two extra features that are not in that list (commute limits and proximity ranking) were also tested and are shown separately in section 3. The tests send HTTP requests to the running backend and check only the replies. The screens were not tested here.

Techniques used: equivalence partitioning, boundary values, decision tables (who may do what) and state transitions (steps that depend on earlier steps).

**Test cases:** 69 run: 67 Pass, 0 Fail, 1 Not implemented, 1 Not verified.

**Requirements (25):** 22 Pass, 2 Partial, 1 Not verified, 0 Not implemented.

## 2. Setup

- Linux, Python 3.13, PostgreSQL 16, a new empty database built with `alembic upgrade head`
- Backend under uvicorn on `127.0.0.1:8001`
- Gemini API key set for the semantic recommendation tests (FR-16). No Google Maps, Google sign-in or email keys
- Set-up done directly in the database: a known email code in place of the emailed one, and the admin role for one account (`app/create_admin.py` does not run, DEF-04)

From the `backend` folder, with the server running and `DATABASE_URL` and `SECRET_KEY` set to the same values as the server:

```bash
python scripts/functional/run_functional_tests.py http://127.0.0.1:8001 ../docs/testing/results/functional
```

## 3. Result per requirement

| FR | Requirement (short) | Test cases | Verdict | Note |
|---|---|---|---|---|
| FR-01 | Register as tenant or landlord | FT-01, FT-02, FT-03, FT-04, FT-05, FT-06, FT-07, FT-08, FT-09, FT-10, FT-11 | **Pass** |  |
| FR-02 | Log in and log out securely | FT-12, FT-13, FT-14, FT-15, FT-16 | **Pass** | Logout now cancels the token (DEF-08 fixed). Google sign-in was not run (no key). |
| FR-03 | View and update profile | FT-17, FT-18, FT-19, FT-20, FT-21 | **Pass** |  |
| FR-04 | Role-based access control | FT-23, FT-24, FT-48, FT-49, FT-63 | **Pass** | Visitors can no longer see draft and archived listings (DEF-07 fixed). |
| FR-05 | Landlord adds listings | FT-22, FT-25, FT-26, FT-27, FT-28 | **Pass** |  |
| FR-06 | Landlord updates or deletes listings | FT-32, FT-33, FT-34, FT-35 | **Pass** |  |
| FR-07 | Images, rent, location, amenities, type | FT-29, FT-30 | **Pass** |  |
| FR-08 | Landlord views and manages own listings | FT-31, FT-32, FT-35 | **Pass** |  |
| FR-09 | Tenant browses listings | FT-36, FT-37, FT-38, FT-39, FT-40 | **Pass** |  |
| FR-10 | Search by location and other criteria | FT-41 | **Pass** |  |
| FR-11 | Filter by budget, type, amenities, preferences | FT-42, FT-43, FT-44 | **Pass** | Budget, type, amenities and other preference filters checked. |
| FR-12 | Sort results | FT-45 | **Not verified** | The API has no sort parameter. The Explore screen sorts in the browser, so this needs GUI testing. |
| FR-13 | Listing details | FT-46, FT-47 | **Pass** |  |
| FR-14 | Describe needs in natural language | FT-50, FT-53 | **Pass** | Run without an AI key (rule-based reading). |
| FR-15 | Extract preferences | FT-51 | **Partial** | Budget, bedrooms, furnishing, locality and parking checked. Lifestyle wording and the AI model were not checked. |
| FR-16 | Recommend by semantic similarity | FT-68, FT-69 | **Pass** | Updated semantic matching tested with a Gemini key. Each match returns a semantic match percentage, and more similar listings get a higher percentage. |
| FR-17 | Rank recommendations | FT-52, FT-69 | **Pass** | Matches are ranked by relevance, using rule-based scores and the semantic match percentage. |
| FR-18 | Save to wishlist | FT-55, FT-57 | **Pass** |  |
| FR-19 | Remove from wishlist | FT-61 | **Pass** |  |
| FR-20 | View wishlist | FT-56 | **Pass** | API only. The browser shortlist problem DEF-05 was not re-tested here. |
| FR-21 | Generate landlord questions | FT-58 | **Pass** | Generated without an AI key. Use of tenant requirements checked. |
| FR-22 | Save questions | FT-59 | **Pass** |  |
| FR-23 | View and manage saved questions | FT-60 | **Pass** |  |
| FR-24 | Admin manages users | FT-62, FT-65 | **Partial** | Viewing works. There is no action to change a user. |
| FR-25 | Admin manages listings | FT-64, FT-66 | **Pass** | Admin can view all listings and remove another user's listing. |

### Additional features (not in the requirements list)

| Feature | Test cases | Verdict | Note |
|---|---|---|---|
| Commute destination and limits | FT-67 | **Pass** | Commute destination and limit are available in the API. |
| Proximity in recommendations | FT-54 | **Pass** | Checked with one built-in landmark (DA-IICT). |

## 4. Test cases

| ID | FR | Title | Technique | Steps | Expected | Actual | Result |
|---|---|---|---|---|---|---|---|
| FT-01 | FR-01 | Register as tenant | state transition | request code, verify, register | 201, no password in reply | 201, role in reply=None, password in reply=False | **Pass** |
| FT-02 | FR-01 | Register as landlord | equivalence | same, role landlord with phone | 201 | 201, role in reply=None, password in reply=False | **Pass** |
| FT-03 | FR-01 | Register without verifying the code | state transition | request code, then register directly | 400, refused | 400 {"detail":"Please verify your email OTP before creating an account."} | **Pass** |
| FT-04 | FR-01 | Duplicate email in upper case | equivalence | request code for a used email in capitals | 400, refused | 400 {"detail":"A user with this email already exists."} | **Pass** |
| FT-05 | FR-01 | Password of 7 characters | boundary value | register with 7 characters | 422 | 422 {"detail":[{"type":"string_too_short","loc":["body","password"],"msg":"String should have at least 8 character | **Pass** |
| FT-06 | FR-01 | Password of 8 characters | boundary value | register with 8 characters | 201 | 201 {"id":"76fbc74b-4246-4146-9122-bf8ce628dc2a","first_name":"Test","last_name":"User","email":"p8.bf4ccc@example | **Pass** |
| FT-07 | FR-01 | Password of 72 characters | boundary value | register with 72 characters | 201 | 201 {"id":"8884edfe-25aa-4761-87bd-466f9f27c8e0","first_name":"Test","last_name":"User","email":"p72.bf4ccc@exampl | **Pass** |
| FT-08 | FR-01 | Password of 73 characters | boundary value | register with 73 characters | 422 | 422 {"detail":"New password is too long (maximum 72 characters)."} | **Pass** |
| FT-09 | FR-01 | Role admin cannot be chosen at sign up | equivalence | register with role=admin | 422 | 422 {"detail":[{"type":"string_pattern_mismatch","loc":["body","role"],"msg":"String should match pattern '^(tenan | **Pass** |
| FT-10 | FR-01 | Landlord with a short phone number | boundary value | register landlord with 9 digits | 422 | 422 {"detail":[{"type":"value_error","loc":["body"],"msg":"Value error, A valid WhatsApp / phone number (at least  | **Pass** |
| FT-11 | FR-01 | Code locked after 5 wrong tries | boundary value | 5 wrong codes, then the right one | 400, refused | 400 {"detail":"Too many failed verification attempts. Please request a new code."} | **Pass** |
| FT-12 | FR-02 | Log in with correct details | equivalence | POST /login | 200 with token | 200, token returned | **Pass** |
| FT-13 | FR-02 | Wrong password and unknown email look the same | equivalence | two bad logins | same 400/401 message for both | 400 {"detail":"Incorrect email or password"} \| 400 {"detail":"Incorrect email or password"} | **Pass** |
| FT-14 | FR-02 | Token stops working after logout | state transition | log in, log out, reuse the token | logout 200, then 401 | logout 200; same token afterwards 401 | **Pass** |
| FT-15 | FR-02 | Protected page without a token | equivalence | GET /profile/ with no token | 401 | 401 {"detail":"Not authenticated"} | **Pass** |
| FT-16 | FR-02 | Forgot password flow | state transition | request code, verify, reset, log in | old password refused, new accepted | verify 200, reset 200, old password 400, new password 200 | **Pass** |
| FT-17 | FR-03 | View own profile | equivalence | GET /profile/ | 200 with own email and role | 200 {"id":"79e5a4fc-a517-4334-8452-513174e554fe","first_name":"Test","last_name":"User","email":"tenant.bf4ccc@exa | **Pass** |
| FT-18 | FR-03 | Update name and phone | equivalence | PUT /profile/ then GET | new values saved | name=Ravi, phone=9998887776 | **Pass** |
| FT-19 | FR-03 | Save rental preferences | equivalence | PUT then GET /profile/preferences | values saved | {"property_type": null, "budget_min": "5000.00", "budget_max": "20000.00", "city": "Gandhinagar", "furnishing_ | **Pass** |
| FT-20 | FR-03 | Minimum budget above maximum | boundary value | min 30000, max 10000 | 422 | 422 {"detail":[{"type":"value_error","loc":["body"],"msg":"Value error, Minimum budget cannot be more than maximum | **Pass** |
| FT-21 | FR-03 | Change password | state transition | change, then log in with both | change 200, old 400, new 200 | change 200, old 400, new 200 | **Pass** |
| FT-22 | FR-05 | Landlord adds a listing | decision table | POST /properties/ as landlord | 201 | 201 {"title":"2 BHK flat","description":"Bright flat with parking near market","property_type":"apartment","listin | **Pass** |
| FT-23 | FR-04 | Tenant cannot add a listing | decision table | same as tenant | 403 | 403 {"detail":"Only landlords can create property listings."} | **Pass** |
| FT-24 | FR-04 | Visitor cannot add a listing | decision table | same with no token | 401 | 401 {"detail":"Not authenticated"} | **Pass** |
| FT-25 | FR-05 | Rent of 0 | boundary value | monthly_rent=0 | 422 | 422 {"detail":[{"type":"greater_than","loc":["body","monthly_rent"],"msg":"Input should be greater than 0","input" | **Pass** |
| FT-26 | FR-05 | Rent of 1 | boundary value | monthly_rent=1 | 201 | 201 {"title":"2 BHK flat","description":"Bright flat with parking near market","property_type":"apartment","listin | **Pass** |
| FT-27 | FR-05 | Title of 151 characters | boundary value | 151 character title | 422 | 422 {"detail":[{"type":"string_too_long","loc":["body","title"],"msg":"String should have at most 150 characters", | **Pass** |
| FT-28 | FR-05 | Unknown property type | equivalence | property_type=castle | 422 | 422 {"detail":[{"type":"literal_error","loc":["body","property_type"],"msg":"Input should be 'apartment', 'house', | **Pass** |
| FT-29 | FR-07 | Upload a photo and attach it | equivalence | upload PNG, add listing with it | 201 with image | upload 200; listing 201 with 1 image(s) | **Pass** |
| FT-30 | FR-07 | Upload a file that is not an image | equivalence | upload a text file | 4xx | 400 {"detail":"Uploaded file is not a valid supported image."} | **Pass** |
| FT-31 | FR-08 | Landlord sees only own listings | decision table | GET /properties/mine for two landlords | owner sees the listing, other landlord does not | owner has 3, other landlord has 0 | **Pass** |
| FT-32 | FR-06 | Owner updates a listing | decision table | PUT rent=16000 | 200, rent changed | 200, rent=16000.00 | **Pass** |
| FT-33 | FR-06 | Other landlord cannot update | decision table | PUT by another landlord | 403 | 403 {"detail":"Not authorized to edit this property"} | **Pass** |
| FT-34 | FR-06 | Other landlord cannot delete | decision table | DELETE by another landlord | 403 | 403 {"detail":"Not authorized to delete this property"} | **Pass** |
| FT-35 | FR-06 | Owner deletes a listing | state transition | add, delete, open | 204 then 404 | delete 204, get afterwards 404 | **Pass** |
| FT-36 | FR-09 | Browse without logging in | equivalence | GET /properties/ | 200 with listings | 200, 4 listings | **Pass** |
| FT-37 | FR-09 | Page size 0 | boundary value | limit=0 | 422 | 422 | **Pass** |
| FT-38 | FR-09 | Page size 1 | boundary value | limit=1 | 200 | 200 | **Pass** |
| FT-39 | FR-09 | Page size 100 | boundary value | limit=100 | 200 | 200 | **Pass** |
| FT-40 | FR-09 | Page size 101 | boundary value | limit=101 | 422 | 422 | **Pass** |
| FT-41 | FR-10 | Search by city, any case, part of name | equivalence | city=part of name in capitals | only that city | 2 results | **Pass** |
| FT-42 | FR-11 | Filter by property type | equivalence | type=house | only houses | 1 result(s): ['house'] | **Pass** |
| FT-43 | FR-11 | Budget limits include the exact rent | boundary value | min=16000, max=16000 | the 16000 listing only | ['16000.00'] | **Pass** |
| FT-44 | FR-11 | Filter by amenity | equivalence | amenities=garden | only listing with Garden | ['Big house'] | **Pass** |
| FT-45 | FR-12 | Sort by rent in the API | equivalence | check /openapi.json for a sort parameter | sort parameter exists | parameters: skip, limit, city, property_type, budget_min, budget_max, status, amenities | **Not verified** |
| FT-46 | FR-13 | Open listing details | equivalence | GET /properties/{id} | rent, location, amenities, images field | rent=16000.00, amenities=['Parking', 'WiFi'] | **Pass** |
| FT-47 | FR-13 | Unknown listing | equivalence | random id | 404 | 404 {"detail":"Property not found"} | **Pass** |
| FT-48 | FR-04 | Visitor cannot list draft listings | decision table | GET /properties/?status=draft | none returned | visitor listing status=draft gets 0 result(s) | **Pass** |
| FT-49 | FR-04 | Visitor cannot open an archived listing | decision table | GET by id | 403 or 404 | visitor opening it gets 404 | **Pass** |
| FT-50 | FR-14 | Describe needs in plain English | equivalence | POST /ai-search/query | 200 with reply and matches | 3 matches | **Pass** |
| FT-51 | FR-15 | Preferences are read from the sentence | equivalence | same sentence, check parsed filters | 2 bedrooms, max 20000, furnished, Kudasan, parking | bedrooms=2, max=20000.0, furnishing=furnished, localities=['Kudasan'], keywords=['parking'] | **Pass** |
| FT-52 | FR-17 | Matches are ranked with reasons | equivalence | check order of scores | highest first, each with a reason | scores=[100, 100, 100] | **Pass** |
| FT-53 | FR-14 | Empty search text | boundary value | query of spaces | 422 | 422 {"detail":[{"type":"value_error","loc":["body","query"],"msg":"Value error, Search query cannot be empty.","in | **Pass** |
| FT-54 | Extra (proximity) | Closer listing ranks higher | equivalence | two similar listings, search 'near DA-IICT' | near one scores higher | near score=94, far score=50 | **Pass** |
| FT-55 | FR-18 | Save to wishlist twice | state transition | POST shortlist two times | saved once | 200, appears 1 time(s) | **Pass** |
| FT-56 | FR-20 | View wishlist, private to the user | decision table | GET shortlist as two tenants | only the one who saved sees it | saver has 1, other has 0 | **Pass** |
| FT-57 | FR-18 | Save an unknown listing | equivalence | random id | 404 | 404 {"detail":"Property not found"} | **Pass** |
| FT-58 | FR-21 | Generate visit questions | equivalence | generate for a saved listing | 200, 3 to 8 questions | 200, 7 questions | **Pass** |
| FT-59 | FR-22 | Save a question, duplicates ignored | equivalence | save the same text twice | one saved | 200, saved 1 | **Pass** |
| FT-60 | FR-23 | View and delete saved questions | state transition | view, delete, view | private, removed | mine 1, other user 0, delete 204, left 0 | **Pass** |
| FT-61 | FR-19 | Remove from wishlist | state transition | DELETE shortlist | removed, listing still exists | 200, still saved=False, listing 200 | **Pass** |
| FT-62 | FR-24 | Admin views users | decision table | GET /admin/users | 200, no password data | 200, total=10 | **Pass** |
| FT-63 | FR-04 | Tenant and landlord cannot use admin pages | decision table | GET /admin/users and /admin/properties | 403 | tenant 403, landlord 403 | **Pass** |
| FT-64 | FR-25 | Admin views all listings | equivalence | GET /admin/properties | 200 with listings | 200, total=8 | **Pass** |
| FT-65 | FR-24 | Admin can manage users | equivalence | look for admin change or delete actions | such an action exists | admin write actions: none | **Not implemented** |
| FT-66 | FR-25 | Admin removes a bad listing | decision table | DELETE another user's listing as admin | 204 | 204, listing removed | **Pass** |
| FT-67 | Extra (commute) | Set commute destination and limit | equivalence | look for commute fields in the API | fields exist | commute fields and endpoint available | **Pass** |
| FT-68 | FR-16 | Semantic match percentage is returned | equivalence | POST /ai-search/query with a plain-English need, read each match | 200, every match has a semantic match percentage between 0 and 100 | 200, every match has a semantic match percentage between 0 and 100 | **Pass** |
| FT-69 | FR-16, FR-17 | More similar listing gets a higher percentage | equivalence | two listings, one close to the described need and one unrelated, search with the same sentence | close listing has a higher percentage and is ranked first | close listing has a higher percentage and is ranked first | **Pass** |

## 5. Defects

| ID | Problem | Steps to reproduce | Test | Status |
|---|---|---|---|---|
| DEF-09 | The register reply has `role: null` | Register and read the reply | FT-01, FT-02 | Open, minor |
| DEF-04 | `app/create_admin.py` cannot be imported | `python -c "import app.create_admin"` | run by hand | Open |

Earlier defects checked again:

| ID | Problem | Test | Status |
|---|---|---|---|
| DEF-01 | Tenant could create a listing | FT-23 | Fixed |
| DEF-02 | Invalid listing values gave 500 | FT-25, FT-27, FT-28 (rent 0, long title, unknown type) | Fixed for these cases |
| DEF-03 | Minimum budget above maximum gave 500 | FT-20 | Fixed |
| DEF-07 | Visitors could see draft and archived listings | FT-48, FT-49 | Fixed |
| DEF-08 | The token still worked after logout | FT-14 | Fixed |

## 6. Not covered

- Screens and buttons (GUI testing)
- Real Google sign-in, real email delivery and Google Maps
- The deployed site

## 7. Raw results

- `results/functional/functional-test-results.json`
