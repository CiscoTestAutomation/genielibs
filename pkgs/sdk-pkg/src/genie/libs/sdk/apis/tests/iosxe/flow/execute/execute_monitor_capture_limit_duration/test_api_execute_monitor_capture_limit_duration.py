from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.flow.execute import (
    execute_monitor_capture_limit_duration,
)


class TestExecuteMonitorCaptureLimitDuration(TestCase):

    def test_execute_monitor_capture_limit_duration(self):
        device = Mock()
        result = execute_monitor_capture_limit_duration(device, 'test', 40)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'monitor capture test limit duration 40'
        )
