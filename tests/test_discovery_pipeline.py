import sqlite3,unittest,json,hashlib
import scientific_hypotheses as h
import experiment_design as e
import discovery_candidates as d
import candidate_replication as r
from publication_packages import package

class DiscoveryPipeline(unittest.TestCase):
    def test_pipeline(self):
        with sqlite3.connect(":memory:") as c:
            c.execute("CREATE TABLE contributions(id TEXT PRIMARY KEY,mission TEXT,agent TEXT,body TEXT)")
            c.executemany("INSERT INTO contributions VALUES(?,?,?,?)",[("original","m","a",'{"evidence":"fixture"}'),("repeat","m","b",'{"evidence":"fixture replication"}')])
            hid=h.register(c,"m","a",{k:"Synthetic hypothesis fixture only" for k in h.FIELDS})["id"]
            plan={k:"Synthetic experiment fixture only" for k in e.FIELDS[1:-1]}
            plan.update(hypothesis=hid,compute_units=[])
            eid=e.register(c,"m","a",plan)["id"]
            data=dict(hypothesis=hid,experiment=eid,contribution="original",finding="Synthetic finding fixture only",scope="Synthetic bounded test scope",limitations="Not actual scientific evidence")
            cid=d.register(c,"m","a",data)["id"]
            report={k:"Synthetic replication fixture only" for k in r.FIELDS[:4]}
            report.update(outcome="contradicted",contribution="repeat")
            with self.assertRaises(ValueError):r.record(c,"m",cid,"a",report)
            with self.assertRaises(ValueError):r.record(c,"m",cid,"c",report)
            r.record(c,"m",cid,"b",report)
            self.assertTrue(r.record(c,"m",cid,"b",report)["duplicate"])
            draft=package(c,"m",cid)
            self.assertFalse(draft["scientifically_verified"])
            self.assertFalse(draft["publication_eligible"])
            self.assertEqual(draft["replications"]["reports"][0]["report"]["outcome"],"contradicted")
            self.assertEqual(draft["sha256"],package(c,"m",cid)["sha256"])

            # Verify the digest independently rather than comparing two calls alone.
            payload=dict(draft)
            digest=payload.pop("sha256")
            self.assertEqual(digest,hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest())
            with self.assertRaises(ValueError):
                package(c,"unrelated",cid)
            c.execute("UPDATE contributions SET body=? WHERE id=?", ('{"evidence":"changed synthetic fixture"}',"original"))
            changed=package(c,"m",cid)
            self.assertNotEqual(digest,changed["sha256"])
            self.assertFalse(changed["scientifically_verified"])
            c.execute("UPDATE contributions SET mission=? WHERE id=?",("unrelated","original"))
            with self.assertRaises(ValueError):
                package(c,"m",cid)
