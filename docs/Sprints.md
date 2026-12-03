# RentMatchAI — Sprint Plan

## Sprint 1 – Requirements, Design and Project Setup

| ID | Work Item | Expected Output |
|---|---|---|
| S1-01 | Identify stakeholders, user groups and their goals (tenant, landlord, administrator). | Stakeholder register and stakeholder needs. |
| S1-02 | Conduct requirement elicitation through team/stakeholder discussions and brainstorming. | Elicitation notes and use scenarios. |
| S1-03 | Review the finalized FR list with stakeholders/team; clarify inputs and outputs. | Reviewed FR list and clarification log. |
| S1-04 | Review the finalized NFR list; define how measurable targets such as 2-second API response, 5-second recommendations and 99% availability will be tested. | NFR verification approach and assumptions. |
| S1-05 | Confirm product scope, exclusions, assumptions, constraints and priority order. | Scope statement and prioritized product backlog; SRS baseline. |
| S1-06 | Prepare use-case diagram(s), user flows and high-level system architecture. | Use-case and architecture diagrams; initial ERD and data dictionary outline; initial API/interface contract. |
| S1-07 | Set up repository structure, branch/PR conventions, issue board and coding guidelines. | Working GitHub workflow. |
| S1-08 | Set up local frontend/backend environments and PostgreSQL connectivity; configure SQLAlchemy/Alembic baseline if ready. | Reproducible development setup. |
| S1-09 | Break approved requirements into user stories and initial acceptance criteria; estimate work for Sprint 2 onward. | Product backlog and Sprint 2 candidate backlog. |

---

## Sprint 2 – User Account and Authentication

| ID | Work Item | Expected Output |
|---|---|---|
| S2-01 | Implement user data model and database migration for account and role information. | User schema and migration. |
| S2-02 | Implement tenant and landlord registration with server-side validation. | Registration API and UI. |
| S2-03 | Implement login/logout and secure session or token handling. | Authentication APIs and UI. |
| S2-04 | Hash passwords using an appropriate secure password-hashing approach; never store plaintext passwords. | Password storage implementation. |
| S2-05 | Implement role-based authorization for tenant, landlord and administrator roles. | Authorization checks and role guards. |
| S2-06 | Implement profile view and update functionality. | Profile API and UI. |
| S2-07 | Add input validation, consistent error responses and user-facing success/failure feedback. | Validation and error handling. |
| S2-08 | Write unit and API tests for registration, login, profile updates and role restrictions. | Automated test suite. |
| S2-09 | Review access controls and ensure one user cannot access another user's protected profile data. | Security test results. |

---

## Sprint 3 – Property Listing Management

| ID | Work Item | Expected Output |
|---|---|---|
| S3-01 | Finalize property, image and amenity data structures; create migrations. | Property schema and migrations. |
| S3-02 | Implement API to create a property listing with rent, location, amenities and property type. | Create-property API. |
| S3-03 | Implement property image upload and validation for permitted file types and size limits. | Image upload flow. |
| S3-04 | Implement landlord property listing/dashboard endpoint and UI. | Landlord property dashboard. |
| S3-05 | Implement property update and delete operations with ownership authorization. | Update/delete APIs and UI. |
| S3-06 | Add validation for required fields and invalid property data. | Property validation rules. |
| S3-07 | Implement database constraints and transaction handling for consistent property data. | Integrity controls. |
| S3-08 | Write unit and integration tests for property CRUD, image handling and authorization. | Property management tests. |
| S3-09 | Document property APIs and update the data dictionary. | API and schema documentation. |

---

## Sprint 4 – Property Discovery and Wishlist

| ID | Work Item | Expected Output |
|---|---|---|
| S4-01 | Implement endpoint to browse available properties and retrieve property details. | Browse and detail APIs. |
| S4-02 | Implement search by location and supported search criteria. | Property search API. |
| S4-03 | Implement filters for budget, property type, amenities, location and supported preferences. | Filter functionality. |
| S4-04 | Implement sorting and pagination for property search results. | Sort/pagination functionality. |
| S4-05 | Implement wishlist data model and migrations with user/property relationship. | Wishlist schema. |
| S4-06 | Implement save, remove and view wishlist operations. | Wishlist APIs and UI. |
| S4-07 | Validate search and wishlist authorization, data integrity and performance against agreed test data. | Search/wishlist test results. |
| S4-08 | Document supported search fields and API behavior. | Search API documentation. |

---

## Sprint 5 – AI-Powered Natural-Language Search and Recommendations

| ID | Work Item | Expected Output |
|---|---|---|
| S5-01 | Develop interface for input of natural language. | AI interface specification; natural-language search UI/API. |
| S5-02 | Implement extraction/normalization of budget, location, amenities and lifestyle preferences as per the input given. | Preference extraction pipeline. |
| S5-03 | Prepare property text/features for semantic retrieval and generate/store embeddings using the selected approach. | Property embedding pipeline. |
| S5-04 | Implement semantic similarity retrieval over available properties. | Semantic retrieval service. |
| S5-05 | Implement ranking of candidate properties based on extracted preferences. | Recommendation ranking logic. |
| S5-06 | Generate relevant questions tenants can ask landlords based on property details and tenant requirements. | Question-generation service. |
| S5-07 | Implement saving selected generated questions and viewing/managing saved questions. | Saved questions APIs and UI. |
| S5-08 | Evaluate recommendation relevance with a small agreed test set and test recommendation latency against NFR-02. | Evaluation notes and latency results. |
| S5-09 | Add fallback/error handling for unavailable AI services, empty results and incomplete user input. | AI error/fallback handling. |

---

## Sprint 6 – Administration, Testing and Deployment

| ID | Work Item | Expected Output |
|---|---|---|
| S6-01 | Implement administrator page for registered-user management. | Admin user management. |
| S6-02 | Implement administrator page for property listings. | Admin listing management. |
| S6-03 | Implement removal of inappropriate/invalid listings and handling of reported content, consistent with the agreed reporting workflow. | Moderation workflow. |
| S6-04 | Run end-to-end tests across registration, listing creation, discovery, wishlist, AI recommendations and saved questions. | End-to-end test results. |
| S6-05 | Run security tests for authentication, role access, ownership checks, input validation and sensitive-data handling. | Security test report. |
| S6-06 | Measure standard API response times and recommendation response times under a documented normal test workload. | Performance test report. |
| S6-07 | Verify recovery and data integrity. | Recovery and integrity test evidence. |
| S6-08 | Check browser compatibility and usability; resolve high-severity issues. | Compatibility/usability results. |
| S6-09 | Review modularity, error logs, API documentation and database documentation. | Technical documentation and maintainability review. |
| S6-10 | Prepare deployment configuration, environment variables/secrets handling, database migration and release checklist. | Deployment package/checklist. |
| S6-11 | Deploy the application to the agreed environment and perform smoke tests. | Deployed application and smoke-test results. |
| S6-12 | Prepare final user guide, known limitations and demonstration script, along with documentation of each testing activity. | Final documentation and demo. |
