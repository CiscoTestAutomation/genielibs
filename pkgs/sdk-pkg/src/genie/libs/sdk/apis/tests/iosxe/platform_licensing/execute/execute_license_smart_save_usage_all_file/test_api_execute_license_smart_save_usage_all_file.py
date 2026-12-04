from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform_licensing.execute import (
    execute_license_smart_save_usage_all_file,
)


class TestExecuteLicenseSmartSaveUsageAllFile(TestCase):

    def test_execute_license_smart_save_usage_all_file(self):
        device = Mock()
        result = execute_license_smart_save_usage_all_file(
            device, 'bootflash:test.txt'
        )

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'license smart save usage all file bootflash:test.txt'
        )
