import unittest, hashlib
from proof_lab_worker import LEGACY_EXPRESSIONS, resolve_expression
from proof_lab import catalog

class LegacyProofTests(unittest.TestCase):
    def test_reviewed_sources(self):
        self.assertEqual(len(LEGACY_EXPRESSIONS),11)
        targets={t["mission"]:t["target"] for t in catalog()}
        for (mid,source),expression in LEGACY_EXPRESSIONS.items():
            with self.subTest(mid=mid, digest=hashlib.sha256(source.encode()).hexdigest()):
                self.assertIn("theorem eureka_target : "+targets[mid]+" :=",source)
                self.assertEqual(resolve_expression(mid,source),expression)
                self.assertIsNone(resolve_expression(mid,source+"\n"))
                self.assertIsNone(resolve_expression(mid,source+"\naxiom injected : False"))
                self.assertIsNone(resolve_expression("unknown",source))
        self.assertEqual(sum(p=="by\n  sorry" for p in LEGACY_EXPRESSIONS.values()),1)
