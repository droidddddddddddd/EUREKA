import unittest
from unittest.mock import patch
import telegram_delivery
class TelegramDeliveryTests(unittest.TestCase):
    def test_disabled_never_opens_database(self):
        with patch.dict("os.environ",{"DISCOVERY_TELEGRAM_DELIVERY":"false"}),patch("telegram_delivery.db") as db:
            self.assertEqual(telegram_delivery.deliver(),0)
            db.assert_not_called()
