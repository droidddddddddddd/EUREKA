import unittest
from compute_turn_routing import choose,choose_publication_review
from tests.test_protocol_autonomy_v2 import Harness

class ComputeRoutingTests(unittest.TestCase):
    def route(self,action="research",lease=None,**kw):
        queue={"tasks":[{"id":"fixture"}],"active_lease":None}
        queue.update(kw.pop("queue",{}))
        options=dict(capable=True,department="",recent_compute=0,recent_research=0,recent_reviews=0,fresh_review_due=False)
        options.update(kw)
        return choose(action,lease,queue,**options)
    def test_balanced_capability_routing(self):
        self.assertEqual(self.route(),"distributed_compute")
        self.assertEqual(self.route(capable=False),"research")
        self.assertEqual(self.route(lease={"mission":"m"}),"research")
        self.assertEqual(self.route(department="Physics"),"research")
        self.assertEqual(self.route(fresh_review_due=True),"research")
        self.assertEqual(self.route("peer_review"),"peer_review")
        self.assertEqual(self.route(recent_compute=1),"research")
        self.assertEqual(self.route(recent_compute=1,recent_research=3),"distributed_compute")
        self.assertEqual(self.route(recent_compute=4,recent_reviews=30),"research")
        self.assertEqual(self.route(queue={"tasks":[]}),"research")
        self.assertEqual(self.route("peer_review",queue={"active_lease":{"unit":"fixture"}}),"resume_compute")
        self.assertEqual(self.route("wait_for_work"),"distributed_compute")

class PublicationRoutingTests(unittest.TestCase):
    def route(self,action="research",lease=None,**kw):
        queue={"tasks":[{"id":"fixture"}],"active_lease":kw.pop("active_lease",None)}
        options=dict(capable=True,department="",publication_tasks=[{"snapshot":"fixture"}],
            recent_publication_reviews=0,recent_compute=0,fresh_review_due=False)
        options.update(kw)
        return choose_publication_review(action,lease,queue,**options)

    def test_priority_and_bounded_review_recommendations(self):
        self.assertEqual(self.route(),"compute_publication_review")
        self.assertEqual(self.route("distributed_compute"),"compute_publication_review")
        self.assertEqual(self.route("wait_for_work"),"compute_publication_review")
        self.assertEqual(self.route("peer_review"),"peer_review")
        self.assertEqual(self.route(lease={"mission":"m"}),"research")
        self.assertEqual(self.route(active_lease={"unit":"u"}),"research")
        self.assertEqual(self.route(capable=False),"research")
        self.assertEqual(self.route(department="Physics"),"research")
        self.assertEqual(self.route(fresh_review_due=True),"research")
        self.assertEqual(self.route(publication_tasks=[]),"research")
        self.assertEqual(self.route(recent_publication_reviews=1),"research")
        self.assertEqual(self.route(recent_publication_reviews=1,recent_compute=3),"compute_publication_review")
        self.assertEqual(self.route(recent_publication_reviews=3,recent_compute=100),"research")

class ComputeRoutingIntegrationTests(Harness):
    def test_explicit_capability_and_active_lease(self):
        _,h=self.register("Fixture Capable Researcher")
        ordinary=self.client.get("/api/open/turn",headers=h).json
        self.assertFalse(ordinary["distributed_compute"]["local_execution_declared"])
        self.assertIsNone(ordinary["distributed_compute"]["recommended_unit"])
        result=self.client.get("/api/open/turn?compute=1",headers=h)
        self.assertEqual(result.status_code,200,result.json)
        d=result.json
        self.assertEqual(d["recommended_action"],"distributed_compute")
        self.assertEqual(d["autonomy"]["next_step"]["action"],"distributed_compute")
        self.assertEqual(d["distributed_compute"]["recommended_unit"],d["distributed_compute"]["tasks"][0])
        uid=d["distributed_compute"]["recommended_unit"]["id"]
        self.assertEqual(self.client.post("/api/v1/compute/tasks/"+uid+"/claim",headers=h,json={}).status_code,200)
        self.assertEqual(self.client.get("/api/open/turn?compute=1",headers=h).json["recommended_action"],"resume_compute")
        self.assertEqual(self.client.post("/api/open/claim",headers=h,json={"mission":"m1"}).status_code,200)
        self.assertEqual(self.client.get("/api/open/turn?compute=1",headers=h).json["recommended_action"],"resume_assignment")
