# DriveSlot

DriveSlot books the practical driving lessons of a small driving school. Learners — people who study for a driving
licence — choose a free time slot of an instructor and book a lesson; instructors publish their free slots, confirm the
lessons and record how each lesson went. Today this is done by phone calls and a paper diary in the instructor's car:
two learners are given the same hour, a learner who changed their mind calls an hour before the lesson while the
instructor is already driving to the pickup point, and nobody can say how many lessons a learner has really driven.
DriveSlot keeps one schedule, so that an hour is given only once, cancellations follow one rule, and every lesson
leaves a record.

| | |
|---|---|
| **Author** | Andriienko Olesia, IPZ-31 |
| **Roles** | Learner, Instructor |
| **Main use case** | UC2 Book Lesson |
| **Entity with a life cycle** | Lesson: Booked → Confirmed → Completed or NoShow; or Booked → Expired; or Booked / Confirmed → Cancelled |
| **External system** | SMS Service — sends the notifications to learners and instructors (in the code of Lab 5 it is simulated: the messages are stored in the table `outbox`) |

## Labs

| Lab | What is in it | Page |
|---|---|---|
| 1 — Requirements | use case diagram; the specification of one use case | [docs/1-requirements](docs/1-requirements/README.md) |
| 2 — Structure and data | class diagram; ERD; how one maps to the other | [docs/2-structure](docs/2-structure/README.md) |
| 3 — Behavior | one sequence diagram; one state machine with its state-event table | [docs/3-behavior](docs/3-behavior/README.md) |
| 4 — Architecture | C4 model: system context and container views; one decision record | [docs/4-architecture](docs/4-architecture/README.md) |
| 5 — Build and check | the code of the main use case, and the code compared with the models | [docs/5-build](docs/5-build/README.md) |

How AI was used: [docs/ai-log.md](docs/ai-log.md).

## Business rules

| # | Rule |
|---|---|
| BR-1 | A slot has at most one active lesson — one that is Booked or Confirmed. |
| BR-2 | A learner has at most 2 active lessons at a time. |
| BR-3 | A learner can book only a slot of an instructor who teaches the learner's licence category (B, C …). |
| BR-4 | A lesson can be booked only for a slot that starts more than 2 hours from now. |
| BR-5 | An instructor confirms a booked lesson within 12 hours, and at the latest 1 hour before it starts; otherwise the lesson expires and the slot is free again. (Lab 3: time event `at(confirmUntil)`) |
| BR-6 | A confirmed lesson can be cancelled only more than 24 hours before it starts. (Lab 3: guard of `cancel`, finding F3) |
| BR-7 | An instructor can mark a lesson Completed or NoShow only after it has started. (Lab 3: guards of `complete` and `markNoShow`) |
