# QueueCare QA Test Report

## 1. What Was Built

- **Backend:** Python + FastAPI REST API (`main.py`) handling user registration, Bearer token authentication, appointment CRUD operations, daily queue assignment, and role-based access control (`patient` vs. `staff`).
- **Storage:** In-memory Python lists and dictionaries (`users`, `tokens`, `appointments`) for zero-configuration setup and isolated test resets.
- **Frontend:** Lightweight single-page HTML/JavaScript interface (`static/index.html`) served directly by FastAPI, instrumented with `data-testid` attributes for deterministic browser automation.
- **Test Automation:**
  - **API Suite (`tests/test_api.py`):** 20 automated tests using `pytest` and FastAPI `TestClient`.
  - **UI Suite (`tests/test_ui.py`):** 3 end-to-end Playwright browser tests covering login validation, booking creation, form error handling, editing, and cancellation.

## 2. What Was Tested

### Covered Areas
- **Authentication & Authorization:** Registration, login token generation, missing/invalid Bearer tokens (`401`), cross-patient access blocking (`403`), and staff-only queue serving permissions (`403`).
- **Appointment CRUD & Queue Logic:** Sequential daily queue number assignment, role-filtered appointment lists, single-ID lookups (`404` on missing IDs), reason/doctor updates, and cancellations.
- **Boundary & Edge Cases:** Past-date rejection on create and reschedule, malformed date strings (`DD-MM-YYYY` validation), duplicate same-day bookings for active appointments, graceful handling of repeated cancellations or repeated serving actions, and re-booking on the same date after cancellation.
- **UI Workflows:** Empty form validation, invalid credential feedback, booking creation reflected in the DOM, inline reason editing, and appointment cancellation.

### Intentionally Skipped Areas
- **Token Expiration & Password Hashing:** Tokens remain valid until server restart and passwords are stored in plain text in memory to keep the prototype focused on functional QA behavior.
- **Cross-Browser Matrix:** Automated UI tests target Chromium; Firefox and WebKit were not included to prioritize execution speed and stability.

## 3. What Was Automated vs. Manual

- **Automated (23 tests):** All 20 API scenarios (5 Happy Path, 8 Negative, 7 Edge Cases) and 4 core UI workflows were automated so every code change can be regression-tested in under 10 seconds.
- **Manual Exploratory Testing:** Swagger UI (`/docs`) and visual layout checks in Chrome were performed manually to verify CSS visibility toggles, form reset behavior after booking, and human-readable error messaging.

## 4. Bugs Found During Development & Testing

1. **Pydantic Default `422` vs. Expected `400` on Missing Fields:**
   - *Issue:* Submitting an appointment payload with missing required fields initially returned HTTP `422 Unprocessable Entity` instead of `400 Bad Request`.
   - *Fix:* Added a custom `@app.exception_handler(RequestValidationError)` in `main.py` to normalize validation errors into HTTP `400` responses.
2. **Duplicate Booking Rule Blocked Re-Booking After Cancellation:**
   - *Issue:* An early version of the duplicate same-day check scanned all appointments for `patient_id` and `date` without checking `status != "cancelled"`, preventing a patient from re-booking after cancelling an earlier slot.
   - *Fix:* Updated the duplicate check on both `POST /appointments` and `PUT /appointments/{id}` to ignore appointments with `status == "cancelled"`.
3. **Queue Number Collision Risk When Re-Booking on the Same Date:**
   - *Discovery:* When a patient cancels an appointment and re-books on the same date, `queue_number` increments based on total bookings created for that date (`same_day_count + 1`). While this avoids duplicate queue numbers, it leaves gaps in active queue numbering if earlier patients cancel.
4. **In-Memory Session Loss on Page Refresh (Known Limitation):**
   - *Discovery:* Because the frontend stores the Bearer token in a JavaScript variable rather than `localStorage`, refreshing the browser page logs the user out back to the authentication screen.

## 5. What I Would Improve With More Time

- **Persistent Storage:** Migrate from in-memory lists to SQLite or PostgreSQL so user accounts, hashed passwords, and appointment histories persist across server restarts.
- **Staff Queue UI Controls:** Add a dedicated "Today's Queue" filter tab in `static/index.html` alongside Playwright UI tests for the staff "Mark Served" workflow.
- **Concurrency & Rate Limiting:** Add database-level locking around queue number generation so simultaneous bookings cannot receive identical queue numbers under heavy load.
