from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    execute_license_smart_save_usage_unreported_file,
)


class TestExecuteLicenseSmartSaveUsageUnreportedFile(TestCase):

    def test_execute_license_smart_save_usage_unreported_file(self):
        device = Mock()
        result = execute_license_smart_save_usage_unreported_file(
            device, 'bootflash:test.txt'
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'license smart save usage unreported file bootflash:test.txt'
        )
