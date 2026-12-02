import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.ipv6.configure import (
    configure_ipv6_neighbor,
    unconfigure_ipv6_neighbor,
)


class TestIpv6NeighborConfiguration(unittest.TestCase):

    def test_configure_ipv6_neighbor(self):
        device = Mock()

        result = configure_ipv6_neighbor(
            device, "2001:db8::10", "GigabitEthernet0/0/0", "0011.2233.4455")

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            "ipv6 neighbor 2001:db8::10 GigabitEthernet0/0/0 0011.2233.4455")

    def test_unconfigure_ipv6_neighbor(self):
        device = Mock()

        result = unconfigure_ipv6_neighbor(
            device, "2001:db8::10", "GigabitEthernet0/0/0", "0011.2233.4455")

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            "no ipv6 neighbor 2001:db8::10 GigabitEthernet0/0/0 0011.2233.4455")


if __name__ == "__main__":
    unittest.main()
