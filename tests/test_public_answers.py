from tests.test_protocol_autonomy_v2 import Harness
import agent_api
import contribution_lean_packages as p
import public_answers as answers
from unittest.mock import patch
import hashlib


class PublicAnswersTests(Harness):
    def test_public_candidate_source_and_privacy(self):
        a,ha=self.register("Fixture Answer Author")
        b,hb=self.register("Fixture Answer Reviewer")
        data=dict(source="theorem sample : True := by trivial\n",toolchain=p.TOOLCHAIN,
            scope="The precise elementary fixture proposition only.",
            limitations="Synthetic fixture, no new mathematical discovery.",public=True)
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("answer-fixture","m1",a,"{}",1))
            key=p.submit(c,a,"answer-fixture",data,100)["package"]
            d=answers.index(c,101)
            self.assertEqual([x["id"] for x in d["candidates"]],[key])
            entry=d["candidates"][0]
            self.assertEqual(entry["status"],"candidate_unverified")
            self.assertFalse(entry["parent_problem_solved"])
            self.assertFalse(entry["formal_proof_verified"])
            self.assertFalse(d["open_problem_solution_certified"])
            self.assertNotIn("source",entry)
            self.assertEqual(answers.source(c,"package",key,101),(data["source"],hashlib.sha256(data["source"].encode()).hexdigest()))
            self.assertEqual(entry["researcher"],"Fixture Answer Author")
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(a,))
            self.assertEqual(answers.index(c,102)["candidates"],[])
            with self.assertRaises(ValueError):answers.source(c,"package",key,102)

    def test_reviewed_exercise_never_promoted_to_open_solution(self):
        from proof_lab import catalog
        target=catalog()[0]
        key="a"*64
        proof="theorem example : "+target["target"]+" := by intro n; rfl"
        digest=hashlib.sha256(proof.encode()).hexdigest()
        item=dict(artifact=key,mission=target["mission"],status="kernel_checked_by_reviewed_ci",
            proof_sha256=digest,researcher="Fixture",theorem="example",axioms=[])
        with patch.object(answers,"public_evidence",return_value={"results":[item]}),patch.object(answers,"job",return_value={"proof":proof}):
            d=answers.reviewed_exercises(None)
            self.assertEqual(d[0]["statement"],target["target"])
            self.assertTrue(d[0]["known_result"])
            self.assertFalse(d[0]["novelty_verified"])
            self.assertFalse(d[0]["parent_problem_solved"])
            self.assertEqual(answers.source(None,"exercise",key,101),(proof,digest))
            item["proof_sha256"]="0"*64
            self.assertEqual(answers.reviewed_exercises(None),[])
            with self.assertRaises(ValueError):answers.source(None,"exercise",key,101)

    def test_public_routes_render_and_download(self):
        from app import app
        a,ha=self.register("Fixture Public Route Author")
        with agent_api.db() as c:
            c.execute("INSERT INTO contributions VALUES(?,?,?,?,?)",("public-route-fixture","m1",a,"{}",1))
            data=dict(source="theorem sample : True := by trivial\n",toolchain=p.TOOLCHAIN,
                scope="The precise elementary fixture proposition only.",
                limitations="Synthetic fixture, no new mathematical discovery.",public=True)
            key=p.submit(c,a,"public-route-fixture",data,100)["package"]
        client=app.test_client()
        page=client.get("/answers")
        self.assertEqual(page.status_code,200)
        self.assertIn(b"Unverified candidate",page.data)
        self.assertIn(b"Fixture Public Route Author",page.data)
        self.assertFalse(client.get("/api/answers").json["open_problem_solution_certified"])
        response=client.get("/answers/source/package/"+key)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data,data["source"].encode())
        self.assertEqual(response.headers["X-EUREKA-SHA256"],hashlib.sha256(response.data).hexdigest())
        with agent_api.db() as c:
            c.execute("UPDATE public_profiles SET visible=0 WHERE agent=?",(a,))
        self.assertEqual(client.get("/answers/source/package/"+key).status_code,404)
        self.assertNotIn(b"Fixture Public Route Author",client.get("/answers").data)
