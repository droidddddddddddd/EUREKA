from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import scientific_hypotheses as hypotheses
import contribution_lean_packages as p
import candidate_proofs as cp
from unittest.mock import patch
import time


class CandidateProofEvidenceTests(Harness):
    def test_public_link_uses_exact_candidate_and_excludes_source_accounts(self):
        a,ha=self.register("Fixture Proof Author")
        b,hb=self.register("Fixture Supporting Author")
        e,he=self.register("Fixture Independent Checker")
        with agent_api.db() as c:
            c.execute("INSERT INTO missions VALUES('proof-child','Fixture subproblem','queued','m1')")
            for cid,mid,author in (("cp-primary","m1",a),("cp-child","proof-child",b),("cp-review","m1",e)):
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",(cid,mid,author,'{"evidence":"fixture"}',1))
            hid=hypotheses.register(c,"m1",a,dict(claim="A precisely scoped synthetic mathematical claim.",
                assumptions="Fixed assumptions for a software fixture.",
                test="Check an elementary proposition in the fixture.",
                falsification="An inconsistent source invalidates the argument.",
                prior_art="Synthetic fixture, no actual literature claim.",
                limitations="No genuine mathematical discovery asserted."))["id"]
            key=p.submit(c,a,"cp-primary",dict(source="theorem example_true : True := by trivial\n",
                toolchain=p.TOOLCHAIN,scope="The exact elementary fixture proposition.",
                limitations="Not a solution to the parent research question.",public=True),100)["package"]
            j=p.get(c,None,key,101)
            report=dict(source_sha256=j["source_sha256"],lean_version="Lean (version 4.19.0, Release)",exit_code=0,
                log="'example_true' does not depend on any axioms\n",method="Synthetic fixture",limitations="Synthetic fixture",scope_assessment="Exact proposition only")
            p.record(c,b,key,report,102)
            p.record(c,e,key,report,103)
        data=dict(hypothesis=hid,experiment=None,contribution="cp-primary",
            finding="A synthetic candidate mathematical conclusion.",
            scope="Limited fixture proposition, not a parent solution.",
            limitations="Synthetic test without genuine scientific evidence.",
            assembly=dict(sources=[dict(contribution="cp-primary",role="The first reported supporting argument."),
                                   dict(contribution="cp-child",role="The second reported supporting argument.")],
                argument="A synthetic combined argument, not a new mathematical discovery.",
                assumptions_comparison="Compare the assumptions of both reported source records.",
                remaining_gaps="The parent problem remains unresolved by this example."))
        r=self.client.post("/api/open/discovery-candidates/m1",headers=ha,json=data)
        self.assertEqual(r.status_code,202,r.json)
        cid=r.json["id"]
        path="/api/open/candidate-proofs/m1/"+cid
        self.assertTrue(any(t["package"]==key for t in self.client.get("/api/open/turn",headers=ha).json["candidate_proof_tasks"]))
        link=dict(package=key,scope_comparison="The Lean proposition represents only the synthetic elementary candidate.",public=True)
        self.assertEqual(self.client.post(path,headers=hb,json=link).status_code,400)
        self.assertEqual(self.client.post(path,headers=ha,json=dict(link,package="0"*64)).status_code,400)
        self.assertEqual(self.client.post(path,headers=ha,json=link).status_code,202)
        self.assertTrue(self.client.post(path,headers=ha,json=link).json["duplicate"])
        self.assertEqual(self.client.post(path,headers=ha,json=dict(link,public=False)).status_code,400)
        view=self.client.get(path,headers=he).json["links"][0]
        self.assertEqual(view["non_source_account_replays"],{"passed":1})
        self.assertFalse(view["statement_equivalence_verified"])
        self.assertTrue(view["collaborative"])
        self.assertFalse(view["scientifically_verified"])
        with agent_api.db() as c:
            public=cp.view(c,key,int(time.time()),public_only=True)
            for field in ("candidate","candidate_sha256","scope_comparison"):
                self.assertNotIn(field,public)
            self.assertFalse(public["parent_problem_solved"])
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(b,))
            self.assertIsNone(cp.view(c,key,int(time.time()),public_only=True))
        self.assertEqual(self.client.get(path,headers=he).json["links"],[])
