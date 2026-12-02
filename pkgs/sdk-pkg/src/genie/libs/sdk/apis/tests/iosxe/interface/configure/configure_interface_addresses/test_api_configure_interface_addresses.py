import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_interface_addresses,
    unconfigure_interface_addresses,
)


class TestInterfaceAddresses(unittest.TestCase):

    def test_configure_ipv4_and_ipv6(self):
        device = Mock()
        configure_interface_addresses(
            device, "GigabitEthernet0/0/0", "192.0.2.1", "255.255.255.0",
            "2001:db8::1/64")
        device.configure.assert_called_once_with([
            "interface GigabitEthernet0/0/0",
            "ip address 192.0.2.1 255.255.255.0",
            "ipv6 address 2001:db8::1/64",
        ])

    def test_unconfigure_selected_family(self):
        device = Mock()
        unconfigure_interface_addresses(
            device, "GigabitEthernet0/0/0", ipv4=False, ipv6=True)
        device.configure.assert_called_once_with([
            "interface GigabitEthernet0/0/0", "no ipv6 address"])


if __name__ == "__main__":
    unittest.main()
