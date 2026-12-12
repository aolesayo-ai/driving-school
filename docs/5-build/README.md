# Lab 5 — Build and check

## What was built

UC2 Book Lesson as one vertical slice: from the API operation `POST /lessons` through the business rules and the
Lesson state machine down to a SQLite database. The other events of a lesson (confirm, cancel, complete, markNoShow)
and the list of free slots are built too, because they take a few lines once the transition table exists.

| File | What it is | Model it follows |
|---|---|---|
| `src/db.py` | the `CREATE TABLE` statements, the index of BR-1, demo data | the ERD and the rules under the mapping table (Lab 2) |
| `src/lessons.py` | the business rules: `book()` (UC2), `change()`, `apply_time_events()`, the table `TRANSITIONS` | the use case specification (Lab 1), the state machine and state-event table (Lab 3), ADR-001 (Lab 4) |
| `src/api.py` | the HTTP API: turns requests into calls of `lessons.py` and results into JSON | the sequence diagram (Lab 3) and the container API (Lab 4) |
| `tests/test_state_machine.py` | the state machine, cell by cell, without a database | the state machine and state-event table (Lab 3), TC5 |
| `tests/test_book_lesson.py` | UC2 with its extensions, and TC1–TC4, against a real SQLite database | the use case (Lab 1), the tests of Lab 3 |

## How to run it

Needed: **Python 3.10 or newer** (tested with 3.14). Nothing else — `sqlite3`, `http.server` and `unittest` are part
of Python. The commands below are written for **Git Bash on Windows**, run from the root of the repository; on macOS
and Linux write `python3` instead of `py`.

Start the API (it creates `driveslot.db` in the root of the repository on the first start, with demo slots for the
next two days):

```bash
py src/api.py
```

Run the tests:

```bash
py -m unittest discover -s tests -v
```

In a second terminal, look at the free slots, then learner 1 (Oksana, category B) books slot 1 — the main success
scenario:

```bash
curl http://localhost:8000/slots
```

```bash
curl -X POST http://localhost:8000/lessons -H "Content-Type: application/json" -d '{"learnerId": 1, "slotId": 1, "pickupPoint": "Main gate of the dormitory"}'
```

```json
{
  "id": 1,
  "learnerId": 1,
  "slotId": 1,
  "startsAt": "2026-12-13T09:00:00+00:00",
  "endsAt": "2026-12-13T10:00:00+00:00",
  "instructorId": 1,
  "instructor": "Viktor Shliakh",
  "car": "Skoda Fabia AA0001XX",
  "pickupPoint": "Main gate of the dormitory",
  "bookedAt": "2026-12-12T19:12:08+00:00",
  "confirmUntil": "2026-12-13T07:12:08+00:00",
  "status": "Booked"
}
```

Learner 3 (Dana, category C) tries to book slot 2 of an instructor who teaches only B — extension 4c, answered with
`409 Conflict`:

```bash
curl -X POST http://localhost:8000/lessons -H "Content-Type: application/json" -d '{"learnerId": 3, "slotId": 2, "pickupPoint": "Library"}'
```

```json
{
  "error": "the instructor teaches category B, not C",
  "details": [
    "B"
  ]
}
```

Stop the API (Ctrl+C), start it again, and the lesson is still there: `curl http://localhost:8000/lessons/1`.

The other addresses: `POST /lessons/1/confirm`, `/cancel`, `/complete`, `/no-show`. Before a confirmation,
`complete` is refused with `"the lesson was never confirmed: confirm it first"` (finding F4).

In the Windows Command Prompt (`cmd`) the JSON is written with double quotes:
`-d "{\"learnerId\": 1, \"slotId\": 1, \"pickupPoint\": \"Main gate\"}"`. Windows PowerShell 5 removes the inner
quotes — use Git Bash or `cmd`.

## The state machine in the code

`src/lessons.py`, the table `TRANSITIONS` and the function `next_state()` — the only place that decides whether an
event is allowed in a state. Six lines for the six arrows of the diagram, two for the "ignore" cells; every other pair
of the state-event table is refused. The guards are checked in `change()`, right after `next_state()`.

```python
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

def next_state(state, event):
    """The only place that decides whether an event is allowed in a state."""
    if (state, event) not in TRANSITIONS:
        raise NotAllowed(REASONS.get((state, event), f"'{event}' is not allowed when the lesson is {state}"))
    return TRANSITIONS[(state, event)]
```

## Code against the models

Each row compares one thing in the models with the code. **Convergence** — the code is as designed.
**Divergence** — the code has something the models do not. **Absence** — the models have something the code does not.
Every difference has a decision: fix the code, fix the model, or accept it with a reason.

| # | In the models | In the code | Verdict | Decision |
|---|---|---|---|---|
| 1 | Lab 2: class `Lesson`, table `lessons`, enumeration `LessonStatus` with six values; attributes `confirmUntil`, `pickupPoint` … | table `lessons`; the same six names in the `CHECK` of `db.py` and in `STATES` of `lessons.py`; the JSON answer uses the attribute names of the class diagram (`confirmUntil`, `pickupPoint`, `startsAt`) | convergence | — |
| 2 | Lab 2: ERD — `lessons.learner_id`, `lessons.slot_id`, `slots.instructor_id`, `slots.car_id` exactly one; join table `instructor_categories`; BR-1 as a partial unique index | `NOT NULL REFERENCES` on every one of these columns, `PRAGMA foreign_keys = ON`, the join table with a two-column key, the index `one_active_lesson_per_slot`. `test_the_index_guards_br1` shows that the database itself refuses a second active lesson | convergence | — |
| 3 | Lab 1: UC2 step 4 and extensions 4a, 4b, 4c — each refuses with its own reason; 4a shows the active lessons, 4c the instructor's categories | `book()` makes the four checks in the order of step 4; each raises `NotAllowed` with its own message; the 409 answer carries `details` (the active lessons for 4a, the categories for 4c). One test per extension | convergence | — |
| 4 | Lab 1: step 3 — "Learner enters a pickup point"; no extension says what happens without one | the first version stored an empty pickup point, and the instructor would get an SMS "pickup at  " | absence | fixed the code: `book()` refuses an empty pickup point (400 Bad Request). Not added as an extension: the Web App will not send an empty form, so it is an input check, not a situation of the use case |
| 5 | Lab 1: step 6 and extension 6a — notify the instructor by SMS, send later if the SMS Service does not answer | `book()` writes the SMS into `outbox`, in the same transaction as the lesson; nothing ever sends it | absence | accept: Lab 5 allows simulating the external system. Before real use, a small sender has to read `outbox` and set `sent_at` |
| 6 | Lab 3: state machine — 6 arrows, 3 guards, 2 "ignore" cells (F5), the effects `notify instructor` / `notify learner` | `TRANSITIONS` has exactly 8 lines; the guards are in `change()`; the effects are in `book()`, `change()` and `apply_time_events()`. `test_every_other_pair_is_rejected` walks all 30 cells | convergence | — |
| 7 | Lab 4: ADR-001 — the time event is applied before **every** check | the first version applied it inside the transaction of the request, and a refused request rolled the transaction back — the time event with it. A late confirmation was refused, but the lesson stayed Booked and kept its slot. Found by the test TC4 | divergence | fixed the code: `write()` commits on a refusal (`NotAllowed`, `NotFound`), because a refusal is raised before the operation writes anything |
| 8 | Lab 3: the sequence diagram has one operation, `POST /lessons`, with the answers 201 and 409 | the API also has `GET /slots`, `GET /lessons/{id}`, `POST /lessons/{id}/confirm`, `/cancel`, `/complete`, `/no-show`, and answers 404 (no such learner, slot or lesson) and 400 (bad JSON, empty pickup point) | divergence | accept: these belong to UC1, UC3, UC5 and UC6, which have no sequence diagram; 404 cannot happen in UC2 when the slot is chosen from the list (step 1) |
| 9 | Lab 2: `startsAt`, `confirmUntil` … are times — the models did not say in which time zone | the code stores and compares every time in UTC; the demo slot "09:00" is 11:00 in Kyiv | divergence | fixed the model: a sentence under the ERD now says that all timestamps are UTC and the Web App shows local time. The code was right — comparing local times would break the 2-hour and 24-hour rules on the night the clock changes |
| 10 | Lab 4: container Web App (HTML, JavaScript) | not built: the slice is driven by `curl` and by the tests | absence | accept for the MVP: one use case through the API first; the pages come next |
| 11 | Lab 4: containers API (Python) and Database (SQLite); relationships "Calls — JSON/HTTP", "Reads and writes … — SQL" | `src/api.py` on `http.server`, one SQLite file, JSON over HTTP | convergence | — |
| 12 | Lab 1: precondition "the learner is signed in"; UC5 and UC6 are done by the instructor of the lesson | no sign-in; `learnerId` comes in the request body, and anybody can confirm or complete any lesson | absence | accept for the MVP only. Before real use this must be built: today anybody can book in anybody's name and confirm a lesson for an instructor |

**What the comparison showed.** The parts that were modelled most carefully — the ERD and the state machine — are
in the code line for line, and the test of the transition table checks every cell of Lab 3. The real differences were
where a model was silent: the decision record did not say what happens to the time event when a request is refused
(row 7 — found only when a test ran the rules against a real database), and no model said in which time zone the
times live (row 9). The gaps that remain — the Web App, the SMS sender and sign-in — are known and chosen; the most
dangerous of them before real use is the missing sign-in.
