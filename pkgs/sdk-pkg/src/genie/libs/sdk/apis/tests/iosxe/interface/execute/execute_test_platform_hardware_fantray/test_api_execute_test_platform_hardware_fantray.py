import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.execute import (
    execute_test_platform_hardware_fantray,
)


class TestExecuteTestPlatformHardwareFantray(TestCase):

    def test_execute_test_platform_hardware_fantray(self):
        device = Mock()
        expected_output = (
            "Fantray speed(RPM)\r\n"
            "Row  Fan1   | Fan2   | Fan3   | Throttle | Interrupt Source\r\n"
            "---  ------   ------ ------   --------   ----------------\r\n"
            "1    7950     8010    8040     58%        0               \r\n"
            "2    7950     8010    8010     58%        0               \r\n"
            "3    8010     8010    8010     58%        0               \r\n"
            "Fantray global interrupt source register = 0x8700\r\n"
            "Fantray global version : 0x18101008\r\n"
            "Fantray AIRDAM Status : 0x84\r\n"
            "Fantray beacon LED status: off\r\n"
            "Fantray status LED: green"
        )
        device.execute.return_value = expected_output

        result = execute_test_platform_hardware_fantray(
            device,
            "On",
            2,
        )

        self.assertEqual(result, expected_output)
        expected_commands = (
            "test platform hardware chassis fantray service-mode On switch 2"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
