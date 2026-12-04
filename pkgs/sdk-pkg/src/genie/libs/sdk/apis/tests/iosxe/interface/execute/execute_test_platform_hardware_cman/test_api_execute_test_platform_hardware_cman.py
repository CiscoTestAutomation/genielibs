import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.execute import (
    execute_test_platform_hardware_cman,
)


class TestExecuteTestPlatformHardwareCman(TestCase):

    def test_execute_test_platform_hardware_cman(self):
        device = Mock()
        device.execute.return_value = None

        result = execute_test_platform_hardware_cman(
            device,
            "cman-thermal",
            "active",
            "R0",
            "temperature",
            "fake",
            "on",
            None,
            0,
        )

        self.assertIsNone(result)
        expected_commands = (
            "test  platform hardware  cman-thermal switch active R0 "
            "temperature fake on"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
