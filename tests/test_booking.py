from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

from fastapi.testclient import TestClient

from src import db
from src.api import DemoSmsService, create_app
from src.states import Status, TransitionRefused, transition


NOW = datetime(2030, 1, 1, 9, tzinfo=UTC)
START = NOW + timedelta(hours=1)
END = START + timedelta(minutes=30)
PHONE = "+380501234567"


class StateMachineTests(unittest.TestCase):
    def test_owner_can_cancel_before_start(self):
        self.assertEqual(
            transition(Status.BOOKED, "cancel", now=NOW, starts_at=START, ends_at=END, is_owner=True),
            Status.CANCELLED,
        )

    def test_cancellation_at_start_is_refused(self):
        with self.assertRaises(TransitionRefused):
            transition(Status.BOOKED, "cancel", now=START, starts_at=START, ends_at=END, is_owner=True)

    def test_cancelled_appointment_cannot_be_marked_completed(self):
        with self.assertRaises(TransitionRefused):
            transition(Status.CANCELLED, "recordAttended", now=END, starts_at=START, ends_at=END,
                       is_assigned_doctor=True)

    def test_doctor_can_record_a_no_show_at_end(self):
        self.assertEqual(
            transition(Status.BOOKED, "recordNoShow", now=END, starts_at=START, ends_at=END,
                       is_assigned_doctor=True),
            Status.NO_SHOW,
        )


class BookingTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.sqlite3"

    def client(self, sms=None):
        return TestClient(create_app(self.path, sms=sms, clock=lambda: NOW, retry_seconds=0.05))

    def slot_query(self, client):
        profile = client.post("/demo/session").json()
        return {"doctor_id": profile["doctor_id"], "date": profile["date"]}

    def test_booking_success_persists_and_conflict_stores_nothing(self):
        with self.client() as client:
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/booking.js").status_code, 200)
            query = self.slot_query(client)
            slot_id = client.get("/slots", params=query).json()["slots"][0]["id"]
            payload = {"slot_id": slot_id, "phone": PHONE}
            created = client.post("/appointments", json=payload)
            self.assertEqual(created.status_code, 201)
            self.assertEqual(created.json()["status"], "Booked")

        with self.client() as restarted:
            self.slot_query(restarted)
            remaining = restarted.get("/slots", params=query).json()["slots"]
            self.assertNotIn(slot_id, [slot["id"] for slot in remaining])
            self.assertEqual(restarted.post("/appointments", json=payload).status_code, 409)
        with db.connect(self.path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0], 1)
            sms = conn.execute("SELECT * FROM sms_confirmation_requests").fetchone()
            self.assertEqual(sms["appointment_id"], created.json()["id"])
            self.assertIsNotNone(sms["accepted_at"])

    def test_invalid_phone_and_missing_session_store_nothing(self):
        with self.client() as client:
            self.assertEqual(client.post("/appointments", json={"slot_id": 1, "phone": PHONE}).status_code, 401)
            self.slot_query(client)
            for payload in ({"slot_id": 1, "phone": "123"}, {"slot_id": 1}):
                with self.subTest(payload=payload):
                    self.assertEqual(client.post("/appointments", json=payload).status_code, 400)
        with db.connect(self.path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0], 0)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM sms_confirmation_requests").fetchone()[0], 0)

    def test_sms_retry_after_restart_reuses_pending_id(self):
        offline = DemoSmsService(unavailable=True)
        with self.client(offline) as client:
            query = self.slot_query(client)
            slot_id = client.get("/slots", params=query).json()["slots"][0]["id"]
            created = client.post("/appointments", json={"slot_id": slot_id, "phone": PHONE})
            self.assertEqual(created.status_code, 201)
            pending = db.pending_requests(self.path)
            self.assertEqual(len(pending), 1)
            request_id = pending[0]["id"]

        online = DemoSmsService()
        with self.client(online):
            deadline = time.monotonic() + 3
            while db.pending_requests(self.path) and time.monotonic() < deadline:
                time.sleep(0.02)
            self.assertEqual(db.pending_requests(self.path), [])
            self.assertEqual(online.accepted_ids, {request_id})

    def test_two_concurrent_books_create_one_appointment(self):
        db.initialize(self.path, NOW.date())

        def attempt():
            try:
                db.book(self.path, 1, 1, PHONE, lambda: NOW)
            except db.SlotUnavailable:
                return False
            return True

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda _: attempt(), range(2)))
        self.assertEqual(sorted(results), [False, True])
        with db.connect(self.path) as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0], 1)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM sms_confirmation_requests").fetchone()[0], 1)
