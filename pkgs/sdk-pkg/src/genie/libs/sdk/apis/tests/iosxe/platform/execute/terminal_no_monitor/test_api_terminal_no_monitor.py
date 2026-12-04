from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import terminal_no_monitor


class TestTerminalNoMonitor(TestCase):

    def test_terminal_no_monitor(self):
        device = Mock()
        result = terminal_no_monitor(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('terminal no monitor')
