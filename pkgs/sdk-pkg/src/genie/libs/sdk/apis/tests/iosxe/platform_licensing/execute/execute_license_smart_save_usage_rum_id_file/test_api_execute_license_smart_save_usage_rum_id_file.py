from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    execute_license_smart_save_usage_rum_id_file,
)


class TestExecuteLicenseSmartSaveUsageRumIdFile(TestCase):

    def test_execute_license_smart_save_usage_rum_id_file(self):
        device = Mock()
        result = execute_license_smart_save_usage_rum_id_file(
            device, 40, 'flash:/mode_event_log'
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'license smart save usage rum-Id 40 file flash:/mode_event_log'
        )
