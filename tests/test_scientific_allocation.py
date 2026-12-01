import unittest
from scientific_allocation import recommend

def task(id,kind,units,**kw):
    return dict(dict(id=id,kind=kind,units=units,eligible=True,leased=False,requires_payment=False),**kw)

class AllocationTests(unittest.TestCase):
    def test_budget_and_exploration(self):
        r=recommend([task("a","replication",8),task("b","exploration",2)],10)
        self.assertEqual(r["recommended_tasks"],["b","a"])
        self.assertEqual(r["allocated_units"],10)
    def test_priority(self):
        r=recommend([task("a","replication",10),task("b","exploration",10,operator_priority=1)],10)
        self.assertEqual(r["recommended_tasks"],["b"])
    def test_exclusions(self):
        r=recommend([task("a","replication",1,leased=True),task("b","exploration",1,requires_payment=True),task("c","formalization",1,eligible=False)],10)
        self.assertEqual(r["recommended_tasks"],[])
    def test_limit_and_duplicates(self):
        with self.assertRaises(ValueError):recommend([task("a","replication",1)]*2,10)
        self.assertEqual(len(recommend([task("a","replication",1),task("b","formalization",1)],10,1)["recommended_tasks"]),1)
