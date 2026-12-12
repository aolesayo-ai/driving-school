# Lab 3 — Behavior

## Sequence diagram: UC2 Book Lesson

```mermaid
sequenceDiagram
    actor Learner
    participant Web as Web App
    participant API
    participant DB as Database
    participant SMS as SMS Service

    Note over Learner,Web: the free slots are on the screen (steps 1-2)
    Learner->>Web: book(slot, pickup point)
    Web->>API: POST /lessons
    API->>DB: expire the Booked lessons whose confirmation deadline has passed (ADR-001)
    DB-->>API: done
    API->>DB: read the learner's active lessons, the slot with its active lesson, and the instructor's categories
    DB-->>API: rows
    alt the learner has 2 active lessons (4a)
        API-->>Web: 409 Conflict, with the learner's active lessons
        Web-->>Learner: shows the active lessons
    else the slot is taken or starts too soon (4b)
        API-->>Web: 409 Conflict, with the reason
        Web-->>Learner: shows the reason and the free slots
    else the instructor does not teach the learner's category (4c)
        API-->>Web: 409 Conflict, with the instructor's categories
        Web-->>Learner: shows the reason and the free slots
    else the booking is allowed
        API->>DB: insert the lesson (Booked) and the SMS for the instructor
        DB-->>API: saved
        API-->>Web: 201 Created, with the lesson
        Web-->>Learner: shows the lesson and its status
    end
    Note over API,SMS: later, outside this request (6, 6a)
    API-)SMS: send "New lesson booked" to the instructor
```

How it follows the use case:

| Use case | In the diagram |
|---|---|
| steps 1-2: the learner chooses a slot, the system shows it | not drawn — the note at the top says so |
| step 3: the learner enters a pickup point and books | `book(slot, pickup point)`, `POST /lessons` |
| step 4: the system checks the learner, the slot and the category | "expire the Booked lessons …" (so that an expired lesson frees its slot, BR-5) and "read the learner's active lessons, the slot …" |
| extension 4a: 2 active lessons | the first branch of `alt`: 409 Conflict, with the learner's active lessons |
| extension 4b: the slot is taken or starts too soon | the second branch: 409 Conflict, with the reason; the Web App shows the free slots again (continues at step 1) |
| extension 4c: the instructor does not teach the category | the third branch: 409 Conflict, with the instructor's categories |
| step 5: store the lesson as Booked | the last branch: "insert the lesson (Booked) …" |
| step 6 and extension 6a: notify the instructor; the SMS Service does not answer | the SMS is inserted together with the lesson; `send "New lesson booked"` is asynchronous and happens later, so a silent SMS Service does not stop the use case |
| step 7: show the lesson | `201 Created, with the lesson`, "shows the lesson and its status" |

## State machine: Lesson

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Booked : book / notify instructor
    Booked --> Confirmed : confirm / notify learner
    Booked --> Cancelled : cancel / notify instructor
    Booked --> Expired : at(confirmUntil) / notify learner
    Confirmed --> Cancelled : cancel [more than 24 h before the start] / notify instructor
    Confirmed --> Completed : complete [the slot has started]
    Confirmed --> NoShow : markNoShow [the slot has started]
    Completed --> [*]
    NoShow --> [*]
    Cancelled --> [*]
    Expired --> [*]
```

The six states are the six values of the enumeration `LessonStatus` in the [class diagram](../2-structure/README.md).
In Completed, NoShow, Cancelled and Expired the lesson is no longer active; after Cancelled or Expired the slot is
free again.

## State-event table

Every state meets every event. A cell says what happens: **→ State** (a transition), **reject** (the user gets an
error, nothing changes), **ignore** (nothing changes, no error) or **n/a** (the event cannot occur in this state).
No cell stays empty. The event `book` creates the lesson and has no column.

| State \ Event | confirm | cancel | complete | markNoShow | at(confirmUntil) |
|---|---|---|---|---|---|
| **Booked** | → Confirmed | → Cancelled, always (F1) | reject (F4) | reject (F4) | → Expired |
| **Confirmed** | ignore (F5) | → Cancelled, if more than 24 h before the start; else reject (F3) | → Completed, if the slot has started; else reject | → NoShow, if the slot has started; else reject | n/a |
| **Completed** | reject | reject | reject | reject | n/a |
| **NoShow** | reject | reject | reject | reject | n/a |
| **Cancelled** | reject (F2) | ignore (F5) | reject | reject | n/a |
| **Expired** | reject (F2) | reject | reject | reject | n/a |

n/a: the confirmation deadline matters only while the lesson is Booked.

## Findings

| # | Cell | What the table showed | Decision |
|---|---|---|---|
| **F1** | Booked × cancel | The first diagram had one arrow `cancel [more than 24 h before the start]` from both Booked and Confirmed. But a learner may book a slot that starts in 5 hours (BR-4 allows it) and notice a mistake a minute later — with the guard, they could not undo their own fresh booking, although the instructor has not even confirmed it. | Booked × cancel is **always allowed**; the 24-hour guard stays only on Confirmed × cancel. The diagram now has two separate `cancel` arrows. |
| **F2** | Cancelled × confirm, Expired × confirm | The instructor opens a list that is a few minutes old and confirms a lesson that the learner has just cancelled, or that has just expired and whose slot another learner may already have booked. | **reject**. The code checks the state at the moment of the change, and applies the time events first (ADR-001), not the state the instructor saw. |
| **F3** | Confirmed × cancel, less than 24 h before the start | The instructor may already be driving to the pickup point. A late cancel would leave the instructor with an empty hour and no warning. | **reject**, with the message "call your instructor". If the learner does not come, the instructor marks the lesson NoShow. New rule BR-6. |
| **F4** | Booked × complete, Booked × markNoShow | An instructor forgot to confirm and drove the lesson anyway, then wants to mark it Completed. | **reject**: a lesson must be confirmed first, because the confirmation is what tells the learner the lesson takes place. No change to the diagram. |
| **F5** | Confirmed × confirm, Cancelled × cancel | A slow connection: "confirm" or "cancel" is pressed twice. An error would suggest that something went wrong although the lesson is in exactly the state the user wanted. | **ignore**: accepted, nothing changes. In the code these are two transitions that lead back to the same state. |

## Tests that follow from the model

| Test | Events | Expected | Covers |
|---|---|---|---|
| TC1 | book, confirm, complete (after the start) | Booked → Confirmed → Completed | the main path |
| TC2 | book, cancel (5 hours before the start) | Cancelled | F1 |
| TC3 | book, confirm, cancel 10 hours before the start | rejected, the lesson stays Confirmed | F3, a "reject" cell with a guard |
| TC4 | book, wait past the confirmation deadline, confirm | the lesson is Expired, the confirmation is rejected, the slot can be booked again | F2 and the time event |
| TC5 | all 30 pairs of state × event | the 6 arrows and the 2 "ignore" cells are accepted, every other pair is refused | the whole table |
