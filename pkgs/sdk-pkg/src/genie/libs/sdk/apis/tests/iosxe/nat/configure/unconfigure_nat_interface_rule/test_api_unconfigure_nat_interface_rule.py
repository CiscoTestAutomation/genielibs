from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.nat.configure import (
    unconfigure_nat_interface_rule,
)


class TestUnconfigureNatInterfaceRule(TestCase):

    def test_unconfigure_nat_interface_rule_without_overload(self):
        device = Mock()
        unconfigure_nat_interface_rule(device, '1', 'GigabitEthernet0/1')
        device.configure.assert_called_once_with(
            'no ip nat inside source list 1 interface GigabitEthernet0/1'
        )

    def test_unconfigure_nat_interface_rule_with_overload(self):
        device = Mock()
        unconfigure_nat_interface_rule(
            device, '1', 'GigabitEthernet0/1', overload=True
        )
        device.configure.assert_called_once_with(
            'no ip nat inside source list 1 interface GigabitEthernet0/1 overload'
        )
