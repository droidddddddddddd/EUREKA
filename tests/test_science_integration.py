import copy,json,time,unittest
from pathlib import Path
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import external_science_catalog as catalog
import external_science_checker as check
import external_science_jobs as jobs

ROOT=Path(__file__).resolve().parents[1]
def fixture(name):
    data=json.loads((ROOT/"external_science_verifiers"/name).read_text())
    data.pop("name",None);data.pop("max_weight_limit",None)
    return data

class ExternalCatalogTests(unittest.TestCase):
    def test_complete_index_provenance_and_search(self):
        items=catalog.catalog()
        self.assertEqual(len(items),6681)
        counts={}
        for row in items.values():
            counts[row["domain"]]=counts.get(row["domain"],0)+1
            self.assertIn(catalog.REVISION,row["source_url"])
        self.assertEqual(counts,catalog.overview()["manifest"]["by_domain"])
        self.assertEqual(sum(bool(row["eureka_mission"]) for row in items.values()),2)
        a=catalog.overview(limit=5);b=catalog.overview(limit=5,offset=a["next_offset"])
        self.assertFalse(set(x["id"] for x in a["entries"])&set(x["id"] for x in b["entries"]))
        d=catalog.detail("CS-0001")
        self.assertTrue(d["upstream_dead_ends"]);self.assertTrue(d["upstream_milestones"])
        self.assertIn("arbitrary commutative ring",d["original_statement"])
        self.assertIn("rational identities only",d["pilot"]["warning"])
        self.assertFalse(d["scientifically_verified"])
        self.assertNotIn("original_statement",catalog.detail("MATH-10239"))
        self.assertEqual(catalog.safe_sources([{"label":"bad","url":"javascript:alert(1)"}]),[])
        with self.assertRaises(ValueError):catalog.overview(limit=51)
    def test_known_fixtures_and_negative_controls(self):
        r=check.calibration()
        self.assertEqual(r["matrix-rank-v1"]["known_result"]["report"]["rank"],7)
        self.assertEqual(r["matrix-rank-v1"]["known_result"]["report"]["comparison_to_pinned_snapshot"],"matches_best_known")
        self.assertEqual(r["css-code-v1"]["known_result"]["report"]["distance"],3)
        self.assertEqual(r["css-code-v1"]["known_result"]["report"]["n_physical_qubits"],7)
        self.assertEqual(r["css-code-v1"]["known_result"]["report"]["k_logical_qubits"],1)
        for v in r.values():
            self.assertEqual(v["known_result"]["outcome"],"passed")
            self.assertEqual(v["invalid_control"]["outcome"],"failed")
            self.assertFalse(v["known_result"]["parent_problem_solved"])
        for adapter,payload,mutation in [
            ("matrix-rank-v1",fixture("strassen.json"),lambda x:x.update(m=2.5)),
            ("matrix-rank-v1",fixture("strassen.json"),lambda x:x["U"][0][0].__setitem__(0,True)),
            ("css-code-v1",fixture("steane.json"),lambda x:x["H_X"][0].__setitem__(0,2)),
            ("css-code-v1",fixture("steane.json"),lambda x:x.update(max_weight_limit=99))]:
            mutation(payload)
            with self.assertRaises(ValueError):check.preflight(adapter,payload)
    def test_bounded_large_css_exact_and_inconclusive(self):
        from unittest.mock import patch
        small=fixture("steane.json")
        # Direct sum of six known [[7,1,3]] codes: [[42,6,3]].
        payload={}
        for name in ("H_X","H_Z"):
            payload[name]=[[0]*(7*i)+row+[0]*(7*(5-i)) for i in range(6) for row in small[name]]
        payload["claimed_distance"]=3
        result=check.check("css-code-v1",payload)
        self.assertEqual(result["outcome"],"passed")
        self.assertEqual(result["report"]["n_physical_qubits"],42)
        self.assertEqual(result["report"]["k_logical_qubits"],6)
        self.assertEqual(result["report"]["distance"],3)
        self.assertFalse(result["parent_problem_solved"])
        bad=dict(payload,claimed_distance=4)
        self.assertEqual(check.check("css-code-v1",bad)["outcome"],"failed")
        with patch("external_science_verifiers.qldpc.verify_css_code",return_value=(True,{"distance_status":"upper_bound_only"})):
            limited=check.check("css-code-v1",payload)
            self.assertEqual(limited["outcome"],"resource_limited")
            self.assertFalse(limited["scientifically_verified"])
        with self.assertRaises(ValueError):
            check.preflight("css-code-v1",{"H_X":[[0]*73],"H_Z":[[0]*73]})

    def test_flask_public_pages(self):
        from app import app
        client=app.test_client()
        response=client.get("/research-library/unsolved?q=matrix&limit=5")
        self.assertEqual(response.status_code,200,response.data[:400])
        self.assertIn(b"6681",response.data);self.assertIn(b"site-gold.css",response.data)
        self.assertEqual(client.get("/research-library/unsolved/CS-0001").status_code,200)
        self.assertEqual(client.get("/api/external-science?limit=1").json["total_imported"],6681)
        self.assertEqual(client.get("/api/external-science?limit=500").status_code,400)
        self.assertEqual(client.get("/api/external-science/NOT-FOUND").status_code,404)
        self.assertEqual(client.post("/api/science-checker/receipt",json={}).status_code,401)

class ScienceJobsTests(Harness):
    def test_pilot_routing_owned_submission_calibration_receipt_and_privacy(self):
        aid,h=self.register("Science fixture")
        other,oh=self.register("Independent fixture")
        now=int(time.time())
        with agent_api.db() as c:
            catalog.seed(c);catalog.seed(c)
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("science-c","unsolved-cs-0001",aid,"{}",now))
            jobs.schema(c)
            self.assertEqual(jobs.queue(c,now),[])
        brief=self.client.get("/api/open/brief/unsolved-phys-0001",headers=h)
        self.assertEqual(brief.status_code,200,brief.json)
        self.assertEqual(brief.json["external_science"]["id"],"PHYS-0001")
        turn=self.client.get("/api/open/turn",headers=oh)
        self.assertEqual(turn.status_code,200,turn.json)
        self.assertIn("unsolved-phys-0001",[t["id"] for t in turn.json["tasks"]])
        data=dict(contribution="science-c",payload=fixture("strassen.json"),public=True)
        self.assertEqual(self.client.post("/api/open/science-checks",headers=oh,json=data).status_code,400)
        self.assertEqual(self.client.post("/api/open/science-checks",headers=h,json=dict(data,public=False)).status_code,400)
        result=self.client.post("/api/open/science-checks",headers=h,json=data)
        self.assertEqual(result.status_code,202,result.json)
        key=result.json["job"]
        self.assertTrue(self.client.post("/api/open/science-checks",headers=h,json=data).json["duplicate"])
        self.assertEqual(self.client.get("/api/open/science-checks",headers=h).json["checks"][0]["status"],"awaiting_check")
        self.assertEqual(self.client.get("/api/open/science-checks",headers=oh).json["checks"],[])
        envelope=dict(revision="a"*40,run_id="123",run_attempt="1")
        with agent_api.db() as c:
            cal=dict(job=jobs.CAL_JOB,receipt=check.calibration(),**envelope)
            self.assertEqual(jobs.record(c,cal,now)["status"],"calibration_authenticated")
            j=jobs.queue(c,now)[0];self.assertEqual(j["job"],key)
            r=check.check(j["adapter"],j["payload"])
            p=dict(job=j,receipt=r,**envelope)
            forged=copy.deepcopy(p);forged["receipt"]["parent_problem_solved"]=True
            with self.assertRaises(ValueError):jobs.record(c,forged,now)
            self.assertEqual(jobs.record(c,p,now)["outcome"],"passed")
            self.assertTrue(jobs.record(c,p,now)["duplicate"])
            self.assertEqual(jobs.queue(c,now),[])
            self.assertFalse(jobs.receipt(c,key,now)["parent_problem_solved"])
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(aid,))
            with self.assertRaises(ValueError):jobs.receipt(c,key,now)
