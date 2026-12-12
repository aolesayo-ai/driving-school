# Lab 2 — Structure and data

## Class diagram (domain model)

```mermaid
classDiagram
    direction LR
    class Learner {
        name
        phone
        /completedLessons
    }
    class Instructor {
        name
        phone
    }
    class LicenceCategory {
        code
    }
    class Car {
        plateNumber
        model
        transmission
    }
    class Slot {
        startsAt
        endsAt
    }
    class Lesson {
        bookedAt
        confirmUntil
        pickupPoint
        status : LessonStatus
    }
    class LessonStatus {
        <<enumeration>>
        Booked
        Confirmed
        Completed
        NoShow
        Cancelled
        Expired
    }
    Instructor "1" -- "0..*" Slot : offers
    Slot "0..*" -- "1" Car : uses
    Learner "1" -- "0..*" Lesson : books
    Lesson "0..*" -- "1" Slot : takes
    Instructor "0..*" -- "1..*" LicenceCategory : teaches
    Learner "0..*" -- "1" LicenceCategory : studies for
    Lesson ..> LessonStatus
```

How to read it:

- **offers:** An instructor offers any number of slots; a slot is offered by exactly one instructor.
- **uses:** A slot uses exactly one car; a car is used in any number of slots.
- **books:** A learner books any number of lessons; a lesson is booked by exactly one learner.
- **takes:** A lesson takes exactly one slot; a slot can be taken by any number of lessons over time — a cancelled or
  expired lesson stays in the history, and the slot can be booked again (but it has at most one active lesson, see below).
- **teaches:** An instructor teaches one or more licence categories; a category is taught by any number of instructors.
- **studies for:** A learner studies for exactly one licence category; any number of learners study for a category.

Why **Lesson** is a class of its own and not just a line between Learner and Slot: a lesson has facts of its own — when
it was booked, the pickup point, its status — and a slot can have several lessons over its life (one cancelled, then
one booked again).

No composition and no generalization, on purpose. A lesson is not deleted together with its slot or its learner: the
record of driven lessons must stay. Learner and Instructor are two separate classes, not subclasses of a `User`: the
system stores different facts about them.

`/completedLessons` is derived: the number of the learner's lessons with the status Completed. It is not stored.

A rule that the diagram cannot show: **a slot has at most one active lesson** (BR-1), **a learner has at most 2 active
lessons** (BR-2), and **the instructor of the slot teaches the learner's category** (BR-3). The diagram allows a slot
with two Booked lessons, and a C-category learner in the car of a B-only instructor.

## ERD

```mermaid
erDiagram
    instructors ||--o{ slots : offers
    slots }o--|| cars : uses
    learners ||--o{ lessons : books
    lessons }o--|| slots : takes
    instructors ||--|{ instructor_categories : teaches
    licence_categories ||--o{ instructor_categories : "is taught by"
    learners }o--|| licence_categories : "studies for"
    learners {
        integer id PK
        integer licence_category_id FK
        text name
        text phone UK
    }
    instructors {
        integer id PK
        text name
        text phone UK
    }
    licence_categories {
        integer id PK
        text code UK
    }
    instructor_categories {
        integer instructor_id PK, FK
        integer licence_category_id PK, FK
    }
    cars {
        integer id PK
        text plate_number UK
        text model
        text transmission
    }
    slots {
        integer id PK
        integer instructor_id FK
        integer car_id FK
        timestamp starts_at
        timestamp ends_at
    }
    lessons {
        integer id PK
        integer learner_id FK
        integer slot_id FK
        timestamp booked_at
        timestamp confirm_until
        text pickup_point
        text status
    }
    outbox {
        integer id PK
        text phone
        text text
        timestamp created_at
        timestamp sent_at
    }
```

All `timestamp` columns hold UTC time (ISO 8601, for example `2026-12-10T09:00:00+00:00`); the Web App shows them in
the local time of Kyiv. (Added in Lab 5: the first version of the models did not say it — see row 9 of the comparison.)

The table `outbox` has no class behind it and no line to another table. It is a technical table: it holds the SMS
that wait to be sent (extension 6a of UC2). It belongs to the database, not to the domain model.

## From the class diagram to the ERD

| In the class diagram | In the ERD | Rule used |
|---|---|---|
| classes `Learner`, `Instructor`, `LicenceCategory`, `Car`, `Slot`, `Lesson` | tables `learners`, `instructors`, `licence_categories`, `cars`, `slots`, `lessons`, each with `id PK` | a class becomes a table; its name is plural and snake_case |
| attributes `plateNumber`, `startsAt`, `confirmUntil`, `pickupPoint` … | columns `plate_number text`, `starts_at timestamp`, `confirm_until timestamp`, `pickup_point text` … | an attribute becomes a column with a type; camelCase becomes snake_case |
| `Instructor "1" -- "0..*" Slot : offers` | `slots.instructor_id` FK; `instructors \|\|--o{ slots` | one-to-many: the foreign key is on the "many" side |
| `Slot "0..*" -- "1" Car : uses` | `slots.car_id` FK; `slots }o--\|\| cars` | one-to-many: the foreign key is on the "many" side |
| `Learner "1" -- "0..*" Lesson : books` | `lessons.learner_id` FK; `learners \|\|--o{ lessons` | one-to-many: the foreign key is on the "many" side |
| `Lesson "0..*" -- "1" Slot : takes` | `lessons.slot_id` FK; `lessons }o--\|\| slots` | one-to-many: the foreign key is on the "many" side |
| `Learner "0..*" -- "1" LicenceCategory : studies for` | `learners.licence_category_id` FK; `learners }o--\|\| licence_categories` | one-to-many: the foreign key is on the "many" side |
| `Instructor "0..*" -- "1..*" LicenceCategory : teaches` | join table `instructor_categories (instructor_id, licence_category_id)` | many-to-many: a join table whose two foreign keys form its primary key |
| `status : LessonStatus` | column `lessons.status text` | an enumeration becomes a text column with a fixed list of values |
| `/completedLessons` | nothing | a derived attribute is not stored; a query computes it |

**Rules the keys cannot express — and where they will be enforced:**

- **A slot has at most one active lesson (BR-1):** a partial unique index in the database — unique `slot_id` over the
  rows whose `status` is Booked or Confirmed.
- **A learner has at most 2 active lessons (BR-2)** and **the instructor of the slot teaches the learner's category
  (BR-3):** in the code of the API, before the lesson is inserted, inside one write transaction.
- **`status` is one of the six values of LessonStatus:** a CHECK constraint on `lessons.status`.
- **An instructor teaches at least one category (`1..*`):** a foreign key cannot say "at least one"; the code that
  registers an instructor stores the instructor together with their categories.
