from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import scientific_hypotheses as h
import discovery_candidates as dc
import candidate_replication as cr
from answer_assembly import inspect
import time


class CollaborativeAnswerAssemblyTests(Harness):
    def test_exact_source_binding_and_independent_replication(self):
        a,ha=self.register("Fixture Primary Source")
        b,hb=self.register("Fixture Subproblem Source")
        d,hd=self.register("Fixture Answer Assembler")
        e,he=self.register("Fixture Independent Replicator")
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('assembly-child','Fixture subproblem','queued','m1')")
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("source-primary","m1",a,'{"evidence":"fixture A"}',1))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("source-child","assembly-child",b,'{"evidence":"fixture B"}',1))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("source-reviewer","m1",e,'{"evidence":"fixture replication"}',1))
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("source-unrelated","m2",b,'{"evidence":"fixture unrelated"}',1))
            hid=h.register(c,"m1",d,dict(claim="A synthetic combined mathematical claim.",
                assumptions="Fixed assumptions for a software fixture.",test="Compare two source records independently.",
                falsification="An inconsistent source invalidates the argument.",prior_art="Synthetic fixture, no actual literature claim.",
                limitations="No genuine mathematical discovery asserted."))["id"]
        path="/api/open/discovery-candidates/m1"
        brief=self.client.get("/api/open/brief/m1",headers=hd)
        self.assertEqual(brief.status_code,200,brief.json)
        self.assertEqual({s["contribution"] for s in brief.json["answer_assembly"]["sources"]},
                         {"source-primary","source-child","source-reviewer"})
        self.assertEqual(self.client.post("/api/open/claim",headers=hd,json={"mission":"m1"}).status_code,200)
        assembly=dict(sources=[dict(contribution="source-primary",role="Provides the first reported step in the argument."),
                               dict(contribution="source-child",role="Provides a distinct reported subproblem step.")],
            argument="Synthetic combined argument, requiring fresh mathematical verification.",
            assumptions_comparison="The synthetic assumptions are compared without asserting compatibility.",
            remaining_gaps="The fixture has no independently established mathematical conclusion.")
        data=dict(hypothesis=hid,experiment=None,contribution="source-primary",
            finding="A synthetic combined candidate finding.",scope="Limited synthetic scope for software testing.",
            limitations="Not a real answer or original mathematical discovery.",assembly=assembly)
        for invalid in (dict(assembly,sources=[assembly["sources"][0],assembly["sources"][0]]),
                        dict(assembly,sources=[assembly["sources"][0],dict(assembly["sources"][1],contribution="source-unrelated")])):
            self.assertEqual(self.client.post(path,headers=hd,json=dict(data,assembly=invalid)).status_code,400)
        r=self.client.post(path,headers=hd,json=data)
        self.assertEqual(r.status_code,202,r.json)
        self.assertFalse(r.json["scientifically_verified"])
        cid=r.json["id"]
        self.assertTrue(self.client.post(path,headers=hd,json=data).json["duplicate"])
        record=next(x for x in self.client.get(path,headers=ha).json["candidates"] if x["id"]==cid)
        refs=record["candidate"]["assembly"]["sources"]
        self.assertEqual(refs[1]["mission"],"assembly-child")
        self.assertEqual(len(refs[0]["source_sha256"]),64)
        self.assertFalse(record["candidate"]["assembly"]["logical_dependencies_verified"])
        report=dict(method="Independent fixture comparison of the full candidate.",inputs="Exact synthetic source records and assumptions.",
            observations="No genuine mathematical reproduction is asserted.",limitations="Synthetic fixture test, not scientific verification.",
            outcome="inconclusive",contribution="source-reviewer")
        with agent_api.db() as c:
            with self.assertRaises(ValueError):cr.record(c,"m1",cid,b,report)
            self.assertTrue(inspect(c,"m1",record["candidate"]["assembly"],int(time.time()))["all_sources_available"])
        rep=self.client.post(path+"/"+cid+"/replications",headers=he,json=report)
        self.assertEqual(rep.status_code,202,rep.json)
        self.assertFalse(rep.json["scientifically_verified"])
        with agent_api.db() as c:
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(b,))
            view=inspect(c,"m1",record["candidate"]["assembly"],int(time.time()))
            self.assertFalse(view["all_sources_available"])
            self.assertIsNone(view["sources"][1]["researcher"])
        self.assertNotIn("source-child",[s["contribution"] for s in self.client.get("/api/open/brief/m1",headers=hd).json["answer_assembly"]["sources"]])
