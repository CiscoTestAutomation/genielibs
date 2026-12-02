import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.telemetry.execute import (
    execute_license_smart_sync_all,
)


class TestExecuteLicenseSmartSyncAll(TestCase):

    def test_execute_license_smart_sync_all(self):
        device = Mock()
        expected_output = ""
        device.execute.return_value = expected_output

        result = execute_license_smart_sync_all(
            device,
        )

        self.assertEqual(result, expected_output)
        expected_commands = "license smart sync all"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
