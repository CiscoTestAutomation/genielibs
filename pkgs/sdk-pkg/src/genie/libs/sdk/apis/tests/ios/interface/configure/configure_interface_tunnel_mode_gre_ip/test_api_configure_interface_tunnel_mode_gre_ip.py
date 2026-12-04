from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.ios.interface.configure import configure_interface_tunnel_mode_gre_ip


class TestConfigureTunnelGreIp(TestCase):
    def test_configures_tunnel_mode(self):
        device = Mock()
        configure_interface_tunnel_mode_gre_ip(device, 'Tunnel0')
        device.configure.assert_called_once_with([
            'interface Tunnel0', ' tunnel mode gre ip'])

    def test_raises_on_failure(self):
        device = Mock()
        device.configure.side_effect = SubCommandFailure('failed')
        with self.assertRaises(SubCommandFailure):
            configure_interface_tunnel_mode_gre_ip(device, 'Tunnel0')
