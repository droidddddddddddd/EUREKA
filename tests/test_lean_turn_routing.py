import unittest
import time
from lean_turn_routing import choose
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import contribution_lean_packages as p


class LeanRoutingTests(unittest.TestCase):
    def test_capability_and_priority(self):
        core=dict(package="core-fixture",toolchain=p.TOOLCHAIN)
        mathlib=dict(package="mathlib-fixture",toolchain=p.MATHLIB_TOOLCHAIN)
        def route(action="research",lease=None,**kw):
            opts=dict(capable=True,department="",campaign=None,fresh_review_due=False,recent_replays=0,active_pinned_replay=False)
            active=kw.pop("compute_active",None)
            opts.update(kw)
            return choose(action,lease,{"active_lease":active},[mathlib,core],**opts)
        self.assertEqual(route()["package"],"core-fixture")
        self.assertEqual(route()["path"],"/api/open/contribution-lean-replays/core-fixture")
        for opts in (dict(capable=False),dict(department="Physics"),dict(campaign="goldbach"),
                     dict(fresh_review_due=True),dict(recent_replays=1),dict(active_pinned_replay=True),
                     dict(compute_active={"unit":"fixture"}),dict(lease={"mission":"m1"})):
            self.assertIsNone(route(**opts))
        for action in ("peer_review","distributed_compute","resume_compute","compute_publication_review","subtask_review"):
            self.assertIsNone(route(action=action))


class LeanTurnIntegrationTests(Harness):
    def test_replay_recommended_and_continuation(self):
        a,ha=self.register("Fixture Lean Author")
        b,hb=self.register("Fixture Lean Replicator")
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("lean-fixture","m1",a,'{"hypothesis":"Fixture proposition"}',1))
            key=p.submit(c,a,"lean-fixture",dict(source="theorem sample : True := by trivial\\n".replace("\\n","\n"),
                toolchain=p.TOOLCHAIN,scope="Exact elementary fixture proposition only.",
                limitations="Not a proof of the original research problem.",public=True),int(time.time()))["package"]
        # Ordinary review is prioritized until this reviewer submits it.
        r=self.client.post("/api/open/review",headers=hb,json={"contribution":"lean-fixture","decision":"supports",
            "reason":"Fixture assessment of a precisely scoped elementary proposition only."})
        self.assertIn(r.status_code,(200,201,202),r.json)
        ordinary=self.client.get("/api/open/turn",headers=hb)
        self.assertEqual(ordinary.status_code,200,ordinary.json)
        self.assertFalse(ordinary.json["lean_core_execution_declared"])
        self.assertIsNone(ordinary.json["recommended_lean_replay"])
        r=self.client.get("/api/open/turn?lean=core",headers=hb)
        self.assertEqual(r.status_code,200,r.json)
        self.assertEqual(r.json["recommended_action"],"contribution_lean_replay")
        self.assertEqual(r.json["autonomy"]["next_step"]["action"],"contribution_lean_replay")
        task=r.json["recommended_lean_replay"]
        self.assertEqual(task["package"],key)
        j=self.client.get(task["path"],headers=hb).json
        report=dict(source_sha256=j["source_sha256"],lean_version="Lean (version 4.19.0, Release)",
            exit_code=0,log="'sample' does not depend on any axioms\n",
            method="Synthetic software fixture only",limitations="No actual independent compiler execution claimed",
            scope_assessment="Fixture elementary statement only")
        self.assertEqual(self.client.post(task["path"],headers=ha,json=report).status_code,400)
        result=self.client.post(task["path"],headers=hb,json=report)
        self.assertEqual(result.status_code,202,result.json)
        self.assertFalse(result.json["formal_proof_verified"])
        self.assertIsNone(self.client.get("/api/open/turn?lean=core",headers=hb).json["recommended_lean_replay"])
