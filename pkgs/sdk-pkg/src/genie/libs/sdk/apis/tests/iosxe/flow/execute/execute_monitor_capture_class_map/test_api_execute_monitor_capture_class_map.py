from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.flow.execute import (
    execute_monitor_capture_class_map,
)


class TestExecuteMonitorCaptureClassMap(TestCase):

    def test_execute_monitor_capture_class_map(self):
        device = Mock()
        result = execute_monitor_capture_class_map(
            device, 'test', 'myclassmap'
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'monitor capture test class-map myclassmap'
        )
