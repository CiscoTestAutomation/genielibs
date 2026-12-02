from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    clear_ip_mfib_counters,
)


class TestClearIpMfibCounters(TestCase):

    def test_clear_ip_mfib_counters(self):
        device = Mock()
        result = clear_ip_mfib_counters(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('clear ip mfib counters')
