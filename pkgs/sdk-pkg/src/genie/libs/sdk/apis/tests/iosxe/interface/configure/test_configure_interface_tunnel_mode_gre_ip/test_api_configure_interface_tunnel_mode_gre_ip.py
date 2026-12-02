from unittest import TestCase
from unittest.mock import Mock
from genie.libs.sdk.apis.iosxe.interface.configure import configure_interface_tunnel_mode_gre_ip


class TestConfigureInterfaceTunnelModeGreIp(TestCase):

    def test_configure_interface_tunnel_mode_gre_ip(self):
        self.device = Mock()
        tunnel_name = 'Tunnel10'

        configure_interface_tunnel_mode_gre_ip(self.device, tunnel_name=tunnel_name)

        expected_commands = [
            f'interface {tunnel_name}',
            'tunnel mode gre ip'
        ]
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (expected_commands,)
        )
