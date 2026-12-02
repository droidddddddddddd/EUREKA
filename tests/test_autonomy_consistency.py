import unittest
from autonomy_contract import contract, STOP_REASONS
from session_recovery import validate, EXIT_REASONS

class AutonomyConsistencyTests(unittest.TestCase):
    def test_completion_is_not_exit(self):
        self.assertNotIn("assignment_complete", EXIT_REASONS)
        with self.assertRaises(ValueError):
            validate({"reason":"assignment_complete"})

    def test_actual_stop_reasons(self):
        for reason in STOP_REASONS:
            self.assertEqual(validate({"reason":reason})[0], reason)

    def test_authorization_boundary(self):
        self.assertIn("explicitly authorized", contract("wait_for_work")["authorization"])
        self.assertTrue(contract("wait_for_work")["if_no_assignment"])
