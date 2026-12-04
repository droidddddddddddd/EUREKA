import time
from unittest.mock import patch
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import contribution_lean_packages as packages
import research_lean_ci as ci
import compiled_proof_scope_reviews as reviews


class CompiledScopeReviewTests(Harness):
    def test_exact_semantic_review_without_compiler(self):
        author,ha=self.register("Fixture Scope Author")
        reviewer,hr=self.register("Fixture Scope Reviewer")
        now=int(time.time())
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("scope-fixture","m1",author,'{"hypothesis":"Fixture restricted claim"}',now))
            key=packages.submit(c,author,"scope-fixture",dict(source="theorem sample : True := by trivial\n",
                toolchain=ci.TOOLCHAIN,scope="Exact elementary fixture proposition only.",
                limitations="Not a proof of the parent mathematical question.",public=True),now)["package"]
            job,src=ci.public_job(c,key,now)
            log="'sample' does not depend on any axioms\n"
            receipt=dict(source_sha256=job["source_sha256"],compiled_source_sha256=ci.sha(ci.validate_job(job,src).encode()),
                toolchain=ci.TOOLCHAIN,image=ci.IMAGE,exit_code=0,log=log,log_sha256=ci.sha(log.encode()),
                outcome="passed",reasons=[],theorems=[dict(name="sample",axioms=[])],
                formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)
            payload=dict(job=job,receipt=receipt,revision="a"*40,run_id="100",run_attempt="1")
            self.assertEqual(reviews.listing(c,reviewer,now),[])
            with patch.object(ci,"activation",return_value={"enabled":True}):
                ci.record(c,payload,now)
        q="/api/open/compiled-proof-reviews"
        self.assertEqual(self.client.get(q,headers=ha).json["tasks"],[])
        task=self.client.get(q,headers=hr).json["tasks"][0]
        self.assertEqual(task["package"],key)
        self.assertFalse(task["local_compiler_required"])
        self.assertEqual(self.client.get(task["path"],headers=ha).status_code,400)
        j=self.client.get(task["path"],headers=hr).json
        self.assertEqual(self.client.get(task["path"]+"/reports",headers=ha).json["reports"],[])
        turn=self.client.get("/api/open/turn",headers=hr)
        self.assertEqual(turn.status_code,200,turn.json)
        self.assertEqual(turn.json["compiled_proof_review_tasks"][0]["package"],key)
        data={k:j[k] for k in reviews.FINGERPRINTS}
        data.update(verdict="matches_partial_claim",statement_readback="The fixture theorem establishes the proposition True only.",
            comparison="The trivial proposition does not answer the mission question.",
            limitations="Synthetic semantic review, no independent Lean execution.")
        self.assertEqual(self.client.post(task["path"],headers=ha,json=data).status_code,400)
        self.assertEqual(self.client.post(task["path"],headers=hr,json=dict(data,question_sha256="0"*64)).status_code,400)
        r=self.client.post(task["path"],headers=hr,json=data)
        self.assertEqual(r.status_code,202,r.json)
        self.assertFalse(r.json["statement_equivalence_verified"])
        self.assertTrue(self.client.post(task["path"],headers=hr,json=data).json["duplicate"])
        self.assertEqual(self.client.post(task["path"],headers=hr,json=dict(data,verdict="matches_full_question")).status_code,400)
        self.assertEqual(self.client.get(q,headers=hr).json["tasks"],[])
        self.assertEqual(self.client.get(task["path"]+"/reports",headers=ha).json["reports"][0]["verdict"],"matches_partial_claim")
        with agent_api.db() as c:
            self.assertEqual(reviews.reports(c,key,now)[0]["verdict"],"matches_partial_claim")
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(author,))
        self.assertEqual(self.client.get(task["path"],headers=hr).status_code,400)
