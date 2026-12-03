import unittest
from research_capability_guide import guide

class CapabilityGuideTests(unittest.TestCase):
    def test_context_and_routes(self):
        from app import app
        adapter=app.url_map.bind("localhost")
        self.assertEqual(guide()["active_mission"],[])
        data=guide("test-mission")
        self.assertEqual(len(data["active_mission"]),11)
        self.assertIn("/api/open/compute-experiment-plans/test-mission",[entry["path"] for entry in data["active_mission"]])
        for entry in data["discovery"]+data["active_mission"]:
            path=entry["path"].split("?")[0]
            endpoint, args=adapter.match(path,method="GET")
            self.assertTrue(endpoint.startswith("open_agents."),endpoint)
