"""The database of DriveSlot: the tables of the ERD (Lab 2) and a little demo data."""

import sqlite3
from datetime import datetime, time, timedelta, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS licence_categories (
    id   INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS learners (
    id                  INTEGER PRIMARY KEY,
    licence_category_id INTEGER NOT NULL REFERENCES licence_categories (id),  -- studies for exactly 1 category
    name                TEXT NOT NULL,
    phone               TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS instructors (
    id    INTEGER PRIMARY KEY,
    name  TEXT NOT NULL,
    phone TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS instructor_categories (                  -- many-to-many: Instructor teaches Category
    instructor_id       INTEGER NOT NULL REFERENCES instructors (id),
    licence_category_id INTEGER NOT NULL REFERENCES licence_categories (id),
    PRIMARY KEY (instructor_id, licence_category_id)
);

CREATE TABLE IF NOT EXISTS cars (
    id           INTEGER PRIMARY KEY,
    plate_number TEXT NOT NULL UNIQUE,
    model        TEXT NOT NULL,
    transmission TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS slots (
    id            INTEGER PRIMARY KEY,
    instructor_id INTEGER NOT NULL REFERENCES instructors (id),       -- offered by exactly 1 instructor
    car_id        INTEGER NOT NULL REFERENCES cars (id),              -- uses exactly 1 car
    starts_at     TEXT NOT NULL,
    ends_at       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS lessons (
    id            INTEGER PRIMARY KEY,
    learner_id    INTEGER NOT NULL REFERENCES learners (id),          -- booked by exactly 1 learner
    slot_id       INTEGER NOT NULL REFERENCES slots (id),             -- takes exactly 1 slot
    booked_at     TEXT NOT NULL,
    confirm_until TEXT NOT NULL,
    pickup_point  TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN
                  ('Booked', 'Confirmed', 'Completed', 'NoShow', 'Cancelled', 'Expired'))
);

-- BR-1: a slot has at most one active lesson (Booked or Confirmed)
CREATE UNIQUE INDEX IF NOT EXISTS one_active_lesson_per_slot
    ON lessons (slot_id) WHERE status IN ('Booked', 'Confirmed');

-- the SMS that wait to be sent (UC2 extension 6a)
CREATE TABLE IF NOT EXISTS outbox (
    id         INTEGER PRIMARY KEY,
    phone      TEXT NOT NULL,
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL,
    sent_at    TEXT
);
"""

DEMO = """
INSERT INTO licence_categories (id, code) VALUES (1, 'B'), (2, 'C');
INSERT INTO learners (id, licence_category_id, name, phone) VALUES
    (1, 1, 'Oksana Lis', '+380000000001'),
    (2, 1, 'Marko Hai', '+380000000002'),
    (3, 2, 'Dana Ros', '+380000000003');
INSERT INTO instructors (id, name, phone) VALUES
    (1, 'Viktor Shliakh', '+380000000101'),
    (2, 'Halyna Kermo', '+380000000102');
INSERT INTO instructor_categories (instructor_id, licence_category_id) VALUES (1, 1), (2, 1), (2, 2);
INSERT INTO cars (id, plate_number, model, transmission) VALUES
    (1, 'AA0001XX', 'Skoda Fabia', 'manual'),
    (2, 'AA0002XX', 'Renault Logan', 'automatic'),
    (3, 'AA0003XX', 'MAN TGL truck', 'manual');
"""

# the demo slots: (instructor, car, days after the day of creation, hour in UTC)
DEMO_SLOTS = [(1, 1, 1, 9), (1, 1, 1, 11), (1, 1, 2, 9), (2, 2, 1, 14), (2, 3, 2, 15)]


def connect(path="driveslot.db", today=None):
    """Open the database, create the tables if needed and add the demo data once.
    The demo slots lie in the next two days after `today`, so that they can be booked."""
    db = sqlite3.connect(path, isolation_level=None, check_same_thread=False)  # transactions are explicit
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")  # SQLite checks foreign keys only when asked to
    db.executescript(SCHEMA)
    if db.execute("SELECT COUNT(*) FROM learners").fetchone()[0] == 0:
        today = today or datetime.now(timezone.utc).date()
        db.executescript("BEGIN;" + DEMO + "COMMIT;")
        db.execute("BEGIN")
        for slot_id, (instructor, car, days, hour) in enumerate(DEMO_SLOTS, start=1):
            start = datetime.combine(today + timedelta(days=days), time(hour), tzinfo=timezone.utc)
            db.execute("INSERT INTO slots (id, instructor_id, car_id, starts_at, ends_at) VALUES (?, ?, ?, ?, ?)",
                       (slot_id, instructor, car, start.isoformat(timespec="seconds"),
                        (start + timedelta(hours=1)).isoformat(timespec="seconds")))
        db.execute("COMMIT")
    return db
