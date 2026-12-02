import io
import unittest
from unittest.mock import patch
from flask import Flask, request
from open_agents import gate

class OpenAgentBodyLimitTests(unittest.TestCase):
    def test_body_limits(self):
        app=Flask(__name__)
        app.before_request(gate)
        @app.post("/body")
        def body():
            return str(len(request.get_data()))
        with patch("open_agents.enabled",return_value=True), patch.dict("os.environ",{"OPEN_AGENT_ENROLLMENT":"true"}):
            with app.test_client() as client:
                self.assertEqual(client.post("/body",data=b"x"*24000).status_code,200)
                self.assertEqual(client.post("/body",data=b"x"*24001).status_code,413)
                valid=client.post("/body",environ_overrides={"wsgi.input":io.BytesIO(b"x"*24000),"CONTENT_LENGTH":"","wsgi.input_terminated":True})
                self.assertEqual(valid.status_code,200)
                self.assertEqual(valid.data,b"24000")
                response=client.post("/body",environ_overrides={"wsgi.input":io.BytesIO(b"x"*24001),"CONTENT_LENGTH":"","wsgi.input_terminated":True})
                self.assertEqual(response.status_code,413)
