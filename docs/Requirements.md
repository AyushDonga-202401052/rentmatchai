# RentMatchAI — Functional and Non-Functional Requirements Specification

**Project:** RentMatchAI – Personalized Rental Assistant  
**Course:** IT314 — Software Engineering (Autumn 2026–27)

---

## 1. Functional Requirements (FR)

### A. User Authentication and Management *(Sprint 2)*
* **FR-01:** The system shall allow users to register as tenants or landlords.
* **FR-02:** The system shall allow registered users to log in and log out securely.
* **FR-03:** The system shall allow users to view and update their profile information.
* **FR-04:** The system shall provide role-based access control for tenants, landlords, and administrators.

### B. Property Management — Landlord *(Sprint 3)*
* **FR-05:** The system shall allow landlords to add new rental property listings.
* **FR-06:** The system shall allow landlords to update or delete their property listings.
* **FR-07:** The system shall allow landlords to upload property images and provide details such as rent, location, amenities, and property type.
* **FR-08:** The system shall allow landlords to view and manage their listed properties.

### C. Property Discovery and Search — Tenant *(Sprint 4)*
* **FR-09:** The system shall allow tenants to browse available rental properties.
* **FR-10:** The system shall allow tenants to search properties using location and other search criteria.
* **FR-11:** The system shall allow tenants to filter properties based on budget, property type, amenities, and other preferences.
* **FR-12:** The system shall allow tenants to sort search results based on relevant attributes such as rental price.
* **FR-13:** The system shall display detailed information about each property, including images, rent, location, and amenities.

### D. AI-Based Personalized Recommendations *(Sprint 5)*
* **FR-14:** The system shall allow tenants to describe their rental requirements using natural language.
* **FR-15:** The system shall extract relevant preferences such as budget, location, amenities, and lifestyle requirements from natural-language input.
* **FR-16:** The system shall recommend properties based on semantic similarity between tenant requirements and property descriptions.
* **FR-17:** The system shall rank recommended properties based on their relevance to tenant preferences.

### E. Wishlist Management *(Sprint 4)*
* **FR-19:** The system shall allow tenants to save properties to their wishlist.
* **FR-20:** The system shall allow tenants to remove properties from their wishlist.
* **FR-21:** The system shall allow tenants to view their saved properties.

### F. AI-Based Landlord Questions *(Sprint 5)*
* **FR-22:** The system shall generate relevant questions that tenants can ask landlords based on property information and tenant requirements.
* **FR-23:** The system shall allow users to save selected generated questions for future reference.
* **FR-24:** The system shall allow users to view and manage their saved questions.

### G. Administration *(Sprint 6)*
* **FR-25:** The system shall allow administrators to view and manage registered users.
* **FR-26:** The system shall allow administrators to monitor and manage property listings.
* **FR-27:** The system shall allow administrators to remove inappropriate or invalid listings and manage reported content.

### H. Commute & Proximity Preferences *(Sprints 4 & 5)*
* **FR-28:** The system shall allow tenants to specify their preferred commute destination and commute constraints. *(Sprint 4)*
* **FR-29:** The system shall consider proximity to important locations when recommending properties. *(Sprint 5)*

---

## 2. Non-Functional Requirements (NFR)

* **NFR-01 – Performance:** The system shall respond to standard API requests within 2 seconds under normal operating conditions.
* **NFR-02 – Performance:** The system shall generate property recommendations within 5 seconds under normal operating conditions.
* **NFR-03 – Security:** The system shall store passwords using secure password hashing algorithms.
* **NFR-04 – Security:** The system shall enforce role-based authorization to prevent unauthorized access to restricted resources.
* **NFR-05 – Security:** The system shall protect sensitive data during transmission using HTTPS/TLS.
* **NFR-06 – Security:** The system shall validate and sanitize user inputs to prevent common security vulnerabilities.
* **NFR-07 – Reliability:** The system shall handle unexpected failures without corrupting stored user or property data.
* **NFR-08 – Availability:** The system shall target at least 99% availability during normal operational periods.
* **NFR-09 – Scalability:** The system shall support an increasing number of users and property listings without requiring major architectural changes.
* **NFR-10 – Usability:** The system shall provide an intuitive and user-friendly interface for tenants and landlords.
* **NFR-11 – Usability:** The system shall provide clear feedback for successful operations, validation errors, and failed requests.
* **NFR-12 – Maintainability:** The system shall follow a modular architecture to simplify debugging, maintenance, and future enhancements.
* **NFR-13 – Maintainability:** The system shall maintain proper technical documentation for APIs, database schemas, and system components.
* **NFR-14 – Compatibility:** The system shall function correctly on commonly used modern web browsers.
* **NFR-15 – Data Integrity:** The system shall maintain consistency of stored data through appropriate database constraints and transaction management.
* **NFR-16 – Privacy:** The system shall restrict access to personal information according to user roles and applicable privacy requirements.
* **NFR-17 – Backup and Recovery:** The system shall support regular database backups and recovery in case of data loss or system failure.
* **NFR-18 – Testability:** The system shall be designed to support unit testing, integration testing, and system testing.

---

## 3. Priority Classification

### Functional Requirements
* **High Priority:**
  * Authentication and user management (`FR-01`–`FR-04`)
  * Property management (`FR-05`–`FR-08`)
  * Property search and filtering (`FR-09`–`FR-13`)
  * AI-based property recommendations (`FR-14`–`FR-17`)
  * Wishlist management (`FR-19`–`FR-21`)
  * AI-generated landlord questions (`FR-22`–`FR-24`)
* **Medium Priority:**
  * Commute destination constraints and proximity-aware recommendations (`FR-28`, `FR-29`)
* **Low Priority:**
  * Administrative management (`FR-25`–`FR-27`)
  * Advanced analytics and additional administrative features

### Non-Functional Requirements
* **High Priority:** Security (`NFR-03`–`NFR-06`), Performance (`NFR-01`, `NFR-02`), Reliability (`NFR-07`), Data integrity (`NFR-15`)
* **Medium Priority:** Scalability (`NFR-09`), Maintainability (`NFR-12`, `NFR-13`), Privacy (`NFR-16`), Backup and recovery (`NFR-17`)

---

## 4. Requirement Implementation Status (Completed vs. Pending)

| Feature Area | FR IDs | Planned Sprint | Implementation Status | Notes |
| :--- | :--- | :--- | :--- | :--- |
| **Authentication & Profiles** | `FR-01`–`FR-04` | Sprint 2 | **Completed** | Registration, JWT login, Google OAuth, profile updates, and tenant/landlord RBAC are live. |
| **Property Management** | `FR-05`–`FR-08` | Sprint 3 | **Mostly Completed** | Listing CRUD and ownership authorization (`403 Forbidden`) work; persistent backend image storage uses fallback media. |
| **Discovery, Search & Sort** | `FR-09`–`FR-13` | Sprint 4 | **Completed** | Browse, keyword search, locality/BHK/furnishing/budget filters, sorting, and detail view with WhatsApp inquiry are live. |
| **Wishlist Management** | `FR-19`–`FR-21` | Sprint 4 | **Completed** | Save, remove, and view shortlisted properties work via client-side persistence. |
| **Commute Preferences** | `FR-28` | Sprint 4 | **Partially Implemented** | Commute time estimates and sorting exist; custom user commute destination & max-time inputs are partial. |
| **AI Recommendations & Proximity** | `FR-14`–`FR-17`, `FR-29` | Sprint 5 | **Partially Implemented** | Match percentage badges and structured *"Why this home could fit"* rationale work; full NLP semantic retrieval remains pending (Issue `#20`). |
| **AI Landlord Questions** | `FR-22`–`FR-24` | Sprint 5 | **Partially Implemented** | Visit questions render on property detail pages (`FR-22`); saving and managing selected questions (`FR-23`, `FR-24`) are pending. |
| **Administration & Moderation** | `FR-25`–`FR-27` | Sprint 6 | **Not Implemented** | Low-priority admin user/listing moderation panel and abuse reporting workflow were not completed in the current release. |
