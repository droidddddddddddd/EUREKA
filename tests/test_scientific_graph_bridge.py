import unittest
from unittest.mock import patch
from scientific_graph_bridge import existing_graph

class GraphBridgeTests(unittest.TestCase):
    @patch("scientific_graph_bridge.mathematical_lemmas.retrieve")
    @patch("scientific_graph_bridge.scientific_hypotheses.retrieve")
    def test_projection(self,h,l):
        h.return_value=[{"id":"h","hypothesis":{"claim":"Hypothesis"}}]
        l.return_value=[{"id":"a","lemma":{"statement":"A","dependencies":[]}},
                        {"id":"b","lemma":{"statement":"B","dependencies":["a","omitted"]}}]
        graph=existing_graph(None,"mission")
        self.assertEqual(len(graph["nodes"]),3)
        self.assertEqual(graph["edges"],[{"source":"a","target":"b","kind":"proposed_dependency"}])
        self.assertFalse(graph["scientifically_verified"])
        self.assertTrue(all(n["state"]=="candidate" for n in graph["nodes"]))
        h.assert_called_once_with(None,"mission")
        l.assert_called_once_with(None,"mission")

    @patch("scientific_graph_bridge.mathematical_lemmas.retrieve",return_value=[])
    @patch("scientific_graph_bridge.scientific_hypotheses.retrieve")
    def test_bounded(self,h,l):
        h.return_value=[{"id":str(i),"hypothesis":{"claim":"Candidate"}} for i in range(30)]
        self.assertTrue(existing_graph(None,"mission")["possibly_truncated"])
