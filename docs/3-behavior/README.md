# Lab 3 — Behavior

## Sequence diagram

The diagram follows [UC2 — Book an Appointment](../1-requirements/). The signed-in patient uses the Web App. The Booking API manages slot searches, booking, and confirmation requests. The Database stores the [entities defined in Lab 2](../2-structure/).

```mermaid
sequenceDiagram
    actor Patient
    participant App as Web App
    participant API as Booking API
    participant DB as Database
    participant SMS as SMS Service

    Patient->>App: Select doctor and date
    App->>API: GET /slots with doctor and date
    API->>DB: Find future open slots without a Booked appointment
    DB-->>API: Available slots or empty list
    API-->>App: 200 OK with available slots
    alt No available slots (2a)
        App-->>Patient: Show no available slots and invite a new selection
    else Slots are available
        App-->>Patient: Show available slots
        Patient->>App: Select slot and submit phone number
        App->>API: POST /appointments with slot and phone number
        Note over API: Check +380 followed by exactly nine digits
        alt Phone number is missing or invalid (4a)
            API-->>App: 400 Bad Request with expected phone format
            App-->>Patient: Ask for corrected phone number
        else Phone number is valid
            API->>DB: Recheck slot and save Booked appointment and pending SMS request in one transaction
            DB-->>API: Commit with appointment and request ID, or roll back
            alt Slot is no longer available (5a)
                API-->>App: 409 Conflict with slot unavailable
                App->>API: GET /slots with the same doctor and date
                API->>DB: Refresh available slots
                DB-->>API: Updated slots or empty list
                API-->>App: 200 OK with updated slots
                App-->>Patient: Explain conflict and show current availability
            else Appointment committed
                API->>SMS: Submit confirmation with stable request ID
                alt SMS Service accepts the request
                    SMS-->>API: Request accepted
                    API->>DB: Record request acceptance timestamp
                    DB-->>API: Acceptance recorded
                else SMS Service fails or times out (6a)
                    opt SMS Service returns a temporary error
                        SMS-->>API: Temporary failure
                    end
                    Note over API: If no reply arrives, the Booking API reaches its timeout
                    Note over API,DB: The persisted request remains pending for retry with the same ID
                end
                API-->>App: 201 Created with Booked appointment
                App-->>Patient: Show doctor, date, time, and Booked status
            end
        end
    end
```

When no slots remain, the patient can change the doctor or date. After a phone validation error, the patient can submit a corrected phone number. After a booking conflict, the same availability search is repeated before the patient selects another slot.

| Lab 1 step or extension | Messages or branch |
| --- | --- |
| 1–2. Select a doctor and date, then show available slots. | `Select doctor and date`, `GET /slots`, the Database query, and `Show available slots`. |
| 2a. No slots are available. | The first `alt` branch shows the empty result and prompts the patient to choose again. |
| 3–4. Submit the selected slot and verify the phone number. | `POST /appointments` carries the selected slot and phone number. The Booking API checks the phone format. |
| 4a. The phone number is missing or invalid. | The Booking API responds with `400 Bad Request`. The Web App asks for a corrected number. |
| 5. Recheck the slot and save the appointment and SMS request. | The Database transaction checks the slot and commits both records together. |
| 5a. The slot is no longer available. | The transaction rolls back. The Booking API responds with `409 Conflict`, and the Web App refreshes availability. |
| 6. Submit the confirmation request. | The Booking API sends the stable request ID to the SMS Service and records acceptance if it receives it. |
| 6a. SMS failure or timeout. | The committed appointment stays Booked and the request stays pending for retry with the same ID. |
| 7. Show the booking result. | `201 Created` returns the appointment. The Web App displays its doctor, date, time, and Booked status. |

## Appointment state machine

```mermaid
stateDiagram-v2
    state "No-show" as NoShow

    [*] --> Booked: book [slot available] / save appointment and pending SMS request
    Booked --> Cancelled: cancel [owner and before start] / release slot
    Booked --> Completed: recordAttended [assigned doctor and appointment ended]
    Booked --> NoShow: recordNoShow [assigned doctor and appointment ended]
    Cancelled --> [*]
    Completed --> [*]
    NoShow --> [*]

    note right of Cancelled
        Reject outcome requests for this appointment ID,
        even if the same slot has since been rebooked.
    end note
```

The three terminal states remain stored in booking history. SMS acceptance and retry update the confirmation request only. The appointment state changes through the events below.

## State-event table

The `book` event creates the appointment and therefore has no column. A rejected event leaves the appointment state and slot unchanged.

| Current state | `cancel` | `recordAttended` | `recordNoShow` |
| --- | --- | --- | --- |
| Booked | **Cancelled** if requested by the patient who owns the appointment before its scheduled start. Release the slot. Otherwise reject. | **Completed** if requested by the assigned doctor at or after the scheduled end. Otherwise reject. | **No-show** if requested by the assigned doctor at or after the scheduled end. Otherwise reject. |
| Cancelled | Reject. The slot was already released. | Reject. The old appointment cannot be marked Completed. | Reject. The old appointment cannot be marked No-show. |
| Completed | Reject. | Reject. | Reject. |
| No-show | Reject. | Reject. | Reject. |

## Findings

| ID | Cell | Finding | Decision |
| --- | --- | --- | --- |
| F1 | Cancelled × `recordAttended` | A doctor can leave an appointment open in the browser while the patient cancels it and another patient rebooks the slot. A request based on the old view may arrive after rebooking. | Address outcome requests by appointment ID and check the current stored state within the same write operation. Reject the cancelled appointment and leave the replacement appointment untouched. The state machine records the rejection at Cancelled. |
| F2 | Booked × `cancel` | A patient can open the cancellation form before the start and submit it at or after the start. Checking only the time when the form opened would allow a late cancellation. | Check the time when applying the transition. The guard is strictly before the slot start. At the start or later, reject and keep the appointment Booked. |

## Suggested test cases

| ID | Given | Event | Expected result |
| --- | --- | --- | --- |
| TC1 | A Booked appointment owned by the signed-in patient, before the slot starts. | The patient cancels it. | The appointment becomes Cancelled and the slot can be booked again. |
| TC2 | A Booked appointment and the current time equals the slot start. | The owner cancels it. | The request is rejected and the appointment stays Booked. |
| TC3 | A Cancelled appointment whose slot was rebooked under a new appointment ID. | The assigned doctor sends `recordAttended` for the old ID after the slot ends. | The request is rejected. The old record stays Cancelled and the replacement stays Booked. |
| TC4 | A Booked appointment whose time interval has ended. | The assigned doctor records non-attendance. | The appointment becomes No-show. |
| TC5 | A future slot is open and no appointment is Booked for it. | A signed-in patient books the slot, then the SMS request times out. | The booking succeeds. One Booked appointment and one pending confirmation request are stored. A retry reuses the same request ID. |
