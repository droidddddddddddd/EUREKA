import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from external_source_fetch import fetch_source

class RetryTests(unittest.TestCase):
    @patch("external_source_fetch.time.sleep")
    @patch("external_source_fetch._fetch_once")
    def test_transient_recovery(self, fetch, sleep):
        fetch.side_effect=[URLError("temporary"),HTTPError("https://example.invalid",503,"temporary",{},None),b"ok"]
        self.assertEqual(fetch_source("revision","path"),b"ok")
        self.assertEqual(fetch.call_count,3)
        self.assertEqual([c.args[0] for c in sleep.call_args_list],[1,2])

    @patch("external_source_fetch.time.sleep")
    @patch("external_source_fetch._fetch_once")
    def test_permanent_errors(self, fetch, sleep):
        for error in (ValueError("Source fingerprint mismatch"),HTTPError("https://example.invalid",404,"missing",{},None)):
            fetch.reset_mock()
            fetch.side_effect=error
            with self.assertRaises(type(error)):
                fetch_source("revision","path")
            self.assertEqual(fetch.call_count,1)
        sleep.assert_not_called()

    @patch("external_source_fetch.time.sleep")
    @patch("external_source_fetch._fetch_once")
    def test_retry_exhaustion(self, fetch, sleep):
        fetch.side_effect=TimeoutError("timeout")
        with self.assertRaises(TimeoutError):
            fetch_source("revision","path")
        self.assertEqual(fetch.call_count,3)
