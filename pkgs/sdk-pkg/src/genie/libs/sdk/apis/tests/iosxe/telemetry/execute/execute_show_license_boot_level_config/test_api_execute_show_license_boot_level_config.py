import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.telemetry.execute import (
    execute_show_license_boot_level_config,
)


class TestExecuteShowLicenseBootLevelConfig(TestCase):

    def test_execute_show_license_boot_level_config(self):
        device = Mock()
        expected_output = (
            "license boot level network-advantage addon dna-advantage"
        )
        device.execute.return_value = expected_output

        result = execute_show_license_boot_level_config(
            device,
        )

        self.assertEqual(result, expected_output)
        expected_commands = "show running-config | i license boot level"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
