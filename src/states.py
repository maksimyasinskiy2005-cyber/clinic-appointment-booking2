from datetime import datetime
from enum import StrEnum


class Status(StrEnum):
    BOOKED = "Booked"
    CANCELLED = "Cancelled"
    COMPLETED = "Completed"
    NO_SHOW = "No-show"


class TransitionRefused(ValueError):
    pass


def transition(
    current: Status | None,
    event: str,
    *,
    now: datetime,
    starts_at: datetime,
    ends_at: datetime,
    slot_available: bool = False,
    is_owner: bool = False,
    is_assigned_doctor: bool = False,
) -> Status:
    """Evaluate a transition against the current stored state and time."""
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
