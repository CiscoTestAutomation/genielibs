from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.clear import clear_interface_range


class TestClearInterfaceRange(TestCase):

    def test_clear_interface_range(self):
        device = Mock()
        result = clear_interface_range(device, 'Loopback', '10-500')

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            [
                'default interface range Loopback 10-500',
                'no interface range Loopback 10-500',
            ]
        )
