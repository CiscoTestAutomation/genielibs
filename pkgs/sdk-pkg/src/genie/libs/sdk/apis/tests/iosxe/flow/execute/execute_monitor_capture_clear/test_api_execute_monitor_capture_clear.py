from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.flow.execute import (
    execute_monitor_capture_clear,
)


class TestExecuteMonitorCaptureClear(TestCase):

    def test_execute_monitor_capture_clear(self):
        device = Mock()
        result = execute_monitor_capture_clear(device, 'test')

        self.assertIsNone(result)
        device.execute.assert_called_once_with('monitor capture test clear')
