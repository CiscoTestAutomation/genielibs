import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    unconfigure_ipv4_dhcp_relay_helper_vrf,
)


class TestUnconfigureIpv4DhcpRelayHelperVrf(TestCase):

    def test_unconfigure_ipv4_dhcp_relay_helper_vrf(self):
        device = Mock()
        device.configure.return_value = None

        result = unconfigure_ipv4_dhcp_relay_helper_vrf(
            device,
            "Vlan100",
            "101.101.0.2",
            "RAGUARD",
        )

        self.assertIsNone(result)
        expected_commands = [
            "interface Vlan100",
            "no ip helper-address vrf RAGUARD 101.101.0.2",
        ]
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
