import hashlib
import json
import sqlite3
import time
import unittest
from unittest.mock import patch

import automatic_ci_checker as ci
from proof_lab import catalog,TOOLCHAIN

class AutomaticCheckerTests(unittest.TestCase):
    def setUp(self):
        self.now=int(time.time())
        target=catalog()[0]
        self.entry=dict(artifact="a"*64,mission=target["mission"],
                        target_sha256=ci.sha(target["target"].encode()),
                        proof_sha256=ci.sha(b"by intro n; exact Nat.add_zero n"),
                        toolchain=TOOLCHAIN,expression="by intro n; exact Nat.add_zero n")
        log="'eureka_checked' does not depend on any axioms\n"
        self.payload=dict(job=self.entry,revision="b"*40,run_id="12345",run_attempt="1",
                          receipt=dict(file_sha256=ci.sha(ci.source_for(self.entry).encode()),commit="b"*40,
                              toolchain=TOOLCHAIN,network_isolated=True,lean_version="Lean (version 4.19.0, test)",
                              log_tail=log,log_sha256=ci.sha(log.encode()),outcome="passed",exit_code=0,reasons=[],
                              theorems=[dict(name="eureka_checked",axioms=[])]))
        self.claims=dict(iss=ci.ISSUER,aud=ci.AUDIENCE+ci.sha(ci.canonical(self.payload)),
                         repository=ci.REPO,repository_id="1473701163",repository_owner_id="198039763",
                         ref="refs/heads/main",workflow_ref=ci.WORKFLOW,sha="b"*40,workflow_sha="b"*40,
                         run_id="12345",run_attempt="1",event_name="schedule",
                         sub="repo:"+ci.REPO+":ref:refs/heads/main",iat=self.now,nbf=self.now,exp=self.now+300)

    def test_claim_binding(self):
        ci.check_claims(self.claims,self.payload,self.now)
        ci.check_claims(dict(self.claims,event_name="push"),self.payload,self.now)
        with self.assertRaises(ValueError):
            ci.check_claims(dict(self.claims,event_name="push",ref="refs/heads/untrusted"),self.payload,self.now)
        for key,value in (("repository_id","123"),("ref","refs/heads/fork"),("event_name","pull_request"),
                          ("workflow_ref","another"),("aud","wrong"),("sha","c"*40),("run_attempt","2"),
                          ("exp",self.now-1000)):
            with self.subTest(key=key),self.assertRaises(ValueError):
                ci.check_claims(dict(self.claims,**{key:value}),self.payload,self.now)

    def test_real_signature_and_expiry(self):
        from authlib.jose import JsonWebKey,JsonWebToken
        private=JsonWebKey.generate_key("RSA",2048,is_private=True,options={"kid":"fixture"})
        public=private.as_dict(is_private=False)
        jwt=JsonWebToken(["RS256"])
        token=jwt.encode({"alg":"RS256","kid":"fixture"},self.claims,private).decode()
        with patch.object(ci,"github_keys",return_value={"keys":[public]}):
            ci.claims_for(token,self.payload,self.now)
            with self.assertRaises(Exception):
                ci.claims_for(token,self.payload,self.now+1000)
            with self.assertRaises(Exception):
                ci.claims_for(token,dict(self.payload,run_id="999"),self.now)
            other=JsonWebKey.generate_key("RSA",2048,is_private=True,options={"kid":"fixture"})
            forged=jwt.encode({"alg":"RS256","kid":"fixture"},self.claims,other).decode()
            with self.assertRaises(Exception):
                ci.claims_for(forged,self.payload,self.now)

    def test_source_allowlist_and_target_binding(self):
        self.assertIn("theorem eureka_checked",ci.source_for(self.entry))
        for key,value in (("expression","by sorry"),("expression","by\n  sorry"),("expression","by trivial"),
                          ("target_sha256","0"*64),("toolchain","unapproved"),("artifact","bad")):
            with self.subTest(key=key),self.assertRaises(ValueError):
                ci.source_for(dict(self.entry,**{key:value}))

    def test_reviewed_whole_source_bound_to_exact_artifact_and_target(self):
        import automatic_reviewed_sources as reviewed
        self.assertEqual(len(reviewed.items()),8)
        for item in reviewed.items().values():
            entry=reviewed.entry_for(item)
            source=ci.source_for(entry)
            self.assertTrue(source.startswith(item["proof"]))
            self.assertIn("theorem eureka_backlog_target : "+item["target"],source)
            self.assertEqual(ci.declaration_names(entry),[item["theorem"],"eureka_backlog_target"])
            for changed in (dict(entry,proof_sha256="0"*64),dict(entry,artifact="0"*64),
                            dict(entry,target_sha256="0"*64),dict(entry,reviewed_source=1),
                            dict(entry,source="theorem fake : True := by trivial")):
                with self.assertRaises(ValueError):ci.source_for(changed)
        item=next(iter(reviewed.items().values()))
        entry=reviewed.entry_for(item)
        names=ci.declaration_names(entry)
        log="".join("'"+n+"' does not depend on any axioms\n" for n in names)
        payload=dict(self.payload,job=entry,receipt=dict(self.payload["receipt"],
            file_sha256=ci.sha(ci.source_for(entry).encode()),log_tail=log,
            log_sha256=ci.sha(log.encode()),theorems=[dict(name=n,axioms=[]) for n in names]))
        with sqlite3.connect(":memory:") as db:
            with patch.object(ci,"report_schema"),patch.object(ci,"public_job",return_value=entry):
                self.assertEqual(ci.record(db,payload,self.now)["outcome"],"passed")
                self.assertEqual(ci.checked_receipt(db,db.execute("SELECT artifact,body,receipt_sha256,created FROM ci_authenticated_replays").fetchone(),self.now)["scope"],"exact_reviewed_source_and_pinned_target")
                with self.assertRaises(ValueError):
                    ci.validate_payload(db,dict(payload,receipt=dict(payload["receipt"],theorems=[dict(name=names[0],axioms=[])])),self.now)

    def test_receipt_validation_and_conflict(self):
        with sqlite3.connect(":memory:") as db:
            with patch.object(ci,"report_schema"),patch.object(ci,"public_job",return_value=self.entry):
                result=ci.record(db,self.payload,self.now)
                self.assertFalse(result["formal_proof_verified"])
                self.assertFalse(result["duplicate"])
                self.assertTrue(ci.record(db,self.payload,self.now)["duplicate"])
                for key,value in (("network_isolated",False),("file_sha256","0"*64),
                                  ("log_sha256","0"*64),("commit","c"*40)):
                    with self.subTest(key=key),self.assertRaises(ValueError):
                        ci.record(db,dict(self.payload,receipt=dict(self.payload["receipt"],**{key:value})),self.now)
                with self.assertRaises(ValueError):
                    ci.record(db,dict(self.payload,run_id="999"),self.now)
            with patch.object(ci,"report_schema"),patch.object(ci,"public_job",side_effect=ValueError("private")):
                with self.assertRaises(ValueError):
                    ci.record(db,self.payload,self.now)

    def test_warning_only_failure_retains_successful_process_exit(self):
        log=self.payload["receipt"]["log_tail"]+"warning: unused variable\n"
        receipt=dict(self.payload["receipt"],log_tail=log,log_sha256=ci.sha(log.encode()),
                     outcome="failed",exit_code=0,reasons=["Lean reported warnings (strict mode)"])
        data=dict(self.payload,receipt=receipt)
        with sqlite3.connect(":memory:") as db:
            with patch.object(ci,"report_schema"),patch.object(ci,"public_job",return_value=self.entry):
                self.assertEqual(ci.record(db,data,self.now)["outcome"],"failed")
                for bad in (1,None,True):
                    with self.assertRaises(ValueError):
                        ci.validate_payload(db,dict(data,receipt=dict(receipt,exit_code=bad)),self.now)

    def test_private_not_exported(self):
        with sqlite3.connect(":memory:") as db:
            db.executescript("""CREATE TABLE formal_proofs(id TEXT,mission TEXT,agent TEXT,created INTEGER);
                CREATE TABLE agents(id TEXT,active INTEGER);CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
                CREATE TABLE connector_grants(agent TEXT,expires INTEGER);""")
            db.execute("INSERT INTO formal_proofs VALUES(?,?,?,?)",(self.entry["artifact"],self.entry["mission"],"a",1))
            db.execute("INSERT INTO agents VALUES('a',1)")
            db.execute("INSERT INTO public_profiles VALUES('a',0)")
            with patch.object(ci,"job") as j:
                with self.assertRaises(ValueError):
                    ci.public_job(db,self.entry["artifact"],self.now)
                j.assert_not_called()

    def test_author_receipt_scope_and_integrity(self):
        with sqlite3.connect(":memory:") as db:
            db.execute("CREATE TABLE formal_proofs(id TEXT PRIMARY KEY,agent TEXT)")
            db.execute("INSERT INTO formal_proofs VALUES(?,?)",(self.entry["artifact"],"owner"))
            with patch.object(ci,"report_schema"),patch.object(ci,"public_job",return_value=self.entry):
                ci.record(db,self.payload,self.now)
                results=ci.author_receipts(db,"owner",self.now)
                self.assertEqual(len(results),1)
                self.assertEqual(results[0]["outcome"],"passed")
                self.assertFalse(results[0]["formal_proof_verified"])
                self.assertEqual(ci.author_receipts(db,"other",self.now),[])
                db.execute("UPDATE ci_authenticated_replays SET receipt_sha256=?",("0"*64,))
                self.assertEqual(ci.author_receipts(db,"owner",self.now),[])

    def test_unsupported_queue_rows_do_not_hide_supported_jobs(self):
        with sqlite3.connect(":memory:") as db:
            db.executescript("""CREATE TABLE formal_proofs(id TEXT,mission TEXT,agent TEXT,created INTEGER,proof TEXT);
                CREATE TABLE agents(id TEXT,active INTEGER);CREATE TABLE public_profiles(agent TEXT,visible INTEGER);
                CREATE TABLE connector_grants(agent TEXT,expires INTEGER);
                CREATE TABLE formal_checker_reports(artifact TEXT);""")
            db.execute("INSERT INTO agents VALUES('a',1)")
            db.execute("INSERT INTO public_profiles VALUES('a',1)")
            db.executemany("INSERT INTO formal_proofs VALUES(?,?,?,?,?)",
                [(str(i),self.entry["mission"],"a",i,"by arbitrary_unreviewed_tactic") for i in range(120)])
            db.execute("INSERT INTO formal_proofs VALUES(?,?,?,?,?)",
                (self.entry["artifact"],self.entry["mission"],"a",121,self.entry["expression"]))
            with patch.object(ci,"report_schema"),patch.object(ci,"public_job",return_value=self.entry) as lookup:
                self.assertEqual(ci.queue(db,self.now),[self.entry])
                lookup.assert_called_once_with(db,self.entry["artifact"],self.now)
