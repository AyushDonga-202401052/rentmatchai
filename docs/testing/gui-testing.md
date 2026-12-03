# GUI Testing

**Project:** RentMatch AI
**Tested by:** Naitik Chavda & Ayush Donga

## 1. What we tested

We tested the web app the way a user uses it: a real browser opens the pages, types into the forms, presses the buttons and checks what appears on the screen. Each test also checks the result where it matters, for example that a deleted listing is really gone from the database.

We covered the main tenant and landlord flows: sign up with the email code, log in and out, browse and filter homes, open a listing, shortlist, AI search, add / edit / delete a listing, and change the password. We also checked that text from a listing cannot run as code, and that pages fit a phone screen.

Every test ran in three browser engines: **Chromium** (Chrome, Edge), **Firefox** and **WebKit** (Safari).

## 2. Setup

| Item | Used |
|---|---|
| Test tool | Playwright 1.65.3 for Python, with pytest and pytest-playwright 0.10.0 |
| Browsers | Chromium 159, Firefox 159, WebKit 27.2 (all headless, 1280×720 unless the test sets a phone size) |
| Frontend | the project's Next.js 16.4.6 app as a **production build** (`npm run build`, then `npm run start`) on `http://localhost:3000` |
| Backend | the project's FastAPI app on `http://127.0.0.1:8001` |
| Database | PostgreSQL 17, separate database `rentmatch_gui` |
| Test data | 3 accounts (1 landlord, 2 tenants) and 12 Gandhinagar listings from [`backend/scripts/gui/seed_gui_data.py`](../../backend/scripts/gui/seed_gui_data.py). At the start of each run all tables are emptied and the seed is added again, so every run starts the same |
| Tests | [`tests/gui/`](../../tests/gui/) – 4 files, 38 tests |
| AI / email | no Gemini/OpenAI or Resend key, so AI search uses its fallback and the signup code is not emailed (see below) |

We used the production build because the development server shows a Next.js debug button in the bottom-left corner that covers the account menu, and because users see the production build.

**Signup code.** Without an email key the backend only writes the 6-digit code to its log. The signup test asks for a code through the page like a user, then replaces that code in the database with a known one (`123456`, hashed the same way the backend does) and types it into the six boxes. Everything else in the flow is real.

## 3. Results

| Browser | Tests | Passed | Failed | Known defects (xfail) | Time |
|---|---:|---:|---:|---:|---:|
| Chromium 159 | 38 | 36 | 0 | 2 | 2 min 20 s |
| Firefox 159 | 38 | 36 | 0 | 2 | 2 min 33 s |
| WebKit 27.2 | 38 | 36 | 0 | 2 | 2 min 55 s |
| **Total** | **114** | **108** | **0** | **6** | |

`xfail` means the test checks the correct behaviour, the app does not do it yet, and the test is marked with the defect id. The same 2 tests are xfail in all three browsers, both for DEF-06. They are marked `strict`, so when the defect is fixed the test will start passing and pytest will report it.

## 4. Test cases

### 4.1 Sign up, log in, log out (`test_auth_gui.py`)

| ID | Test | Steps | Expected | Result |
|---|---|---|---|---|
| GUI-01 | Landing page | open `/` | page title has "RentMatch"; a sign-in link is visible | Pass |
| GUI-02 | Protected page | open `/dashboard/explore` without logging in | sent to `/login?redirect=...`, login form shown | Pass |
| GUI-03 | Wrong password | log in with a wrong password | "Incorrect email or password" shown, still on `/login` | Pass |
| GUI-04 | Tenant login | log in as tenant | "Tenant Dashboard", "Welcome back, Ravi" | Pass |
| GUI-05 | Landlord login | log in as landlord | "Landlord Dashboard", "My Properties" in the menu | Pass |
| GUI-06 | Menu by role | log in as tenant | "My Shortlist" shown, "My Properties" not shown | Pass |
| GUI-07 | Role needed first | open `/signup` | submit button reads "Select a Role to Continue" and is disabled | Pass |
| GUI-08 | Short password | sign up with a 7-character password | "Password must be at least 8 characters." | Pass |
| GUI-09 | Bad email | sign up with `not-an-email` | "...valid email address..." | Pass |
| GUI-10 | Full signup | fill the form, get the code screen, type the 6-digit code, press "Verify Email" | account created, dashboard shows "Welcome back, Asha" | Pass |
| GUI-11 | Wrong code | type `000000` on the code screen | error about an invalid or expired code, still on `/signup` | Pass |
| GUI-12 | Log out | open the account menu, "Sign Out", then open `/dashboard` | sent back to `/login` | Pass |
| GUI-13 | Show password | type a password, press the eye button | the password becomes readable | Pass |

### 4.2 Tenant (`test_tenant_gui.py`)

| ID | Test | Steps | Expected | Result |
|---|---|---|---|---|
| GUI-14 | Browse homes | open Find Properties | the seeded listings are shown | Pass |
| GUI-15 | Search box | type "Koba" | only the Koba house is left | Pass |
| GUI-16 | Area filter | press "Kudasan" | Kudasan flat shown, Infocity studio hidden | Pass |
| GUI-17 | BHK filter | press "3+ BHK" | 3BHK shown, studio hidden | Pass |
| GUI-18 | No results | search for a place that does not exist | no cards, a "no results" message | Pass |
| GUI-19 | Listing details | open "2BHK near Infocity" | details page with title and ₹18,000 | Pass |
| GUI-20 | Shortlist from details | "Save home", open My Shortlist, remove it | listing appears, then "Your shortlist is empty" | Pass |
| GUI-21 | Shortlist heart on a card | press the heart on a card, then press it again | "saved" and "removed" messages; the page does not change | Pass |
| GUI-22 | Shortlist per account | tenant A saves a home and signs out; tenant B signs in on the same browser | B's shortlist is empty | Pass |
| GUI-23 | AI search | type "2 bhk near infocity under 20k" and send | "2BHK near Infocity" in the answer; search history box shown | Pass |

### 4.3 Landlord (`test_landlord_gui.py`)

| ID | Test | Steps | Expected | Result |
|---|---|---|---|---|
| GUI-24 | Form checks | press Publish with an empty form; then fill it with a 2-letter title | browser marks the empty required field; then "Title must be at least 5 characters long." and "Please resolve the highlighted validation errors." | Pass |
| GUI-25 | Add listing | fill title, description, area and rent, press Publish, reload | the new listing is in My Properties, also after reload | Pass |
| GUI-26 | Edit listing | open the new listing, "Edit Details", change rent to 17,250, "Save Changes" | ₹17,250 on the page and `17250` in the database | Pass |
| GUI-27 | Delete listing | open the new listing, "Delete" | confirmation "Are you sure you want to permanently delete...", then "Listing permanently deleted." and the row is gone from the database | Pass |
| GUI-28 | Owner controls hidden | tenant opens a landlord's listing | no "Owner Mode" box and no "Edit Details" button | Pass |

### 4.4 Settings, safety, phone screen (`test_settings_and_ui_gui.py`)

| ID | Test | Steps | Expected | Result |
|---|---|---|---|---|
| GUI-29 | Wrong current password | Settings → Password, wrong current password | "Current password is incorrect." | Pass |
| GUI-30 | Short / mismatched password | 6-character new password; then two different new passwords | "New password must be at least 8 characters."; "New passwords do not match." | Pass |
| GUI-31 | Change password | correct current password, new password twice | "Password updated successfully!"; login with the new password works | Pass |
| GUI-32 | HTML in a listing | a listing titled `<img src=x onerror=alert('xss')> Sneaky flat` with `<script>` in the description; tenant searches for it and opens it | the title is shown as plain text, no alert pops up, no `<img src="x">` in the page | Pass |
| GUI-33 | Phone: `/login` | 375×812 screen | page is not wider than the screen | Pass |
| GUI-34 | Phone: `/signup` | 375×812 screen | not wider than the screen | Pass |
| GUI-35 | Phone: `/` (home) | 375×812 screen | not wider than the screen | **xfail – DEF-06** |
| GUI-36 | Phone: Find Properties | 375×812, logged in | not wider than the screen | Pass |
| GUI-37 | Phone: My Shortlist | 375×812, logged in | not wider than the screen | Pass |
| GUI-38 | Phone: menu button | 375×812, home page | the menu (☰) button is inside the screen | **xfail – DEF-06** |

Screenshots of the last screen of every test, for each browser: [`results/gui/screenshots/`](results/gui/screenshots/).

## 5. Defects found

### DEF-06 – On a phone the home page is wider than the screen and the menu button is off-screen

| | |
|---|---|
| Where | top navigation bar on `/` (`frontend/src/components/layout/Navbar.tsx`) |
| Steps | open `/` on a 375 px wide screen |
| Expected | everything fits the screen; the menu (☰) button can be tapped |
| Actual | the page is 422 px wide (47 px too wide). The menu button sits at x = 386–422 px, outside the 375 px screen, and the Login button touches the edge. The menu can only be reached by scrolling sideways |
| Evidence | GUI-35 and GUI-38 in all three browsers; screenshot `screenshots/chromium/test_phone_menu_button_is_on_screen_chromium_.png` |
| Suggested fix | let the navbar items shrink or wrap below `md`, or hide the Login text and keep only its icon on small screens |

## 6. Problems in our own tests that we fixed

These were mistakes in the tests, not in the app, and we list them so the results can be trusted:

- **Shortlist heart.** At first the test pressed the whole listing card instead of the small heart, because the card's accessible name also contains "Save to shortlist". The page opened the listing and the test failed for the wrong reason. We switched to an exact name match and checked the screenshot again.
- **Firefox redirect timing.** After login the app finishes its own redirect a moment later. Firefox cancelled our next page load (`NS_BINDING_ABORTED`) in one test. The login helper now waits until the page is idle. After that all browsers passed.
- **Development overlay.** On the development server the Next.js debug button covered the account menu, so "Sign Out" could not be clicked. We moved to the production build.

## 7. Link to non-functional requirements

| NFR | What GUI testing shows |
|---|---|
| NFR-10 (easy-to-use interface) | the main tenant and landlord tasks can be finished through the UI in all three browsers (GUI-01 to GUI-31). On a phone, login, signup, Find Properties and My Shortlist fit the screen, but the home page does not (DEF-06) |
| NFR-11 (clear feedback) | every failed action in the tests shows a clear message: wrong password, short password, bad email, wrong code, form errors, mismatched passwords; successful actions show a confirmation (saved, removed, updated, deleted). Messages appear as pop-up notifications; empty required fields are also marked by the browser next to the field |
| NFR-14 (modern browsers) | the same 38 tests give the same result in Chromium, Firefox and WebKit |
| NFR-04 (role-based access, UI side) | tenants do not see "My Properties" or the owner controls on a listing (GUI-06, GUI-28) |
| NFR-06 (input handling) | HTML and script in a listing are shown as text and not run (GUI-32) |
| NFR-16 (privacy) | one account's shortlist is not shown to the next account on the same browser (GUI-22) |

## 8. Not covered

- Real email delivery of the signup code, and Google sign-in (both need keys we do not have).
- AI answers from a real Gemini/OpenAI model (the fallback answer was tested).
- Real phones and tablets: we tested a phone-sized window in desktop browsers, not touch devices.
- Edge and Chrome as branded browsers: they use the Chromium engine that we tested.
- Compare page, image upload, and the forgot-password screen were not covered by these tests.

## 9. Raw results

| File | Contents |
|---|---|
| `results/gui/gui-run-chromium.txt`, `gui-run-firefox.txt`, `gui-run-webkit.txt` | pytest output for each browser |
| `results/gui/gui-junit-chromium.xml`, `gui-junit-firefox.xml`, `gui-junit-webkit.xml` | every test with its time and result (JUnit format) |
| `results/gui/screenshots/<browser>/` | last screen of every test |
