from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.management.execute import execute_clear_console


class TestExecuteClearConsole(TestCase):

    def test_execute_clear_console(self):
        device = Mock()
        result = execute_clear_console(device)

        self.assertIsNone(result)
        device.connect.assert_called_once_with(via='telnet', alias='telnet')
        device.execute.assert_called_once_with('clear line 0')
        device.telnet.disconnect.assert_called_once_with()
