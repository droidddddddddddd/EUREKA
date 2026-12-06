import sqlite3,unittest
from unittest.mock import patch
import proof_frontier_sync as f

class FrontierTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY,question TEXT)")
        self.c.executemany("INSERT INTO missions VALUES(?,?)",[("m","Erdős Problem #396"),("q","Quantum binary constant weight codes")])
    def tearDown(self):self.c.close()
    def test_pinned_catalog(self):
        revision,groups=f.bundled()
        self.assertEqual(len(groups),121)
        self.assertEqual(sum(len(__import__("json").loads(x[2])) for x in groups.values()),1155)
        v=f.view(self.c,q="constant weight codes")
        self.assertTrue(any(x["id"]=="a-24-8-6-upper" for x in v["results"]))
        self.assertTrue(v["sources"]["lumina"]["stale"])
        self.assertFalse(v["scientifically_verified"])
    def test_delta_and_failure_preserve_last_success(self):
        a=f.group_files("lefttosolve",[("proofs/Erdos396.x.lean","a"*40,10),("reductions/ABC.abc.R1.lean","c"*40,5)])
        f.install(self.c,"lefttosolve","1"*40,a,100)
        self.assertEqual(f.view(self.c,mission="m")["results"][0]["id"],"396")
        self.assertEqual(f.view(self.c,q="ABC")["results"][0]["id"],"ABC")
        self.assertEqual(f.view(self.c)["recent_changes"],[])
        b=f.group_files("lefttosolve",[("proofs/Erdos396.x.lean","b"*40,20),("reductions/ABC.abc.R1.lean","c"*40,5)])
        self.assertEqual(f.install(self.c,"lefttosolve","2"*40,b,200)["updated"],1)
        self.assertEqual(f.view(self.c)["recent_changes"][0]["id"],"396")
        self.assertEqual(f.view(self.c,q="ABC")["results"][0]["revision"],"1"*40)
        self.c.commit()
        with patch.object(f,"fetch",side_effect=ValueError("truncated")):
            self.assertEqual(f.poll(self.c,"lefttosolve",2000)["status"],"error")
        self.assertEqual(f.view(self.c,mission="m",now=2000)["results"][0]["revision"],"2"*40)
        self.assertEqual(f.poll(self.c,"lefttosolve",2010)["status"],"cooldown")
    def test_complete_subtrees_and_unchanged(self):
        head={"sha":"1"*40,"commit":{"tree":{"sha":"2"*40}}}
        dirs=[dict(path=p,type="tree",sha=c*40) for p,c in zip(("proofs","reductions","statements"),"abc")]
        blobs=[dict(path="Erdos396.x.lean",type="blob",mode="100644",sha="d"*40,size=10)]
        with patch.object(f,"get_json",return_value=head),patch.object(f,"tree",side_effect=[dirs,blobs,[],[]]) as t:
            rev,g=f.fetch("lefttosolve")
            self.assertEqual(rev,"1"*40);self.assertIn("396",g)
            self.assertEqual(t.call_count,4)
        with patch.object(f,"get_json",return_value=head),patch.object(f,"tree") as t:
            self.assertEqual(f.fetch("lefttosolve","1"*40),("1"*40,None));t.assert_not_called()
        with patch.object(f,"get_json",return_value={"sha":"2"*40,"truncated":True,"tree":[]}):
            with self.assertRaises(ValueError):f.tree("lefttosolve","2"*40)
