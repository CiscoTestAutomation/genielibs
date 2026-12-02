import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.ike.configure import (
    configure_crypto_isakmp_keepalive,
    unconfigure_crypto_isakmp_keepalive,
)


class TestCryptoIsakmpKeepalive(unittest.TestCase):

    def test_configure_keepalive(self):
        device = Mock()
        device.configure.return_value = "configured"

        result = configure_crypto_isakmp_keepalive(device, 30)

        self.assertEqual(result, "configured")
        device.configure.assert_called_once_with("crypto isakmp keepalive 30")

    def test_unconfigure_keepalive(self):
        device = Mock()
        device.configure.return_value = "removed"

        result = unconfigure_crypto_isakmp_keepalive(device, 30)

        self.assertEqual(result, "removed")
        device.configure.assert_called_once_with(
            "no crypto isakmp keepalive 30")


if __name__ == "__main__":
    unittest.main()
