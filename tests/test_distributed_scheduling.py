import hashlib,json,runpy,sqlite3,unittest
from compute_units import compute,units,reference_result
from compute_campaign_evidence import evidence
from compute_campaign_report import report,markdown
from compute_reports import report as unit_report

class SchedulingCampaignTests(unittest.TestCase):
    def test_partition_and_independent_dynamic_program(self):
        work=[u for u in units() if u["id"].startswith("scheduling3-")]
        self.assertEqual([(u["start"],u["end"]) for u in work],[(i,i+3) for i in range(0,64,4)])
        worker=runpy.run_path("static/eureka_cpu.py")
        for u in work:
            actual=compute(u)
            self.assertEqual(actual,worker["compute"](u))
            self.assertEqual(actual["tested"],4)
            rows=actual["scheduling_cases"]
            self.assertEqual(actual["sha256"],hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest())
            for case,jobs,best,witness,lpt,lpt_loads,lower in rows:
                self.assertEqual(jobs,[1+((case+1)*(j+3)*17+case*case*(j+1)+j*j*11)%31 for j in range(8)])
                # Independently enumerate reachable unordered load triples.
                states={(0,0,0)}
                for duration in jobs:
                    states={tuple(sorted(load+d if i==m else load for i,load in enumerate(state))) for state in states for m in range(3) for d in (duration,)}
                self.assertEqual(best,min(max(state) for state in states))
                self.assertEqual(len(witness),8)
                self.assertEqual(witness[0],0)
                self.assertTrue(all(m in (0,1,2) for m in witness))
                self.assertEqual(max(sum(d for d,m in zip(jobs,witness) if m==i) for i in range(3)),best)
                self.assertEqual(lower,max(max(jobs),(sum(jobs)+2)//3))
                self.assertLessEqual(lower,best)
                self.assertLessEqual(best,lpt)
                self.assertEqual(sum(lpt_loads),sum(jobs))
                self.assertEqual(max(lpt_loads),lpt)
                # Independent simulation of the heuristic with stable ordering.
                loads=[0,0,0]
                for duration in sorted(jobs,reverse=True):
                    loads[loads.index(min(loads))]+=duration
                self.assertEqual(lpt_loads,loads)
        with self.assertRaises(ValueError):compute(dict(work[0],end=10**9))
    def test_distinct_instances_and_immutable_evidence(self):
        with sqlite3.connect(":memory:") as c:
            evidence(c,"scheduling3")
            for u in units():
                if u["id"].startswith("scheduling3-"):
                    c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",(u["id"],"a",reference_result(u["id"]),1))
            d=evidence(c,"scheduling3")
            before=json.dumps(d,sort_keys=True)
            r=report(d)
            self.assertIn("30 of 64 recorded cases",r["findings"])
            self.assertIn("30 distinct job-duration multisets, of which 15 reached the optimum",r["findings"])
            self.assertIn("Repeated instances count toward case coverage",markdown(r))
            self.assertEqual(json.dumps(d,sort_keys=True),before)
            self.assertEqual(evidence(c,"scheduling3")["evidence_sha256"],d["evidence_sha256"])

    def test_aggregate_report_and_corruption(self):
        with sqlite3.connect(":memory:") as c:
            evidence(c,"scheduling3")
            for aid in ("a","b"):
                c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",("scheduling3-v1-0",aid,reference_result("scheduling3-v1-0"),1))
            d=evidence(c,"scheduling3")
            self.assertEqual(d["campaign_inputs"],64)
            self.assertEqual(d["page_totals"]["inputs_checked"],4)
            self.assertEqual(len(d["page_totals"]["scheduling_cases"]),4)
            self.assertEqual(d["page_totals"]["multi_account_units"],1)
            self.assertIn("LPT reached",report(d)["findings"])
            self.assertIn("Scheduling cases",markdown(report(d)))
            self.assertIn("scheduling",unit_report(c,"scheduling3-v1-0")["title"])
            c.execute("UPDATE compute_results SET body='{}' WHERE agent='b'")
            self.assertEqual(evidence(c,"scheduling3")["page_totals"]["inputs_checked"],0)
