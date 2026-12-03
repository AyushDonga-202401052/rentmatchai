# RentMatchAI — Sprint Plan

**Project:** RentMatchAI – Personalized Rental Assistant  
**Course:** IT314 — Software Engineering (Autumn 2026–27)  
**Methodology:** Agile Scrum  
**Team Size:** 9 Members  
**Total Sprints:** 6

---

## 1. Sprint Overview

The project is divided into six sprints. Each sprint focuses on a specific set of features and deliverables required to develop the RentMatchAI system.

## 2. Sprint Details

### Sprint 1 – Requirement Validation and Project Setup

**Goal:** Finalize project requirements, system design, and development environment.

**Requirement Coverage:** FR-01 to FR-17, FR-19 to FR-29, and NFR-01 to NFR-18.

**Planned Tasks:**
- Review and validate functional and non-functional requirements.
- Identify stakeholders and define project scope.
- Prepare and finalize the Software Requirements Specification (SRS).
- Prepare use case diagrams, architecture diagrams, and ER diagrams.
- Define initial API interfaces and system structure.
- Set up the GitHub repository and development environment.
- Prepare user stories and the product backlog.

**Deliverables:**
- Finalized SRS document.
- Use case and system design diagrams.
- Initial database design.
- Configured development environment.
- Product backlog.

### Sprint 2 – Authentication and User Management

**Goal:** Implement secure authentication and user account management.

**Requirement Coverage:** FR-01 to FR-04.

**Planned Tasks:**
- Implement user registration and login.
- Implement logout functionality.
- Implement secure password hashing.
- Implement session or token-based authentication.
- Implement role-based access control for tenants, landlords, and administrators.
- Implement user profile creation and management.
- Add input validation and error handling.
- Write unit tests for authentication and user management.

**Deliverables:**
- Working authentication system.
- User profile management.
- Role-based access control.
- Authentication test results.

### Sprint 3 – Landlord Property Management

**Goal:** Enable landlords to manage their rental property listings.

**Requirement Coverage:** FR-05 to FR-08.

**Planned Tasks:**
- Create property database models and migrations.
- Implement property listing creation.
- Implement property viewing and details.
- Implement property update and deletion.
- Add property information such as rent, location, property type, and amenities.
- Implement property image upload.
- Ensure landlords can manage only their own listings.
- Write unit tests for property management.

**Deliverables:**
- Property management module.
- Property listing and image upload functionality.
- Property management test results.

### Sprint 4 – Property Discovery, Search, Wishlist, and Commute

**Goal:** Enable tenants to discover and manage properties based on their preferences.

**Requirement Coverage:** FR-09 to FR-13, FR-19 to FR-21, and FR-28.

**Planned Tasks:**
- Implement property browsing and detailed property views.
- Implement property search functionality.
- Add filters and sorting options.
- Implement wishlist functionality.
- Allow tenants to save and manage preferred properties.
- Implement commute destination and preference management.
- Add relevant property information to search results.
- Write tests for search, filters, wishlist, and commute features.

**Deliverables:**
- Property discovery and search module.
- Filtering and sorting functionality.
- Wishlist functionality.
- Commute preference management.
- Test results.

### Sprint 5 – AI Recommendations and Landlord Questions

**Goal:** Implement AI-based property recommendations and question generation.

**Requirement Coverage:** FR-14 to FR-17, FR-22 to FR-24, and FR-29.

**Planned Tasks:**
- Implement natural language preference input.
- Extract user preferences from natural language queries.
- Implement semantic search and property retrieval.
- Develop property ranking and recommendation logic.
- Include relevant location and proximity preferences.
- Generate questions tenants can ask landlords.
- Allow users to save generated questions.
- Add error handling and tests for AI-related functionality.

**Deliverables:**
- AI-based property recommendation module.
- Natural language preference processing.
- Landlord question generation.
- AI functionality test results.

### Sprint 6 – Administration, Testing, and Deployment

**Goal:** Complete administrative functionality, verify the system, and prepare it for deployment.

**Requirement Coverage:** FR-25 to FR-27, overall functional requirements, and NFR-01 to NFR-18.

**Planned Tasks:**
- Implement administrative user management.
- Implement listing management and moderation functionality.
- Integrate all system modules.
- Perform functional, integration, and system testing.
- Verify performance, security, reliability, and usability requirements.
- Test backup and recovery procedures.
- Verify browser and device compatibility.
- Fix identified defects.
- Prepare deployment configuration and deploy the application.
- Perform final smoke testing and prepare the project demonstration.

**Deliverables:**
- Administrative module.
- Integrated and tested application.
- Test reports.
- Deployed application.
- Final project documentation and demonstration.

---

## 3. Definition of Done

A sprint task will be considered complete when:

- Its defined acceptance criteria are satisfied.
- The implemented functionality passes the required tests.
- Code has been reviewed and merged into the main branch.
- No unresolved critical defects remain.
- Relevant documentation is updated.

## 4. Scope Notes

- The sprint plan is based on the finalized functional and non-functional requirements.
- FR-18 is not included because it is absent from the current requirements list.
- Payment processing is excluded because it is not part of the finalized functional requirements.
- Non-functional requirements apply across the relevant system components and are verified throughout development.
- Any major change in project scope must be reviewed and agreed upon by the team.
