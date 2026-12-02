import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_platform_virtualization,
)


class TestExecutePlatformVirtualization(TestCase):

    def test_execute_platform_virtualization(self):
        device = Mock()
        expected_output = (
            " Rom-monitor variable ENABLE_VTX has already been set."
        )
        device.execute.return_value = expected_output

        result = execute_platform_virtualization(
            device,
            "RP",
            "active",
        )

        self.assertEqual(result, expected_output)
        expected_commands = (
            "set platform hardware rom-monitor virtualization RP active"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
