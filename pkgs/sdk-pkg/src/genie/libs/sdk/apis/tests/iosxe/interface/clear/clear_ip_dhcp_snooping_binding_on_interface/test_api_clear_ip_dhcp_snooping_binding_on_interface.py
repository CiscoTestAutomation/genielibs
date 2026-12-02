from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.clear import (
    clear_ip_dhcp_snooping_binding_on_interface,
)


class TestClearIpDhcpSnoopingBindingOnInterface(TestCase):

    def test_clear_ip_dhcp_snooping_binding_on_interface(self):
        device = Mock()
        interface = 'GigabitEthernet1/4/0/14'
        result = clear_ip_dhcp_snooping_binding_on_interface(
            device, interface
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            [f'clear ip dhcp snooping binding interface {interface}']
        )
