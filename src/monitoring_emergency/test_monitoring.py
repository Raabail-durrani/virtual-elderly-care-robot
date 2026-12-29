import unittest
from monitoring import EmergencyEngine, State


def run(engine, start, end):
    for t in range(start, end + 1):
        engine.tick(t)


class EmergencyTests(unittest.TestCase):
    def setUp(self):
        self.e = EmergencyEngine()

    def kinds(self, kind):
        return [x for x in self.e.log if x.kind == kind]

    def test_inactivity_starts_exactly_at_limit(self):
        run(self.e, 0, 59)
        self.assertEqual(self.e.state, State.NORMAL)
        self.e.tick(60)
        self.assertEqual(self.e.state, State.CHECKING)

    def test_activity_resets_timer(self):
        self.e.activity(50)
        run(self.e, 51, 109)
        self.assertEqual(self.e.state, State.NORMAL)

    def test_no_reply_asks_three_times_then_alerts(self):
        run(self.e, 0, 105)
        self.assertEqual(len(self.kinds("ASK_USER")), 3)
        self.assertEqual(self.e.state, State.ALERTING)

    def test_user_ok_cancels_fall(self):
        self.e.fall(5, "bathroom")
        self.e.user_ok(7)
        self.assertEqual(self.e.state, State.NORMAL)
        self.assertEqual(self.kinds("ALERT"), [])

    def test_unanswered_fall_alerts_after_24s(self):
        self.e.fall(0)
        run(self.e, 1, 23)
        self.assertEqual(self.e.state, State.CHECKING)
        self.e.tick(24)
        self.assertEqual(self.e.state, State.ALERTING)

    def test_movement_does_not_cancel_fall(self):
        self.e.fall(0)
        self.e.activity(2)
        self.assertEqual(self.e.state, State.CHECKING)

    def test_sos_alerts_immediately(self):
        self.e.sos(1, "kitchen")
        self.assertEqual(self.e.state, State.ALERTING)
        self.assertEqual(self.kinds("ALERT")[0].level, "CRITICAL")

    def test_sos_during_check_alerts_immediately(self):
        self.e.fall(0)
        self.e.sos(1)
        self.assertEqual(self.e.reason, "SOS")
        self.assertEqual(self.e.state, State.ALERTING)

    def test_unacknowledged_alert_becomes_critical(self):
        self.e.fall(0)
        run(self.e, 1, 84)
        self.assertEqual([a.level for a in self.kinds("ALERT")],
                         ["HIGH", "HIGH", "HIGH", "CRITICAL"])

    def test_only_caregiver_closes_alert(self):
        self.e.sos(0)
        self.e.user_ok(1)
        self.assertEqual(self.e.state, State.ALERTING)
        self.e.acknowledge(2)
        self.assertEqual(self.e.state, State.NORMAL)


if __name__ == "__main__":
    unittest.main()
