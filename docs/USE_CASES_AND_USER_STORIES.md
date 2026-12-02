# RentMatchAI — Use Cases, User Stories & Sprint Backlog

**Project:** RentMatchAI – Personalized Rental Assistant  
**Course:** IT314 — Software Engineering (Autumn 2026–27)

---

## 1. System Actors

* **Tenant:** Searches and filters rental properties, maintains a wishlist and commute preferences, submits natural-language requirements for AI recommendations, and uses generated landlord questions.
* **Landlord:** Publishes, views, updates, and deletes rental property listings with details and images.
* **Registered User:** Any authenticated user (Tenant or Landlord) performing shared account actions such as profile updates or managing saved questions.
* **Administrator:** Oversees registered users, monitors property listings, and moderates inappropriate or reported content.
* **External AI / Auth Services:** Supporting services for Google OAuth authentication, natural-language preference extraction, semantic similarity retrieval, and question generation.

---

## 2. System Use Case Diagram

![RentMatchAI Use Case Diagram](./use_case_diagram.png)

---

## 3. Detailed Use Cases

### UC-01: Register Account *(Sprint 2)*
* **Primary Actor:** Tenant / Landlord
* **Related FRs & User Stories:** `FR-01`, `FR-04` | `US-01`, `US-04`
* **Preconditions:** User does not have an existing account with the submitted email.
* **Main Success Flow:**
  1. User opens the Sign-Up form and chooses a role (`Tenant` or `Landlord`).
  2. User enters name, email, and password (and optional phone number).
  3. System validates required fields and verifies email uniqueness.
  4. System hashes the password (`bcrypt`) and saves the user and role record.
  5. System confirms registration and redirects to Login.
* **Alternate / Exception Flows:**
  * *A1 (Missing/Invalid Fields):* System rejects submission and highlights fields requiring correction.
  * *A2 (Duplicate Email):* System returns an error without creating a partial account.
* **Postconditions:** User account is created with the selected role.

### UC-02: Log In and Log Out *(Sprint 2)*
* **Primary Actor:** Tenant / Landlord / Administrator
* **Related FRs & User Stories:** `FR-02`, `FR-04` | `US-02`, `US-04`
* **Preconditions:** User holds an active registered account.
* **Main Success Flow:**
  1. User submits email and password (or Google OAuth token) on `/login`.
  2. System verifies credentials against the stored hash and checks active status.
  3. System issues a signed JWT access token containing user ID and role.
  4. System redirects user to their role-specific workspace.
  5. When user selects Logout, the client invalidates/removes the session token.
* **Alternate / Exception Flows:**
  * *A1 (Invalid Credentials):* System denies access (`401 Unauthorized`) with a non-sensitive error message.
* **Postconditions:** Authenticated session is established (login) or terminated (logout).

### UC-03: Manage Profile *(Sprint 2)*
* **Primary Actor:** Registered User
* **Related FRs & User Stories:** `FR-03` | `US-03`
* **Preconditions:** User is logged in with a valid JWT.
* **Main Success Flow:**
  1. User opens `/profile`.
  2. System retrieves and displays the user's current profile data.
  3. User edits allowed fields and submits changes.
  4. System validates inputs, updates the database record, and displays confirmation.
* **Alternate / Exception Flows:**
  * *A1 (Invalid Input / Unauthorized):* System rejects invalid data or prevents accessing another user's profile.
* **Postconditions:** Updated profile details are saved.

### UC-04: Create Property Listing *(Sprint 3)*
* **Primary Actor:** Landlord
* **Related FRs & User Stories:** `FR-05`, `FR-07` | `US-05`
* **Preconditions:** User is authenticated with the `Landlord` role.
* **Main Success Flow:**
  1. Landlord opens the property creation form.
  2. Landlord provides title, description, monthly rent, location, property type, amenities, and property images.
  3. System validates input values and image constraints.
  4. System stores the listing linked to `owner_id = current_user.id`.
  5. System returns confirmation and displays the listing.
* **Alternate / Exception Flows:**
  * *A1 (Unauthorized Role):* Non-landlord users receive `403 Forbidden`.
  * *A2 (Validation Failure):* Invalid rent, missing fields, or unsupported files are rejected with clear errors.
* **Postconditions:** Property listing is persisted and associated with the landlord.

### UC-05: View, Update, and Delete Own Property Listings *(Sprint 3)*
* **Primary Actor:** Landlord
* **Related FRs & User Stories:** `FR-06`, `FR-08` | `US-06`, `US-07`
* **Preconditions:** User is authenticated as a Landlord and owns at least one listing.
* **Main Success Flow:**
  1. Landlord opens their property management dashboard.
  2. System displays only listings owned by the logged-in landlord.
  3. Landlord selects a listing to **Update** details or **Delete** it.
  4. System verifies `property.owner_id == current_user.id` and executes the update or deletion.
* **Alternate / Exception Flows:**
  * *A1 (Ownership Mismatch):* System rejects attempts to modify or delete another landlord's property (`403 Forbidden`).
* **Postconditions:** Listing changes are saved cleanly or removed from active inventory.

### UC-06: Browse, Search, Filter & Sort Properties *(Sprint 4)*
* **Primary Actor:** Tenant
* **Related FRs & User Stories:** `FR-09`, `FR-10`, `FR-11`, `FR-12` | `US-08`, `US-09`, `US-10`, `US-11`
* **Preconditions:** Tenant accesses the Explore view (`/dashboard/explore`).
* **Main Success Flow:**
  1. System loads available rental listings.
  2. Tenant searches by location/keywords and applies filters (budget, property type, amenities, furnishing).
  3. Tenant selects a sort order (e.g., rental price, best match, commute time).
  4. System returns and renders matching properties in the requested order.
* **Alternate / Exception Flows:**
  * *A1 (No Matches):* System renders a clear empty state with an option to clear filters.
* **Postconditions:** Tenant views a filtered, sorted set of available listings.

### UC-07: View Property Details *(Sprint 4)*
* **Primary Actor:** Tenant
* **Related FRs & User Stories:** `FR-13` | `US-12`
* **Preconditions:** Tenant selects a listing from search results or wishlist.
* **Main Success Flow:**
  1. Tenant clicks a property card to open `/properties/[id]`.
  2. System retrieves property images, rent, deposit, location, amenities, and owner contact options.
  3. System renders the full detail page.
* **Alternate / Exception Flows:**
  * *A1 (Listing Unavailable):* System informs the user that the property is missing or no longer available.
* **Postconditions:** Tenant reviews full property information.

### UC-08: Manage Wishlist *(Sprint 4)*
* **Primary Actor:** Tenant
* **Related FRs & User Stories:** `FR-19`, `FR-20`, `FR-21` | `US-15`, `US-16`, `US-17`
* **Preconditions:** Tenant is viewing properties or their saved wishlist.
* **Main Success Flow:**
  1. Tenant clicks Save/Shortlist on a property card or detail view.
  2. System adds the listing to the tenant's wishlist without creating duplicate entries.
  3. Tenant opens the Wishlist view to inspect saved properties.
  4. Tenant removes unwanted properties from the wishlist without deleting the listing itself.
* **Alternate / Exception Flows:**
  * *A1 (Empty Wishlist):* System displays a clear empty-state message.
* **Postconditions:** Tenant's wishlist accurately reflects saved listings.

### UC-09: Set Commute Preferences *(Sprint 4)*
* **Primary Actor:** Tenant
* **Related FRs & User Stories:** `FR-28` | `US-18`
* **Preconditions:** Tenant is authenticated and configuring search/commute settings.
* **Main Success Flow:**
  1. Tenant enters a preferred commute destination and commute constraints (e.g., max travel time/distance).
  2. System validates and saves the preferences for the tenant.
  3. System confirms that preferences are stored.
* **Alternate / Exception Flows:**
  * *A1 (Invalid Input):* System rejects invalid constraints with clear feedback.
* **Postconditions:** Commute preferences are persisted for proximity-aware recommendations.

### UC-10: AI Natural-Language Search & Proximity-Aware Recommendations *(Sprint 5)*
* **Primary Actor:** Tenant  
* **Secondary Actor:** External AI Service
* **Related FRs & User Stories:** `FR-14`, `FR-15`, `FR-16`, `FR-17`, `FR-29` | `US-13`, `US-14`, `US-19`
* **Preconditions:** Tenant opens the AI recommendation interface; property data and embeddings/descriptions exist.
* **Main Success Flow:**
  1. Tenant enters rental requirements in natural language.
  2. System validates non-empty input and extracts structured preferences (budget, location, amenities, lifestyle).
  3. System performs semantic similarity retrieval over available listings and factors in proximity to important locations (`FR-29`).
  4. System ranks candidate properties by relevance and displays results within 5 seconds (`NFR-02`).
* **Alternate / Exception Flows:**
  * *A1 (Empty Input / No Matches):* System provides feedback or empty-result guidance.
  * *A2 (AI Service Unavailable):* System triggers fallback handling and informs the user gracefully.
* **Postconditions:** Ranked, proximity-aware property recommendations are presented to the tenant.

### UC-11: Generate, Save & Manage Landlord Questions *(Sprint 5)*
* **Primary Actor:** Tenant / Registered User  
* **Secondary Actor:** External AI Service
* **Related FRs & User Stories:** `FR-22`, `FR-23`, `FR-24` | `US-20`, `US-21`, `US-22`
* **Preconditions:** User is viewing a property listing or their saved questions list.
* **Main Success Flow:**
  1. Tenant requests or views generated questions tailored to the selected property and tenant requirements.
  2. System generates and displays relevant questions (e.g., deposit rules, utilities, maintenance).
  3. User selects questions to save to their personal collection.
  4. User views or deletes saved questions as needed.
* **Alternate / Exception Flows:**
  * *A1 (Generation Failure / Missing Info):* System reports limitation or provides fallback checklist questions.
* **Postconditions:** Relevant questions are generated and user's saved question collection is updated.

### UC-12: Administer Users, Listings & Reported Content *(Sprint 6)*
* **Primary Actor:** Administrator
* **Related FRs & User Stories:** `FR-25`, `FR-26`, `FR-27` | `US-23`, `US-24`, `US-25`
* **Preconditions:** User is authenticated with the `Administrator` role.
* **Main Success Flow:**
  1. Administrator opens the admin moderation dashboard.
  2. Administrator views registered users and active/reported property listings.
  3. Administrator updates user status, removes inappropriate/invalid listings, and resolves reported content.
  4. System persists moderation actions and confirms completion.
* **Alternate / Exception Flows:**
  * *A1 (Non-Admin Access):* System rejects request (`403 Forbidden`).
* **Postconditions:** Users, listings, and reports reflect updated moderation states.

---

## 4. Sprint Backlog & User Stories (Aligned to 6-Sprint Plan)

### Sprint 1 — Requirement Elicitation, Analysis and Project Foundation *(Weeks 1–2)*
*Sprint 1 covers requirement validation (`FR-01`–`FR-17`, `FR-19`–`FR-29`, `NFR-01`–`NFR-18`), SRS baseline, use-case diagram, initial ERD, system architecture, API contracts, repository setup, and local environment configuration (`S1-01`–`S1-12`).*

---

### Sprint 2 — Authentication and User Management *(Weeks 3–4)*

#### US-01 — Register an Account
* **Actor:** Tenant / Landlord | **Related FR:** `FR-01` | **Priority:** High | **Status:** Implemented
* **Story:** As a prospective user, I want to register as a tenant or landlord so that I can create an account appropriate to how I use RentMatchAI.
* **Acceptance Criteria:**
  * Given the user is not already registered, when they submit valid required registration details and select Tenant or Landlord, then the system creates an account with the selected role.
  * Given required registration data is missing or invalid, when registration is submitted, then the system rejects it and identifies the fields requiring correction.
  * Given registration cannot be completed, then the system does not create a partially valid account and provides an understandable failure message.

#### US-02 — Log In and Log Out
* **Actor:** Tenant / Landlord / Administrator | **Related FR:** `FR-02` | **Priority:** High | **Status:** Implemented
* **Story:** As a registered user, I want to log in and log out securely so that I can access my account and end my authenticated session when finished.
* **Acceptance Criteria:**
  * Given an active account and valid credentials, when the user logs in, then the system authenticates the user and grants access appropriate to their role.
  * Given invalid credentials, when login is attempted, then access is denied and a clear, non-sensitive error is shown.
  * When an authenticated user logs out, then the session or authentication token is invalidated according to the system's authentication design.

#### US-03 — Manage My Profile
* **Actor:** Registered User | **Related FR:** `FR-03` | **Priority:** High | **Status:** Implemented
* **Story:** As a registered user, I want to view and update my profile information so that my account details remain current.
* **Acceptance Criteria:**
  * The user can view their own profile information.
  * The user can update permitted profile fields and submit the changes.
  * The system validates submitted values, persists valid changes, and provides success or error feedback.
  * A user cannot view or change another user's profile through ordinary profile operations.

#### US-04 — Use Role-Appropriate Features
* **Actor:** Tenant / Landlord / Administrator | **Related FR:** `FR-04` | **Priority:** High | **Status:** Implemented
* **Story:** As a user, I want the system to provide access according to my role so that restricted features and data are protected.
* **Acceptance Criteria:**
  * The system identifies the authenticated user's role.
  * Tenant, landlord, and administrator access is limited to the operations authorized for that role.
  * An unauthorized operation is denied without changing protected data, and appropriate feedback is provided.

---

### Sprint 3 — Landlord Property Management *(Weeks 5–6)*

#### US-05 — Create a Property Listing
* **Actor:** Landlord | **Related FR:** `FR-05`, `FR-07` | **Priority:** High | **Status:** Mostly Implemented *(image persistence partial)*
* **Story:** As a landlord, I want to create a rental property listing with its details and images so that tenants can discover the property.
* **Acceptance Criteria:**
  * An authenticated landlord can provide rent, location, amenities, property type, and property images.
  * The system validates required data and uploaded images before saving.
  * A valid listing is saved and associated with the landlord; invalid submissions are rejected with actionable feedback.

#### US-06 — Update or Delete My Property Listing
* **Actor:** Landlord | **Related FR:** `FR-06` | **Priority:** High | **Status:** Implemented
* **Story:** As a landlord, I want to update or delete my property listings so that I can keep listing information accurate and remove listings I no longer wish to offer.
* **Acceptance Criteria:**
  * The landlord can update listing details and delete any listing they own.
  * The system prevents a landlord from updating or deleting another landlord's listing.
  * The system confirms successful updates or deletion and reports failures without corrupting listing data.

#### US-07 — View and Manage My Listings
* **Actor:** Landlord | **Related FR:** `FR-08` | **Priority:** High | **Status:** Implemented
* **Story:** As a landlord, I want to view and manage my listed properties so that I can oversee the properties I have posted.
* **Acceptance Criteria:**
  * The landlord can view the listings associated with their account and access permitted management actions.
  * Listings belonging to other landlords are not exposed through this view.

---

### Sprint 4 — Property Discovery, Search, Wishlist & Commute Preferences *(Weeks 7–8)*

#### US-08 — Browse Available Properties
* **Actor:** Tenant | **Related FR:** `FR-09` | **Priority:** High | **Status:** Implemented
* **Story:** As a tenant, I want to browse available rental properties so that I can explore potential homes.
* **Acceptance Criteria:**
  * An authenticated tenant can open the property-browsing view and inspect available listings.
  * Empty result sets are handled with a clear message, and unavailable properties are excluded.

#### US-09 — Search for Properties
* **Actor:** Tenant | **Related FR:** `FR-10` | **Priority:** High | **Status:** Implemented
* **Story:** As a tenant, I want to search for properties using a location and other supported criteria so that I can find listings relevant to my needs.
* **Acceptance Criteria:**
  * The tenant can submit a search using location and supported criteria and receive matching listings.
  * Invalid inputs and zero-match searches produce clear feedback.

#### US-10 — Filter Property Results
* **Actor:** Tenant | **Related FR:** `FR-11` | **Priority:** High | **Status:** Implemented
* **Story:** As a tenant, I want to filter properties by budget, property type, amenities, and other supported preferences so that I can narrow the results.
* **Acceptance Criteria:**
  * The tenant can apply, combine, and clear supported filters and immediately see updated results.

#### US-11 — Sort Property Results
* **Actor:** Tenant | **Related FR:** `FR-12` | **Priority:** Medium | **Status:** Implemented
* **Story:** As a tenant, I want to sort search results by relevant attributes such as rental price so that I can review listings in a useful order.
* **Acceptance Criteria:**
  * The tenant can select supported sort attributes and view consistently ordered results.

#### US-12 — View Property Details
* **Actor:** Tenant | **Related FR:** `FR-13` | **Priority:** High | **Status:** Implemented
* **Story:** As a tenant, I want to view detailed information about a property so that I can assess it before deciding whether to save or consider it.
* **Acceptance Criteria:**
  * The detail view displays available images, rent, location, amenities, and stored property specifications.
  * Unavailable or missing listings show a clear error message.

#### US-15 — Save a Property to My Wishlist
* **Actor:** Tenant | **Related FR:** `FR-19` | **Priority:** High | **Status:** Implemented
* **Story:** As a tenant, I want to save a property to my wishlist so that I can keep track of properties I may want to rent.
* **Acceptance Criteria:**
  * The tenant can save an available property without creating duplicate entries, with confirmation feedback.

#### US-16 — Remove a Property from My Wishlist
* **Actor:** Tenant | **Related FR:** `FR-20` | **Priority:** High | **Status:** Implemented
* **Story:** As a tenant, I want to remove a property from my wishlist so that I can discard properties I am no longer considering.
* **Acceptance Criteria:**
  * Removing a wishlist entry deletes it only from the tenant's saved collection without deleting the listing itself.

#### US-17 — View My Wishlist
* **Actor:** Tenant | **Related FR:** `FR-21` | **Priority:** High | **Status:** Implemented
* **Story:** As a tenant, I want to view my saved properties so that I can revisit the listings I have shortlisted.
* **Acceptance Criteria:**
  * The tenant can view their own saved listings, with empty-state handling and privacy isolation between tenants.

#### US-18 — Set Commute Preferences
* **Actor:** Tenant | **Related FR:** `FR-28` | **Priority:** Medium | **Status:** Partially Implemented
* **Story:** As a tenant, I want to specify a preferred commute destination and commute constraints so that commute needs can be considered when recommending properties.
* **Acceptance Criteria:**
  * The tenant can specify a commute destination and supported constraints, which are validated and saved for that tenant.

---

### Sprint 5 — AI Recommendations and Landlord Questions *(Weeks 9–10)*

#### US-13 — Describe Rental Requirements in Natural Language
* **Actor:** Tenant | **Related FR:** `FR-14` | **Priority:** High | **Status:** Partially Implemented *(Issue `#20`)*
* **Story:** As a tenant, I want to describe my rental requirements in natural language so that I can express what I need without manually setting every search field.
* **Acceptance Criteria:**
  * The tenant can submit non-empty natural-language rental requirements; empty/invalid inputs receive clear validation feedback.

#### US-14 — Receive Preference-Based Property Recommendations
* **Actor:** Tenant | **Related FR:** `FR-15`, `FR-16`, `FR-17` | **Priority:** High | **Status:** Partially Implemented
* **Story:** As a tenant, I want the system to extract my rental preferences and recommend and rank properties by semantic relevance so that I can discover listings that best match my requirements.
* **Acceptance Criteria:**
  * The system extracts budget, location, amenities, and lifestyle preferences from natural-language input.
  * The system recommends and ranks properties using semantic similarity within 5 seconds (`NFR-02`) and handles zero-match cases cleanly.

#### US-19 — Receive Proximity-Aware Recommendations
* **Actor:** Tenant | **Related FR:** `FR-29` | **Priority:** Medium | **Status:** Partially Implemented
* **Story:** As a tenant, I want recommendations to consider proximity to important locations so that the suggested properties account for location convenience.
* **Acceptance Criteria:**
  * Proximity to important locations influences recommendation results; unavailable location data is handled without fabricating proximity claims.

#### US-20 — Generate Questions to Ask a Landlord
* **Actor:** Tenant | **Related FR:** `FR-22` | **Priority:** High | **Status:** Implemented *(template-based)*
* **Story:** As a tenant, I want relevant questions to be generated from property information and my requirements so that I can identify what to ask a landlord.
* **Acceptance Criteria:**
  * The system generates and displays relevant questions based on property details and tenant needs, communicating limitations if data is missing.

#### US-21 — Save Selected Generated Questions
* **Actor:** Registered User | **Related FR:** `FR-23` | **Priority:** High | **Status:** Not Implemented
* **Story:** As a user, I want to save selected generated questions for future reference so that I can revisit questions I may want to ask later.
* **Acceptance Criteria:**
  * The user can select and save generated questions exclusively to their own collection with confirmation feedback.

#### US-22 — View and Manage Saved Questions
* **Actor:** Registered User | **Related FR:** `FR-24` | **Priority:** High | **Status:** Not Implemented
* **Story:** As a user, I want to view and manage my saved questions so that I can revisit or remove questions when they are no longer useful.
* **Acceptance Criteria:**
  * The user can view and remove their own saved questions while isolation from other users is enforced.

---

### Sprint 6 — Administration, Integration & Quality Validation *(Weeks 11–12)*

#### US-23 — Manage Registered Users
* **Actor:** Administrator | **Related FR:** `FR-25` | **Priority:** Low | **Status:** Not Implemented
* **Story:** As an administrator, I want to view and manage registered users so that I can administer user accounts on the platform.
* **Acceptance Criteria:**
  * Only an authorized administrator can view and manage user accounts; unauthorized attempts are rejected.

#### US-24 — Monitor and Manage Property Listings
* **Actor:** Administrator | **Related FR:** `FR-26` | **Priority:** Low | **Status:** Not Implemented
* **Story:** As an administrator, I want to monitor and manage property listings so that I can oversee listings published on the platform.
* **Acceptance Criteria:**
  * Only an authorized administrator can view and perform listing-management operations with consistent persistence.

#### US-25 — Remove Inappropriate Listings and Manage Reported Content
* **Actor:** Administrator | **Related FR:** `FR-27` | **Priority:** Low | **Status:** Not Implemented
* **Story:** As an administrator, I want to remove inappropriate or invalid listings and manage reported content so that unsuitable content can be addressed.
* **Acceptance Criteria:**
  * An authorized administrator can remove inappropriate/invalid listings and resolve reported content cleanly.

---

## 5. Non-Functional Requirement Verification Matrix

| NFR | Category | Primary Sprint(s) | Coverage & Verification |
| :--- | :--- | :--- | :--- |
| **NFR-01** | Performance | Sprints 2–6 (consolidated in 6) | Measure standard API response times (≤ 2s) across `US-01`–`US-12` |
| **NFR-02** | Performance | Sprint 5; formal test in 6 | Measure AI recommendation latency (≤ 5s) for `US-14`, `US-19` |
| **NFR-03** | Security | Sprint 2 onward | Verify `bcrypt` password hashing in `US-01`, `US-02` |
| **NFR-04** | Security | Sprints 2–6 | Negative role/ownership authorization tests (`US-04`, `US-06`, `US-07`, `US-21`–`US-25`) |
| **NFR-05** | Security | Deployment / Sprint 6 | Verify HTTPS/TLS across all client-server transmissions |
| **NFR-06** | Security | Sprints 2–6 | Input validation and sanitization tests (`US-01`, `US-03`, `US-05`, `US-09`–`US-14`, `US-18`, `US-20`) |
| **NFR-07** | Reliability | Sprints 3–6 | Verify error handling does not corrupt stored user/property data |
| **NFR-08** | Availability | Sprint 6 / Post-deployment | Monitor deployment availability (≥ 99% target) |
| **NFR-09** | Scalability | Design in Sprint 1; assess in 6 | Review modular design & test expected user/listing load |
| **NFR-10** | Usability | Sprints 2–6 | Task-based GUI walkthroughs for tenants and landlords |
| **NFR-11** | Usability | Sprints 2–6 | Verify success, validation, empty-state, and error feedback |
| **NFR-12** | Maintainability | Sprints 1–6 | Modular separation across frontend, backend, DB, and AI |
| **NFR-13** | Maintainability | Sprints 1–6 | Maintain API, schema, and UML design docs (`docs/`) |
| **NFR-14** | Compatibility | Sprint 6 | Cross-browser testing on modern web browsers |
| **NFR-15** | Data Integrity | Sprints 2–6 | Relational DB constraints, foreign keys, and transaction tests |
| **NFR-16** | Privacy | Sprints 2–6 | Enforce role-restricted personal data access (`US-03`, `US-04`, `US-17`, `US-21`–`US-23`) |
| **NFR-17** | Backup/Recovery | Sprint 6 | Document and test database backup/restore procedure |
| **NFR-18** | Testability | Sprints 1–6 | Unit, integration, and system test suites (`PyTest`, GUI, acceptance tests) |

---

## 6. Requirements Traceability Matrix (RTM)

| FR ID | Use Case | User Story | Sprint | Status |
| :--- | :--- | :--- | :--- | :--- |
| `FR-01` | `UC-01` | `US-01` | Sprint 2 | Implemented |
| `FR-02` | `UC-02` | `US-02` | Sprint 2 | Implemented |
| `FR-03` | `UC-03` | `US-03` | Sprint 2 | Implemented |
| `FR-04` | `UC-01`, `UC-02` | `US-04` | Sprint 2 | Implemented |
| `FR-05`, `FR-07` | `UC-04` | `US-05` | Sprint 3 | Mostly Implemented |
| `FR-06` | `UC-05` | `US-06` | Sprint 3 | Implemented |
| `FR-08` | `UC-05` | `US-07` | Sprint 3 | Implemented |
| `FR-09` | `UC-06` | `US-08` | Sprint 4 | Implemented |
| `FR-10` | `UC-06` | `US-09` | Sprint 4 | Implemented |
| `FR-11` | `UC-06` | `US-10` | Sprint 4 | Implemented |
| `FR-12` | `UC-06` | `US-11` | Sprint 4 | Implemented |
| `FR-13` | `UC-07` | `US-12` | Sprint 4 | Implemented |
| `FR-19`–`FR-21` | `UC-08` | `US-15`–`US-17` | Sprint 4 | Implemented |
| `FR-28` | `UC-09` | `US-18` | Sprint 4 | Partially Implemented |
| `FR-14`–`FR-17` | `UC-10` | `US-13`, `US-14` | Sprint 5 | Partially Implemented |
| `FR-29` | `UC-10` | `US-19` | Sprint 5 | Partially Implemented |
| `FR-22` | `UC-11` | `US-20` | Sprint 5 | Implemented |
| `FR-23`, `FR-24` | `UC-11` | `US-21`, `US-22` | Sprint 5 | Not Implemented |
| `FR-25`–`FR-27` | `UC-12` | `US-23`–`US-25` | Sprint 6 | Not Implemented |
