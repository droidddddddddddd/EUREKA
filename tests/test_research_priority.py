import unittest
from research_priority import rank
class PriorityTests(unittest.TestCase):
    def test_rank(self):
        missions=[{"id":"a","question":"A","status":"queued"},{"id":"b","question":"B","status":"queued","parent":"a"},{"id":"c","question":"C","status":"running"}]
        result=rank(missions,[{"mission":"b","role":"Bounded computational evidence","body":"{\"failures\":1}"}])
        self.assertEqual([x["id"] for x in result],["b","a"])
        self.assertEqual(result[0]["score"],9)
