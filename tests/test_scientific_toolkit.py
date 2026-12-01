import sqlite3,unittest
from scientific_toolkit import discover,recommend
from scientific_experiments import register,retrieve
from experiment_replications import record,summary

class ScientificToolkitTests(unittest.TestCase):
    def test_discovery(self):
        self.assertEqual(len(discover()["tools"]),8)
        self.assertEqual(recommend("counterexamples",["hypothesis"])["results"][0]["id"],"hypothesis")
        self.assertFalse(recommend("graphs")["server_execution_enabled"])
        with self.assertRaises(ValueError):recommend("graphs",["unknown"])
        with self.assertRaises(ValueError):discover("unknown")

    def test_experiments(self):
        with sqlite3.connect(":memory:") as c:
            c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
            c.executemany("INSERT INTO missions VALUES(?)",[("m",),("other",)])
            data=dict(hypothesis="Test an identity",tools={"sympy":"1.13"},method="Exact arithmetic",inputs="Integers 1 to 10",seed=None,results="All matched",limitations="Finite range",evidence="Recorded output")
            a=register(c,"m","a",data)["id"]
            self.assertTrue(register(c,"m","a",data)["duplicate"])
            b=register(c,"m","b",data)["id"]
            d=register(c,"other","b",data)["id"]
            self.assertEqual(len(retrieve(c,"m")),2)
            with self.assertRaises(ValueError):register(c,"m","a",dict(data,seed=True))
            with self.assertRaises(ValueError):record(c,"m","a",a,b,"supports","Detailed comparison of results")
            with self.assertRaises(ValueError):record(c,"m","b",a,d,"supports","Detailed comparison of results")
            result=record(c,"m","b",a,b,"challenges","Detailed comparison of results")
            self.assertEqual(result["status"],"challenged")
            self.assertFalse(result["scientifically_verified"])
            self.assertEqual(summary(c,"m",a)["reported_outcomes"]["challenges"],1)
            with self.assertRaises(ValueError):record(c,"m","b",a,b,"supports","Detailed comparison of results")
