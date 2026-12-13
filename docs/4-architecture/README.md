# Lab 4 — Architecture

Both C4 views are generated from [workspace.dsl](workspace.dsl). The actors match [Lab 1](../1-requirements/), and the container names match the sequence diagram in [Lab 3](../3-behavior/).

## System context

![C4 system context for Clinic Appointment Booking](context.svg)

Patients and doctors use Clinic Appointment Booking. The system asks the external SMS Service to send booking confirmations. The booking record remains in the clinic system when the SMS Service is unavailable.

## Containers

![C4 container view for Clinic Appointment Booking](containers.svg)

| Container | Technology | Responsibility |
| --- | --- | --- |
| Web App | HTML, CSS, JavaScript | Presents the patient and doctor interfaces. Sends slot searches and appointment actions to the Booking API and displays its responses. |
| Booking API | Python, FastAPI | Handles `GET /slots` and `POST /appointments`, validates requests, enforces booking and state-transition rules, and submits or retries SMS confirmations. |
| Database | SQLite | Stores patients, doctors, appointment slots, appointments, and confirmation requests. Enforces foreign keys and permits at most one Booked appointment per slot. |

In Lab 3, the Patient uses the Web App. The Web App calls the Booking API using HTTPS and JSON. The API accesses SQLite through Python's `sqlite3` driver and submits confirmations to the SMS Service over HTTPS.

## ADR-001 — Persist SMS confirmation requests with bookings

**Status** Accepted.

**Context** UC2, step 6, requests confirmation by SMS. Extension 6a requires the booking to survive a provider timeout or temporary failure. The system must also retain enough information to retry after a restart.

**Decision** The Booking API writes the appointment and its pending confirmation request in one SQLite transaction. After commit it makes a first SMS attempt with a short timeout. Each attempt sends the same request ID, which the SMS Service uses to deduplicate retries. The API records acceptance when it receives it. An API background task revisits pending requests, including after restart.

**Alternative considered** Send the confirmation during the booking request without storing a pending record. This would reduce implementation work, but a timeout or process exit could leave a committed booking without a recoverable confirmation request.

**Consequences** Booking and confirmation intent are recorded together. SMS can be delayed while the booking remains valid. The first attempt adds up to one timeout interval to the booking response. The system also needs retry scheduling and a way to inspect requests that stay pending.

The decision appears in [Lab 2](../2-structure/) as `sms_confirmation_requests` and in [Lab 3](../3-behavior/) as the commit before SMS submission and the pending retry in extension 6a.
