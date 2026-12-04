import json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from tools import automatic_research_mathlib_client as worker
import research_mathlib_ci as m

class MathlibWorkerTests(unittest.TestCase):
    def setUp(self):
        self.env=dict(GITHUB_SHA="a"*40,GITHUB_RUN_ID="100",GITHUB_RUN_ATTEMPT="1")
        self.j=m.JOB
        compiled=m.validate_job(self.j,m.SOURCE)
        name=self.j["declarations"][0]
        log="'"+name+"' does not depend on any axioms\n"
        self.r=dict(source_sha256=self.j["source_sha256"],compiled_source_sha256=m.sha(compiled.encode()),
            toolchain=m.TOOLCHAIN,mathlib_revision=m.MATHLIB_REVISION,dependency_lock_sha256=m.LOCK_SHA,
            image=m.IMAGE,exit_code=0,log=log,log_sha256=m.sha(log.encode()),outcome="passed",reasons=[],
            theorems=[dict(name=name,axioms=[])],formal_proof_verified=False,parent_problem_solved=False,novelty_verified=False)
        self.row=dict(job=self.j,receipt=self.r,revision="a"*40,run_id="100",run_attempt="1")
    def test_empty_batch_never_compiles_or_requests_identity(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.env,clear=True):
            out=Path(d)/"batch.json"
            with patch.object(worker,"readiness",return_value=False),patch.object(worker,"controls") as c,patch.object(worker,"request") as req:
                worker.compile_batch(Path(d),Path(d),"",out)
                self.assertEqual(json.loads(out.read_bytes()),[])
                worker.publish(out)
                c.assert_not_called();req.assert_not_called()
    def test_calibration_compile_and_publish_separate(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.env,clear=True):
            out=Path(d)/"batch.json"
            control=dict(isolation_probe_passed=True,results=[dict(outcome="passed",expected="passed")])
            with patch.object(worker,"controls",return_value=control),patch.object(worker,"checked",return_value=self.r):
                worker.compile_batch(Path(d),Path(d),"",out,calibrate=True)
                self.assertEqual(json.loads(out.read_bytes()),[self.row])
            ack=dict(status="calibration_authenticated",package=self.j["package"],receipt_sha256=m.sha(m.canonical(self.row)),outcome="passed",calibration_only=True)
            with patch.dict(os.environ,dict(ACTIONS_ID_TOKEN_REQUEST_URL="https://pipelines.actions.githubusercontent.com/token",ACTIONS_ID_TOKEN_REQUEST_TOKEN="fixture")),patch.object(worker,"request",side_effect=[dict(calibration_only=True),dict(value="fixture-token"),ack]) as req,patch.object(worker,"checked") as check:
                worker.publish(out)
                self.assertEqual(req.call_count,3)
                self.assertEqual(req.call_args_list[2].args[2],m.canonical(self.row))
                check.assert_not_called()
                with self.assertRaises(ValueError):worker.compile_batch(Path(d),Path(d),"",out,calibrate=True)
    def test_tampering_never_requests_identity(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.env,clear=True):
            out=Path(d)/"batch.json"
            for row in (dict(self.row,run_id="999"),dict(self.row,receipt=dict(self.r,mathlib_revision="0"*40)),
                        dict(self.row,receipt=dict(self.r,formal_proof_verified=True)),dict(self.row,receipt=dict(self.r,log="changed"))):
                out.write_bytes(m.canonical([row]))
                with patch.object(worker,"request") as req:
                    with self.assertRaises(ValueError):worker.publish(out)
                    req.assert_not_called()

    def test_resource_diagnostic_worker_envelope(self):
        j=dict(m.JOB,package="b"*64,contribution="c",mission="m")
        receipt=dict(self.r,outcome="resource_limited",exit_code=137,reasons=["process_terminated"],theorems=[])
        row=dict(self.row,job=j,receipt=receipt)
        control=dict(isolation_probe_passed=True,results=[dict(outcome="passed",expected="passed")])
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,self.env,clear=True):
            out=Path(d)/"batch.json"
            with patch.object(worker,"jobs",return_value=[dict(job=j,source=m.SOURCE)]),patch.object(worker,"controls",return_value=control),patch.object(worker,"checked",return_value=receipt):
                worker.compile_batch(Path(d),Path(d),"",out)
            self.assertEqual(json.loads(out.read_bytes()),[row])
            worker.validate_result(row)
            with self.assertRaises(ValueError):worker.validate_result(dict(row,receipt=dict(receipt,exit_code=0)))
            with self.assertRaises(ValueError):worker.validate_result(dict(self.row,receipt=receipt))
