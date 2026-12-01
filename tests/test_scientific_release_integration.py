import sqlite3
import unittest
import scientific_graph as graph
import scientific_graph_public as public
import scientific_forecast_registry as forecasts
import scientific_forecasting as ledger

class ScientificReleaseTests(unittest.TestCase):
    def setUp(self):
        self.c=sqlite3.connect(":memory:")
        self.addCleanup(self.c.close)
        self.c.execute("CREATE TABLE missions(id TEXT PRIMARY KEY)")
        self.c.execute("INSERT INTO missions VALUES('m')")
        graph.schema(self.c)
        public.schema(self.c)
        forecasts.schema(self.c)

    def test_public_isolation(self):
        c=self.c
        graph.add_claim(c,"a","m","Private original text")
        graph.add_claim(c,"b","m","Unpublished dependency")
        graph.add_dependency(c,"a","b")
        self.assertEqual(public.snapshot(c,"m")["nodes"],[])
        public.publish(c,"a","Screened summary")
        with self.assertRaises(ValueError):
            public.publish_edge(c,"b","a")
        result=public.snapshot(c,"m")
        self.assertEqual(result["nodes"][0]["statement"],"Screened summary")
        self.assertEqual(result["edges"],[])
        self.assertEqual(public.snapshot(c,"other")["nodes"],[])
        public.withdraw(c,"a")
        self.assertEqual(public.snapshot(c,"m")["nodes"],[])

    def test_forecast_lifecycle(self):
        c=self.c
        forecasts.register(c,"q","m","Will the experiment reproduce?","Exact documented result matches",100,10)
        forecasts.submit(c,"q","agent",0.8,20)
        with self.assertRaises(ValueError):
            forecasts.resolve(c,"q",1,"reviewed evidence",99)
        with self.assertRaises(ValueError):
            forecasts.submit(c,"q","other",0.5,100)
        forecasts.resolve(c,"q",1,"reviewed evidence",101)
        self.assertAlmostEqual(ledger.calibration(c,"agent")["brier_score"],0.04)
        self.assertFalse(ledger.calibration(c,"agent")["scientific_confidence"])
