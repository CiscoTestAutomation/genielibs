from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.flow.execute import (
    execute_monitor_capture_vlan_in_match_any,
)


class TestExecuteMonitorCaptureVlanInMatchAny(TestCase):

    def test_execute_monitor_capture_vlan_in_match_any(self):
        device = Mock()
        result = execute_monitor_capture_vlan_in_match_any(
            device, 'test', 33
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'monitor capture test vlan 33 in match any'
        )
