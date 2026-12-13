# Lab 2 — Structure and Data

The model supports [UC2 — Book an Appointment](../1-requirements/) and the appointment rules in the [project README](../../README.md).

## Class diagram

```mermaid
classDiagram
    class Patient {
        fullName
        email
    }
    class Doctor {
        fullName
        specialty
    }
    class AppointmentSlot {
        startsAt
        endsAt
        openForBooking
    }
    class Appointment {
        bookedAt
        status : AppointmentStatus
    }
    class SmsConfirmationRequest {
        recipientPhone
        requestedAt
        acceptedAt
    }
    class AppointmentStatus {
        <<enumeration>>
        Booked
        Cancelled
        Completed
        No-show
    }

    Doctor "1" -- "0..*" AppointmentSlot : offers
    Patient "1" -- "0..*" Appointment : books
    AppointmentSlot "1" -- "0..*" Appointment : holds booking history for
    Appointment "1" -- "1" SmsConfirmationRequest : generates
    Appointment ..> AppointmentStatus : uses
```

`acceptedAt` is optional. An empty value means the SMS request is pending. An acceptance timestamp means the SMS Service accepted the request. The system keeps the request even when a delivery attempt fails so it can retry using the same request ID.

| Scenario | Model check |
| --- | --- |
| One patient cancels a booking and a second patient books the same future slot. | The slot can have multiple historical appointments. The first is Cancelled and the second is Booked. |
| An appointment exists without an appointment slot. | The multiplicity requires every appointment to reference exactly one slot. |
| A slot has two appointments in the Booked state. | The diagram allows multiple historical appointments per slot. BR-1 limits how many can be Booked at the same time. |

## Entity-relationship diagram

```mermaid
erDiagram
    patients {
        integer id PK
        text full_name
        text email UK
    }
    doctors {
        integer id PK
        text full_name
        text specialty
    }
    appointment_slots {
        integer id PK
        integer doctor_id FK
        text starts_at "UTC"
        text ends_at "UTC"
        boolean open_for_booking
    }
    appointments {
        integer id PK
        integer patient_id FK
        integer slot_id FK
        text booked_at "UTC"
        text status "AppointmentStatus value"
    }
    sms_confirmation_requests {
        text id PK "Stable request ID"
        integer appointment_id FK, UK
        text recipient_phone
        text requested_at "UTC"
        text accepted_at "UTC, nullable while pending"
    }

    doctors ||--o{ appointment_slots : offers
    patients ||--o{ appointments : books
    appointment_slots ||--o{ appointments : holds_booking_history_for
    appointments ||--|| sms_confirmation_requests : generates
```

Foreign keys are required. Date and time fields use ISO 8601 timestamps in UTC. A doctor is reached from an appointment through its slot. Availability is calculated from the slot's start time, `open_for_booking`, and the absence of a Booked appointment.

## From the class diagram to the ERD

| Class diagram element | ERD element | Mapping rule |
| --- | --- | --- |
| Patient | `patients` | Create a table and assign a primary key. Map the patient's name and email to text columns. Keep the sign-in email unique. |
| Doctor | `doctors` | Create a table with a primary key and columns for the doctor's name and specialty. |
| AppointmentSlot | `appointment_slots` | Create a table with a primary key, two timestamp columns, and a Boolean that records whether booking is open. |
| Appointment | `appointments` | Create a table with a primary key, a booking timestamp, and a status column. |
| SmsConfirmationRequest | `sms_confirmation_requests` | Create a table with a stable primary key that the system reuses when retrying the request. Keep the recipient number and timestamps with the request. |
| Doctor offers AppointmentSlot | `appointment_slots.doctor_id` | One-to-many. Place the required foreign key on the slot side. |
| Patient books Appointment | `appointments.patient_id` | One-to-many. Place the required foreign key on the appointment side. |
| AppointmentSlot holds booking history | `appointments.slot_id` | One-to-many. Place the required foreign key on the appointment side so a slot can retain cancelled bookings. |
| Appointment generates SmsConfirmationRequest | `sms_confirmation_requests.appointment_id` | One-to-one. Use a required, unique foreign key. Create both rows in the same transaction to guarantee that each appointment has its request. |
| AppointmentStatus | `appointments.status` | Store an enumeration value as text and use a check constraint to allow only Booked, Cancelled, Completed, or No-show. |
| Available slot | Calculated when searching for or booking a slot | Derive availability from the slot and its Booked appointments. Store the doctor's decision to open the slot. |

## Rule enforcement

| Rule | Enforcement |
| --- | --- |
| BR-1. At most one Booked appointment per slot. | Use a partial unique index on `appointments.slot_id` for rows whose status is Booked. The database can therefore reject concurrent reservations for the same slot while retaining Cancelled, Completed, and No-show rows. |
| BR-2, BR-3, and BR-5. Permission, time, and state checks. | The application checks the acting patient or doctor, the appointment state, and the relevant time before changing the appointment or slot. Booking and closing recheck slot availability within their write transactions. |
| BR-4. A temporary SMS failure leaves the appointment Booked. | The application commits the appointment and pending request together, then submits the SMS request. The retry process picks up pending requests and uses the same request ID. |
