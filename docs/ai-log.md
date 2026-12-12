# AI log

One short entry per lab — a few honest lines are enough.
If you did not use AI in a lab, write one line instead: "Lab 2 — AI not used."
Never give an AI tool passwords, keys or other people's personal data.

## Lab 1 — 2026-12-12

| | |
|---|---|
| **Tool** | Claude (Anthropic) |
| **What I asked** | I gave it the lab description (PDF) and the starter files and asked it to draft all labs. In Lab 1: the use case diagram in PlantUML and the specification of the main use case. |
| **What I accepted** | The use case diagram (6 use cases, Learner and Instructor on the left, SMS Service on the right) and the specification of UC2 Book Lesson. I checked it against the checklist of Lab 1: no "Log in", no CRUD list, every use case is verb + noun, the main scenario has 7 steps without buttons, every extension has a step number and an ending, and the name "Book Lesson" is the same in the diagram, the specification and on the front page. |
| **What I rejected, and why** | The first draft was a different system — GameShelf, board game loans in a student club. I rejected it: the course spreadsheet already had "BoardGameClub", and the rule is one system per student. I chose Driving school lessons, which was still free, and asked for the labs to be redone for it. |

## Lab 2 — 2026-12-12

| | |
|---|---|
| **Tool** | Claude (Anthropic) |
| **What I asked** | A draft of the class diagram, the ERD and the mapping table, derived from the specification of UC2. |
| **What I accepted** | 6 classes and the enumeration LessonStatus. I read every association aloud in both directions (for example "a lesson takes exactly one slot; a slot is taken by any number of lessons over time") and checked that every "1" -- "0..*" became a foreign key on the "many" side and that "teaches" (many-to-many) became the join table instructor_categories. |
| **What I rejected, and why** | I did not add a `User` superclass for Learner and Instructor: the system stores different facts about them, and no use case needs "any user". I also kept the names in English, although the course allows Ukrainian: the same names are used in the code of Lab 5. |

## Lab 3 — 2026-12-12

| | |
|---|---|
| **Tool** | Claude (Anthropic) |
| **What I asked** | A draft of the sequence diagram of UC2, the Lesson state machine, its state-event table and the findings. |
| **What I accepted** | The six states are the same as LessonStatus in Lab 2, and the table has no empty cell (6 states × 5 events). The most useful part was the findings, especially F3 — a confirmed lesson cannot be cancelled less than 24 hours before the start, because the instructor may already be on the way. |
| **What I rejected, and why** | In the first version `cancel` had the 24-hour guard from both Booked and Confirmed. That would stop a learner from undoing a booking made a minute ago for a slot 5 hours away. Finding F1 removed the guard from Booked × cancel. |

## Lab 4 — 2026-12-12

| | |
|---|---|
| **Tool** | Claude (Anthropic) |
| **What I asked** | A draft of workspace.dsl, the two views and ADR-001. |
| **What I accepted** | Three containers (Web App, API, Database) — the same participants as in the sequence diagram of Lab 3 — and ADR-001: the API applies the time event `at(confirmUntil)` itself before every check, without a separate scheduler. |
| **What I rejected, and why** | A message queue or a separate notification service: for one driving school that is one more container to run and monitor. The SMS wait in the table `outbox` instead (see Lab 2). |

## Lab 5 — 2026-12-12

| | |
|---|---|
| **Tool** | Claude (Anthropic) |
| **What I asked** | The code of UC2 in Python (src/db.py, src/lessons.py, src/api.py) and the tests, written from the models of Labs 1–4, and the table "Code against the models". |
| **What I accepted** | The code and the 19 tests. I ran `py -m unittest discover -s tests -v` myself: all tests pass. The first run found a real bug (row 7 of the comparison): a refused request rolled back the time event, so a late confirmation was refused but the lesson stayed Booked. It was fixed in the code. |
| **What I rejected, and why** | I did not build the Web App and a real SMS sender in this lab: the lab asks for one vertical slice, and both gaps are written down in the comparison table (rows 5 and 10) with their reason. |
