from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.flow.execute import (
    execute_monitor_capture_start_capture_filter,
)


class TestExecuteMonitorCaptureStartCaptureFilter(TestCase):

    def test_execute_monitor_capture_start_capture_filter(self):
        device = Mock()
        result = execute_monitor_capture_start_capture_filter(
            device, 'test', 'ANY'
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'monitor capture test start capture-filter ANY'
        )
