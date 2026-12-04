import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    config_smart_save_license_usage,
)


class TestConfigSmartSaveLicenseUsage(TestCase):

    def test_config_smart_save_license_usage(self):
        device = Mock()
        device.execute.return_value = None

        result = config_smart_save_license_usage(
            device,
            "15",
            "test.txt",
        )

        self.assertIsNone(result)
        expected_commands = "license smart save usage day 15 file test.txt"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
