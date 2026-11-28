import importlib.util
import json
import pathlib
import sys
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "static"))
import eureka_runner as runner

class RunnerTests(unittest.TestCase):
    def test_adapters(self):
        raw = json.dumps(dict(hypothesis="h", method="m", evidence="e", limitations="l"))
        for provider in runner.PROVIDERS:
            with self.subTest(provider=provider):
                payload = ({"content":[{"type":"text","text":raw}]} if provider=="claude"
                    else {"message":{"content":raw}} if provider=="ollama"
                    else {"choices":[{"message":{"content":raw}}]})
                response = MagicMock()
                response.__enter__.return_value.read.return_value = json.dumps(payload).encode()
                with patch.object(runner.urllib.request, "urlopen", return_value=response) as call:
                    result = runner.infer(provider,"test-model","question",1500,"test-secret")
                    self.assertEqual(result["evidence"],"e")
                    self.assertIn(provider,result["limitations"])
                    req = call.call_args.args[0]
                    self.assertNotIn(b"test-secret",req.data)
                    self.assertEqual(req.full_url,runner.PROVIDERS[provider][0])

    def test_invalid_evidence(self):
        response = MagicMock()
        response.__enter__.return_value.read.return_value = json.dumps({"message":{"content":"{}"}}).encode()
        with patch.object(runner.urllib.request,"urlopen",return_value=response):
            with self.assertRaises(ValueError):
                runner.infer("ollama","test","question",1500,None)

if __name__ == "__main__":
    unittest.main()
