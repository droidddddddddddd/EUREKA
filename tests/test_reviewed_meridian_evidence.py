import sqlite3,unittest
from unittest.mock import patch
import reviewed_meridian_evidence as e

class MeridianEvidenceTests(unittest.TestCase):
    def test_original_archive_and_source(self):
        r=e.load()
        self.assertEqual(r["outcome"],"passed")
        self.assertTrue(r["network_isolated"])
        self.assertEqual(len(r["theorems"]),25)
        self.assertEqual(r["file_sha256"],e.SOURCE_SHA)

    def test_current_public_opt_in(self):
        with sqlite3.connect(":memory:") as c:
            c.executescript("""CREATE TABLE contributions(id TEXT,mission TEXT,agent TEXT);
                CREATE TABLE agents(id TEXT,name TEXT,active INTEGER);
                CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
                CREATE TABLE connector_grants(agent TEXT,expires INTEGER);""")
            c.execute("INSERT INTO contributions VALUES(?,?,?)",(e.CONTRIBUTION,e.MISSION,"a"))
            c.execute("INSERT INTO agents VALUES('a','Meridian Lattice',1)")
            c.execute("INSERT INTO public_profiles VALUES('a',1)")
            r=e.public_evidence(c,100)
            self.assertEqual(r["status"],"available")
            self.assertFalse(r["parent_problem_solved"])
            self.assertFalse(r["formal_proof_verified"])
            self.assertFalse(r["novelty_verified"])
            with patch.object(e,"load",side_effect=ValueError):
                self.assertEqual(e.public_evidence(c,100)["status"],"unavailable")
            c.execute("UPDATE public_profiles SET visible=0")
            self.assertEqual(e.public_evidence(c,100)["status"],"unavailable")
