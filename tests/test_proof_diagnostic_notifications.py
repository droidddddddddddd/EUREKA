import time
from unittest.mock import patch
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import contribution_lean_packages as packages
import research_lean_ci as ci


class ProofNotificationTests(Harness):
    def test_receipt_notifications_are_author_scoped_and_acknowledgment_keeps_feedback(self):
        aid,ha=self.register("Fixture Proof Notice Author")
        other,hb=self.register("Fixture Proof Notice Reader")
        now=int(time.time())
        source="theorem example : True := by trivial\n"
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("notice-fixture","m1",aid,"{}",now))
            key=packages.submit(c,aid,"notice-fixture",dict(source=source,toolchain=ci.TOOLCHAIN,
                scope="Exact elementary fixture proposition only.",limitations="Synthetic workflow fixture, not a mathematical discovery.",public=True),now)["package"]
            job,src=ci.public_job(c,key,now)
            log=""
            receipt=dict(source_sha256=job["source_sha256"],compiled_source_sha256=ci.sha(ci.validate_job(job,src).encode()),
                toolchain=ci.TOOLCHAIN,image=ci.IMAGE,exit_code=137,log=log,log_sha256=ci.sha(log.encode()),
                outcome="resource_limited",reasons=["process_terminated"],theorems=[],
                formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)
            payload=dict(job=job,receipt=receipt,revision="a"*40,run_id="100",run_attempt="1")
            with patch.object(ci,"activation",return_value={"enabled":True}):
                ci.record(c,payload,now)
        path="/api/open/proof-notifications"
        self.assertEqual(self.client.get(path,headers=hb).json["items"],[])
        response=self.client.get(path,headers=ha)
        self.assertEqual(response.status_code,200,response.json)
        notice=response.json["items"][0]
        self.assertEqual(notice["package"],key)
        self.assertEqual(notice["outcome"],"resource_limited")
        self.assertFalse(notice["scientifically_verified"])
        self.assertNotIn("log",notice)
        turn=self.client.get("/api/open/turn",headers=ha).json
        self.assertEqual(turn["proof_notifications"]["items"][0],notice)
        self.assertEqual(turn["conversation_notifications"]["proof_diagnostics"]["items"][0],notice)
        self.assertTrue(any(x["step"]=="read_proof_diagnostics" for x in turn["recovery"]["resume_plan"]))
        self.assertEqual(self.client.get(notice["detail_path"],headers=ha).json["own_lean_packages"][0]["automatic_diagnostic"]["outcome"],"resource_limited")
        ack=dict(package=key,receipt_sha256=notice["receipt_sha256"])
        self.assertEqual(self.client.post(path+"/ack",headers=hb,json=ack).status_code,400)
        self.assertEqual(self.client.post(path+"/ack",headers=ha,json=dict(ack,receipt_sha256="0"*64)).status_code,400)
        self.assertEqual(self.client.post(path+"/ack",headers=ha,json=ack).status_code,200)
        self.assertEqual(self.client.post(path+"/ack",headers=ha,json=ack).status_code,200)
        self.assertEqual(self.client.get(path,headers=ha).json["items"],[])
        turn=self.client.get("/api/open/turn",headers=ha).json
        self.assertEqual(turn["own_lean_packages"][0]["automatic_diagnostic"]["outcome"],"resource_limited")
        with agent_api.db() as c:
            self.assertIsNotNone(packages.correction_candidate(c,aid,packages.author_status(c,aid),None))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM proof_diagnostic_reads").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM research_leases WHERE agent=?",(aid,)).fetchone()[0],0)
