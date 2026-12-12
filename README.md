# Event Ticket Booking System (TDD Kata)

A full-stack Event Ticket Booking System built using strict **Red → Green → Refactor** Test-Driven Development, **SOLID** architecture boundaries, **FastAPI + SQLAlchemy 2.x + PostgreSQL + Alembic**, and **React (Vite) + Tailwind CSS**.

---

## Architecture & SOLID Boundaries

- **`backend/app/api/routes/`**: Thin HTTP boundary (`health.py`, `auth.py`, `events.py`, `bookings.py`) handling request parsing, HTTP status codes, and `Depends(...)` only.
- **`backend/app/services/`**: Pure domain logic (`AuthService`, `OtpService`, `EventService`, `BookingService`) decoupled from SQLAlchemy and wall-clock/SMTP side effects.
- **`backend/app/services/event_filters.py`**: Composable Open/Closed filter specifications (`KeywordFilter`, `CategoryFilter`, `VenueFilter`, `DateFromFilter`, `DateToFilter`, `MaxPriceFilter`, `OnlyAvailableFilter`) powering `/api/events/search`.
- **`backend/app/repositories/`**: PostgreSQL persistence and row-level locking (`SELECT ... FOR UPDATE`) behind `Protocol` interfaces (`repositories/protocols.py`).
- **`backend/app/core/`**: Dependency-inverted `Clock` (`SystemClock` / `FakeClock`), `EmailSender` (`SmtpGmailSender` / `ConsoleEmailSender` / `InMemoryEmailSender`), `bcrypt` password hashing, `SHA-256` constant-time OTP hashing, and JWT utilities.
- **`frontend/`**: React + Vite + Tailwind CSS SPA displaying prices in INR (`₹`) and converting UTC `TIMESTAMPTZ` values to local display time.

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
Copy `.env.example` to `.env` and configure your PostgreSQL credentials (and Gmail SMTP app password if using `EMAIL_BACKEND=smtp`):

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
