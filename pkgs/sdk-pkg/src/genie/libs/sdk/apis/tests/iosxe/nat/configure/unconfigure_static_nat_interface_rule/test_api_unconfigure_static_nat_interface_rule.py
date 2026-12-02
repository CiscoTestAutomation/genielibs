from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.iosxe.nat.configure import unconfigure_static_nat_interface_rule

class TestUnconfigureStaticNatInterfaceRule(TestCase):
    def test_remove_rule(self):
        device = Mock()
        unconfigure_static_nat_interface_rule(device, '10.0.0.1', 'GigabitEthernet0/1')
        device.configure.assert_called_once_with('no ip nat inside source static 10.0.0.1 interface GigabitEthernet0/1')

    def test_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('error')
        with self.assertRaises(SubCommandFailure):
            unconfigure_static_nat_interface_rule(device, '10.0.0.1', 'GigabitEthernet0/1')
