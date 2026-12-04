import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from tools import automatic_research_lean_client as worker

class ResearchWorkerTests(unittest.TestCase):
    def setUp(self):
        self.env=dict(GITHUB_SHA="a"*40,GITHUB_RUN_ID="123",GITHUB_RUN_ATTEMPT="1")
        self.source="theorem t : True := by trivial\n"
        self.j=dict(package="b"*64,contribution="c",mission="m",source_sha256=worker.sha(self.source.encode()),
            toolchain=worker.TOOLCHAIN,declarations=["t"])
        compiled=worker.validate_job(self.j,self.source)
        log="'t' does not depend on any axioms\n"
        self.receipt=dict(source_sha256=self.j["source_sha256"],compiled_source_sha256=worker.sha(compiled.encode()),
            toolchain=worker.TOOLCHAIN,image=worker.IMAGE,exit_code=0,log=log,log_sha256=worker.sha(log.encode()),
            outcome="passed",reasons=[],theorems=[dict(name="t",axioms=[])],formal_proof_verified=False,
            parent_problem_solved=False,novelty_verified=False)
        self.row=dict(job=self.j,receipt=self.receipt,revision=self.env["GITHUB_SHA"],run_id="123",run_attempt="1")
        self.controls=dict(isolation_probe_passed=True,results=[dict(outcome="passed",expected="passed")])

    def test_disabled_gate_skips_compilation_and_token_requests(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.env,clear=True):
            out=Path(d)/"batch.json"
            with patch.object(worker,"readiness",return_value=False),patch.object(worker,"checked") as check,patch.object(worker,"request") as req:
                worker.compile_batch(Path(d),out)
                self.assertEqual(json.loads(out.read_bytes()),[])
                worker.publish(out)
                check.assert_not_called()
                req.assert_not_called()

    def test_compile_and_separate_publish(self):
        batch=dict(enabled=True,schema_version=1,jobs=[dict(job=self.j,source=self.source)])
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.env,clear=True):
            out=Path(d)/"batch.json"
            with patch.object(worker,"readiness",return_value=True),patch.object(worker,"request",return_value=batch),patch.object(worker,"canaries",return_value=self.controls),patch.object(worker,"checked",return_value=self.receipt) as check:
                worker.compile_batch(Path(d),out)
                check.assert_called_once()
                self.assertEqual(json.loads(out.read_bytes()),[self.row])
            identity=dict(ACTIONS_ID_TOKEN_REQUEST_URL="https://pipelines.actions.githubusercontent.com/token",ACTIONS_ID_TOKEN_REQUEST_TOKEN="fixture")
            ack=dict(package=self.j["package"],outcome="passed",status="workflow_authenticated_untrusted_source_diagnostic")
            with patch.dict(os.environ,identity),patch.object(worker,"readiness",return_value=True),patch.object(worker,"checked") as check,patch.object(worker,"request",side_effect=[dict(value="synthetic-token"),ack]) as req:
                worker.publish(out)
                self.assertEqual(req.call_count,2)
                self.assertEqual(req.call_args_list[1].args[2],worker.canonical(self.row))
                check.assert_not_called()
                with self.assertRaises(ValueError):worker.compile_batch(Path(d),out)

    def test_corrupt_artifact_never_requests_identity(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.env,clear=True):
            out=Path(d)/"batch.json"
            for row in (dict(self.row,run_id="999"),dict(self.row,receipt=dict(self.receipt,log="changed")),
                        dict(self.row,receipt=dict(self.receipt,formal_proof_verified=True)),dict(self.row,job=dict(self.j,source=self.source))):
                out.write_bytes(worker.canonical([row]))
                with patch.object(worker,"readiness",return_value=True),patch.object(worker,"request") as req:
                    with self.assertRaises(ValueError):worker.publish(out)
                    req.assert_not_called()
            out.write_bytes(worker.canonical([self.row,self.row]))
            with patch.object(worker,"readiness",return_value=True),patch.object(worker,"request") as req:
                with self.assertRaises(ValueError):worker.publish(out)
                req.assert_not_called()

    def test_resource_limit_published_but_infrastructure_error_deferred(self):
        batch=dict(enabled=True,schema_version=1,jobs=[dict(job=self.j,source=self.source)])
        limited=dict(self.receipt,outcome="infrastructure_or_resource_limit",exit_code=137,reasons=["completed"])
        limited.pop("theorems")
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.env,clear=True):
            out=Path(d)/"batch.json"
            with patch.object(worker,"readiness",return_value=True),patch.object(worker,"request",return_value=batch),patch.object(worker,"canaries",return_value=self.controls),patch.object(worker,"checked",return_value=limited):
                worker.compile_batch(Path(d),out)
            rows=json.loads(out.read_bytes())
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]["receipt"]["outcome"],"resource_limited")
            self.assertEqual(rows[0]["receipt"]["reasons"],["process_terminated"])
            self.assertEqual(rows[0]["receipt"]["theorems"],[])
            worker.validate_result(rows[0])
            with patch.object(worker,"readiness",return_value=True),patch.object(worker,"request",return_value=batch),patch.object(worker,"canaries",return_value=self.controls),patch.object(worker,"checked",return_value=dict(limited,exit_code=125)):
                worker.compile_batch(Path(d),out)
            self.assertEqual(json.loads(out.read_bytes()),[])
