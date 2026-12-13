CREATE TABLE IF NOT EXISTS patients (
    id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS doctors (
    id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    specialty TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS appointment_slots (
    id INTEGER PRIMARY KEY,
    doctor_id INTEGER NOT NULL REFERENCES doctors(id),
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL CHECK (ends_at > starts_at),
    open_for_booking BOOLEAN NOT NULL CHECK (open_for_booking IN (0, 1))
);

CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES patients(id),
    slot_id INTEGER NOT NULL REFERENCES appointment_slots(id),
    booked_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('Booked', 'Cancelled', 'Completed', 'No-show'))
);

CREATE UNIQUE INDEX IF NOT EXISTS one_booked_appointment_per_slot
ON appointments(slot_id) WHERE status = 'Booked';

CREATE TABLE IF NOT EXISTS sms_confirmation_requests (
    id TEXT PRIMARY KEY NOT NULL,
    appointment_id INTEGER NOT NULL UNIQUE REFERENCES appointments(id),
    recipient_phone TEXT NOT NULL,
    requested_at TEXT NOT NULL,
    accepted_at TEXT
);
