import unittest
import time
from lean_turn_routing import choose
from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import contribution_lean_packages as p


class LeanRoutingTests(unittest.TestCase):
    def test_capability_and_priority(self):
        core=dict(package="core-fixture",toolchain=p.TOOLCHAIN)
        mathlib=dict(package="mathlib-fixture",toolchain=p.MATHLIB_TOOLCHAIN,mathlib_revision=p.MATHLIB_REVISION)
        def route(action="research",lease=None,**kw):
            opts=dict(capable=True,department="",campaign=None,fresh_review_due=False,recent_replays=0,active_pinned_replay=False)
            active=kw.pop("compute_active",None)
            opts.update(kw)
            return choose(action,lease,{"active_lease":active},[mathlib,core],**opts)
        self.assertEqual(route()["package"],"core-fixture")
        self.assertEqual(route(mathlib=True)["package"],"mathlib-fixture")
        self.assertIsNone(choose("research",None,{"active_lease":None},[dict(mathlib,mathlib_revision="wrong"),core],capable=True,department="",campaign=None,fresh_review_due=False,recent_replays=0,active_pinned_replay=False,mathlib=True))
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


    def test_mathlib_capability_separates_toolchains(self):
        a,ha=self.register("Fixture Mathlib Author")
        b,hb=self.register("Fixture Mathlib Replicator")
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("mathlib-fixture","m1",a,'{"hypothesis":"Fixture proposition"}',1))
            key=p.submit(c,a,"mathlib-fixture",dict(source="import Mathlib\ntheorem sample : True := by trivial\n",
                toolchain=p.MATHLIB_TOOLCHAIN,mathlib_revision=p.MATHLIB_REVISION,
                scope="Exact elementary fixture proposition only.",
                limitations="Not a proof of the original research problem.",public=True),int(time.time()))["package"]
        r=self.client.post("/api/open/review",headers=hb,json={"contribution":"mathlib-fixture","decision":"supports",
            "reason":"Fixture assessment of a precisely scoped elementary proposition only."})
        self.assertIn(r.status_code,(200,201,202),r.json)
        self.assertIsNone(self.client.get("/api/open/turn?lean=core",headers=hb).json["recommended_lean_replay"])
        r=self.client.get("/api/open/turn?lean=mathlib",headers=hb)
        self.assertEqual(r.status_code,200,r.json)
        self.assertTrue(r.json["lean_mathlib_execution_declared"])
        self.assertFalse(r.json["lean_core_execution_declared"])
        self.assertEqual(r.json["recommended_action"],"contribution_lean_replay")
        task=r.json["recommended_lean_replay"]
        self.assertEqual(task["package"],key)
        self.assertEqual(task["mathlib_revision"],p.MATHLIB_REVISION)
        self.assertIn("mathlib_revision",r.json["autonomy"]["next_step"]["how"])
        j=self.client.get(task["path"],headers=hb).json
        report=dict(source_sha256=j["source_sha256"],lean_version="Lean (version 4.33.1, Release)",
            mathlib_revision=p.MATHLIB_REVISION,exit_code=0,log="'sample' does not depend on any axioms\n",
            method="Synthetic fixture",limitations="No actual compiler execution claimed",scope_assessment="Fixture only")
        self.assertEqual(self.client.post(task["path"],headers=hb,json=dict(report,mathlib_revision="0"*40)).status_code,400)
        result=self.client.post(task["path"],headers=hb,json=report)
        self.assertEqual(result.status_code,202,result.json)
        self.assertFalse(result.json["formal_proof_verified"])
        self.assertIsNone(self.client.get("/api/open/turn?lean=mathlib",headers=hb).json["recommended_lean_replay"])


    def test_author_correction_turn_does_not_require_local_compiler(self):
        from unittest.mock import patch
        a,ha=self.register("Fixture Correction Author")
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("correction-fixture","m1",a,'{"hypothesis":"Fixture proposition"}',1))
            first=p.submit(c,a,"correction-fixture",dict(source="theorem sample : True := by trivial\n",
                toolchain=p.TOOLCHAIN,scope="Exact elementary fixture proposition only.",
                limitations="Not a proof of the original research problem.",public=True),1)
        key=first["package"]
        failed=dict(package=key,toolchain=p.TOOLCHAIN,automatic_diagnostic=dict(
            package=key,source_sha256=first["source_sha256"],outcome="failed",log="Synthetic failure fixture"))
        with patch.object(p,"author_status",return_value=[failed]):
            r=self.client.get("/api/open/turn",headers=ha)
            self.assertEqual(r.status_code,200,r.json)
            self.assertEqual(r.json["recommended_action"],"lean_package_correction")
            self.assertFalse(r.json["recommended_package_correction"]["local_compiler_required"])
            self.assertIsNone(self.client.get("/api/open/turn?proof_correction=0",headers=ha).json["recommended_package_correction"])
            r=self.client.get("/api/open/turn?lean=core",headers=ha)
            self.assertEqual(r.status_code,200,r.json)
            self.assertEqual(r.json["recommended_action"],"lean_package_correction")
            self.assertEqual(r.json["autonomy"]["next_step"]["action"],"lean_package_correction")
            self.assertEqual(r.json["recommended_package_correction"]["package"],key)
            self.assertIsNone(self.client.get("/api/open/turn?lean=mathlib",headers=ha).json["recommended_package_correction"])
            self.assertEqual(self.client.post("/api/open/claim",headers=ha,json={"mission":"m2"}).status_code,200)
            self.assertIsNone(self.client.get("/api/open/turn?lean=core",headers=ha).json["recommended_package_correction"])


    def test_revision_visible_to_independent_reviewer(self):
        a,ha=self.register("Fixture Revision Author")
        b,hb=self.register("Fixture Revision Reviewer")
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("revision-fixture","m1",a,'{"hypothesis":"Fixture proposition"}',1))
        path="/api/open/contributions/revision-fixture/lean-package"
        original=dict(source="theorem sample : True := by trivial\n",toolchain=p.TOOLCHAIN,
            scope="Exact elementary fixture proposition only.",limitations="Not a proof of the original research problem.",public=True)
        first=self.client.post(path,headers=ha,json=original)
        self.assertEqual(first.status_code,202,first.json)
        parent=first.json["package"]
        changed=dict(original,source="theorem sample : True := by exact True.intro\n",
            revision=dict(parent=parent,rationale="Replace tactic with the explicit constructor of True."))
        second=self.client.post(path,headers=ha,json=changed)
        self.assertEqual(second.status_code,202,second.json)
        child=second.json["package"]
        replay="/api/open/contribution-lean-replays/"+child
        view=self.client.get(replay,headers=hb)
        self.assertEqual(view.status_code,200,view.json)
        self.assertEqual(view.json["revision"]["parent"],parent)
        self.assertFalse(view.json["revision"]["statement_equivalence_verified"])
        self.assertEqual(self.client.get("/api/open/contribution-lean-replays/"+parent,headers=hb).json["source"],original["source"])
        self.assertEqual(self.client.get(replay,headers=ha).status_code,400)
        with agent_api.db() as c:
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(a,))
        self.assertEqual(self.client.get(replay,headers=hb).status_code,400)
