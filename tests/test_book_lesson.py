"""UC2 Book Lesson and the life of a lesson, against a real SQLite database (in memory).

The demo slots are created for the days after 2026-12-09:
slot 1: 10 Dec 09:00, slot 2: 10 Dec 11:00, slot 3: 11 Dec 09:00 (instructor 1, category B);
slot 4: 10 Dec 14:00 (instructor 2, B and C), slot 5: 11 Dec 15:00 (instructor 2, the truck). All times UTC.
"""

import os
import sys
import unittest
from datetime import date, datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import db as database  # noqa: E402
import lessons  # noqa: E402

DAY = date(2026, 12, 9)
OKSANA, MARKO, DANA = 1, 2, 3  # Oksana and Marko study for B, Dana for C


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=timezone.utc)


T0 = at(9, 18)


class BookLessonTest(unittest.TestCase):
    def setUp(self):
        self.db = database.connect(":memory:", today=DAY)

    def outbox(self):
        return self.db.execute("SELECT * FROM outbox ORDER BY id").fetchall()

    def status(self, lesson):
        return lessons.get(self.db, lesson["id"])["status"]

    def test_main_success_scenario(self):
        lesson = lessons.book(self.db, OKSANA, 1, "Main gate of the dormitory", now=T0)
        self.assertEqual(lesson["status"], "Booked")
        self.assertEqual(lesson["confirmUntil"], "2026-12-10T06:00:00+00:00")  # 12 h after booking (BR-5)
        sms = self.outbox()
        self.assertEqual(len(sms), 1)  # step 6: one SMS for the instructor, waiting in outbox
        self.assertEqual(sms[0]["phone"], "+380000000101")
        self.assertIn("Main gate", sms[0]["text"])

    def test_confirmation_deadline_is_one_hour_before_a_close_slot(self):  # BR-5
        lesson = lessons.book(self.db, OKSANA, 1, "Gate", now=at(10, 5))
        self.assertEqual(lesson["confirmUntil"], "2026-12-10T08:00:00+00:00")

    def test_4a_two_active_lessons(self):
        lessons.book(self.db, OKSANA, 1, "Gate", now=T0)
        lessons.book(self.db, OKSANA, 2, "Gate", now=T0)
        with self.assertRaises(lessons.NotAllowed) as refused:
            lessons.book(self.db, OKSANA, 3, "Gate", now=T0)
        self.assertEqual(len(refused.exception.details), 2)  # the learner's active lessons are shown

    def test_4b_slot_taken(self):
        lessons.book(self.db, OKSANA, 1, "Gate", now=T0)
        with self.assertRaisesRegex(lessons.NotAllowed, "no longer free"):
            lessons.book(self.db, MARKO, 1, "Library", now=T0)

    def test_4b_slot_starts_too_soon(self):  # BR-4
        with self.assertRaisesRegex(lessons.NotAllowed, "2 hours or less"):
            lessons.book(self.db, OKSANA, 1, "Gate", now=at(10, 7, 30))

    def test_4c_wrong_category(self):  # BR-3
        with self.assertRaisesRegex(lessons.NotAllowed, "teaches category B, not C"):
            lessons.book(self.db, DANA, 1, "Gate", now=T0)
        self.assertEqual(lessons.book(self.db, DANA, 5, "Gate", now=T0)["status"], "Booked")

    def test_empty_pickup_point_is_refused(self):  # step 3
        with self.assertRaises(ValueError):
            lessons.book(self.db, OKSANA, 1, "   ", now=T0)

    def test_the_index_guards_br1(self):
        lessons.book(self.db, OKSANA, 1, "Gate", now=T0)
        with self.assertRaises(Exception):
            self.db.execute("INSERT INTO lessons (learner_id, slot_id, booked_at, confirm_until, pickup_point, status)"
                            " VALUES (2, 1, 'x', 'y', 'z', 'Booked')")

    def test_free_slots(self):  # UC1
        lessons.book(self.db, OKSANA, 1, "Gate", now=T0)
        self.assertEqual([s["id"] for s in lessons.free_slots(self.db, now=T0)], [2, 4, 3, 5])

    def test_tc1_main_path_of_the_state_machine(self):
        lesson = lessons.book(self.db, OKSANA, 1, "Gate", now=T0)
        lessons.change(self.db, lesson["id"], "confirm", now=at(9, 20))
        with self.assertRaisesRegex(lessons.NotAllowed, "not started"):  # guard [the slot has started]
            lessons.change(self.db, lesson["id"], "complete", now=at(10, 8))
        done = lessons.change(self.db, lesson["id"], "complete", now=at(10, 10))
        self.assertEqual(done["status"], "Completed")
        self.assertIn("confirmed", self.outbox()[1]["text"])  # effect of confirm: notify learner

    def test_tc2_booked_lesson_can_always_be_cancelled(self):  # F1
        lesson = lessons.book(self.db, OKSANA, 1, "Gate", now=at(10, 3))  # 6 hours before the start
        self.assertEqual(lessons.change(self.db, lesson["id"], "cancel", now=at(10, 3, 5))["status"], "Cancelled")
        again = lessons.change(self.db, lesson["id"], "cancel", now=at(10, 3, 6))  # F5: ignored
        self.assertEqual(again["status"], "Cancelled")

    def test_tc3_late_cancel_of_a_confirmed_lesson_is_rejected(self):  # F3, BR-6
        early = lessons.book(self.db, OKSANA, 3, "Gate", now=T0)  # slot 3: 11 Dec 09:00
        lessons.change(self.db, early["id"], "confirm", now=T0)
        with self.assertRaisesRegex(lessons.NotAllowed, "call your instructor"):
            lessons.change(self.db, early["id"], "cancel", now=at(10, 23))  # 10 hours before
        self.assertEqual(self.status(early), "Confirmed")
        self.assertEqual(lessons.change(self.db, early["id"], "cancel", now=at(9, 19))["status"], "Cancelled")

    def test_tc4_late_confirmation_is_rejected_and_the_slot_is_free(self):  # F2, time event
        lesson = lessons.book(self.db, OKSANA, 1, "Gate", now=T0)  # confirm until 10 Dec 06:00
        with self.assertRaisesRegex(lessons.NotAllowed, "deadline"):
            lessons.change(self.db, lesson["id"], "confirm", now=at(10, 6, 30))
        self.assertEqual(self.status(lesson), "Expired")
        other = lessons.book(self.db, MARKO, 1, "Library", now=at(10, 6, 40))
        self.assertEqual(other["status"], "Booked")

    def test_the_lesson_survives_a_restart(self):
        path = os.path.join(os.path.dirname(__file__), "restart-test.db")
        if os.path.exists(path):
            os.remove(path)
        try:
            first = database.connect(path, today=DAY)
            lesson = lessons.book(first, OKSANA, 1, "Gate", now=T0)
            first.close()
            second = database.connect(path)
            self.assertEqual(lessons.get(second, lesson["id"])["status"], "Booked")
            second.close()
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main()
