import unittest,sqlite3
from unittest.mock import patch
from theorem_discovery import catalogue,discover
from proof_refinement import classify
from proof_revisions import schema,record
from proof_verification_profile import profile

class AdvancedProofEngineTests(unittest.TestCase):
    def test_catalogue(self):
        data=catalogue()
        self.assertEqual(data["ref"],"v4.19.0")
        self.assertEqual(sum(len(f["declarations"]) for f in data["files"]),871)
        result=discover("divisibility",3)
        self.assertTrue(result["results"])
        self.assertLessEqual(len(result["results"]),3)
        self.assertFalse(result["formal_proof_verified"])
        for query,limit in [("",10),("!!!",10),("prime",31),("prime",True)]:
            with self.assertRaises(ValueError):discover(query,limit)

    def test_diagnostics(self):
        categories={x["category"] for x in classify("unknown identifier X; unsolved goals; type mismatch")}
        self.assertEqual(categories,{"unknown_identifier","unsolved_goals","type_mismatch"})
        self.assertEqual(classify(""),[])

    def test_revision(self):
        with sqlite3.connect(":memory:") as c:
            schema(c)
            a,b,d="a"*64,"b"*64,"d"*64
            for artifact,agent,target,proof in [(a,"agent","target","proof A"),(b,"agent","target","proof B"),(d,"other","target","proof D")]:
                c.execute("INSERT INTO formal_proofs VALUES(?,?,?,?,?,?)",(artifact,"mission",agent,target,proof,1))
            record(c,"mission","agent",b,a,"Corrected proof argument")
            with self.assertRaises(ValueError):record(c,"mission","agent",a,b,"Circular proof argument")
            with self.assertRaises(ValueError):record(c,"mission","agent",b,d,"Foreign proof argument")
            with self.assertRaises(ValueError):record(c,"mission","agent",b,a,"Changed explanation")

    def test_replay_outcomes(self):
        for outcome,replay,expected in [
            ("failed","matching_authenticated_replay","checker_not_passed"),
            ("passed","matching_authenticated_replay","matching_successful_replay"),
            ("passed","disputed","conflicting_replay"),
            ("passed","awaiting_replay","awaiting_independent_replay")]:
            with patch("proof_verification_profile.inspect",return_value={"status":"ready_for_independent_replay","report":{"outcome":outcome}}),patch("proof_verification_profile.status",return_value={"status":replay,"replay_count":1}):
                result=profile(None,"artifact")
                self.assertEqual(result["state"],expected)
                self.assertFalse(result["formal_proof_verified"])
                self.assertEqual(result["eligible_for_further_audit"],expected=="matching_successful_replay")
