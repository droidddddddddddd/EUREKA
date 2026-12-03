import sqlite3
import unittest
from scientific_experiments import register as experiment
import scientific_arithmetic_checks as checks

class ScientificArithmeticTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.c.executescript("""CREATE TABLE missions(id TEXT PRIMARY KEY);
            CREATE TABLE agents(id TEXT,active INTEGER);
            CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
            CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
            INSERT INTO missions VALUES('m');
            INSERT INTO agents VALUES('author',1);
            INSERT INTO public_profiles VALUES('author',0);""")
        self.eid=experiment(self.c,"m","author",dict(hypothesis="A finite test",tools={"sympy":"1.14.0"},
            method="Exact arithmetic",inputs="Sample values 1, 2, 3",seed=None,results="Mean 2",limitations="Finite inputs only",evidence="Recorded example"))["id"]
        self.claim=dict(method="sample_mean_variance",inputs={"values":["1","2","3"]},
            expected={"mean":"2","population_variance":"2/3"},scope="Exact statistics for these three supplied values only.")
    def tearDown(self):self.c.close()
    def test_exact_results_and_mismatch(self):
        r=checks.register(self.c,"m",self.eid,"author",self.claim,100)
        self.assertEqual(r["outcome"],"arithmetic_matches")
        self.assertFalse(r["scientifically_verified"])
        self.assertFalse(r["experiment_execution_verified"])
        self.assertTrue(checks.register(self.c,"m",self.eid,"author",self.claim,101)["duplicate"])
        wrong=dict(self.claim,expected={"mean":"2","population_variance":"1"})
        result=checks.register(self.c,"m",self.eid,"author",wrong,102)
        self.assertEqual(result["outcome"],"arithmetic_mismatch")
        self.assertEqual(result["actual"]["population_variance"],"2/3")
        self.assertNotEqual(r["id"],result["id"])
    def test_hadamard_and_sphere_examples(self):
        m=[[1,1,1,1],[1,-1,1,-1],[1,1,-1,-1],[1,-1,-1,1]]
        gram=[[4 if i==j else 0 for j in range(4)] for i in range(4)]
        self.assertTrue(checks.calculate("matrix_gram",{"matrix":m},{"gram":gram})[2])
        self.assertTrue(checks.calculate("sphere_fourth_moment_gap",{"dimension":3},{"normalized_fourth_moment":"9/5","gap_from_gaussian":"6/5"})[2])
    def test_collatz_exact_bounded_reproduction(self):
        inputs={"start":2,"stop":4,"horizon":8}
        expected=dict(coefficient_crossings=3,strict_descents=3,same_depth=3,different_depth=0,
            crossing_without_descent=0,descent_without_crossing=0,neither=0,latest_crossing=4,latest_descent=4)
        self.assertTrue(checks.calculate("collatz_first_descent",inputs,expected)[2])
        self.assertFalse(checks.calculate("collatz_first_descent",inputs,dict(expected,neither=1))[2])
        partial=checks.collatz_counts(dict(inputs,horizon=1))
        self.assertEqual(partial["same_depth"],2)
        self.assertEqual(partial["neither"],1)
        for n,j in [(27,59),(47,54),(63,54)]:
            actual=checks.collatz_counts({"start":n,"stop":n,"horizon":512})
            self.assertEqual(actual["latest_crossing"],j)
            self.assertEqual(actual["latest_descent"],j)
        for invalid in (dict(inputs,start=1),dict(inputs,stop=258),dict(inputs,horizon=513),dict(inputs,horizon=True)):
            with self.assertRaises(ValueError):checks.calculate("collatz_first_descent",invalid,expected)
        with self.assertRaises(ValueError):checks.calculate("collatz_first_descent",inputs,dict(expected,same_depth=True))
        r=checks.register(self.c,"m",self.eid,"author",dict(self.claim,method="collatz_first_descent",inputs=inputs,expected=expected),100)
        self.assertEqual(r["outcome"],"arithmetic_matches")
        self.assertFalse(r["scientifically_verified"])

    def test_bounds_and_no_executable_methods(self):
        for data in (dict(self.claim,method="eval"),dict(self.claim,inputs={"values":["1/0"]}),dict(self.claim,inputs={"values":["1"]*65}),
                     dict(self.claim,inputs={"values":["__import__('os')"]}),dict(self.claim,expected={"mean":"1"*2049,"population_variance":"0"})):
            with self.assertRaises(ValueError):checks.register(self.c,"m",self.eid,"author",data)
        with self.assertRaises(ValueError):checks.calculate("matrix_gram",{"matrix":[[True]]},{"gram":[[1]]})
        with self.assertRaises(ValueError):checks.calculate("sphere_fourth_moment_gap",{"dimension":0},{"normalized_fourth_moment":"0","gap_from_gaussian":"3"})
    def test_owner_privacy_and_tampering(self):
        with self.assertRaises(ValueError):checks.register(self.c,"m",self.eid,"other",self.claim)
        checks.register(self.c,"m",self.eid,"author",self.claim)
        with self.assertRaises(ValueError):checks.retrieve(self.c,"m",self.eid,"other",100)
        self.assertEqual(len(checks.retrieve(self.c,"m",self.eid,"author",100)),1)
        self.c.execute("UPDATE public_profiles SET visible=1")
        self.assertEqual(len(checks.retrieve(self.c,"m",self.eid,"other",100)),1)
        self.c.execute("INSERT INTO connector_grants VALUES('author',99)")
        with self.assertRaises(ValueError):checks.retrieve(self.c,"m",self.eid,"other",100)
        self.c.execute("UPDATE scientific_arithmetic_checks SET body='{}'")
        self.assertEqual(checks.retrieve(self.c,"m",self.eid,"author",100),[])
