from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    unconfigure_interface_ipv6_addresses,
)


class TestUnconfigureInterfaceIpv6Addresses(TestCase):

    def test_unconfigure_interface_ipv6_addresses(self):
        device = Mock()

        unconfigure_interface_ipv6_addresses(device, 'GigabitEthernet0/0/0')

        device.configure.assert_called_once_with([
            'interface GigabitEthernet0/0/0',
            'no ipv6 address',
        ])
