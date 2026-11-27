import unittest
from replication import validate
class ReplicationTests(unittest.TestCase):
    def test_validation(self):
        self.assertIsNone(validate({"verdict":"proven"}))
        self.assertIsNotNone(validate(dict(verdict="inconclusive",method="test",evidence="none",limitations="limited",model="self reported")))
