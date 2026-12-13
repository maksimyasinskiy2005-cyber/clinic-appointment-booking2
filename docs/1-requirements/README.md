# Lab 1 — Requirements

## Use case diagram

![Use case diagram for Clinic Appointment Booking](use-case-diagram.svg)

[PlantUML source](use-case-diagram.puml)

| Actor | Type | Goals or responsibilities |
| --- | --- | --- |
| Patient | Primary, human | Find available slots, book an appointment, view their appointments, and cancel their own bookings. |
| Doctor | Primary, human | View appointments in their schedule, open or close appointment slots, and record appointment outcomes. |
| SMS Service | Supporting, external system | Accept confirmation requests from Clinic Appointment Booking and send SMS messages to patients. |

## Use case specification

### UC2 — Book an Appointment

| Field | Details |
| --- | --- |
| Primary actor | Patient |
| Level | User goal |
| Precondition | The patient is signed in. |
| Success guarantee | The system stores a Booked appointment for the patient and the selected slot. That slot is unavailable for another booking. The system stores an SMS confirmation request for the appointment. |

### Main success scenario

1. The patient selects a doctor and an appointment date.
2. The system lists the available slots for that doctor on the selected date.
3. The patient selects a slot, provides a phone number for confirmation, and requests the appointment.
4. The system checks that the phone number starts with `+380` followed by exactly nine digits.
5. The system checks that the slot is still available and saves the Booked appointment and its pending confirmation request together. The reservation prevents another booking from claiming the same slot.
6. The system submits the confirmation request to the SMS Service with a unique request ID. The SMS Service accepts it, and the system records that acceptance.
7. The system shows the patient the doctor, date, time, and Booked status.

### Extensions

| Step | Condition | System response | Continuation |
| --- | --- | --- | --- |
| 2a | No slots are available for the selected doctor and date. | The system reports that no slots are available and lets the patient choose another date or doctor. | Resume at step 1. |
| 4a | The phone number is missing or has the wrong format. | The system shows the expected format and asks the patient to correct the number. | Resume at step 3. |
| 5a | Another patient booked the selected slot, or the doctor closed it before the reservation completed. | The system reports that the slot is no longer available. It creates neither an appointment nor a confirmation request. | Resume at step 2. |
| 6a | The SMS Service is temporarily unavailable or does not respond. | The system keeps the appointment Booked and schedules another attempt using the same request ID. The SMS Service treats repeated requests with the same ID as one request. | Continue at step 7. |

### Terms

| Term | Definition |
| --- | --- |
| Appointment slot | A specific time interval in a doctor's schedule. |
| Available slot | A future slot that the doctor has opened for booking and that has no Booked appointment. |
