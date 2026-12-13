import asyncio
from contextlib import asynccontextmanager, suppress
from datetime import UTC, date, datetime, timedelta
import logging
import os
from pathlib import Path
import re
import sqlite3
from threading import Lock
from uuid import uuid4

from fastapi import Cookie, FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import db


class BookingRequest(BaseModel):
    slot_id: int
    phone: str = ""


class DemoSmsService:
    """A local provider stand-in with repeat acceptance for the same ID."""

    def __init__(self, unavailable=False):
        self.unavailable = unavailable
        self.accepted_ids = set()
        self.lock = Lock()

    def submit(self, request_id, phone):
        with self.lock:
            if request_id in self.accepted_ids:
                return
            if self.unavailable:
                raise TimeoutError("Simulated SMS Service timeout.")
            self.accepted_ids.add(request_id)


def utc_now():
    return datetime.now(UTC)


def create_app(database=None, sms=None, clock=utc_now, retry_seconds=5):
    path = Path(database or os.environ.get("CLINIC_DB", "clinic.sqlite3"))
    provider = sms if sms is not None else DemoSmsService(os.environ.get("CLINIC_SMS_OFFLINE") == "1")
    sessions = set()

    def deliver(request_id, phone):
        try:
            provider.submit(request_id, phone)
        except TimeoutError:
            return
        db.record_sms_acceptance(path, request_id, clock())

    def retry_pending():
        for row in db.pending_requests(path):
            deliver(row["id"], row["recipient_phone"])

    async def retry_loop():
        while True:
            await asyncio.sleep(retry_seconds)
            try:
                await asyncio.to_thread(retry_pending)
            except sqlite3.Error:
                logging.getLogger(__name__).exception("Could not update pending SMS requests.")

    @asynccontextmanager
    async def lifespan(app):
        db.initialize(path, clock().date())
        retry_task = asyncio.create_task(retry_loop())
        try:
            yield
        finally:
            retry_task.cancel()
            with suppress(asyncio.CancelledError):
                await retry_task

    app = FastAPI(title="Clinic Appointment Booking", lifespan=lifespan)

    def patient_id(session):
        if session not in sessions:
            raise HTTPException(401, "Start a demo patient session first.")
        return 1

    @app.post("/demo/session")
    def demo_session(response: Response, clinic_session: str | None = Cookie(default=None)):
        token = clinic_session if clinic_session in sessions else uuid4().hex
        sessions.add(token)
        response.set_cookie("clinic_session", token, httponly=True, samesite="strict")
        return {"doctor_id": 1, "date": (clock().date() + timedelta(days=1)).isoformat()}

    @app.get("/slots")
    def get_slots(doctor_id: int, date: date, clinic_session: str | None = Cookie(default=None)):
        patient_id(clinic_session)
        return {"slots": db.available_slots(path, doctor_id, date, clock())}

    @app.post("/appointments", status_code=201)
    def post_appointment(booking: BookingRequest, clinic_session: str | None = Cookie(default=None)):
        owner = patient_id(clinic_session)
        if not re.fullmatch(r"\+380[0-9]{9}", booking.phone):
            raise HTTPException(400, "Use +380 followed by exactly nine digits.")
        try:
            appointment, request_id = db.book(path, owner, booking.slot_id, booking.phone, clock)
        except db.SlotUnavailable as error:
            raise HTTPException(409, str(error)) from error
        try:
            deliver(request_id, booking.phone)
        except sqlite3.Error:
            logging.getLogger(__name__).exception("Booking committed. SMS acceptance will be retried.")
        return appointment

    app.mount("/", StaticFiles(directory=Path(__file__).with_name("static"), html=True), name="web")
    return app


app = create_app()
