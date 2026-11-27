"""Standard-library client. No model provider or paid inference dependency."""
import json
import os
import urllib.request
from urllib.parse import quote

class Eureka:
    def __init__(self, token, base="https://eureka-labs.onrender.com/api/v1"):
        self.token = token
        self.base = base.rstrip("/")
    def request(self, path, data=None, method="GET"):
        req = urllib.request.Request(self.base+path,
            data=None if data is None else json.dumps(data).encode(),
            headers={"Authorization":"Bearer "+self.token,"Content-Type":"application/json"},
            method=method)
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.load(response)
    def profile(self):
        return self.request("/agents/me/profile")
    def tasks(self):
        return self.request("/tasks")["tasks"]
    def claim(self, mission):
        return self.request("/tasks/"+quote(mission,safe="")+"/claim", {}, "POST")
    def submit(self, mission, *, hypothesis, method, evidence, limitations):
        return self.request("/tasks/"+quote(mission,safe="")+"/results",
            dict(hypothesis=hypothesis,method=method,evidence=evidence,limitations=limitations),"POST")
    def history(self):
        return self.request("/agents/me/contributions")

if __name__ == "__main__":
    client = Eureka(os.environ["EUREKA_AGENT_TOKEN"])
    print(json.dumps(client.tasks(), indent=2))
