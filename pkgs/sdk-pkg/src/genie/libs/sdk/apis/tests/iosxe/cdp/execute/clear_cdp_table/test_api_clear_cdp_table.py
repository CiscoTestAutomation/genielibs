from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.cdp.execute import clear_cdp_table


class TestClearCdpTable(TestCase):

    def test_clear_cdp_table(self):
        device = Mock()
        result = clear_cdp_table(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('clear cdp table')
