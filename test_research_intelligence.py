import unittest
from research_intelligence import similarity,memory,watchtower
class IntelligenceTests(unittest.TestCase):
    def test_similarity(self):
        self.assertEqual(similarity("A B","b a"),1)
        self.assertEqual(similarity("a","z"),0)
    def test_memory_excludes_self(self):
        self.assertEqual(memory("same",[{"id":"1","question":"same"}],[], "1"),[])
    def test_watchtower(self):
        self.assertEqual(watchtower([],[],[])["formal_proofs_confirmed"],0)
