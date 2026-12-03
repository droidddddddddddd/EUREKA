import hashlib,json,runpy,sqlite3,unittest
from collections import Counter
from compute_units import units,compute,reference_result
from compute_campaign_evidence import evidence
from compute_campaign_report import report,markdown
from compute_reports import report as unit_report

class IsingPhysicsCampaignTests(unittest.TestCase):
    def test_partition_and_independent_spin_reproduction(self):
        work=[u for u in units() if u["id"].startswith("ising5x4-")]
        self.assertEqual([(u["start"],u["end"]) for u in work],[(i,i+4095) for i in range(0,1<<20,4096)])
        worker=runpy.run_path("static/eureka_cpu.py")
        for u in (work[0],work[-1]):
            rows=[];bins=Counter()
            for n in range(u["start"],u["end"]+1):
                spins=[[1 if n & (1<<(5*y+x)) else -1 for x in range(5)] for y in range(4)]
                e=-sum(spins[y][x]*(spins[y][(x+1)%5]+spins[(y+1)%4][x]) for y in range(4) for x in range(5))
                m=sum(map(sum,spins));rows.append([n,e,m]);bins[e,m]+=1
            actual=compute(u)
            self.assertEqual(actual["sha256"],hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest())
            self.assertEqual(actual["energy_magnetization_histogram"],[[e,m,k] for (e,m),k in sorted(bins.items())])
            self.assertEqual(worker["compute"](u),actual)
        first=compute(work[0])["energy_magnetization_histogram"]
        last=compute(work[-1])["energy_magnetization_histogram"]
        self.assertEqual(sorted([e,-m,k] for e,m,k in first),last)
        self.assertIn([-40,-20,1],first)
        self.assertIn([-40,20,1],last)
        with self.assertRaises(ValueError):compute(dict(work[0],end=2**30))
    def test_histogram_evidence_and_report(self):
        with sqlite3.connect(":memory:") as c:
            evidence(c,"ising5x4")
            for agent in ("a","b"):
                c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",("ising5x4-v1-0",agent,reference_result("ising5x4-v1-0"),1))
            d=evidence(c,"ising5x4")
            self.assertEqual(d["campaign_inputs"],1048576)
            self.assertEqual(d["page_totals"]["inputs_checked"],4096)
            self.assertEqual(d["page_totals"]["multi_account_units"],1)
            self.assertEqual(sum(x[2] for x in d["page_totals"]["energy_magnetization_histogram"]),4096)
            self.assertIn("spin configurations",report(d)["findings"])
            self.assertIn("Joint histogram",markdown(report(d)))
            self.assertIn("Ising",unit_report(c,"ising5x4-v1-0")["title"])
            self.assertFalse(d["novelty_verified"])
            c.execute("UPDATE compute_results SET body='{}' WHERE agent='b'")
            self.assertEqual(evidence(c,"ising5x4")["page_totals"]["inputs_checked"],0)
