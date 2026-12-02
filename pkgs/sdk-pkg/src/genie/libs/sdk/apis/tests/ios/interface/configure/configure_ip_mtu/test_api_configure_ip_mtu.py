from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.ios.interface.configure import configure_ip_mtu


class TestConfigureIpMtu(TestCase):
    def test_configures_ip_mtu(self):
        device = Mock()
        configure_ip_mtu(device, 'GigabitEthernet0/0', 68)
        device.configure.assert_called_once_with([
            'interface GigabitEthernet0/0', ' ip mtu 68'])

    def test_raises_on_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('failed')
        with self.assertRaises(SubCommandFailure):
            configure_ip_mtu(device, 'GigabitEthernet0/0', 68)
