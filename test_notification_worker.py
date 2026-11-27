import unittest
from unittest.mock import patch
import notification_worker
class NotificationWorkerTests(unittest.TestCase):
    def test_channel_isolation(self):
        with patch("notification_worker.notification_delivery.deliver",side_effect=RuntimeError("secret")),patch("notification_worker.telegram_delivery.deliver",return_value=2):
            result=notification_worker.run()
            self.assertFalse(result["email"]["ok"])
            self.assertEqual(result["telegram"],{"attempted":2,"ok":True})
