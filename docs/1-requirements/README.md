# Lab 1 — Requirements

## Use case diagram

![Use case diagram](use-case-diagram.svg)

Source: [use-case-diagram.puml](use-case-diagram.puml)

| Actor | Kind | What they want from the system |
|---|---|---|
| **Learner** | primary, a person | find a free hour with an instructor of their licence category, book a lesson and be sure the instructor will come; cancel in time when plans change |
| **Instructor** | primary, a person | fill their free hours without phone calls, know in advance whom to pick up where, and keep a record of every lesson |
| **SMS Service** | supporting, an external system | the system uses it to send SMS: to the instructor about a new booking or a cancellation, to the learner when a lesson is confirmed |

## Use case specification: UC2 Book Lesson

| Field | Content |
|---|---|
| **Primary actor** | Learner |
| **Level** | user goal |
| **Precondition** | The learner is signed in. |
| **Success guarantee** | A lesson with the status Booked is stored for this learner and this slot, with a pickup point and a confirmation deadline. An SMS for the instructor is stored and will be sent. |

**Main success scenario**

1. Learner chooses a free slot from the schedule.
2. System shows the slot: the instructor, the car and the time.
3. Learner enters a pickup point and books the lesson.
4. System checks that the learner has fewer than 2 active lessons, that the slot is still free and starts more than 2 hours from now, and that the instructor teaches the learner's licence category.
5. System stores the lesson with the status Booked and a confirmation deadline.
6. System notifies the instructor by SMS.
7. System shows the learner the lesson and its status.

**Extensions**

- **4a.** The learner already has 2 active lessons:
  System refuses the booking and shows the learner's active lessons. The use case ends.
- **4b.** The slot is no longer free (another learner booked it a moment ago), or it starts in 2 hours or less:
  System says so. The use case continues at step 1.
- **4c.** The instructor does not teach the learner's licence category:
  System refuses the booking and says which category the instructor teaches. The use case continues at step 1.
- **6a.** The SMS Service does not answer:
  System keeps the lesson and sends the SMS later. The use case continues at step 7.

**Words used above.**

- **Slot** — one hour of one instructor with one car, published as free for lessons.
- **Free slot** — a slot that has no active lesson.
- **Active lesson** — a lesson with the status Booked or Confirmed.
- **Confirmation deadline** — 12 hours after the booking, but at the latest 1 hour before the slot starts (BR-5).
