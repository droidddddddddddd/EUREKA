import copy
import json
import unittest
from pathlib import Path
from tools.check_core_backlog import source_for
from tools.lean_pr_check import static_policy


class CoreBacklogTests(unittest.TestCase):
    def setUp(self):
        p=Path(__file__).resolve().parents[1]/"proofs/backlog/CoreBacklog20261202.json"
        self.items=json.loads(p.read_text(encoding="utf-8"))["items"]
    def test_reviewed_artifacts_exact_source_and_target(self):
        self.assertEqual(len(self.items),19)
        self.assertEqual(len({i["artifact"] for i in self.items}),19)
        for item in self.items:
            source=source_for(item)
            self.assertTrue(source.startswith(item["proof"]))
            self.assertTrue(source.endswith("theorem eureka_backlog_target : "+item["target"]+" := "+item["theorem"]+"\n"))
            reasons,names=static_policy(source)
            if item["negative_control"]:
                self.assertTrue(any("proof hole" in r for r in reasons))
            else:
                self.assertEqual(reasons,[],item["artifact"])
            self.assertEqual(names,[item["theorem"],"eureka_backlog_target"])
    def test_changed_target_proof_hash_or_toolchain_rejected(self):
        for k,v in (("target","True"),("target_sha256","0"*64),("proof","by trivial"),("proof_sha256","0"*64),("toolchain","other"),("theorem","eureka_backlog_target")):
            with self.subTest(k=k),self.assertRaises(ValueError):
                source_for(dict(self.items[0],**{k:v}))
