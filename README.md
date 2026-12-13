# Event Ticket Booking System (TDD Kata)

A full-stack Event Ticket Booking System built using strict **Red → Green → Refactor** Test-Driven Development, **SOLID** architecture boundaries, **FastAPI + SQLAlchemy 2.x + PostgreSQL + Alembic**, and **React (Vite) + Tailwind CSS**.

---

## System Overview & Architecture

The application follows a clean layered architecture where HTTP transport, domain business rules, and PostgreSQL persistence are strictly decoupled through Python `Protocol` abstractions and FastAPI dependency injection.

### High-Level Component Architecture

```mermaid
flowchart TB
    subgraph Client["Frontend SPA (React + Vite + Tailwind)"]
        Pages["Pages: Events, MyBookings, AdminEvents,\nLogin, Register, VerifyOtp, ForgotPassword"]
        Ctx["AuthContext + ProtectedRoute"]
        ApiClient["utils/api.js (Bearer JWT) & utils/format.js (INR ₹ / Local Time)"]
        Pages --> Ctx
        Pages --> ApiClient
    end

    subgraph API["FastAPI HTTP Boundary (backend/app/api/)"]
        Routes["Thin Routers:\nhealth.py | auth.py | events.py | bookings.py"]
        ErrHandler["error_handlers.py\n(DomainError → HTTP Status)"]
        Deps["deps.py\n(Composition Root / DI Wiring)"]
    end

    subgraph Domain["Domain Services & Abstractions (backend/app/services/)"]
        AuthSvc["AuthService"]
        OtpSvc["OtpService"]
        EventSvc["EventService"]
        BookingSvc["BookingService"]
        Filters["event_filters.py\n(EventFilter Strategy Specs)"]
    end

    subgraph Contracts["Ports / Protocols"]
        RepoProto["repositories/protocols.py\n(User, Otp, Event, Booking Protocols)"]
        CoreProto["core/clock.py (Clock)\ncore/email.py (EmailSender)"]
    end

    subgraph Infra["Infrastructure & Persistence"]
        Repos["SqlAlchemy*Repository\n(SELECT ... FOR UPDATE Row Locks)"]
        PG[("PostgreSQL\n(users, otp_tokens, events, bookings)")]
        SysClock["SystemClock (UTC)"]
        Mailers["SmtpGmailSender / ConsoleEmailSender"]
        Repos --> PG
    end

    ApiClient -->|"REST / JSON (/api/*)"| Routes
    Routes --> ErrHandler
    Routes --> Deps
    Deps --> AuthSvc & OtpSvc & EventSvc & BookingSvc
    AuthSvc --> OtpSvc
    EventSvc --> Filters
    AuthSvc & OtpSvc & EventSvc & BookingSvc -.->|"depends on abstractions"| RepoProto & CoreProto
    Repos -.->|"implements"| RepoProto
    SysClock & Mailers -.->|"implements"| CoreProto
    Deps -->|"injects concretes"| Repos & SysClock & Mailers
```

---

### Database Schema (ER Diagram)

```mermaid
erDiagram
    USERS {
        int id PK
        string name
        string email UK
        string password_hash
        string role "user | admin"
        bool is_verified
        timestamptz created_at
    }

    OTP_TOKENS {
        int id PK
        int user_id FK
        string email
        string otp_hash "SHA-256 hex"
        string purpose "email_verification | password_reset"
        timestamptz expires_at
        timestamptz used_at
        int attempts
        int max_attempts
        timestamptz created_at
    }

    EVENTS {
        int id PK
        string event_code UK
        string title
        text description
        string category
        string venue
        timestamptz event_datetime
        numeric ticket_price
        int total_seats
        int seats_available
        int created_by FK
        timestamptz created_at
        timestamptz updated_at
    }

    BOOKINGS {
        int id PK
        int user_id FK
        int event_id FK
        int tickets
        numeric ticket_price_at_booking
        numeric total_price
        string status "confirmed | cancelled"
        timestamptz booked_at
        timestamptz cancelled_at
    }

    USERS ||--o{ OTP_TOKENS : "receives"
    USERS ||--o{ EVENTS : "creates (admin)"
    USERS ||--o{ BOOKINGS : "owns"
    EVENTS ||--o{ BOOKINGS : "has"
```

---

### Atomic Ticket Booking & Cancellation Flow

```mermaid
sequenceDiagram
    actor User
    participant SPA as React SPA
    participant Route as bookings.py + deps.py
    participant Service as BookingService
    participant EventRepo as SqlAlchemyEventRepository
    participant BookingRepo as SqlAlchemyBookingRepository
    participant DB as PostgreSQL
    participant Mailer as EmailSender

    User->>SPA: Confirm booking (N tickets)
    SPA->>Route: POST /api/events/{id}/book (Bearer JWT)
    Route->>Route: get_current_user() validates JWT & is_verified
    Route->>Service: book_event(event_id, user_id, payload)
    Service->>EventRepo: get_by_id_for_update(event_id)
    EventRepo->>DB: SELECT ... FROM events WHERE id = ? FOR UPDATE
    DB-->>EventRepo: Locked Event row
    Service->>Service: Validate future event_datetime & seats_available >= N
    Service->>EventRepo: save(seats_available -= N)
    Service->>BookingRepo: create(status="confirmed", total_price = price * N)
    Service->>Mailer: send(Booking Confirmed email)
    Route->>DB: get_db() commits transaction atomically
    Route-->>SPA: 201 Created (BookingResponse)
```

---

### OTP Verification & Authentication Flow

```mermaid
flowchart LR
    Reg["POST /api/auth/register\n(is_verified = False)"] -->|"Issue 6-digit OTP\n(SHA-256 hash, 10m TTL)"| Mail["EmailSender\n(SMTP / Console)"]
    Mail --> Verify["POST /api/auth/verify-email\n(constant-time hash check,\nmax 5 attempts)"]
    Verify -->|"is_verified = True"| Login["POST /api/auth/login"]
    Reg -->|"Login before verification"| Blocked["403 Forbidden"]
    Login -->|"Valid bcrypt password\n& verified"| JWT["JWT Access Token\n(HS256, UTC iat/exp)"]
    Forgot["POST /api/auth/forgot-password"] -->|"purpose = password_reset"| Reset["POST /api/auth/reset-password"]
```

---

## SOLID Principles Applied

Every layer of the backend is explicitly structured around the five **SOLID** principles:

| Principle | Where Applied | How It Works in This System |
| :--- | :--- | :--- |
| **S — Single Responsibility Principle (SRP)** | `api/routes/`, `api/error_handlers.py`, `core/database.py`, `core/security.py`, `services/`, `repositories/` | Each module has one clear reason to change: routers only parse HTTP inputs and invoke services; `error_handlers.py` maps `DomainError` subclasses to HTTP status codes; `database.py` (`get_db`) owns transaction commit/rollback; `security.py` owns `bcrypt`, `SHA-256` OTP hashing, and JWT utilities; `OtpService`, `AuthService`, `EventService`, and `BookingService` each govern one domain boundary; repositories isolate SQLAlchemy queries. |
| **O — Open/Closed Principle (OCP)** | `backend/app/services/event_filters.py`, `backend/app/services/otp_service.py`, `backend/app/api/error_handlers.py` | Event search uses the `EventFilter` protocol (`KeywordFilter`, `CategoryFilter`, `VenueFilter`, `DateFromFilter`, `DateToFilter`, `MaxPriceFilter`, `OnlyAvailableFilter`) registered in `_FILTER_BUILDERS`. New search filters can be added without modifying `EventService.search_events()` or `SqlAlchemyEventRepository.search()`. Similarly, `_PURPOSE_EMAIL_TEMPLATES` (keyed by `OtpPurpose`) and `_EXCEPTION_STATUS_MAP` allow extending OTP types and domain error mappings declaratively. |
| **L — Liskov Substitution Principle (LSP)** | `backend/app/core/clock.py`, `backend/app/core/email.py`, `backend/app/repositories/` | `SystemClock` and `FakeClock` are interchangeable implementations of `Clock` (both return timezone-aware UTC `datetime` from `now_utc()`). `SmtpGmailSender`, `ConsoleEmailSender`, and `InMemoryEmailSender` are interchangeable implementations of `EmailSender`. SQLAlchemy repositories and in-memory unit-test doubles satisfy identical `Protocol` contracts without breaking service expectations. |
| **I — Interface Segregation Principle (ISP)** | `backend/app/repositories/protocols.py`, `backend/app/core/clock.py`, `backend/app/core/email.py` | Instead of a single fat repository or utility interface, contracts are split into focused `Protocol` definitions: `UserRepositoryProtocol`, `OtpRepositoryProtocol`, `EventRepositoryProtocol`, `BookingRepositoryProtocol`, `Clock`, and `EmailSender`. Each service receives only the exact protocols it needs (e.g., `OtpService` depends solely on `OtpRepositoryProtocol`, `EmailSender`, and `Clock`). |
| **D — Dependency Inversion Principle (DIP)** | `backend/app/services/*.py` & `backend/app/api/deps.py` | High-level domain services (`AuthService`, `OtpService`, `EventService`, `BookingService`) depend only on `Protocol` abstractions rather than concrete SQLAlchemy sessions, `smtplib`, or system clocks. Concrete implementations are constructed and injected at the FastAPI composition root (`backend/app/api/deps.py`). |

---

## Project Structure & Module Boundaries

- **`backend/app/api/routes/`**: Thin HTTP boundary (`health.py`, `auth.py`, `events.py`, `bookings.py`) handling request parsing, HTTP status codes, and `Depends(...)` only.
- **`backend/app/api/deps.py`**: Composition root wiring concrete repositories, `Clock`, `EmailSender`, and domain services.
- **`backend/app/api/error_handlers.py`**: Centralized translation from `DomainError` (`ValidationError`, `UnauthorizedError`, `ForbiddenError`, `NotFoundError`, `ConflictError`) to HTTP status codes (`400`, `401`, `403`, `404`, `409`).
- **`backend/app/services/`**: Pure domain logic (`AuthService`, `OtpService`, `EventService`, `BookingService`) and composable Open/Closed filters (`event_filters.py`), decoupled from SQLAlchemy and wall-clock/SMTP side effects.
- **`backend/app/repositories/`**: `Protocol` interfaces (`protocols.py`) and PostgreSQL SQLAlchemy 2.x implementations (`user_repo.py`, `otp_repo.py`, `event_repo.py`, `booking_repo.py`) including row-level locking (`SELECT ... FOR UPDATE`).
- **`backend/app/models/`**: SQLAlchemy 2.x ORM models (`User`, `OtpToken`, `Event`, `Booking`) with DB-level `CheckConstraint` and `ForeignKey` rules.
- **`backend/app/core/`**: Configuration (`config.py`), engine/session management (`database.py`), `Clock` (`clock.py`), `EmailSender` (`email.py`), and cryptographic utilities (`security.py`).
- **`frontend/`**: React + Vite + Tailwind CSS SPA displaying prices in INR (`₹`) and converting UTC `TIMESTAMPTZ` values to local display time.

---

## API Endpoints

| Domain | Method & Path | Auth | Purpose |
| :--- | :--- | :--- | :--- |
| **Health** | `GET /api/health` | Public | Service health check |
| **Auth** | `POST /api/auth/register` | Public | Register unverified user & send 6-digit OTP |
| **Auth** | `POST /api/auth/verify-email` | Public | Verify email with OTP (`email_verification`) |
| **Auth** | `POST /api/auth/resend-otp` | Public | Re-issue verification OTP |
| **Auth** | `POST /api/auth/login` | Public | Authenticate verified user & issue Bearer JWT |
| **Auth** | `POST /api/auth/forgot-password` | Public | Send password-reset OTP (no account enumeration) |
| **Auth** | `POST /api/auth/reset-password` | Public | Verify `password_reset` OTP & update password |
| **Auth** | `GET /api/auth/me` | User | Get authenticated user profile |
| **Events** | `GET /api/events` | Public | List all events ordered by `event_datetime` |
| **Events** | `GET /api/events/search` | Public | Filter by `query`, `category`, `venue`, `date_from`, `date_to`, `max_price`, `only_available` |
| **Events** | `GET /api/events/{event_id}` | Public | Fetch single event details |
| **Events** | `POST /api/events` | Admin | Create event (unique `event_code`) |
| **Events** | `PUT /api/events/{event_id}` | Admin | Update event & safely adjust `total_seats` |
| **Events** | `DELETE /api/events/{event_id}` | Admin | Delete event |
| **Bookings** | `POST /api/events/{event_id}/book` | User | Atomically lock event row, reserve tickets, send confirmation email |
| **Bookings** | `GET /api/bookings/me` | User | List current user's bookings |
| **Bookings** | `POST /api/bookings/{booking_id}/cancel` | User | Cancel pre-event booking, restore seats, send cancellation email |

---

## Core Business Rules Implemented

- **OTP Email Verification & Password Reset:**
  - `POST /api/auth/register` creates an unverified user (`is_verified = False`) and dispatches a 6-digit numeric OTP via `EmailSender`.
  - `POST /api/auth/login` returns `403 Forbidden` until `POST /api/auth/verify-email` succeeds.
  - `POST /api/auth/resend-otp`, `POST /api/auth/forgot-password`, and `POST /api/auth/reset-password`.
  - OTPs are stored exclusively as `SHA-256` hashes with 10-minute expiry, single-use consumption (`used_at`), purpose separation (`"email_verification"` vs `"password_reset"`), and 5-attempt lockout.
- **Admin Events & Search:**
  - Admin-only `POST /api/events`, `PUT /api/events/{id}` (including updating/increasing `total_seats` safely while preserving already-booked seats), and `DELETE /api/events/{id}`.
  - Globally unique `event_code` (`409 Conflict` on duplicate).
  - Composable filter search at `GET /api/events/search`.
- **Atomic Bookings & Cancellations:**
  - `POST /api/events/{id}/book` locks the `events` row with `SELECT ... FOR UPDATE`, rejects past events (`400`) and invalid seat counts (`400`), computes `total_price = ticket_price_at_booking * tickets`, stores `booked_at` in UTC, and dispatches a booking confirmation email.
  - `POST /api/bookings/{id}/cancel` verifies ownership (`403`), prevents cancelling after `event_datetime` (`400`) or cancelling twice (`409`), restores `tickets` to `seats_available`, and dispatches a cancellation email.

---

## Local Setup Instructions

### 1. Environment Variables
Copy `.env.example` to `.env` and configure your PostgreSQL credentials (and SMTP credentials if using `EMAIL_BACKEND=smtp`):

```powershell
Copy-Item .env.example .env
```

Create the PostgreSQL databases `event_booking_db` and `event_booking_test_db` on `localhost:5432`.

### 2. Backend Setup & Migrations
```powershell
python -m venv .venv
.\.venv\Scripts\pip.exe install -r backend/requirements.txt

cd backend
..\.venv\Scripts\alembic.exe upgrade head
..\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api/*` requests to `http://127.0.0.1:8000`.

### 4. Vercel Deployment
The root `vercel.json` is configured for Vercel Services monorepo deployment:
- `backend/` (`app/main.py` exporting `app`) handles `/api/:path*`
- `frontend/` (Vite SPA with `frontend/vercel.json` rewrite fallback) handles `/(.*)`

---

## Test Report Summary

### Backend Unit Tests (`pytest backend/tests/unit/`)
- **36 / 36 passed** covering:
  - `test_core.py` (8 tests): UTC `Clock` / `FakeClock`, `bcrypt` password hashing, 6-digit OTP generation, `SHA-256` constant-time OTP hashing, JWT roundtrip & expiry, `InMemoryEmailSender`.
  - `test_otp_service.py` (6 tests): hashed OTP persistence, single-use consumption, purpose isolation, 10-minute expiry, 5-attempt invalidation, superseding active OTPs.
  - `test_auth_service.py` (9 tests): unverified registration + OTP email, duplicate email `409`, unverified login `403`, email verification, wrong password `401`, resend OTP flows, forgot/reset password.
  - `test_event_service.py` (6 tests): admin authorization, unique `event_code` (`409`), seat capacity update consistency, missing event `404`, composable search filters.
  - `test_booking_service.py` (7 tests): atomic seat decrement, row locking invocation, total price calculation, overbooking/past-event `400`, owner-only pre-event single cancellation restoring seats, booking confirmation and cancellation emails.

### Frontend Tests & Build (`frontend/`)
- **4 / 4 Vitest tests passed** (`npm test`) for INR (`₹`) formatting and UTC date utilities (`src/utils/format.test.js`).
- **Vite production build passed** (`npm run build`).

### PostgreSQL Integration & Concurrency Tests (`pytest backend/tests/integration/`)
- Integration suites (`test_repositories_postgres.py` and `test_api_end_to_end.py`) require a running PostgreSQL test database configured via `TEST_DATABASE_URL` in `.env` (pending local PostgreSQL credentials setup).

---

## My AI Usage

- **Assistant:** Antigravity (AI pair-programming assistant).
- **How AI Was Used:**
  - Planned the vertical TDD slices (`Red -> Green -> Refactor`) and SOLID directory boundaries.
  - Assisted in writing unit and integration tests before production code, implementing FastAPI routes, SQLAlchemy 2.x models/repositories, Alembic migration scripts, and the React + Tailwind frontend.
  - Maintained git commit discipline with milestone commits (`test:`, `feat:`, `chore:`) and `Co-authored-by` attribution.
- **Verification & Ownership:**
  - All backend unit tests (`36 passed`) and frontend Vitest tests (`4 passed`) + Vite build were executed and verified in the local workspace after edits.
  - Raw prompt/session transcripts should be exported into `prompts/` before final submission without fabrication or alteration.
