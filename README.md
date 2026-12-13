# Clinic Appointment Booking

Clinic Appointment Booking is a web system for scheduling appointments with doctors. Patients can find available times, book an appointment, view their upcoming appointments, and cancel a booking when needed. Doctors manage their available times and record whether a patient attended. The system addresses two problems with phone bookings and shared calendars: double bookings and missed confirmations.

| Field | Details |
| --- | --- |
| Author | Maksym Yasynskyi |
| Human roles | Patient, Doctor |
| Main use case | UC2 — Book an Appointment |
| Entity with a life cycle | Appointment |
| Appointment states | Booked, Cancelled, Completed, No-show |
| External system | SMS Service |

## Labs

| Lab | Contents | Page |
| --- | --- | --- |
| 1 — Requirements | Use case diagram and specification for the main use case | [Lab 1](docs/1-requirements/) |
| 2 — Structure and data | Domain class diagram, ERD, and class-to-table mapping | [Lab 2](docs/2-structure/) |
| 3 — Behavior | Booking sequence, appointment state machine, and state-event table | [Lab 3](docs/3-behavior/) |
| 4 — Architecture | C4 context and container views and an architecture decision record | [Lab 4](docs/4-architecture/) |
| 5 — Build and check | Working booking flow, tests, and comparison with the models | [Lab 5](docs/5-build/) |

[AI log](docs/ai-log.md)

## Business rules

| ID | Rule |
| --- | --- |
| BR-1 | Each appointment slot can have at most one appointment in the Booked state. |
| BR-2 | A patient can cancel only their own Booked appointment and only before its scheduled start. A cancelled appointment releases the slot for booking. |
| BR-3 | Only the doctor assigned to a Booked appointment can record its outcome. After the appointment ends, the doctor marks it Completed if the patient attended or No-show if the patient did not attend. |
| BR-4 | An appointment remains Booked if the SMS Service is unavailable. The system saves a pending confirmation request with the appointment so it can retry sending it. |
| BR-5 | A doctor can close a slot only in their own schedule and only if it has no Booked appointment. |
