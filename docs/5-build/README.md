# Lab 5 — Build and Check

## What was built

The demo implements [UC2 — Book an Appointment](../1-requirements/). A patient opens a demo session, searches for an available slot, submits a booking, and sees the confirmation. The Booking API atomically stores the appointment and an SMS confirmation request in SQLite. The local SMS simulator accepts the request or simulates a timeout. The API retries pending requests in the background.

The runnable slice includes an HTML and JavaScript browser page, a FastAPI API, the five tables from Lab 2, and automated tests. Demo sign-in uses a single seeded patient. The doctor pages and the cancellation and attendance endpoints are outside the implemented slice. Their transition rules are covered by the state-machine function.

## How to run

Install Python 3.11 or later. From the repository root, use these commands on Windows.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

On macOS or Linux, use the following commands.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn src.api:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000/>. The page creates a demo session and shows tomorrow's slots in UTC. Choose a time and use the example number `+380501234567`. The default database is `clinic.sqlite3` in the repository root. Restarting the server reuses this database. Use a new browser session after a server restart.

Run the tests from the repository root using the applicable command.

| Platform | Command |
| --- | --- |
| Windows | ` .\.venv\Scripts\python.exe -m unittest discover -s tests -v ` |
| macOS or Linux | ` .venv/bin/python -m unittest discover -s tests -v ` |

The tests create temporary databases and leave the demo database untouched. To demonstrate extension 6a manually, stop the server, set `CLINIC_SMS_OFFLINE=1` in its environment, and restart it. Book an available slot. The appointment is Booked and its SMS confirmation remains pending. Start the server again with that setting removed. The background task retries the pending request with its original ID.

### Example API requests

With the server running, open <http://127.0.0.1:8000/docs>. Execute `POST /demo/session`, then pass the returned `doctor_id` and `date` to `GET /slots`. The browser keeps the demo session cookie. Choose an available slot ID, such as `1` in a fresh demo.

```http
POST /appointments
Content-Type: application/json

{"slot_id": 1, "phone": "+380501234567"}
```

Example response with `201 Created`. IDs and the date depend on the demo database.

```json
{"id":1,"slot_id":1,"doctor":"Dr. Morgan","starts_at":"2030-01-02T10:00:00.000000+00:00","status":"Booked"}
```

Submit the same request again. The API returns `409 Conflict` and stores no second appointment or confirmation request.

```json
{"detail":"The selected slot is no longer available."}
```

A missing or invalid phone number returns `400 Bad Request`.

```json
{"detail":"Use +380 followed by exactly nine digits."}
```

## State machine in code

[`src/states.py`](../../src/states.py) evaluates every allowed transition from Lab 3 in one function. Its transition logic is reproduced below. The booking transaction calls it after acquiring the write lock and rechecking the current slot.

```python
if current is None and event == "book" and slot_available and now < starts_at:
    return Status.BOOKED
if current == Status.BOOKED:
    if event == "cancel" and is_owner and now < starts_at:
        return Status.CANCELLED
    if is_assigned_doctor and now >= ends_at:
        if event == "recordAttended":
            return Status.COMPLETED
        if event == "recordNoShow":
            return Status.NO_SHOW
raise TransitionRefused(f"{event} is refused in state {current}.")
```

[`tests/test_booking.py`](../../tests/test_booking.py) covers cancellation before the start, refusal at the exact start, refusal of a late outcome for a cancelled appointment, and the No-show transition. It also checks persistence after restart, invalid input, concurrent booking, and SMS retry after restart.

## Code against the models

| In the models | In the code | Verdict | Decision |
| --- | --- | --- | --- |
| Lab 1, UC2 steps 1–5 and 7: search for a slot, validate the phone, book and display the result. | `src/static/booking.js` drives the page. `src/api.py` implements `GET /slots` and `POST /appointments`. `src/db.py` commits the booking. | Convergence | Keep the implemented sequence. |
| Lab 1, extensions 2a, 4a and 5a: handle empty availability, invalid input, and a slot that becomes unavailable. | `booking.js` prompts for another date or refreshes slots. `api.py` returns 400 or 409 for refused booking requests. | Convergence | Keep separate responses so the patient knows which input to change. |
| Lab 1, precondition: the patient signs in. | `api.py` issues an in-memory session for a seeded patient through `POST /demo/session`. | Divergence | Keep the demo session so the signed-in path is reproducible without accounts or credentials. Full authentication is outside this slice. |
| Lab 2, ERD: five tables, required foreign keys, status values, and unique SMS request per appointment. | `src/schema.sql` defines the tables and constraints. `db.connect()` enables foreign keys on each connection. | Convergence | Keep the original ERD names and field types. |
| Lab 2, BR-1: at most one Booked appointment per slot. | The partial unique index in `schema.sql` protects the invariant. `db.book()` serializes the check and insert in one write transaction. | Convergence | Keep both the constraint and the transaction. The concurrent-booking test verifies one winner. |
| Lab 3, state diagram and state-event table: book, cancel, record attendance, and record absence. | `states.transition()` contains the guards. The API invokes the booking transition. Cancellation and outcome transitions run in tests. | Partial implementation | Keep all modeled guards. Implement the remaining operations when their use cases are built. |
| Lab 3, SMS extension 6a: a timeout leaves a Booked appointment and a pending request with a stable ID. | `db.book()` stores both rows together. The retry task in `api.py` revisits pending rows and records acceptance. | Convergence | Keep retryable requests in SQLite. The test restarts the app and verifies the same ID. |
| Lab 4, three containers: Web App, Booking API, and Database. | `src/static/`, `src/api.py`, and SQLite correspond to those roles. FastAPI also serves the static page over the same local HTTP origin. | Divergence | Use one process and local HTTP for the demo. A separate static deployment and HTTPS are deferred. |
| Lab 4, external SMS Service over HTTPS/JSON. | `DemoSmsService.submit()` simulates acceptance and timeout. There is no provider network call. | Substitution | Use deterministic local behavior so testing needs no SMS credentials or charges. A future provider adapter must support the same idempotency key. |

The implemented slice verifies the booking from the browser through the API to persistent storage. The comparison identifies where deployment and integration differ from the architecture and where other booking operations remain outside the slice.
