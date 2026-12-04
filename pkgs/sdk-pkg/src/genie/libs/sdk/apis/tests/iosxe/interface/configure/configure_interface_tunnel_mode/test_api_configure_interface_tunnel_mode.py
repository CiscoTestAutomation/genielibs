import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_interface_tunnel_mode,
)


class TestConfigureInterfaceTunnelMode(TestCase):

    def test_configure_interface_tunnel_mode(self):
        device = Mock()
        device.state_machine.current_state = "enable"

        result = configure_interface_tunnel_mode(
            device, "Tunnel1", "ipv6"
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            ["interface Tunnel1", "tunnel mode ipv6"]
        )


if __name__ == "__main__":
    unittest.main()
