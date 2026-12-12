# Lab 4 — Architecture

The model is one text file: [workspace.dsl](workspace.dsl) (Structurizr DSL). Both pictures below are **views of that
one model**, exported from it.

## System context view

![System context view](context.svg)

## Container view

![Container view](containers.svg)

| Container | Technology | What it is responsible for |
|---|---|---|
| **Web App** | HTML, JavaScript | the pages that learners and instructors see: the free slots, the booking, the lessons of the day; no business rules |
| **API** | Python | every business rule: who may book which slot (BR-1 … BR-4), the life cycle of a lesson and its time event (BR-5), the guards of cancel, complete and markNoShow (BR-6, BR-7) |
| **Database** | SQLite | everything the system must remember: learners, instructors, categories, cars, slots, lessons, and the SMS that wait to be sent |

The persons are the actors of Lab 1 (Learner, Instructor), the external system is the supporting actor SMS Service,
and the three containers are the participants Web App, API and Database of the sequence diagram in Lab 3.

## ADR-001 — The API applies the time event of a lesson itself, before every check

**Status:** accepted

**Context.** One transition of the Lesson state machine (Lab 3) is a time event: `at(confirmUntil)` moves a Booked
lesson to Expired when the instructor has not confirmed it in time (BR-5). Step 4 of UC2 Book Lesson depends on it: a
slot whose lesson has expired must count as free, and an expired lesson must not count among the learner's 2 active
lessons (BR-2). Finding F2 showed the danger: if the status in the database is even a few minutes old, an instructor
can confirm a lesson after its deadline while the same slot has been given to another learner. The guards of `cancel`,
`complete` and `markNoShow` depend on time as well. DriveSlot is one small API with one SQLite file on a cheap server
of the school; nobody watches extra processes there.

**Decision.** The API does not wait for a timer. At the start of every write transaction — before the checks of UC2
and before every event on a lesson — it runs `apply_time_events(now)`: Booked lessons whose `confirm_until` has passed
become Expired, and an SMS for the learner is written to `outbox`. The transition goes through the same transition
table as every other event. The time guards (`[more than 24 h before the start]`, `[the slot has started]`) are
checked against the same `now`.

**Consequences.**

- ✓ Every check sees the status as it is at this moment: there is no window between the deadline and a timer run (F2).
- ✓ No scheduler process: nothing extra to start, configure or monitor.
- ✗ Between two requests the `status` column can be stale: someone who reads the database directly (a report, a
  backup) sees Booked lessons that are in fact Expired.
- ✗ The "your lesson was not confirmed" SMS is written only when someone next uses the system — at night it can be
  hours late.
- ✗ Every write request does one extra UPDATE; fine for one driving school, not for a national booking service.

**Alternatives that were rejected.** A cron job every minute: one more process to run, and still up to a minute of
stale status — exactly the race of F2. Not storing the status at all and computing it from the timestamps on every
read: then `status` would be a derived attribute, and the partial unique index of BR-1 ("one active lesson per slot")
could not be built on it.
