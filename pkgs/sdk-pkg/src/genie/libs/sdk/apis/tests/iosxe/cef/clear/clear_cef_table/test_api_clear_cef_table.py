from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.cef.clear import clear_cef_table


class TestClearCefTable(TestCase):

    def test_clear_cef_table_defaults_to_ipv4(self):
        device = Mock()

        result = clear_cef_table(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('clear cef table ipv4')

    def test_clear_cef_table_ipv6(self):
        device = Mock()

        clear_cef_table(device, 'IPv6')

        device.execute.assert_called_once_with('clear cef table ipv6')

    def test_clear_cef_table_rejects_invalid_address_family(self):
        with self.assertRaises(ValueError):
            clear_cef_table(Mock(), 'ip')
