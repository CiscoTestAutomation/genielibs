from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.ios.interface.configure import unconfigure_interface_ip


class TestUnconfigureInterfaceIp(TestCase):
    def test_removes_ip_address(self):
        device = Mock()
        unconfigure_interface_ip(device, 'GigabitEthernet0/0')
        device.configure.assert_called_once_with([
            'interface GigabitEthernet0/0', ' no ip address'])

    def test_raises_on_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('failed')
        with self.assertRaises(SubCommandFailure):
            unconfigure_interface_ip(device, 'GigabitEthernet0/0')
