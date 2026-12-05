# FinTrack Project Documentation

## 1. Project overview

FinTrack is a multi-user personal finance management web application. It helps users record income and expenses, organize transactions, plan budgets, track savings goals, monitor recurring bills, and understand their financial activity through dashboards and reports.

The project began as a small Flask/SQLite prototype and was incrementally developed into a structured application with:

- Account registration, login, logout, verification, and password recovery flows
- User-scoped financial data and ownership protection
- Transactions, budgets, goals, bills, reports, and account settings
- A session-authenticated REST API under `/api/v1`
- Database migrations and production startup configuration
- Security controls including password hashing, CSRF protection, secure sessions, rate limits, and audit logging
- A responsive Metallic Chic interface built with Jinja, custom CSS, vanilla JavaScript, and selective Bootstrap utilities
- Demo data seeding for presentations and user testing

The current application is intentionally not a React application. It uses server-rendered Flask/Jinja pages with progressive API-backed refreshes. This preserves reliable HTML fallbacks while allowing the interface to become more dynamic over time.

---

## 2. Project goals

### Primary goals

1. Provide a practical personal-finance workspace for individual users.
2. Keep every user's financial data isolated from every other user's data.
3. Make common financial workflows easy to demonstrate and understand.
4. Provide meaningful dashboard and report calculations from real database records.
5. Offer a clean foundation for future deployment and API clients.
6. Preserve understandable architecture suitable for a university project demonstration.

### Non-goals

- The application is not a banking integration.
- It does not connect to live bank accounts.
- It does not provide investment advice.
- It does not currently implement Google OAuth.
- It does not currently provide production email delivery.
- It does not attempt to replace a full accounting or tax system.

---

## 3. User-facing functionality

### 3.1 Authentication and accounts

Users can:

- Register an account.
- Log in and log out.
- Use a hashed password rather than storing plaintext credentials.
- Change their password from Settings.
- Request a password reset.
- Use email-verification tokens in the supported development flow.
- Edit their name, email, currency, timezone, and avatar URL.
- Configure notification and budget-alert preferences.
- Export account data as JSON.
- Anonymize financial data.
- Permanently delete their account and owned data.

The current password-change flow verifies the existing password, validates the replacement password, confirms both new-password fields match, stores a new password hash, increments the reset-token version, records an audit event, and allows the new password to be used on the next login.

### 3.2 Transactions

Transactions support:

- Income and expense types
- Amount, date, category, account, and note
- Recurring flags
- Optional attachments
- Custom categories
- Custom accounts
- Search
- Category, account, type, date, and amount filters
- Pagination
- Individual edit and delete
- Bulk deletion
- CSV import
- CSV export
- Duplicate detection during import
- Ownership-safe access

Transactions are the foundation for dashboard totals, budget spending, reports, and related financial calculations.

### 3.3 Budgets

Users can create budgets with:

- Name
- Amount limit
- Category
- Weekly, monthly, or yearly period
- Warning threshold
- Optional rollover behavior

Budget status is calculated from transactions rather than being a static field. The interface displays spent amount, remaining amount, percentage used, and status such as on track, near limit, or over budget.

### 3.4 Savings goals

Goals support:

- Name
- Target amount
- Saved amount
- Optional deadline
- Contributions
- Contribution history
- Progress percentage
- Monthly savings requirement
- Completion state
- Archive and restore behavior
- Edit and delete operations

Goal contributions are represented separately so progress can be calculated from actual contribution records.

### 3.5 Bills and recurring payments

Bills support:

- Name
- Amount
- Due date
- Monthly, weekly, or yearly recurrence
- Category
- Account
- Paid/unpaid state
- Mark paid/unpaid
- Delete

Mark paid records one linked expense for the displayed occurrence. Mark unpaid reverses the current occurrence. Next occurrence preserves that payment and advances the due date using the original recurrence day. Browsing Dashboard, Bills, or Reports does not record a payment. Deleting a bill retains its historical ledger transactions.

### 3.6 Dashboard

The dashboard calculates and displays:

- Current balance
- Income
- Expenses
- Savings rate
- Spending by category
- Monthly income and expense trends
- Upcoming bills
- Overdue bills
- Recent transactions
- Budget warnings
- Goal progress
- Empty states when the selected period has no data

Supported dashboard periods include current week, current month, current year, all time, and custom start/end dates.

### 3.7 Reports

Reports support:

- Current month
- Previous month
- Current year
- Custom date ranges
- Income total
- Expense total
- Savings total
- Transaction count
- Category breakdown
- Account breakdown
- Monthly income/expense/savings trend
- Budget performance
- Print view
- CSV export
- PDF export through ReportLab

### 3.8 Settings and data controls

The Settings area contains separate tabs for:

- Profile
- Security
- Preferences
- Delete account

Account export includes profile information, preferences, transactions, budgets, goals, and an export timestamp.

Anonymization replaces identifying profile information and removes financial collections while keeping an anonymized account record. Permanent deletion removes the account and related owned data.

---

## 4. Architecture

### 4.1 High-level request flow

```text
Browser
  |
  | HTTP request
  v
Flask application factory
  |
  +-- Public routes
  +-- Authentication routes
  +-- Server-rendered feature routes
  +-- /api/v1 REST blueprint
  +-- CSRF and rate limiting
  +-- SQLAlchemy ORM
  +-- Service modules
  |
  v
SQLite or PostgreSQL database
```

### 4.2 Application factory

`app/__init__.py` defines `create_app()`. The factory:

- Creates the Flask application.
- Loads environment configuration.
- Uses the project-level `static/` directory.
- Creates the instance directory.
- Initializes SQLAlchemy, Flask-Migrate, CSRF protection, and Flask-Limiter.
- Registers CLI commands.
- Registers public, authentication, API, dashboard, transaction, budget, goal, report, and settings route modules.
- Adds session refresh behavior.
- Defines 403, 404, and 500 handlers.
- Exposes `/health`.
- Supplies shared template context including navigation data and today's date.

The factory supports test configuration overrides, which allows the test suite to use isolated databases and configuration.

### 4.3 Route modules

The application separates route concerns into modules:

```text
app/
├── auth/routes.py
├── budgets/routes.py
├── dashboard/routes.py
├── goals/routes.py
├── public/routes.py
├── reports/routes.py
├── settings/routes.py
└── transactions/routes.py
```

This keeps feature-specific request handling localized while sharing the central application setup.

### 4.4 Service modules

Business calculations and reusable behavior are placed in services:

```text
app/services/
├── audit.py
├── bills.py
├── budgets.py
├── dashboard.py
├── presenters.py
└── reports.py
```

Important responsibilities:

- `dashboard.py`: period parsing and dashboard totals/trends.
- `reports.py`: report filtering, aggregation, CSV/PDF-related data.
- `budgets.py`: budget spending and status calculations.
- `bills.py`: recurring bill generation and duplicate protection.
- `audit.py`: sensitive-action audit logging.
- `presenters.py`: presentation helpers used by views.

### 4.5 Templates and frontend

The frontend uses:

- Jinja templates for server-rendered HTML.
- `static/css/style.css` for the FinTrack design system.
- `static/js/app.js` for menus, modals, validation, API refreshes, settings tabs, and loading states.
- Bootstrap 5 CDN utilities for selected responsive layout helpers.

Bootstrap is not the visual source of truth. It is used selectively for utilities such as:

- `d-flex`
- `flex-wrap`
- `gap-*`
- responsive columns
- `table-responsive`

The custom FinTrack CSS controls the palette, cards, buttons, sidebar, typography, spacing, status colors, and visual identity.

### 4.6 Progressive API migration

The application deliberately keeps server-rendered fallbacks. Some pages request fresh JSON after initial rendering:

- Budget resource refresh
- Goal resource refresh
- Bill resource refresh

Dashboard charts and transaction rows render with the same ledger data as Reports. The JSON endpoints expose the underlying totals and resource data for API clients.

---

## 5. Data model

### 5.1 User

The `User` model stores:

- Name
- Unique email
- Password hash
- Currency
- Timezone
- Avatar URL
- JSON preferences
- Email verification state
- Reset-token version

User relationships cascade to owned transactions, budgets, goals, contributions, categories, accounts, bills, and audit logs.

### 5.2 Transaction

The `Transaction` model stores:

- `user_id`
- Transaction type
- Amount
- Category
- Account
- Date
- Note
- Recurring flag
- Attachment filename
- Optional bill relationship

An index on `(user_id, date)` supports common user-scoped date queries.

### 5.3 Budget

The `Budget` model stores:

- User
- Name
- Amount
- Spent value
- Category
- Period
- Warning threshold
- Rollover flag

Spending is recalculated from matching transactions rather than trusted solely from a manually edited value.

### 5.4 Goal and GoalContribution

Goals store target and base saved values. Contributions store:

- User
- Goal
- Optional transaction
- Amount
- Date
- Note

This preserves contribution history and supports progress calculations.

### 5.5 Bill

Bills store:

- User
- Name
- Amount
- Due date
- Recurrence
- Category
- Account
- Paid state

Transactions may reference a bill through `bill_id`.

### 5.6 Category and Account

Categories and accounts are user-scoped and enforce uniqueness per user. This prevents one user's custom categories or accounts from appearing in another user's workspace.

### 5.7 AuditLog

Audit logs record sensitive operations such as:

- Account creation
- Login and failed login
- Profile changes
- Password changes
- Preference changes
- Account export
- Data anonymization
- Account deletion

Audit records include the user, action, IP address when available, and creation timestamp.

---

## 6. REST API

### 6.1 API base

The API base path is:

```text
/api/v1
```

Requests use the existing authenticated Flask session cookie. API requests that are not authenticated return JSON `401` responses instead of browser redirects.

### 6.2 Response envelope

Responses use a consistent structure:

```json
{
  "data": {},
  "errors": {},
  "meta": {}
}
```

Validation errors return HTTP `422`. Missing or unauthorized resources return HTTP `404` or `401` as appropriate.

### 6.3 Resource endpoints

#### Transactions

```text
GET    /api/v1/transactions
POST   /api/v1/transactions
GET    /api/v1/transactions/<id>
PUT    /api/v1/transactions/<id>
DELETE /api/v1/transactions/<id>
```

Supported list filters include type, category, account, search, date range, and amount-related filtering where supported by the client flow.

#### Budgets

```text
GET    /api/v1/budgets
POST   /api/v1/budgets
GET    /api/v1/budgets/<id>
PUT    /api/v1/budgets/<id>
DELETE /api/v1/budgets/<id>
```

#### Goals

```text
GET    /api/v1/goals
POST   /api/v1/goals
GET    /api/v1/goals/<id>
PUT    /api/v1/goals/<id>
DELETE /api/v1/goals/<id>
POST   /api/v1/goals/<id>/contributions
```

#### Bills

```text
GET    /api/v1/bills
POST   /api/v1/bills
GET    /api/v1/bills/<id>
PUT    /api/v1/bills/<id>
DELETE /api/v1/bills/<id>
POST   /api/v1/bills/<id>/advance
```

#### Dashboard, reports, and settings

```text
GET   /api/v1/dashboard
GET   /api/v1/reports
GET   /api/v1/settings
PATCH /api/v1/settings
```

The browser-facing API documentation is available at `/api/docs`, and the OpenAPI contract is stored in `openapi.yaml`.

### 6.4 API security

The API:

- Requires an authenticated session.
- Filters resources by the current user's ID.
- Validates dates and decimal amounts.
- Rejects invalid transaction and budget types.
- Uses CSRF protection for state-changing requests.
- Does not expose another user's resources by numeric ID.

---

## 7. Security and reliability

### Password security

Passwords are hashed with Werkzeug's password hashing helpers. Plaintext passwords are not stored.

### CSRF protection

Flask-WTF CSRF protection is initialized globally. HTML forms include CSRF tokens, and API write requests require the corresponding CSRF header.

### Session security

Configured session protections include:

- HTTP-only cookies
- SameSite `Lax`
- Optional Secure cookies for HTTPS
- Permanent session lifetime
- Session refresh on authenticated requests

### Rate limiting

Flask-Limiter protects sensitive endpoints:

- Login attempts are limited.
- Registration attempts are limited.
- A default application limit is configured.

The default in-memory limiter storage is acceptable for local development and a single-instance demonstration. A shared Redis backend should be used for multiple production instances.

### Ownership enforcement

Feature routes and API queries include the current user's ID. This is a core invariant of the project: a logged-in user must only be able to read or modify their own financial records.

### Error handling

The application provides:

- Friendly 403 responses
- Friendly 404 responses
- Safe 500 responses with database rollback
- JSON authentication errors for API requests
- Field-level validation errors for API requests

### Database reliability

The project uses Flask-Migrate/Alembic migrations. SQLite-specific migration issues were handled with explicit defaults and table-existence guards where necessary.

---

## 8. Database migrations

The migration chain includes:

1. Initial schema
2. Account security fields
3. Transaction management fields
4. Dynamic budgets
5. Goal contributions and archiving
6. Bills and bill-linked transactions
7. Audit logs and indexes
8. Recurrence anchors and unique bill payment occurrences
9. Unique goal contribution links to transactions

Relevant migration files are located in:

```text
migrations/versions/
```

Apply migrations with:

```bash
flask --app app db upgrade
```

New deployments should run migrations before starting the application process.

---

## 9. Design system and interface

The current visual direction is called **Metallic Chic**.

### Design characteristics

- Pale blue and lavender surface palette
- Navy and royal-blue navigation
- Opaque readable cards and forms
- Blue primary actions
- Green positive financial states
- Red expense and destructive states
- Subtle hover and surface-in animations
- Responsive sidebar and toolbar behavior
- Sticky application header and workspace toolbar
- Persistent account actions in the sidebar

### Responsive behavior

The interface supports:

- Desktop multi-column layouts
- Tablet two-column layouts
- Mobile one-column layouts
- Split-screen panes through an intermediate breakpoint
- Collapsed sidebar navigation
- Horizontally scrollable dense transaction tables
- Wrapped dashboard and report filter controls

### Accessibility details

The interface includes:

- Accessible labels for icon-only buttons
- `aria-current="page"` for active navigation
- Visible focus states
- Native form validation
- Status messages with live-region support
- Reduced-motion support
- Text labels paired with financial status colors

The selected finance SVG brand asset is stored at:

```text
static/images/fintrack-logo.svg
```

---

## 10. Repository structure

```text
finance-tracker/
├── app/
│   ├── api/
│   ├── auth/
│   ├── budgets/
│   ├── dashboard/
│   ├── goals/
│   ├── public/
│   ├── reports/
│   ├── services/
│   ├── settings/
│   ├── transactions/
│   ├── templates/
│   ├── __init__.py
│   ├── cli.py
│   ├── extensions.py
│   └── models.py
├── migrations/
├── static/
│   ├── css/style.css
│   ├── images/fintrack-logo.svg
│   └── js/app.js
├── tests/
├── DESIGN_SYSTEM.md
├── Procfile
├── README.md
├── requirements.txt
├── wsgi.py
└── openapi.yaml
```

### Important files

| File | Responsibility |
|---|---|
| `app/__init__.py` | Application factory, extensions, route registration, shared configuration |
| `app/models.py` | Canonical SQLAlchemy data model |
| `app/api/__init__.py` | Versioned REST API |
| `app/services/dashboard.py` | Dashboard calculations |
| `app/services/reports.py` | Report aggregation and export data |
| `app/services/bills.py` | Recurring bill generation |
| `app/services/audit.py` | Sensitive-action audit records |
| `app/cli.py` | CLI commands, including demo data seeding |
| `static/css/style.css` | Main visual system and responsive rules |
| `static/js/app.js` | Shared frontend behavior and API refreshes |
| `tests/test_app.py` | Main regression suite |
| `wsgi.py` | Gunicorn application entrypoint |
| `Procfile` | Platform startup command |

---

## 11. Local development

### Install

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Initialize the database

```bash
flask --app app db upgrade
```

### Seed demo data

```bash
flask --app app seed-demo
```

### Run the application

```bash
flask --app app run --debug
```

### Run tests

```bash
python -m pytest -q
```

The suite covers authentication, ownership, transactions, budgets, goals, dashboard calculations, reports, settings, bills, APIs, exports, and deletion behavior.

---

## 12. Deployment model

The current application is a combined frontend/backend service:

```text
Browser
  |
  v
Flask + Gunicorn
  ├── Jinja HTML
  ├── CSS and JavaScript
  ├── REST API
  └── Database access
       |
       v
Persistent PostgreSQL database
```

There is no need to deploy a separate React frontend for the current architecture.

### Production configuration

Required or recommended variables:

```text
SECRET_KEY=<long-random-production-secret>
DATABASE_URL=<persistent-database-url>
FLASK_ENV=production
FLASK_DEBUG=0
SESSION_COOKIE_SECURE=1
RATELIMIT_STORAGE_URI=<shared-redis-url>
```

### Startup sequence

```bash
flask --app app db upgrade
gunicorn --workers 2 --bind 0.0.0.0:$PORT wsgi:application
```

### Storage guidance

- SQLite is suitable for local development and a single-instance classroom demo.
- PostgreSQL is recommended for public deployment.
- Ephemeral deployment disks should not be used as the only location for the database.
- Uploaded transaction attachments require persistent object storage for production durability.
- Redis should be used for shared rate-limit state across multiple instances.

### Health check

The application exposes:

```text
GET /health
```

Successful health response:

```json
{"status": "ok"}
```

---

## 13. Demo presentation flow

For a professor or evaluator demonstration:

1. Open the landing page and show the visual identity.
2. Log in using the prepared demo account.
3. Show dashboard totals, trends, upcoming bills, and budget alerts.
4. Open Transactions and demonstrate filtering and pagination.
5. Show a budget and how transaction spending affects its status.
6. Show a savings goal and contribution progress.
7. Show recurring bills and paid/unpaid state.
8. Open Reports and demonstrate date filters.
9. Demonstrate CSV/PDF/print export if time allows.
10. Open Settings and show profile, preferences, export, and password-management interfaces.
11. Resize the browser or use split-screen to demonstrate responsive behavior.

Avoid demonstrating destructive actions such as permanent deletion during a live presentation.

---

## 14. Development history

The project was developed incrementally. Major milestones include:

### Foundation and security

- Converted the prototype into an application-factory structure.
- Added modular route packages.
- Added migrations, tests, environment configuration, CSRF, secure sessions, ownership protections, and error pages.

### Account functionality

- Added profile fields, password changes, reset and verification flows, password rules, and session behavior.

### Transactions

- Added full transaction CRUD, filters, pagination, CSV import/export, recurring flags, attachments, custom categories/accounts, duplicate detection, and ownership checks.

### Budgets

- Made budgets transaction-driven.
- Added periods, warning thresholds, rollover support, status calculations, editing, and deletion.

### Goals

- Added contributions, progress calculations, target dates, monthly savings requirements, archive/restore, completion state, and contribution history.

### Dashboard

- Removed hardcoded dashboard values.
- Added period selectors, custom ranges, real totals, category spending, trends, budget warnings, goal progress, recent transactions, and empty states.

### Reports

- Added date filtering, breakdowns, trends, budget performance, CSV export, PDF export, and print view.

### Settings

- Added persistent profile updates, password changes, preferences, account export, anonymization, deletion, and audit logging.

### Bills

- Added recurring bills, due-date handling, paid state, generated transactions, and duplicate protection.

### REST API

- Added versioned authenticated JSON endpoints.
- Added consistent response envelopes, validation, ownership filtering, API documentation, and progressive frontend API refreshes.

### Deployment hardening

- Added rate limiting, audit logs, indexes, Gunicorn configuration, production secret validation, health checks, deployment documentation, and environment guidance.

### Interface refinement

- Established the Metallic Chic design system.
- Added responsive behavior and Bootstrap utility integration.
- Fixed split-screen layouts, sticky shell navigation, sidebar hierarchy, report filter layout, landing-page contrast, card presentation, chart legends, and SVG branding.

---

## 15. Git history and reproducibility

The repository preserves the incremental development history rather than squashing all work into one commit. Major commits document the progression from prototype to completed demo application, including:

- Application foundation
- Dynamic budgets
- Dynamic savings goals
- Data-driven dashboard
- Data-driven reports
- Persistent settings
- Recurring bills
- REST API
- Security and deployment hardening
- UI and responsive refinements
- SVG logo integration
- Project documentation

This history makes it possible to review how the project evolved and why the current architecture was chosen.

---

## 16. Current limitations and future work

### Current limitations

- Google sign-in is not implemented.
- Password reset and email verification do not send real emails.
- Rate limiting defaults to in-memory storage.
- The frontend remains primarily server-rendered.
- API migration is incremental rather than complete.
- No automated browser visual test suite exists yet.
- Production attachment storage still needs object storage configuration.

### Recommended future improvements

1. Add a real email provider for password reset and verification.
2. Add Google OAuth only if required by the product scope.
3. Configure PostgreSQL and Redis for public production.
4. Add persistent object storage for uploaded files.
5. Add browser automation tests for critical responsive flows.
6. Add stronger chart visualizations using real accessible chart components.
7. Complete API-driven interactions for reports and settings.
8. Add scheduled bill reminders if needed.
9. Add structured production logging and monitoring.
10. Add automated backup and restore procedures for production data.

---

## 17. Final project assessment

FinTrack is a functional, multi-user finance application suitable for a university demonstration and further deployment hardening. Its strongest characteristics are:

- Real user-scoped data rather than static mock screens
- A complete set of core personal-finance workflows
- A clear Flask application structure
- A usable migration and deployment story
- Security and ownership checks integrated into the main flows
- A REST API that can support future clients
- A responsive, branded interface
- A preserved, inspectable development history

For a public production release, the main remaining work is infrastructure configuration rather than a fundamental application rewrite: persistent PostgreSQL, Redis-backed rate limiting, email delivery, durable attachment storage, HTTPS, monitoring, and backups.
