import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.gdoi.clear import clear_crypto_gdoi


class TestClearCryptoGdoi(unittest.TestCase):

    def test_clear_crypto_gdoi(self):
        device = Mock()

        result = clear_crypto_gdoi(device)

        self.assertIsNone(result)
        device.execute.assert_called_once()
        args, kwargs = device.execute.call_args
        self.assertEqual(args[0], "clear crypto gdoi")
        self.assertEqual(kwargs["timeout"], 60)
        self.assertTrue(kwargs["reply"])

    def test_clear_crypto_gdoi_timeout(self):
        device = Mock()

        clear_crypto_gdoi(device, timeout=90)

        self.assertEqual(device.execute.call_args.kwargs["timeout"], 90)


if __name__ == "__main__":
    unittest.main()
