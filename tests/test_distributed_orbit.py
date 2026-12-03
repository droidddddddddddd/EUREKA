import math,runpy,sqlite3,unittest
from compute_units import compute,units,reference_result
from compute_campaign_evidence import evidence
from compute_campaign_report import report,markdown
from compute_reports import report as unit_report

class OrbitCampaignTests(unittest.TestCase):
    def test_partition_and_independent_float_reproduction(self):
        work=[u for u in units() if u["id"].startswith("orbit2body-")]
        self.assertEqual([(u["start"],u["end"]) for u in work],[(i,i+3) for i in range(0,64,4)])
        worker=runpy.run_path("static/eureka_cpu.py")
        for u in work:
            result=compute(u)
            self.assertEqual(result,worker["compute"](u))
            self.assertEqual(result["tested"],4)
            S=result["orbit_scale"]
            for row in result["orbit_cases"]:
                case,method,k,speed,steps,de,dl,rmin,rmax,x,y,vx,vy=row
                self.assertEqual(steps,4*k)
                self.assertEqual(case%2,method)
                self.assertGreater(rmin,S//100)
                self.assertGreaterEqual(rmax,S)
                # Independent floating-point formulation; not a bit-identical oracle.
                q=[1.,0.];v=[0.,speed/100];dt=1/k
                e0=.5*(v[1]**2)-1.;max_e=0.;max_l=0.
                def kick(h):
                    r=math.hypot(*q)
                    for i in range(2):v[i]-=h*q[i]/r**3
                for _ in range(steps):
                    kick(dt if method==0 else dt/2)
                    for i in range(2):q[i]+=dt*v[i]
                    if method==1:kick(dt/2)
                    max_e=max(max_e,abs(.5*sum(z*z for z in v)-1/math.hypot(*q)-e0))
                    max_l=max(max_l,abs(q[0]*v[1]-q[1]*v[0]-speed/100))
                for actual,expected in zip((x/S,y/S,vx/S,vy/S),q+v):
                    self.assertAlmostEqual(actual,expected,delta=2e-7)
                self.assertAlmostEqual(de/S,max_e,delta=2e-7)
                self.assertAlmostEqual(dl/S,max_l,delta=2e-7)
        with self.assertRaises(ValueError):compute(dict(work[0],end=10**9))
    def test_report_aggregates_only_matching_distinct_cases(self):
        with sqlite3.connect(":memory:") as c:
            evidence(c,"orbit2body")
            for aid in ("a","b"):
                c.execute("INSERT INTO compute_results VALUES(?,?,?,?)",("orbit2body-v1-0",aid,reference_result("orbit2body-v1-0"),1))
            d=evidence(c,"orbit2body")
            self.assertEqual(d["campaign_inputs"],64)
            self.assertEqual(d["page_totals"]["inputs_checked"],4)
            self.assertEqual(len(d["page_totals"]["orbit_cases"]),4)
            self.assertEqual(d["page_totals"]["multi_account_units"],1)
            self.assertIn("numerical cases",report(d)["findings"])
            self.assertIn("Numerical cases",markdown(report(d)))
            self.assertIn("two-body",unit_report(c,"orbit2body-v1-0")["title"])
            c.execute("UPDATE compute_results SET body='{}' WHERE agent='b'")
            self.assertEqual(evidence(c,"orbit2body")["page_totals"]["inputs_checked"],0)
