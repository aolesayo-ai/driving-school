"""The state machine of Lab 3, cell by cell. Needs no database and no server."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import lessons  # noqa: E402


class StateMachineTest(unittest.TestCase):
    def test_every_arrow_of_the_diagram(self):
        self.assertEqual(lessons.next_state("Booked", "confirm"), "Confirmed")
        self.assertEqual(lessons.next_state("Booked", "cancel"), "Cancelled")
        self.assertEqual(lessons.next_state("Booked", "at(confirmUntil)"), "Expired")
        self.assertEqual(lessons.next_state("Confirmed", "cancel"), "Cancelled")
        self.assertEqual(lessons.next_state("Confirmed", "complete"), "Completed")
        self.assertEqual(lessons.next_state("Confirmed", "markNoShow"), "NoShow")

    def test_ignore_cells_keep_the_state(self):  # finding F5
        self.assertEqual(lessons.next_state("Confirmed", "confirm"), "Confirmed")
        self.assertEqual(lessons.next_state("Cancelled", "cancel"), "Cancelled")

    def test_late_confirmation_is_rejected(self):  # finding F2
        with self.assertRaisesRegex(lessons.NotAllowed, "deadline"):
            lessons.next_state("Expired", "confirm")
        with self.assertRaises(lessons.NotAllowed):
            lessons.next_state("Cancelled", "confirm")

    def test_every_other_pair_is_rejected(self):  # TC5: the rest of the state-event table
        self.assertEqual(len(lessons.TRANSITIONS), 8)  # 6 arrows + 2 "ignore" cells
        for state in lessons.STATES:
            for event in lessons.EVENTS:
                if (state, event) not in lessons.TRANSITIONS:
                    with self.assertRaises(lessons.NotAllowed, msg=f"{state} x {event}"):
                        lessons.next_state(state, event)

    def test_states_and_events_are_those_of_the_models(self):
        self.assertEqual(lessons.STATES, ["Booked", "Confirmed", "Completed", "NoShow", "Cancelled", "Expired"])
        used = {state for state, _ in lessons.TRANSITIONS} | set(lessons.TRANSITIONS.values())
        self.assertLessEqual(used, set(lessons.STATES))
        self.assertLessEqual({event for _, event in lessons.TRANSITIONS}, set(lessons.EVENTS))


if __name__ == "__main__":
    unittest.main()
