import json, os, shutil, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from tools import lean_pr_check as lc

ROOT = Path(__file__).resolve().parents[1]
LEAN = os.getenv("EUREKA_LEAN") or shutil.which("lean")


class StaticPolicy(unittest.TestCase):
    def test_rejects_holes_axioms_and_code_execution(self):
        for src, why in [("theorem a : 1 = 1 := by sorry", "sorry"), ("axiom x : False\ntheorem a : False := x", "axiom"),
                         ("#eval 1\ntheorem a : True := trivial", "#eval"), ("theorem a : 2+2=4 := by native_decide", "native_decide"),
                         ("import Mathlib\ntheorem a : True := trivial", "Mathlib"), ("macro \"x\" : tactic => `(tactic| sorry)\ntheorem a : True := trivial", "syntax"),
                         ("@[implemented_by f] def g := 1\ntheorem a : True := trivial", "native"), ("def f := 1", "no theorem")]:
            reasons, _ = lc.static_policy(src)
            self.assertTrue(any(why in r for r in reasons), (src, reasons))

    def test_comments_and_strings_ignored(self):
        reasons, names = lc.static_policy('/- sorry -/\n-- axiom\ndef s := "sorry"\ntheorem ok : True := trivial\n')
        self.assertEqual(reasons, [])
        self.assertEqual(names, ["ok"])

    def test_namespaced_theorem_names(self):
        code = "namespace A\nnamespace B\ntheorem t : True := trivial\nend B\nprotected theorem u : True := trivial\nend A\ntheorem _root_.v : True := trivial\nlemma w : True := trivial"
        self.assertEqual(lc.theorem_names(code), ["A.B.t", "A.u", "v", "w"])

    def test_mandatory_isolation_refuses_execution(self):
        with patch.object(lc, "isolated_command", return_value=None), patch.object(lc.subprocess, "run") as run:
            rc, log, isolated, timed_out = lc.compile_file("/fake/lean", "theorem t : True := trivial", ["t"], require_isolation=True)
            self.assertEqual(rc, 1)
            self.assertIn("required network isolation unavailable", log)
            self.assertFalse(isolated)
            self.assertFalse(timed_out)
            run.assert_not_called()

    def test_judge_whitelist(self):
        log = "'t' depends on axioms: [propext, Classical.choice]\n'u' depends on axioms: [sorryAx]\n"
        out, reasons, ax = lc.judge(0, log, ["t", "u"], False)
        self.assertEqual(out, "failed")
        self.assertTrue(any("sorryAx" in r for r in reasons))
        self.assertEqual(lc.judge(0, "'t' does not depend on any axioms\n", ["t"], False)[0], "passed")
        self.assertEqual(lc.judge(0, "'t' does not depend on any axioms\nx.lean:1:0: warning: unused\n", ["t"], False)[0], "failed")
        self.assertEqual(lc.judge(None, "", ["t"], True)[0], "timeout")
        self.assertEqual(lc.judge(0, "", ["t"], False)[0], "failed")  # missing axiom report


@unittest.skipUnless(LEAN, "Lean toolchain not installed (CI installs it in lean-pr-check.yml)")
class WithLean(unittest.TestCase):
    def test_fixtures(self):
        out = tempfile.mkdtemp()
        try:
            for name, expected in [("Valid", "passed"), ("Sorry", "rejected"), ("Axiom", "rejected"), ("Wrong", "failed"), ("Native", "rejected")]:
                r = lc.check(str(ROOT / "tests/lean_fixtures" / (name + ".lean")), LEAN, "test", "local")
                self.assertEqual(r["outcome"], expected, (name, r["reasons"]))
                if expected == "passed":
                    self.assertEqual(r["status"], "kernel_checked_by_ci")
                    self.assertEqual({t["name"] for t in r["theorems"]}, {"Fixture.add_zero_eq", "Fixture.em_fixture"})
                else:
                    self.assertEqual(r["status"], "not_verified")
            self.assertEqual(lc.main([str(ROOT / "tests/lean_fixtures/Valid.lean"), "--lean", LEAN, "--out", out]), 0)
            self.assertEqual(lc.main([str(ROOT / "tests/lean_fixtures/Sorry.lean"), "--lean", LEAN, "--out", out]), 1)
            receipt = json.load(open(os.path.join(out, [f for f in os.listdir(out) if "Valid" in f][0])))
            self.assertEqual(receipt["toolchain"], "leanprover/lean4:v4.19.0")
        finally:
            shutil.rmtree(out)
