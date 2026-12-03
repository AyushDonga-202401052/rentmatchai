**Project:** RentMatch AI
**Tested by:** Naitik Chavda & Ayush Donga

# System Testing (Black Box and Acceptance)

## 1. What we tested

We tested the whole application (screens, backend and database together) in the Chrome browser, only through what a user can see and do. The requirement numbers are the same as in `functional-testing.md`. That report checks the backend replies; this one checks the same requirements from the screens.

- **System test cases:** checks of the whole application, including wrong input, limits and access rules.
- **Acceptance test cases:** everyday tasks of a tenant, landlord and admin, to see if the user can finish them.

| Level | Run | Pass | Fail |
|---|---|---|---|
| Acceptance | 18 | 16 | 2 |
| System | 13 | 11 | 2 |
| Total | 31 | 27 | 4 |

Techniques used: equivalence partitioning, boundary values and state transitions.

## 2. Setup

- Linux, Chrome (headless), PostgreSQL 16, a new empty database built with `alembic upgrade head`
- Code from the main branch. Backend under uvicorn on `127.0.0.1:8001`, frontend as the Next.js development server on `localhost:3000`
- No Gemini, Google Maps, Google sign-in or email keys. Outside images and Google sign-in did not load
- Set-up done directly in the database: a known email code in place of the emailed one, and the admin role for one account

From the `backend` folder, with both servers running and `DATABASE_URL` and `SECRET_KEY` set to the same values as the backend:

```bash
python scripts/system/run_system_tests.py ../docs/testing/results/system
```

ST-05 and ST-08 failed in the full run because the script looked for the wrong thing on the screen. We corrected the script and ran those two again by themselves; both passed.

## 3. Acceptance test cases

| ID | FR | Title | Steps | Expected | Actual | Result |
|---|---|---|---|---|---|---|
| ST-01 | FR-01 | A new tenant can create an account | Sign up, choose I Want to Rent, fill the form, enter the email code | Dashboard opens | account created and dashboard opened | **Pass** |
| ST-03 | FR-02, FR-04 | Log in as tenant | Enter correct email and password | Dashboard for that role shows Find Properties | Find Properties shown | **Pass** |
| ST-04 | FR-02, FR-04 | Log in as landlord | Enter correct email and password | Dashboard for that role shows My Properties | My Properties shown | **Pass** |
| ST-05 | FR-02, FR-04 | Log in as admin | Enter correct email and password | Admin dashboard opens | admin overview shown | **Pass** |
| ST-08 | FR-02 | Log out | Open the account menu, Sign Out, then open the dashboard | Login page | signed out, dashboard asks for login again | **Pass** |
| ST-09 | FR-03 | Update profile | Settings, change first name, Update Details, reload | New name is kept | new first name still there after reload | **Pass** |
| ST-11 | FR-05, FR-07, FR-08 | Landlord publishes a listing | Add New Property, fill the details, publish | Listing appears in My Properties | listing shown in My Properties after reload | **Pass** |
| ST-12 | FR-06 | Landlord changes the rent | Edit the listing, set rent 9500, save | New rent shown | new rent 9500 shown after reload | **Pass** |
| ST-13 | FR-08, FR-09 | A paused listing is hidden from tenants | Landlord toggles status; tenant opens Find Properties | Listing not shown | paused listing not in the tenant's list | **Pass** |
| ST-15 | FR-06 | Landlord deletes a listing | Row actions, Delete, confirm | Listing removed | listing gone after reload | **Pass** |
| ST-16 | FR-09 | Tenant browses listings | Open Find Properties | Available listings shown | both listings shown | **Pass** |
| ST-23 | FR-13 | Tenant reads the details of a listing | Click a listing | Rent, location and amenities shown | title, rent, locality and amenity shown | **Pass** |
| ST-24 | FR-18, FR-20 | Tenant saves a listing and views the wishlist | Save to shortlist, open My Shortlist | Listing is there | listing shown in My Shortlist | **Pass** |
| ST-25 | FR-14, FR-15, FR-17 | Tenant describes the need in plain English | RentmatchAI, type the need, send | Matching flat is recommended | matching flat recommended | **Pass** |
| ST-27 | FR-21, FR-22, FR-23 | Visit questions for a shortlisted listing | Ask for questions, save one, open the listing, remove it | Each step works | generated, saved, seen on the listing page and removed | **Pass** |
| ST-28 | FR-19 | Tenant removes a listing from the wishlist | My Shortlist, remove, log in again in a new window | Listing stays removed | removed listing is back in My Shortlist after logging in again | **Fail** |
| ST-29 | FR-24, FR-25 | Admin views users and listings | Open Admin, both tabs | Users and listings shown | users and properties listed | **Pass** |
| ST-31 | FR-25 | Admin removes a bad listing | Admin, Properties tab, remove a listing | A way to remove is available | the admin screen has no delete or remove button | **Fail** |

## 4. System test cases

| ID | FR | Title | Steps | Expected | Actual | Result |
|---|---|---|---|---|---|---|
| ST-02 | FR-01 | A 7 character password is refused | Sign up with a 7 character password | Error message, no account | error shown, stayed on the sign up page | **Pass** |
| ST-06 | FR-02 | Wrong password is refused | Log in with a wrong password | Error message, stays on login | error shown, stayed on the login page | **Pass** |
| ST-07 | FR-04 | Dashboard needs a login | Open /dashboard/explore without logging in | Login page opens | redirected to login | **Pass** |
| ST-10 | FR-05 | Empty listing form is refused | Add New Property, publish with nothing filled | Message to fill the field, nothing saved | browser asks to fill the title, form stays open | **Pass** |
| ST-14 | FR-04 | A visitor cannot open a paused listing by its link | Without logging in, open the link of the paused listing | Listing is not shown | visitor who has the link can still open the paused listing | **Fail** |
| ST-17 | FR-10 | Search by locality | Type Sargasan in the search box | Only the Sargasan house | only Garden house Sargasan shown | **Pass** |
| ST-18 | FR-10 | Search by pincode | Type 382421 in the search box | Only the listing with that pincode | The Sunny flat Kudasan listing (pincode 382421) was not shown | **Fail** |
| ST-19 | FR-10 | Search with no match | Type a word that matches nothing | No properties found message | No properties found shown | **Pass** |
| ST-20 | FR-11 | Budget filter includes the limit | Set maximum budget 15000 | The 15000 flat only | only Sunny flat Kudasan shown | **Pass** |
| ST-21 | FR-11 | Amenity filter | Click the Garden amenity | Only the house with a garden | only Garden house Sargasan shown | **Pass** |
| ST-22 | FR-12 | Sort by rent | Choose lowest rent first, then highest | Order changes with rent | order follows rent both ways | **Pass** |
| ST-26 | FR-14 | Blank search cannot be sent | Type only spaces | Send is disabled | send button disabled | **Pass** |
| ST-30 | FR-04 | Tenant cannot see the admin page | Tenant opens /dashboard/admin | No user data | no user data shown to the tenant | **Pass** |

## 5. Defects

| ID | Problem | Steps to reproduce | Test |
|---|---|---|---|
| DEF-07 | A visitor who has the link can open a paused listing | Landlord pauses a listing, open its link without logging in | ST-14 |
| DEF-12 | Searching by pincode on Find Properties does not find the listing | Type the pincode of a listing in the search box | ST-18 |
| DEF-13 | A listing removed from My Shortlist comes back after logging in again | Save a listing, remove it from My Shortlist, log in again in a new window | ST-28 |
| DEF-14 | The admin page is read-only, so the admin cannot remove a listing from the screen | Log in as admin, open the Properties tab | ST-31 |

## 6. Difference from functional testing

On the code we ran, some results do not match `functional-testing.md`: it records DEF-07 as fixed and records that an admin can remove a listing (FR-25). We also ran its script again on this code: the logout token, draft listing and admin removal cases did not pass. These need to be checked again by the team, to confirm which version of the code has the fixes.

## 7. Not covered

- FR-16 (semantic similarity), which needs a Gemini key. See `functional-testing.md`
- Real Google sign-in, real email delivery and Google Maps
- Other browsers and mobile screen sizes
- The production build and the deployed site

## 8. Raw results

- `results/system/system-test-results.json`
