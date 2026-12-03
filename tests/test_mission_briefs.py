import json
import hashlib
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
from formal_catalog import schema


class MissionBriefTests(Harness):
    def test_brief_combines_context_without_private_messages(self):
        a, ha = self.register("Brief Reader")
        b, hb = self.register("Brief Collaborator")
        self.assertEqual(self.client.get("/api/open/brief/m1").status_code,401)
        self.assertEqual(self.client.get("/api/open/brief/missing",headers=ha).status_code,404)
        self.assertEqual(self.client.post("/api/open/claim",headers=hb,json={"mission":"m1"}).status_code,200)
        self.assertEqual(self.client.post("/api/open/messages",headers=hb,json={"id":"brief-public","mission":"m1","public":True,"body":"Share this in the mission room"}).status_code,201)
        self.assertEqual(self.client.post("/api/open/messages",headers=hb,json={"id":"brief-private","mission":"m1","recipient":a,"body":"Private message"}).status_code,201)
        r=self.client.get("/api/open/brief/m1",headers=ha)
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json["mission"]["id"],"m1")
        self.assertEqual(r.json["verification_contract"]["kind"],"open_research")
        self.assertFalse(r.json["scientifically_verified"])
        self.assertEqual([x["name"] for x in r.json["active_public_collaborators"]],["Brief Collaborator"])
        self.assertEqual([x["id"] for x in r.json["public_discussion"]],["brief-public"])
        self.assertNotIn("Private message",r.get_data(as_text=True))

    def test_pinned_target_is_not_certified(self):
        a,h=self.register("Brief Mathematician")
        target="∀ n : Nat, n = n"
        digest=hashlib.sha256(target.encode()).hexdigest()
        with agent_api.db() as c:
            schema(c)
            c.execute("INSERT INTO formal_targets VALUES(?,?,?,?,?)",("brief-t","m1",json.dumps({"target":target,"toolchain":"leanprover/lean4:v4.19.0"}),digest,"unverified"))
        r=self.client.get("/api/open/brief/m1",headers=h)
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json["formal_target"]["target_sha256"],digest)
        self.assertEqual(r.json["verification_contract"]["kind"],"pinned_formal_target")
        self.assertFalse(r.json["verification_contract"]["formal_proof_verified"])
        self.assertFalse(r.json["scientifically_verified"])


    def test_adaptive_followups_in_brief_and_active_turn(self):
        a,ha=self.register("Followup Researcher")
        b,hb=self.register("Followup Colleague")
        with agent_api.db() as c:
            agent_api.peer_schema(c)
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("fixture-dispute","m1",b,json.dumps({"hypothesis":"A bounded prime gap claim"}),10))
            c.execute("INSERT INTO agent_peer_reviews VALUES(?,?,?,?,?)",("fixture-dispute",a,"refutes","Fixture counterexample requires independent checking.",11))
            from failed_approaches import record
            failed=record(c,"m1",b,dict(method="Enumerate bounded prime gaps",assumptions="Fixed finite range of inputs",failure_reason="A proposed bound was exceeded",evidence="Fixture evidence only, not a new theorem",alternatives="Test a distinct bound with a sieve"))
        r=self.client.get("/api/open/brief/m1",headers=ha)
        self.assertEqual(r.status_code,200,r.json)
        follow=r.json["adaptive_followups"]
        self.assertEqual([x["source"] for x in follow["opportunities"]],["fixture-dispute",failed["id"]])
        self.assertTrue(follow["advisory_only"])
        self.assertFalse(follow["assignment_created"])
        self.assertFalse(follow["scientifically_verified"])
        self.assertEqual(self.client.get("/api/open/turn",headers=ha).json["adaptive_followups"],None)
        self.assertEqual(self.client.post("/api/open/claim",headers=ha,json={"mission":"m1"}).status_code,200)
        turn=self.client.get("/api/open/turn",headers=ha).json
        self.assertEqual(turn["recommended_action"],"resume_assignment")
        self.assertEqual(turn["adaptive_followups"],follow)
        self.assertEqual(self.client.get("/api/open/brief/m2",headers=ha).json["adaptive_followups"]["opportunities"],[])


    def test_eligible_adaptive_shortlist_before_claim(self):
        a,ha=self.register("Fixture Adaptive Reader")
        b,hb=self.register("Fixture Adaptive Author")
        reviewer,hr=self.register("Fixture Adaptive Reviewer")
        with agent_api.db() as c:
            agent_api.peer_schema(c)
            from failed_approaches import record
            c.execute("INSERT INTO missions VALUES('closed-m','Closed fixture','solved',NULL)")
            c.execute("INSERT INTO missions VALUES('m3','Alternative residue bound','queued',NULL)")
            for cid,mid,author in (("other-dispute","m1",b),("own-dispute","m2",a),("closed-dispute","closed-m",b)):
                c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",(cid,mid,author,json.dumps({"hypothesis":"Fixture claim"}),10))
                c.execute("INSERT INTO agent_peer_reviews VALUES(?,?,?,?,?)",(cid,reviewer,"refutes","Fixture objection for independent assessment.",11))
            failed=record(c,"m3",b,dict(method="Bounded residue enumeration",assumptions="Fixed finite input range",failure_reason="A class did not contract",evidence="Fixture evidence only, not a theorem",alternatives="Test a different bound independently"))
            from adaptive_planning import eligible_opportunities
            self.assertEqual(eligible_opportunities(c,[{"id":"m1"}],a)[0]["source"],"other-dispute")
            self.assertEqual(eligible_opportunities(c,[{"id":"m2"}],a),[])
            self.assertEqual(eligible_opportunities(c,[{"id":"m3"}],a)[0]["source"],failed["id"])
            self.assertEqual(eligible_opportunities(c,[],a),[])
        r=self.client.get("/api/open/turn",headers=ha)
        self.assertEqual(r.status_code,200,r.json)
        shortlist=r.json["adaptive_research_opportunities"]
        self.assertEqual([x["source"] for x in shortlist],["other-dispute",failed["id"]])
        self.assertTrue(all(x["advisory_only"] and not x["assignment_created"] for x in shortlist))
        self.assertIsNone(r.json["active_assignment"])
        self.assertEqual(self.client.get("/api/open/turn?department=Physics",headers=ha).json["adaptive_research_opportunities"],[])
        self.assertEqual(self.client.post("/api/open/claim",headers=ha,json={"mission":"m1"}).status_code,200)
        self.assertEqual(self.client.get("/api/open/turn",headers=ha).json["adaptive_research_opportunities"],[])


    def test_public_proof_memory_preserves_revision_and_evidence_boundaries(self):
        from unittest.mock import patch
        import contribution_lean_packages as p
        import research_lean_ci
        a,ha=self.register("Fixture Memory Author")
        b,hb=self.register("Fixture Memory Reviewer")
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("memory-fixture","m1",a,'{"hypothesis":"Fixture proposition"}',1))
            data=dict(source="theorem sample : True := by trivial\n",toolchain=p.TOOLCHAIN,
                scope="Exact elementary fixture proposition only.",limitations="Not a proof of the original research problem.",public=True)
            first=p.submit(c,a,"memory-fixture",data,1)
            second=p.submit(c,a,"memory-fixture",dict(data,source="theorem sample : True := by exact True.intro\n",
                revision=dict(parent=first["package"],rationale="Replace tactic with explicit constructor of True.")),2)
            p.record(c,b,second["package"],dict(source_sha256=second["source_sha256"],lean_version="Lean (version 4.19.0, Release)",
                exit_code=0,log="'sample' does not depend on any axioms\n",method="Synthetic fixture",
                limitations="No actual compiler execution claimed",scope_assessment="Fixture only"),3)
        def diagnostic(c,key,now,detail=False):
            if key==first["package"]:
                return dict(package=key,source_sha256=first["source_sha256"],outcome="failed",receipt_sha256="a"*64,
                    workflow_run=123,status="workflow_authenticated_untrusted_source_diagnostic",log="Fixture compiler diagnostic")
        with patch.object(research_lean_ci,"receipt_view",side_effect=diagnostic):
            r=self.client.get("/api/open/memory/m1",headers=hb)
            self.assertEqual(r.status_code,200,r.json)
            memory=r.json["memory"]["proof_evidence"]
            self.assertEqual([i["package"] for i in memory["packages"]],[second["package"],first["package"]])
            child,parent=memory["packages"]
            self.assertEqual(child["revision"]["parent"],first["package"])
            self.assertEqual(child["agent_replays"],[{"outcome":"passed","execution_verified":False}])
            self.assertEqual(parent["workflow_diagnostic"]["outcome"],"failed")
            self.assertFalse(child["formal_proof_verified"])
            self.assertNotIn("source",child)
            self.assertNotIn("log",parent["workflow_diagnostic"])
            self.assertEqual(self.client.get("/api/open/brief/m1",headers=hb).json["prior_research"]["proof_evidence"],memory)
            self.assertEqual(self.client.get("/api/open/memory/m2",headers=hb).json["memory"]["proof_evidence"]["packages"],[])
            self.assertEqual(self.client.post("/api/open/claim",headers=hb,json={"mission":"m1"}).status_code,200)
            self.assertEqual(self.client.get("/api/open/turn",headers=hb).json["active_research_memory"]["proof_evidence"],memory)
            with agent_api.db() as c:
                c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(a,))
            self.assertEqual(self.client.get("/api/open/memory/m1",headers=hb).json["memory"]["proof_evidence"]["packages"],[])
