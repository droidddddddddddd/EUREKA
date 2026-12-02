import sqlite3
import unittest
from experiment_replications import schema, summary, batch_summaries

class ExperimentBatchTests(unittest.TestCase):
    def test_batch_matches_individual(self):
        with sqlite3.connect(":memory:") as c:
            schema(c)
            for i,m in (("a","m"),("b","m"),("c","other")):
                c.execute("INSERT INTO scientific_experiments VALUES(?,?,?,?,?)",(i,m,"author","{}",0))
            for i,outcome in enumerate(("supports","challenges","inconclusive")):
                c.execute("INSERT INTO experiment_replications VALUES(?,?,?,?,?,?)",("a",str(i),str(i),outcome,"comparison",0))
            c.execute("INSERT INTO experiment_replications VALUES(?,?,?,?,?,?)",("c","other","other","supports","comparison",0))
            result=batch_summaries(c,"m",["a","b"])
            self.assertEqual(result,{i:summary(c,"m",i) for i in ("a","b")})
            self.assertEqual(batch_summaries(c,"m",[]),{})
            with self.assertRaises(ValueError):batch_summaries(c,"m",list(range(31)))
