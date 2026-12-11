# CredVault — Certificate Issuing & Verification Platform (Full Stack)

Full-stack web application for **CredVault**, built for the **ELEVATE SDE Internship (Task 4)**.

This project connects the modular frontend from Task 2 with the Python/SQLite REST backend from Task 3. Every citizen and administrator workflow is backed by live REST API calls and persistent SQLite database storage with protected admin routes, real-time status tracking, certificate issuance, and public verification.

---

## Key Features

- **Citizen Certificate Request (`/request`)**: Validates and submits applications (`Name`, `Phone`, `Gender`, `City`, `State`) to `POST /api/applications` and returns a real database-generated `Application ID` (e.g., `APP-0106`).
- **Live Application Tracking (`/track`)**: Fetches live application status (`Pending`, `Approved`, `Rejected`), submission timestamp, and location from `GET /api/applications/track/:applicationId`.
- **Public Certificate Verification (`/verify`)**: Verifies issued credentials via `GET /api/certificates/verify/:certificateId`, displaying holder name, phone, issued date, and status (`Valid` or `Revoked`, or `Not Found`).
- **Protected Admin Portal (`/admin/login`, `/admin/applications`, `/admin/certificates`)**:
  - Admin authentication via `POST /api/admin/login` using PBKDF2-HMAC-SHA256 password verification and HMAC-SHA256 signed session tokens (`Authorization: Bearer` + `HttpOnly` cookie).
  - Unauthenticated or expired sessions are verified against `GET /api/admin/session` and automatically redirected to `/admin/login`.
  - View and filter applications (`All`, `Pending`, `Approved`, `Rejected`), approve applications (`PATCH /api/admin/applications/:applicationId/approve`) to atomically generate a `Certificate ID`, or reject applications (`PATCH /api/admin/applications/:applicationId/reject`).
  - View and filter issued certificates (`All`, `Valid`, `Revoked`) and revoke credentials (`GET /api/admin/certificates/:certificateId/revoke`) without altering the original application status.
- **Loading, Success & Error States**: All form submissions, lookups, session checks, and table actions display loading spinners, confirmation alerts, and validation/error feedback.

---

## Tech Stack

- **Frontend:** Vanilla HTML5, CSS3, ES6 Modules (Client-side History API SPA router + `fetch()` API client)
- **Backend:** Python 3 standard library (`http.server.ThreadingHTTPServer`) serving both `/api/*` endpoints and the frontend SPA
- **Database:** SQLite (`sqlite3` with foreign keys and WAL mode enabled)

---

## Pages & API Integration

| Page / Action | Route | Backend API | Expected Behavior |
| :--- | :--- | :--- | :--- |
| **Home** | `/` | — | Platform overview and navigation |
| **Request Certificate** | `/request` | `POST /api/applications` | Submit form, save in DB, display generated `Application ID` |
| **Track Application** | `/track` | `GET /api/applications/track/:applicationId` | Show applicant name, live status, and submission date |
| **Verify Certificate** | `/verify` | `GET /api/certificates/verify/:certificateId` | Show holder name, phone, issued date, and status (`Valid` / `Revoked`) |
| **Admin Login** | `/admin/login` | `POST /api/admin/login` | Authenticate admin and issue session token/cookie |
| **Applications** | `/admin/applications` | `GET /api/admin/applications` | List all applications from database (protected) |
| **Issue Application** | `/admin/applications` | `PATCH /api/admin/applications/:applicationId/approve` | Approve application and generate `Certificate ID` |
| **Reject Application** | `/admin/applications` | `PATCH /api/admin/applications/:applicationId/reject` | Mark application as `Rejected` |
| **Certificates** | `/admin/certificates` | `GET /api/admin/certificates` | List all issued certificates from database (protected) |
| **Revoke Certificate** | `/admin/certificates` | `GET /api/admin/certificates/:certificateId/revoke` | Change certificate status to `Revoked` |

---

## Database Schema

- **`applications`**: `applicationId` (PK), `name`, `phone`, `gender`, `city`, `state`, `status` (`Pending` | `Approved` | `Rejected`), `submittedAt`, `rejectionReason`
- **`certificates`**: `certificateId` (PK), `applicationId` (FK -> `applications.applicationId`), `issuedOn`, `status` (`Valid` | `Revoked`)
- **`admins`**: `username` (PK), `password` (salted PBKDF2-HMAC-SHA256 hash)

---

## Project Structure

```text
ELEVATE-SDE-Task-4/
├── .gitignore
├── README.md
├── server.py                       # Unified full-stack HTTP server entrypoint
├── credvault_backend/
│   ├── __init__.py
│   ├── auth.py                     # PBKDF2 hashing & HMAC-SHA256 session tokens
│   ├── config.py                   # Environment-driven server configuration
│   ├── db.py                       # SQLite schema & initial seed records
│   ├── repositories.py             # Database queries & atomic state transitions
│   ├── router.py                   # REST API handlers + frontend SPA static serving
│   └── validators.py               # Input validation & lookup ID normalization
├── frontend/
│   ├── index.html                  # SPA entrypoint
│   ├── css/
│   │   └── styles.css              # Design system & responsive styles
│   └── js/
│       ├── api.js                  # fetch() REST API client & token management
│       ├── app.js                  # Route registration & bootstrap
│       ├── data.js                 # US states list
│       ├── layout.js               # Navbar, admin toolbar, and logout handler
│       ├── router.js               # History API SPA router
│       ├── utils.js                # HTML escaping, date formatting, badges, spinners
│       └── pages/
│           ├── home.js
│           ├── request.js
│           ├── track.js
│           ├── verify.js
│           ├── adminLogin.js
│           ├── adminApplications.js
│           └── adminCertificates.js
├── tests/
│   └── test_api.py                 # End-to-end API, auth, DB & SPA integration tests
└── screenshots/
    ├── 01-home.png
    ├── 02-request.png
    ├── 03-track.png
    ├── 04-verify.png
    ├── 05-admin-login.png
    ├── 06-admin-applications.png
    └── 07-admin-certificates.png
```

---

## Running Locally

Requires **Python 3.10+** (zero external dependencies):

```bash
cd ELEVATE-SDE-Task-4
python3 server.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

### Default Admin Credentials
- **Username:** `admin`
- **Password:** `admin`

### Optional Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `HOST` | `127.0.0.1` | Server bind address |
| `PORT` | `5000` | Server listen port |
| `DB_PATH` | `./credvault.db` | SQLite database path |
| `AUTH_SECRET` | Random on boot | Secret for signing admin session tokens |
| `TOKEN_TTL_SECONDS` | `86400` | Session token lifetime in seconds |
| `ADMIN_USERNAME` | `admin` | Default admin username |
| `ADMIN_PASSWORD` | `admin` | Default admin password |
| `SEED_SAMPLE_DATA` | `true` | Seed sample database records on fresh DB |
| `CORS_ORIGIN` | `*` | Allowed CORS origin |

---

## Running Tests

```bash
cd ELEVATE-SDE-Task-4
python3 -m unittest discover -s tests -v
```

---

## Screenshots

### 1. Home Page (`/`)
![Home Page](screenshots/01-home.png)

### 2. Request Certificate Page (`/request`)
![Request Certificate Page](screenshots/02-request.png)

### 3. Track Application Page (`/track`)
![Track Application Page](screenshots/03-track.png)

### 4. Verify Certificate Page (`/verify`)
![Verify Certificate Page](screenshots/04-verify.png)

### 5. Admin Login Page (`/admin/login`)
![Admin Login Page](screenshots/05-admin-login.png)

### 6. Admin Applications Page (`/admin/applications`)
![Admin Applications Page](screenshots/06-admin-applications.png)

### 7. Admin Certificates Page (`/admin/certificates`)
![Admin Certificates Page](screenshots/07-admin-certificates.png)
