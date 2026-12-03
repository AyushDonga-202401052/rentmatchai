# Changelog

All notable changes to RentMatch AI will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.2.0] - 2026-12-03

### Added
- Self-service **Delete Account** for tenants and landlords (`DELETE /api/v1/profile/` backed by `delete_user_account` in `backend/app/services/account.py`, `ProfileService.deleteAccount`, `AuthContext.deleteAccount`, and a confirmation Danger Zone in `/settings`).
- Admin delete endpoints (`DELETE /api/v1/admin/users/{user_id}` and `DELETE /api/v1/admin/properties/{property_id}` with self-delete protection) and confirmation-gated Delete actions in `/dashboard/admin`.
- Clickable property links/rows in `/dashboard/admin` that navigate to `/properties/[id]`.

## [1.1.1] - 2026-12-03

### Changed
- Replaced the Explore **Max Budget** range slider with **Min to Max** monthly budget numeric inputs in `frontend/src/app/dashboard/explore/page.tsx` (and cleaned up a broken search expression from an earlier merge).
- Removed the `"Verified property photo"` badge text from uncategorized property hero images in `frontend/src/app/properties/[id]/page.tsx`.
- Made **Terms of Service** and **Privacy Policy** clickable `<Link>` targets in `LoginForm` (`frontend/src/components/auth/login-form.tsx`) and the landing/public footer (`frontend/src/app/RootClientLayout.tsx`).

## [1.1.0] - 2026-12-03

### Added
- Optional **Pincode** input in `PropertyFormModal` (Add/Edit Property) persisted to backend `postal_code` with whitespace/blank normalization and client-side length/character validation.
- Pincode display across property listings (`PropertyCard`, `LandlordPropertiesView` grid & table views, `LandlordDashboardView`, `/dashboard/compare`, and `/properties/[id]`) and pincode search matching in Explore, Shortlist, and My Properties.

## [1.0.1] - 2026-12-03

### Fixed
- Updated **Contact / Enquire** (`PropertyContext.openEnquiry`) to fetch fresh property details if `listerPhone` is missing, open WhatsApp directly with the landlord's phone number and pre-filled message, and never fall back to opening the **Send Enquiry** modal prompt.

## [1.0.0] - 2026-12-03

### Added
- Mandatory `LandlordPhoneModal` prompt for landlords without a saved phone number (including Google OAuth accounts) and server-side/client-side property creation lock until a valid 10-digit WhatsApp/phone number is added.

### Changed
- Rebuilt `/dashboard/compare` into a side-by-side 2-property specification comparison (without photos) with top dropdown selectors preventing selection of the same property in both columns.
- Removed the secondary `Gallery view` box from `/properties/[id]` while preserving the main property thumbnail and `See all photos` modal.

### Removed
- Removed the smaller duplicate footer from `/` (`frontend/src/app/page.tsx`), leaving the primary global footer in `RootClientLayout`.
- Removed the `Profile` tab from `/settings`, leaving `My details` and `Password`.

## [0.9.2] - 2026-12-03

### Changed
- Removed the **All photos** upload group from `PropertyFormModal` so landlords upload directly into **Washroom**, **Hall**, **Kitchen**, and **Outdoor**, with support for selecting and uploading multiple photos per room group at once.

## [0.9.1] - 2026-12-03

### Changed
- Replaced the top photo category buttons on `/properties/[id]` with a **See all photos** button at the bottom-right of the main thumbnail opening a grouped photo gallery modal (**All photos**, **Washroom**, **Hall**, **Kitchen**, **Outdoor**).

## [0.9.0] - 2026-12-03

### Added
- Mandatory 10-digit WhatsApp / phone number validation for landlord registration (`UserCreate`, `SignupForm`, `AuthModal`) and landlord profile updates (`profile.py`, `/settings`).
- Serialized `owner_name` and `owner_phone` on property API responses (`PropertyResponse`), and updated **Contact / Enquire** (`PropertyContext.openEnquiry`) to open `https://wa.me/<landlord_phone>?text=...` with a pre-filled property enquiry message (with modal fallback if a legacy listing has no phone).
- Categorized direct WebP property photo upload (`POST /api/v1/properties/photos/upload`, `category` column via Alembic `0009_image_category`) supporting **All photos**, **Washroom**, **Hall**, **Kitchen**, and **Outdoor** groups in `PropertyFormModal` and group-filtered gallery tabs on `/properties/[id]`.

### Removed
- Removed Imgur / external image URL input (`external_image_url` / `externalImageUrl`) from property creation, update, schemas, and `PropertyFormModal`.

## [0.8.5] - 2026-12-03

### Fixed
- Converted **RentmatchAI** (`/dashboard/ai-search`) search history sidebar into a responsive slide-over drawer on mobile (`< md`), defaulted it closed below `1024px`, stacked match cards/empty states cleanly on narrow screens, and made history delete actions visible on touch devices.
- Prevented horizontal overflow on `320px`–`360px` screens across `Navbar`, `BrandLogo`, `DashboardLayout` header, `/privacy`, `/terms`, `OtpInput` 6-digit boxes, auth forms/modals (`AuthModal`, `SignupForm`, `LoginForm`, `ForgotPasswordModal`, `VerifyEmailOtpModal`), `PropertyFormModal`, `DeleteConfirmModal`, `ToastProvider`, `BentoGrid`, and loading skeletons (`PropertiesSkeleton`, `DashboardExploreSkeleton`, `DashboardShortlistSkeleton`, `DashboardShellSkeleton`, `AuthCardSkeleton`, `PropertyDetailSkeleton`).
- Fixed `PropertyCard` badge overlap (`PropertyType` + `Verified`) and added wrapping across locality/furnishing, price/deposit, specs rows, property detail action bars/sticky rent specs, and landlord/tenant dashboard stat metrics (`LandlordPropertiesView`, `LandlordDashboardView`, `TenantDashboardView`).

## [0.8.4] - 2026-12-03

### Fixed
- Re-encoded `backend/requirements.txt` from malformed UTF-16LE (missing leading BOM with an embedded `0xff 0xfe` sequence before `alembic==1.20.1`) to clean UTF-8/ASCII LF text, resolving `UnicodeDecodeError` (`exited with status 2`) during `pip install -r requirements.txt`.

## [0.8.3] - 2026-12-03

### Changed
- Renamed **AI Search** to **RentmatchAI** across the dashboard sidebar, dashboard header, tenant dashboard CTA, property details visit-questions card, dev toolbar, and `/dashboard/ai-search` notifications.
- Removed the **RentmatchAI** navigation item from the landlord sidebar, redirected landlord accounts away from `/dashboard/ai-search` to `/dashboard`, and hid the AI visit-questions card for landlords on `/properties/[id]`.

## [0.8.2] - 2026-12-03

### Added
- Security notification email (`send_password_changed_email` via `RESEND_PASSWORD_CHANGED_TEMPLATE_ID`) sent in the background whenever a user changes or resets their password via `POST /api/v1/profile/change-password` or `POST /api/v1/reset-password`, passing `USER_NAME` and `ACCOUNT_TYPE` template variables.

## [0.8.1] - 2026-12-03

### Changed
- Updated all frontend copy, metadata, search suggestions, empty states, dashboard headlines, signup text, and privacy descriptions across `frontend/src/` from Gandhinagar/Ahmedabad-only framing to Pan-India coverage.
- Updated `getLocationFields` in `frontend/src/services/propertyService.ts` and `PropertyFormModal` defaults to accept any city/locality/state across India rather than defaulting to `Gandhinagar` / `Gujarat`.
- Updated `Explore` (`/dashboard/explore`) city filter chips to compute dynamically from active listings with Pan-India fallback cities.

### Removed
- Removed the **Explore Homes** navigation button from `Navbar.tsx` (desktop header and mobile menu).

## [0.8.0] - 2026-12-03

### Added
- Backend single-image property thumbnail upload endpoint (`POST /api/v1/properties/thumbnail/upload`) powered by `Pillow` (`pillow==13.0.0`) converting uploaded images to compressed WebP data URIs persisted in a new `uploaded_images` PostgreSQL table (`0008_uploaded_images` Alembic migration) and linked into `property_images`.
- Updated `PropertyCreate`, `PropertyUpdate`, and `PropertyResponse` (`uploaded_image_id`, `image_url`, `external_image_url`) so property listings save and return DB-stored WebP thumbnails and external/Imgur links (without remote link fetching).
- Added unit/integration tests in `backend/tests/test_property_images.py`.

### Changed
- Excluded `/settings` from `HeaderSlot` and `FooterSlot` in `RootClientLayout.tsx` so the landing Navbar and Footer no longer render on `/settings`.
- Updated `PropertyFormModal` to use the AI Search tab's animated `MessageScroller` / `MessageScrollerButton` scroller, replaced photo presets with single-image Upload -> WebP backend conversion + optional Imgur/external link input.

### Removed
- Removed preset Unsplash photo grid and `CURATED_PHOTO_PRESETS` from `PropertyFormModal` and `initialData.ts`.

## [0.7.1] - 2026-12-03

### Changed
- Moved Settings from `/dashboard/profile` to `/settings` (with `SettingsLayout` reusing `DashboardLayout`) and synchronized `?tab=` URL query state across `my-details`, `profile`, and `password` (redirecting `/dashboard/profile` to `/settings`).
- Updated all Settings navigation links across `DashboardSidebar`, `DashboardLayout`, `DropdownAccountCard`, `Navbar`, `TenantDashboardView`, `DevToolbar`, `page-curtains`, and `privacy`.

### Added
- Added a **Forgot password?** / **Reset via OTP** option inside the Settings `Password` tab opening `ForgotPasswordModal` pre-filled with the signed-in user's email.

### Removed
- Removed placeholder `Team`, `Plan`, `Billing`, `Email`, `Notifications`, `Integrations`, and `API` tabs from Settings.

## [0.7.0] - 2026-12-03

### Added
- Prompt-driven Landlord Visit Questions in the AI Search tab (`/dashboard/ai-search`):
  - Extended AI Search intent parsing (`visit_questions`) and `POST /api/v1/ai-search/query` to distinguish property search queries from requests asking for landlord visit questions for a specific property, while keeping property search listings working normally.
  - Added Alembic migration `0007_search_visit_questions` (`visit_questions` JSONB column on `search_messages`) so AI-generated visit questions persist across search history reloads.
  - Enforced shortlist-only generation and saving across both AI Search and `POST /api/v1/properties/{property_id}/visit-questions/generate|saved` using PostgreSQL-backed shortlist endpoints (`GET /properties/shortlist`, `POST /properties/shortlist/sync`, `POST/DELETE /properties/{property_id}/shortlist`).
  - Added individual **Save** buttons next to each generated visit question in AI Search plus shortlist toggles on AI Search property cards, persisting `PropertyContext` shortlist state to the backend.

### Changed
- Updated Property Info page (`/properties/[id]`) Landlord Visit Questions card with shadcn/ui components so un-shortlisted listings show **"Save the property to generate the questions"** by default and shortlisted listings display the user's saved visit questions.

## [0.6.1] - 2026-12-02

### Changed
- Updated signup email verification (`RESEND_EMAIL_OTP_TEMPLATE_ID`) to send template variables `{{{USER_NAME}}}`, `{{{OTP}}}`, and `{{{ACCOUNT_TYPE}}}` (`"Tenant"` or `"Property Owner"`).
- Propagated `first_name`, `last_name`, and `role` from `SignupForm`, `AuthModal`, and `VerifyEmailOtpModal` through `POST /api/v1/send-email-otp`.

## [0.6.0] - 2026-12-02

### Added
- Required Email OTP verification gate on account registration (backend + frontend):
  - Added `EmailVerificationOtp` SQLAlchemy model and Alembic migration (`0005_add_email_verification_otps`).
  - Added `POST /api/v1/send-email-otp` and `POST /api/v1/verify-email-otp` endpoints sharing OTP expiry, lockout, and resend-cooldown helpers with Forgot Password.
  - Enforced verified OTP (`UserCreate.otp`) inside `POST /api/v1/register` so accounts cannot be created without completing email OTP verification.
  - Added `send_email_verification_otp_email` using optional `RESEND_EMAIL_OTP_TEMPLATE_ID` (with fallback Resend message / dev console log).
  - Updated `SignupForm` (`/signup`), `AuthModal` (Register tab), `VerifyEmailOtpModal`, and `authService.ts` so pressing Create Account sends the OTP first and completes registration immediately upon OTP verification.

## [0.5.1] - 2026-12-01

### Changed
- Removed all SMTP email logic and `SMTP_*` environment/config fields in favor of Resend exclusively.
- Configured Resend template requests in `backend/app/services/email.py` to omit `from` by default so each template's own configured sender address in Resend is used automatically.
- Capitalized Welcome email `{{{ACCOUNT_TYPE}}}` display labels to `"Tenant"` and `"Property Owner"`.

## [0.5.0] - 2026-12-01

### Added
- Integrated Resend Templates API (`POST https://api.resend.com/emails`) in `backend/app/services/email.py`:
  - Forget OTP email sends template `RESEND_FORGET_OTP_TEMPLATE_ID` with variables `{{{USER_NAME}}}` and `{{{FORGET_OTP}}}`.
  - Welcome Email sends asynchronously on `/register` and first-time `/google` sign-up via `BackgroundTasks`, using template `RESEND_WELCOME_TEMPLATE_ID` with variables `{{{USER_NAME}}}` and `{{{ACCOUNT_TYPE}}}` (`"tenant"` or `"property owner"`).
  - Updated `backend/app/core/config.py` and `backend/alembic/env.py` to support both `backend/.env` and `backend/.env.local`.

## [0.4.1] - 2026-12-01

### Added
- Added development-only floating Dev Playground (`frontend/src/components/dev/DevToolbar.tsx`, toggled via bottom-right `DEV` pill or `⌘⇧D` / `Ctrl+Shift+D`, compiled only when `NODE_ENV === 'development'`):
  - Jump directly into any step of `ForgotPasswordModal` (`email`, `otp`, `reset`, `completed`) and `VerifyEmailOtpModal` (`email`, `otp`, `verified`) without needing to send real OTP emails first.
  - Quick triggers for `AuthModal` (Login / Signup), `PropertyFormModal`, theme toggle, session clear, and one-click route navigation.

## [0.4.0] - 2026-12-01

### Added
- Implemented backend Forgot Password & 6-digit OTP reset endpoints (`POST /api/v1/forgot-password`, `POST /api/v1/verify-otp`, `POST /api/v1/reset-password`) in `backend/app/api/auth.py`:
  - Added `password_reset_otps` SQLAlchemy model and Alembic migration (`0004_add_password_reset_otps`).
  - Stored HMAC-SHA256 OTP digests with expiry (`OTP_EXPIRE_MINUTES`), max failed verification attempt lockout (`OTP_MAX_ATTEMPTS`), resend cooldown (`OTP_RESEND_COOLDOWN_SECONDS`), and anti-enumeration responses.
  - Added `backend/app/services/email.py` for SMTP delivery with non-production dev-log fallback when `SMTP_HOST` is unconfigured.
  - Extracted shared `validate_password_policy`, `hash_otp`, and `verify_otp_hash` helpers into `backend/app/core/security.py`.
  - Added unit and API integration tests in `backend/tests/test_forgot_password.py`.

### Fixed
- Fixed `ForgotPasswordModal.tsx` and `OtpInput.tsx`:
  - Enforced strict `res.valid === true` OTP check, 72-byte max password check, normalized email state sync, Escape-to-close, a recovery Back button on the reset-password step, and valid Tailwind hover stops.
  - Added mobile `one-time-code` multi-digit autofill distribution and prevented post-error focus hijacking in `OtpInput.tsx`.

## [0.3.0] - 2026-11-23

### Added
- Recreated Settings Profile Page matching reference design system at `/dashboard/profile` and `/settings`:
  - Added Settings header with search input and `⌘K` keyboard shortcut badge.
  - Implemented segmented horizontal settings navigation tabs (`My details`, `Profile`, `Password`, `Team`, `Plan`, `Billing`, `Email`, `Notifications` with badge count `2`, `Integrations`, `API`).
  - Implemented 2-column profile form layout with horizontal dividers:
    - Username field with `untitledui.com/` prefix addon box.
    - Website field with `https://` prefix addon box.
    - Photo row with circular avatar preview, `Delete`, and `Update` actions supporting local file upload.
    - Bio row with rich-text formatting toolbar (Bold, Italic, Underline, Link, Align, List), help icon tooltip, and dynamic character counter.
    - Job title field with `Show my job title in my profile` checkbox option.
    - Alternative contact email input with leading mail icon.
  - Added action buttons (Cancel & Save changes) wired to `useAuth()` profile updating and toast notifications.
  - Added `frontend/src/app/settings/page.tsx` redirecting cleanly to `/dashboard/profile`.

## [0.2.6] - 2026-11-23

### Fixed
- Replaced legacy hardcoded dark/beige hex values (`#171513`, `#211E1B`, `#F9F5EF`) with semantic tokens (`bg-background`, `bg-sidebar`, `bg-card`, `border-border`, `border-sidebar-border`) across Dashboard and Property views:
  - Updated `DashboardLayout`, `DashboardSidebar`, `DashboardShellSkeleton`, and `DropdownAccountCard` to consume standard sidebar and background tokens.
  - Standardized `dashboard/ai-search`, `dashboard/profile`, `table.tsx`, `page-curtains.tsx`, and `properties/[id]` views.
  - Converted property and auth modals (`DeleteConfirmModal`, `PropertyFormModal`, `EnquiryModal`, `AuthModal`, `ForgotPasswordModal`, `VerifyEmailOtpModal`, `signup-form`) to semantic cards.

## [0.2.5] - 2026-11-23

### Fixed
- Restored Navbar Login button visibility across light and dark modes:
  - Re-added missing `--color-1` through `--color-5` variables across `:root`, `.dark`, and Tailwind v4 `@theme inline` in `frontend/src/styles.css` and `frontend/src/app/globals.css`.
  - Added CSS variable fallbacks (`var(--color-N, <hsl>)`) inside `rainbowButtonVariants` gradients in `rainbow-button.tsx` to prevent style invalidation when variables are uninitialized.
  - Specified high-contrast solid backgrounds and text utilities (`bg-zinc-950 text-white dark:bg-white dark:text-zinc-950`) and wrapped button content with relative `z-10` layering to guarantee crisp contrast over the ambient animated glow.
- Applied global OKLCH theme variables across landing page and client layouts:
  - Replaced hardcoded legacy `#F9F5EF` (beige) and `#171513` / `#211E1B` (warm dark) with semantic tokens `bg-background`, `bg-card`, and `border-border` in `Navbar.tsx`, `RootClientLayout.tsx`, `page.tsx`, `login/page.tsx`, `signup/page.tsx`, `privacy/page.tsx`, and `terms/page.tsx`.
  - Standardized `ToggleTheme` button styles to use semantic `border-border`, `bg-card`, and `text-foreground`.
  - Updated legacy `.dark` utility classes in `frontend/src/styles.css` to consume `var(--card)`, `var(--background)`, and `var(--border)`.

## [0.2.4] - 2026-11-23

### Changed
- Implemented global OKLCH color system and Tailwind v4 inline theme configuration:
  - Configured `:root` and `.dark` with monochromatic OKLCH palette, Geist typography tokens, and refined elevation shadow variables.
  - Linked CSS variables across Tailwind v4 `@theme inline` for `--color-card`, `--color-primary`, `--color-background`, `--color-foreground`, `--color-sidebar-*`, etc.
  - Standardized base `body` and `.app` elements to reference dynamic CSS variables (`var(--background)` / `var(--foreground)`).
  - Synchronized across `frontend/src/styles.css`, `frontend/src/app/globals.css`, and viewport meta configurations in `layout.tsx`.

## [0.2.3] - 2026-11-23

### Changed
- Refactored dashboard views to remove hyper-rounded "capsule" styling in favor of standard clean dashboard cards and buttons:
  - Replaced `rounded-3xl` header banners, key metric tiles, empty states, and comparison matrix tables with standard clean `rounded-xl`.
  - Replaced `rounded-full` action buttons with `rounded-lg`.
  - Replaced `rounded-full` status badges and criteria tags with `rounded-md`.
  - Standardized form inputs and search fields to `rounded-lg`.
  - Updated segmented control tabs and toggle containers to `rounded-lg` with `rounded-md` active tab buttons.
  - Normalized across Tenant Dashboard, Landlord Dashboard, Properties Portfolio, Profile, Shortlist, Compare, and Explore views.

## [0.2.2] - 2026-11-21

### Fixed
- Fixed Google Sign-In button becoming non-functional after switching between `/login` and `/signup` routes without full page refresh:
  - Initialized `scriptLoaded` state from `window.google?.accounts?.id` to detect already loaded Google Identity Services (GIS) on client-side route transitions.
  - Added `id="google-identity-services"` and `onReady` listener to Next.js `<Script>` to handle repeated component mounting across SPA navigations.
  - Kept Google button overlay DOM container always mounted and active with `requestAnimationFrame` render measurement to ensure the Google OAuth popup triggers accurately even during curtain or fade animations.

## [0.2.1] - 2026-11-20

### Added
- Created dedicated dashboard profile tab route at `/dashboard/profile` (`frontend/src/app/dashboard/profile/page.tsx`) with segmented tabs for Personal Details & Search Preferences and Security & Password updates.
- Added dynamic topbar title mapping for `/dashboard/profile` in `DashboardLayout.tsx`.

### Changed
- Updated all navigation links, sidebar settings triggers, account dropdown options, tenant dashboard shortcuts, and privacy page references from `/profile` to `/dashboard/profile`.

### Removed
- Completely deleted legacy standalone `/profile` route directory (`frontend/src/app/profile/`).

## [0.2.0] - 2026-11-20

### Added
- Added dedicated Privacy Policy route (`/privacy`) formatted with structured legal cards, DPDP / IT Act compliance guidelines, and grievance redressal officer contact channels.
- Added dedicated Terms of Service route (`/terms`) detailing platform zero-brokerage rules, verification standards, tenant diligence recommendations, and listing abuse reporting protocols.
- Linked Privacy Policy and Terms of Service across the global landing page footer (`page.tsx`) and the user registration flow (`signup-form.tsx`).

## [0.1.25] - 2026-11-20

### Added
- Modernized property dropdowns in `PropertyFormModal.tsx` (`Property Type`, `Bedrooms (BHK)`, `Bathrooms`, `Furnishing Status`) with custom `ModernSelect` component featuring portaled popovers, animated chevron indicator, icon pairing, active checkmark states, and option descriptions.
- Expanded property form modal width to `max-w-5xl` (1024px) for a wider, more spacious desktop layout.

## [0.1.24] - 2026-11-20

### Changed
- Moved Property Description textarea from Section 4 into Section 1 ("Basic Information & Location") directly beneath Listing Title in `PropertyFormModal.tsx`.
- Increased modal maximum width from `max-w-2xl` (672px) to `max-w-4xl` (896px) for an expansive, comfortable editing layout.
- Renamed Section 4 to "Listing Photos & Presets".

## [0.1.23] - 2026-11-20

### Added
- Added Building / Society / Street Address (`address_line`) field to Property creation and editing modal (`PropertyFormModal.tsx`) and mapped end-to-end to backend model.
- Added explicit date picker and availability handling (`available_from`) to Section 2 of `PropertyFormModal.tsx`.
- Added address display under location in `LandlordPropertiesView.tsx` table and detailed property view (`/properties/[id]`).
- Added availability date subtext to furnishing column in `LandlordPropertiesView.tsx` table.

### Changed
- Improved `getLocationFields` in `propertyService.ts` to default safely to `Gandhinagar` when a single locality token is provided, satisfying the database `NOT NULL` constraint for `city`.
- Marked `description` with required `*` and validation (minimum 10 characters) matching the PostgreSQL `properties_description_not_empty` constraint.

## [0.1.22] - 2026-11-20

### Removed
- Completely removed the Inbox feature (`/dashboard/inbox`) and its route directory across the project.
- Removed Inbox navigation links and unread message badges from `DashboardSidebar.tsx` for both tenants and landlords.
- Removed the mock "Active Conversations" chat stream and "Direct Inquiries" metric card from `TenantDashboardView.tsx`, replacing it with an active available homes count.
- Removed the mock "Recent Tenant Enquiries" stream and enquiry metric card from `LandlordDashboardView.tsx`, replacing it with a portfolio drafts/inactive count.
- Removed inbox route title handling and 100dvh layout overrides from `DashboardLayout.tsx`.

## [0.1.21] - 2026-11-19

### Added
- Added explicit "Please wait, redirecting..." loading feedback and animated status confirmation banner on both login (`login-form.tsx`) and signup (`signup-form.tsx`) flows to reassure users while the dashboard route resolves and page curtains animate.
- Disabled inputs, submit triggers, and role selectors once authentication succeeds to prevent duplicate submissions during navigation.

### Changed
- Streamlined `LandlordDashboardView.tsx` by removing header status badge, quick enquiries action button, and view switcher toggles.
- Simplified empty state messaging in `LandlordPropertiesView.tsx` instructing landlords to use the top button to add properties.

## [0.1.20] - 2026-11-19

### Added
- Added eye toggle button to password fields in both login and signup forms (`login-form.tsx` and `signup-form.tsx`) allowing users to show or hide their password.
- Installed `@reui/c-dropdown-menu-10` via shadcn CLI and adopted its `DropdownMenu` architecture across all dropdowns on the website (`DropdownAccountCardMD`, `TableRowActionsDropdown`, and `Navbar`).

### Fixed
- Fixed non-scrollable "Add New Property" modal (`PropertyFormModal.tsx`) by pinning the header and action buttons, constraining modal height to `max-h-[90svh] overflow-hidden`, and making the inner form fields container `flex-1 min-h-0 overflow-y-auto` with `overscroll-contain`.

### Removed
- Removed all three "Add Property" buttons from the landlord `/dashboard` view (`LandlordDashboardView.tsx`), centralizing property creation under the dedicated "My Properties" page (`/dashboard/properties`).

## [0.1.19] - 2026-11-19

### Added
- Integrated Untitled UI `Table` component via `npx untitledui@latest add table` for rich landlord property listings management with sorting, status badges, action dropdowns, and responsive density.
- Created dedicated `/dashboard/properties` page (`DashboardPropertiesPage` & `LandlordPropertiesView`) featuring portfolio KPI cards, live search, status filtering, sort options, and Table vs Grid view modes.

### Changed
- Updated Landlord dashboard sidebar navigation to route "My Properties" directly to `/dashboard/properties` with live portfolio counter badge and active route indicator.
- Updated `LandlordDashboardView` to use the Untitled UI `Table` component for its table view mode and added a "Manage All" link to `/dashboard/properties`.

### Removed
- Completely removed the `/profile?tab=listings` tab from `profile/page.tsx`, eliminating redundant property management UI and routing from the personal profile page.
- Added automatic redirect from `/profile?tab=listings` to `/dashboard/properties`.

## [0.1.18] - 2026-11-19

### Removed
- Removed the "Add Property" button from the Landlord dashboard sidebar in `DashboardSidebar.tsx`, streamlining the navigation roster.

## [0.1.17] - 2026-11-18

### Security
- Upgraded `next` and `eslint-config-next` from 16.4.3 to 16.4.6 to address published security advisories.

## [0.1.16] - 2026-11-15

### Changed
- Unified all dashboard routing under the single, clean `/dashboard` URL for all users regardless of role (Tenant/Renter or Landlord/Lister).
- Extracted `TenantDashboardView` and `LandlordDashboardView` to dedicated dashboard components, conditionally rendered at `/dashboard` via `AuthContext`.
- Updated login redirects, signup redirects, Navbar dashboard links, and Sidebar navigation to route directly to `/dashboard`.
- Added automatic permanent redirects in `next.config.ts` as well as route fallbacks in `tenant/page.tsx` and `landlord/page.tsx` so legacy links `/dashboard/tenant`, `/dashboard/landlord`, and `/dashboard/renter` redirect cleanly to `/dashboard`.

## [0.1.15] - 2026-11-15

### Fixed
- Fixed unscrollable conversation list and active chat stream by adding `overflow-hidden` to `ScrollAreaPrimitive.Root` in `scroll-area.tsx`, enforcing `min-h-0 overflow-hidden` on parent flex containers, and moving scroll area padding to inner wrappers so `clientHeight < scrollHeight` and scrollbars trigger properly.
- Removed global `select-none` from inbox layout to allow normal text selection and copying in message threads.

## [0.1.14] - 2026-11-15

### Added
- Expanded Inbox conversation roster with 10 additional realistic users (total 16 conversations) with Unsplash photo avatars, `@handles`, Gandhinagar property listings, and category tags.
- Enriched message histories across multiple chats (Olivia, Phoenix, Demi, Natali, Drew, Orlando, Candice, etc.) with multi-turn discussions on amenities, lease clauses, walk-throughs, and utility provisions.

## [0.1.13] - 2026-11-15

### Added
- Animated vertical active indicator bar in the Inbox conversation list using `motion/react` shared `layoutId="active-chat-indicator"` with spring physics (`stiffness: 380, damping: 32`), creating a fluid glide between conversations when selected.

## [0.1.12] - 2026-11-15

### Changed
- Redesigned the Inbox conversation list to match the modern Untitled UI contact list aesthetic with edge-to-edge subtle dividers, circular photographic portraits, bold participant names, and `@handles`.
- Replaced sample conversations with the full roster from the design spec (Olivia Rhye, Phoenix Baker, Demi Wilkinson, Natali Craig, Drew Cano, Orlando Diggs).
- Updated active chat header, message avatars, and contact information panels to use high-resolution portrait avatars and handles.
- Centered the profile avatar in `DropdownAccountCard.tsx` along the sidebar's $X = 34\text{px}$ icon axis and removed the status indicator bubble.

## [0.1.11] - 2026-11-15

### Fixed
- Completely removed focus outlines, press rings, and double border rings from the account card button, dropdown popover, and menu items (`outline-none focus:outline-none ring-0`).
- Streamlined popover rendering by eliminating competing CSS animation keyframes and restricting button transitions to `transition-[width,background-color]`.

## [0.1.10] - 2026-11-15

### Fixed
- Fixed account dropdown popover width (`w-[236px]`) to match the card and sidebar width pixel-for-pixel, preventing it from overflowing past the sidebar border.
- Replaced aggressive popover zoom animation with clean `fade-in slide-in-from-bottom-1` ease-out transition.

### Removed
- Removed redundant Dark Mode toggle from the account dropdown menu (theme toggle is cleanly housed in the dashboard header).

## [0.1.9] - 2026-11-15

### Fixed
- Fixed sidebar vertical jitter/shake by giving `BrandLogo` and its header container a fixed 40px/44px height, eliminating vertical height shifts when expanding or collapsing.
- Suppressed subscript badge numbers when the respective route is active (e.g., viewing Inbox or Shortlist hides its collapsed unread badge).

### Changed
- Redesigned the bottom profile card with a floating, prominent circular avatar (`size-10`) layered over the card box, where the box sits underneath on the left and smoothly extends outward to the right on hover and retracts under it when collapsed.

## [0.1.8] - 2026-11-15

### Fixed
- Fixed inbox page UI scrolling up out of view when selecting long chat threads (e.g. Dr. Ramesh Patel) by replacing unconstrained `scrollIntoView()` with container-scoped `viewport.scrollTo()`, and locking `DashboardLayout` with `h-[100dvh] overflow-hidden`.
- Removed outline and focus rings from text boxes, textareas, and search inputs in both Inbox and AI Search pages.
- Fixed sidebar transition glitches by unifying button padding, removing flex alignment jumping, and applying fixed `duration-250 ease-out` transition.

### Changed
- Displayed unread inbox number (and shortlist count) as a neat badge/subscript attached to the icon when sidebar is collapsed.
- Configured Support button to directly trigger email to `me@niranjan.lol` with a single click.

## [0.1.7] - 2026-11-15

### Added
- Permanent-collapsed dashboard sidebar that displays icons only by default (68px width) and smoothly expands to full width (256px) on hover with Apple-grade fluid easing (`cubic-bezier(0.16, 1, 0.3, 1)`).
- Floating overlay expansion in `DashboardLayout.tsx` so the main content never undergoes layout shifts when hovering the sidebar.
- Seamless menu awareness: sidebar remains expanded while Support or Account popover menus are open.
- Refactored `SidebarButton` and `DropdownAccountCardMD` for unified icon alignment and graceful text reveal.

## [0.1.6] - 2026-11-15

### Changed
- Moved Settings and Support navigation directly into the sidebar above the bottom profile account card in `DashboardSidebar.tsx`.
- Streamlined `DropdownAccountCard.tsx` menu to focus cleanly on Profile, Dark Mode, and Sign Out.

## [0.1.5] - 2026-11-15

### Fixed
- Fixed single-name Google profiles by dropping PostgreSQL `users_last_name_not_empty` constraint, updating Alembic schema migration, and removing the placeholder "User" string from display names and database records.

## [0.1.4] - 2026-11-15

### Fixed
- Resolved backend IPv6 connect timeout when verifying Google OAuth tokens against `googleapis.com` by enforcing IPv4 resolution with connection timeout adapter.
- Added direct fallback navigation to ensure authenticated Google sessions immediately transition to Dashboard without hanging on the form.

## [0.1.3] - 2026-11-15

### Removed & Fixed
- Completely removed fallback dummy user sessions and mock tokens; inoperative Google sign-in strictly halts and displays the error without logging in.
- Introduced `GoogleAuthButton` preserving the custom theme button UI from `fb4c61d` with native Google Identity Services popup triggering and backend token verification.

## [0.1.2] - 2026-11-15

### Added
- Explicit alert notification informing users whenever the fallback demo Google account is used due to Google OAuth or backend inoperability.

## [0.1.1] - 2026-11-15

### Fixed
- Restored custom Google authentication button with warm theme styling and Google SVG from commit `fb4c61d`.
- Removed clashing Google GSI iframe button (`GoogleSignInButton.tsx`).
- Updated `loginWithGoogle` and `AuthContext` to support both real Google ID tokens and resilient demo authentication fallback when the local backend is offline or cloud origins mismatch.
- Hardened session persistence so users remain logged in across page refreshes even if the backend API is temporarily offline.
