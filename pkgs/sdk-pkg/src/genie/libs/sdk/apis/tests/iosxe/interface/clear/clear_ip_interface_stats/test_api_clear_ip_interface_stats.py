from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.clear import clear_ip_interface_stats


class TestClearIpInterfaceStats(TestCase):

    def test_clear_ip_interface_stats(self):
        device = Mock()

        result = clear_ip_interface_stats(device, 'GigabitEthernet0/0/0.1')

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'clear ip interface GigabitEthernet0/0/0.1 stats')
