from contextlib import contextmanager
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
import sqlite3
from uuid import uuid4

from .states import TransitionRefused, transition


class SlotUnavailable(ValueError):
    pass


def timestamp(value):
    return value.astimezone(UTC).isoformat(timespec="microseconds")


@contextmanager
def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    try:
        with db:
            yield db
    finally:
        db.close()


def initialize(path, today):
    with connect(path) as db:
        db.executescript(Path(__file__).with_name("schema.sql").read_text(encoding="utf-8"))
        db.execute("BEGIN IMMEDIATE")
        db.execute("INSERT OR IGNORE INTO patients VALUES (1, 'Demo Patient', 'patient@example.invalid')")
        db.execute("INSERT OR IGNORE INTO doctors VALUES (1, 'Dr. Morgan', 'Family Medicine')")
        for hour in (10, 11, 12):
            start = datetime.combine(today + timedelta(days=1), time(hour), tzinfo=UTC)
            db.execute(
                """INSERT INTO appointment_slots (doctor_id, starts_at, ends_at, open_for_booking)
                   SELECT 1, ?, ?, 1 WHERE NOT EXISTS (
                       SELECT 1 FROM appointment_slots WHERE doctor_id = 1 AND starts_at = ?
                   )""",
                (timestamp(start), timestamp(start + timedelta(minutes=30)), timestamp(start)),
            )


def available_slots(path, doctor_id, date, now):
    start = datetime.combine(date, time.min, tzinfo=UTC)
    with connect(path) as db:
        rows = db.execute(
            """SELECT s.id, s.starts_at, s.ends_at FROM appointment_slots s
               WHERE s.doctor_id = ? AND s.starts_at >= ? AND s.starts_at < ?
                 AND s.starts_at > ? AND s.open_for_booking = 1
                 AND NOT EXISTS (
                     SELECT 1 FROM appointments a WHERE a.slot_id = s.id AND a.status = 'Booked'
                 )
               ORDER BY s.starts_at""",
            (doctor_id, timestamp(start), timestamp(start + timedelta(days=1)), timestamp(now)),
        ).fetchall()
        return [dict(row) for row in rows]


def book(path, patient_id, slot_id, phone, clock):
    with connect(path) as db:
        db.execute("BEGIN IMMEDIATE")
        now = clock()
        slot = db.execute(
            """SELECT s.*, d.full_name AS doctor_name,
                      (s.open_for_booking = 1 AND NOT EXISTS (
                          SELECT 1 FROM appointments a WHERE a.slot_id = s.id AND a.status = 'Booked'
                      )) AS available
               FROM appointment_slots s JOIN doctors d ON d.id = s.doctor_id WHERE s.id = ?""",
            (slot_id,),
        ).fetchone()
        if slot is None:
            raise SlotUnavailable("The selected slot is no longer available.")
        try:
            status = transition(
                None, "book", now=now,
                starts_at=datetime.fromisoformat(slot["starts_at"]),
                ends_at=datetime.fromisoformat(slot["ends_at"]),
                slot_available=bool(slot["available"]),
            )
        except TransitionRefused as error:
            raise SlotUnavailable("The selected slot is no longer available.") from error

        appointment_id = db.execute(
            "INSERT INTO appointments (patient_id, slot_id, booked_at, status) VALUES (?, ?, ?, ?)",
            (patient_id, slot_id, timestamp(now), status),
        ).lastrowid
        request_id = uuid4().hex
        db.execute(
            """INSERT INTO sms_confirmation_requests (id, appointment_id, recipient_phone, requested_at)
               VALUES (?, ?, ?, ?)""",
            (request_id, appointment_id, phone, timestamp(now)),
        )
        return {
            "id": appointment_id,
            "slot_id": slot_id,
            "doctor": slot["doctor_name"],
            "starts_at": slot["starts_at"],
            "status": status,
        }, request_id


def pending_requests(path):
    with connect(path) as db:
        return db.execute(
            """SELECT id, recipient_phone FROM sms_confirmation_requests
               WHERE accepted_at IS NULL ORDER BY requested_at, id"""
        ).fetchall()


def record_sms_acceptance(path, request_id, now):
    with connect(path) as db:
        db.execute(
            "UPDATE sms_confirmation_requests SET accepted_at = ? WHERE id = ? AND accepted_at IS NULL",
            (timestamp(now), request_id),
        )
