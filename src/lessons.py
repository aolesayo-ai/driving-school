"""The business rules of DriveSlot: UC2 Book Lesson and the life cycle of a Lesson.

Nothing here knows about HTTP: api.py turns requests into calls, and the tests call these functions directly.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

MAX_ACTIVE_LESSONS = 2                    # BR-2
MIN_LEAD_TIME = timedelta(hours=2)        # BR-4
CONFIRM_TIME = timedelta(hours=12)        # BR-5
CONFIRM_BEFORE_START = timedelta(hours=1)  # BR-5
CANCEL_BEFORE_START = timedelta(hours=24)  # BR-6
ACTIVE = ("Booked", "Confirmed")          # "active lesson", Lab 1

STATES = ["Booked", "Confirmed", "Completed", "NoShow", "Cancelled", "Expired"]      # LessonStatus, Lab 2
EVENTS = ["confirm", "cancel", "complete", "markNoShow", "at(confirmUntil)"]         # the columns of the table, Lab 3

# The state machine of Lab 3, one line per arrow. Every pair that is not here is refused.
TRANSITIONS = {
    ("Booked", "confirm"): "Confirmed",            # effect: notify learner
    ("Booked", "cancel"): "Cancelled",             # always allowed (F1); effect: notify instructor
    ("Booked", "at(confirmUntil)"): "Expired",     # effect: notify learner
    ("Confirmed", "cancel"): "Cancelled",          # guard [more than 24 h before the start] (F3)
    ("Confirmed", "complete"): "Completed",        # guard [the slot has started]
    ("Confirmed", "markNoShow"): "NoShow",         # guard [the slot has started]
    ("Confirmed", "confirm"): "Confirmed",         # ignore (F5): pressed twice
    ("Cancelled", "cancel"): "Cancelled",          # ignore (F5): pressed twice
}

REASONS = {  # reject cells that deserve a clearer message than the default one
    ("Booked", "complete"): "the lesson was never confirmed: confirm it first",       # F4
    ("Booked", "markNoShow"): "the lesson was never confirmed: confirm it first",     # F4
    ("Expired", "confirm"): "the confirmation deadline has passed: the learner must book again",  # F2
    ("Cancelled", "confirm"): "the learner has cancelled this lesson",               # F2
}


class NotFound(Exception):
    pass


class NotAllowed(Exception):
    def __init__(self, message, details=None):
        super().__init__(message)
        self.details = details


def next_state(state, event):
    """The only place that decides whether an event is allowed in a state."""
    if (state, event) not in TRANSITIONS:
        raise NotAllowed(REASONS.get((state, event), f"'{event}' is not allowed when the lesson is {state}"))
    return TRANSITIONS[(state, event)]


@contextmanager
def write(db):
    """One write transaction. IMMEDIATE takes the write lock at once, so that the checks of BR-1 … BR-3
    and the insert cannot be interleaved with another request.

    A refusal (NotAllowed, NotFound) is raised before anything of the operation is written, so the
    transaction is still committed: the time events applied at its start must not be lost (ADR-001)."""
    db.execute("BEGIN IMMEDIATE")
    try:
        yield
    except (NotAllowed, NotFound):
        db.execute("COMMIT")
        raise
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def _iso(moment):
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds")


def _time(text):
    return datetime.fromisoformat(text)


def _notify(db, phone, text, now):
    """Simulates the SMS Service: the SMS is stored in outbox and would be sent later (UC2 extension 6a)."""
    db.execute("INSERT INTO outbox (phone, text, created_at) VALUES (?, ?, ?)", (phone, text, _iso(now)))


def apply_time_events(db, now):
    """ADR-001: the time event of the state machine, applied before every check."""
    late = db.execute(
        "SELECT l.*, le.phone FROM lessons l JOIN learners le ON le.id = l.learner_id"
        " WHERE l.status = 'Booked' AND l.confirm_until <= ?", (_iso(now),)).fetchall()
    for lesson in late:
        db.execute("UPDATE lessons SET status = ? WHERE id = ?",
                   (next_state(lesson["status"], "at(confirmUntil)"), lesson["id"]))
        _notify(db, lesson["phone"], f"Your lesson #{lesson['id']} was not confirmed in time; please book another slot", now)


def get(db, lesson_id):
    row = db.execute(
        "SELECT l.*, s.starts_at, s.ends_at, s.instructor_id, i.name AS instructor, c.plate_number, c.model"
        " FROM lessons l JOIN slots s ON s.id = l.slot_id JOIN instructors i ON i.id = s.instructor_id"
        " JOIN cars c ON c.id = s.car_id WHERE l.id = ?", (lesson_id,)).fetchone()
    if row is None:
        raise NotFound(f"no lesson {lesson_id}")
    return {
        "id": row["id"],
        "learnerId": row["learner_id"],
        "slotId": row["slot_id"],
        "startsAt": row["starts_at"],
        "endsAt": row["ends_at"],
        "instructorId": row["instructor_id"],
        "instructor": row["instructor"],
        "car": f"{row['model']} {row['plate_number']}",
        "pickupPoint": row["pickup_point"],
        "bookedAt": row["booked_at"],
        "confirmUntil": row["confirm_until"],
        "status": row["status"],
    }


def active_lessons(db, learner_id):
    rows = db.execute("SELECT id FROM lessons WHERE learner_id = ? AND status IN (?, ?) ORDER BY id",
                      (learner_id, *ACTIVE)).fetchall()
    return [get(db, row["id"]) for row in rows]


def instructor_categories(db, instructor_id):
    return [row["code"] for row in db.execute(
        "SELECT c.code FROM instructor_categories ic JOIN licence_categories c ON c.id = ic.licence_category_id"
        " WHERE ic.instructor_id = ? ORDER BY c.code", (instructor_id,)).fetchall()]


def free_slots(db, now=None):
    """UC1 Find Free Slot: the slots without an active lesson that can still be booked (BR-4)."""
    now = now or datetime.now(timezone.utc)
    rows = db.execute(
        "SELECT s.*, i.name AS instructor, c.model, c.plate_number, c.transmission FROM slots s"
        " JOIN instructors i ON i.id = s.instructor_id JOIN cars c ON c.id = s.car_id"
        " WHERE s.starts_at > ? AND NOT EXISTS (SELECT 1 FROM lessons l WHERE l.slot_id = s.id"
        " AND l.status IN (?, ?)) ORDER BY s.starts_at", (_iso(now + MIN_LEAD_TIME), *ACTIVE)).fetchall()
    return [{"id": r["id"], "startsAt": r["starts_at"], "endsAt": r["ends_at"], "instructorId": r["instructor_id"],
             "instructor": r["instructor"], "categories": instructor_categories(db, r["instructor_id"]),
             "car": f"{r['model']} {r['plate_number']} ({r['transmission']})"} for r in rows]


def book(db, learner_id, slot_id, pickup_point, now=None):
    """UC2 Book Lesson, steps 4 to 7 of the main success scenario."""
    now = now or datetime.now(timezone.utc)
    if not pickup_point or not pickup_point.strip():                        # step 3: a pickup point is required
        raise ValueError("pickupPoint must not be empty")
    with write(db):  # the lesson and the SMS for the instructor are saved together, or not at all
        apply_time_events(db, now)  # ADR-001: an expired lesson frees its slot before we look
        learner = db.execute(
            "SELECT le.*, c.code FROM learners le JOIN licence_categories c ON c.id = le.licence_category_id"
            " WHERE le.id = ?", (learner_id,)).fetchone()
        slot = db.execute(
            "SELECT s.*, i.phone AS instructor_phone FROM slots s JOIN instructors i ON i.id = s.instructor_id"
            " WHERE s.id = ?", (slot_id,)).fetchone()
        if learner is None or slot is None:
            raise NotFound("no such learner or slot")

        active = active_lessons(db, learner_id)                              # step 4
        if len(active) >= MAX_ACTIVE_LESSONS:                                # extension 4a (BR-2)
            raise NotAllowed(f"the learner already has {MAX_ACTIVE_LESSONS} active lessons", details=active)
        taken = db.execute("SELECT 1 FROM lessons WHERE slot_id = ? AND status IN (?, ?)",
                           (slot_id, *ACTIVE)).fetchone()
        if taken:                                                            # extension 4b (BR-1)
            raise NotAllowed("the slot is no longer free")
        starts_at = _time(slot["starts_at"])
        if starts_at - now <= MIN_LEAD_TIME:                                 # extension 4b (BR-4)
            raise NotAllowed("the slot starts in 2 hours or less: it can no longer be booked")
        categories = instructor_categories(db, slot["instructor_id"])
        if learner["code"] not in categories:                                # extension 4c (BR-3)
            raise NotAllowed(f"the instructor teaches category {', '.join(categories)}, not {learner['code']}",
                             details=categories)

        confirm_until = min(now + CONFIRM_TIME, starts_at - CONFIRM_BEFORE_START)  # BR-5
        try:                                                                 # step 5
            cursor = db.execute(
                "INSERT INTO lessons (learner_id, slot_id, booked_at, confirm_until, pickup_point, status)"
                " VALUES (?, ?, ?, ?, ?, 'Booked')", (learner_id, slot_id, _iso(now), _iso(confirm_until), pickup_point))
        except sqlite3.IntegrityError:  # BR-1: the unique index has the last word
            raise NotAllowed("the slot is no longer free") from None

        _notify(db, slot["instructor_phone"],                                # step 6, extension 6a
                f"New lesson booked: {learner['name']}, {slot['starts_at']}, pickup at {pickup_point};"
                f" please confirm before {_iso(confirm_until)}", now)
        return get(db, cursor.lastrowid)                                     # step 7


def change(db, lesson_id, event, now=None):
    """Every other event of the life cycle: confirm (UC5), cancel (UC3), complete and markNoShow (UC6)."""
    now = now or datetime.now(timezone.utc)
    with write(db):
        apply_time_events(db, now)
        lesson = db.execute(
            "SELECT l.*, s.starts_at, le.phone AS learner_phone, i.phone AS instructor_phone FROM lessons l"
            " JOIN slots s ON s.id = l.slot_id JOIN learners le ON le.id = l.learner_id"
            " JOIN instructors i ON i.id = s.instructor_id WHERE l.id = ?", (lesson_id,)).fetchone()
        if lesson is None:
            raise NotFound(f"no lesson {lesson_id}")
        new = next_state(lesson["status"], event)
        if new == lesson["status"]:  # an "ignore" cell: accepted, nothing changes
            return get(db, lesson_id)

        starts_at = _time(lesson["starts_at"])
        if event == "cancel" and lesson["status"] == "Confirmed" and starts_at - now <= CANCEL_BEFORE_START:
            raise NotAllowed("less than 24 hours before the lesson: call your instructor")   # guard, F3, BR-6
        if event in ("complete", "markNoShow") and now < starts_at:
            raise NotAllowed("the lesson has not started yet")                                # guard, BR-7

        db.execute("UPDATE lessons SET status = ? WHERE id = ?", (new, lesson_id))
        if event == "confirm":                                                                 # effect
            _notify(db, lesson["learner_phone"], f"Your lesson at {lesson['starts_at']} is confirmed", now)
        elif event == "cancel":                                                                # effect
            _notify(db, lesson["instructor_phone"], f"The lesson at {lesson['starts_at']} was cancelled", now)
        return get(db, lesson_id)
