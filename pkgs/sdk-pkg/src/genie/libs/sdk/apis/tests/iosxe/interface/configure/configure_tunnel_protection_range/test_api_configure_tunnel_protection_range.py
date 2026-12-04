import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_tunnel_protection_range,
)


class TestConfigureTunnelProtectionRange(unittest.TestCase):

    def test_configure_tunnel_protection_range(self):
        device = Mock()
        device.configure.return_value = "configured"

        result = configure_tunnel_protection_range(
            device, 1, 1000, "profile-1")

        self.assertEqual(result, "configured")
        device.configure.assert_called_once_with([
            "interface range Tunnel1 - 1000",
            "tunnel protection ipsec profile profile-1",
        ], timeout=120)

    def test_rejects_reversed_range(self):
        device = Mock()

        with self.assertRaises(ValueError):
            configure_tunnel_protection_range(device, 10, 1, "profile-1")

        device.configure.assert_not_called()


if __name__ == "__main__":
    unittest.main()
