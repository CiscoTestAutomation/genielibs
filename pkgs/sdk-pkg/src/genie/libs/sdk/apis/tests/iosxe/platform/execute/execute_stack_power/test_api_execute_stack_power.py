import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_stack_power,
)


class TestExecuteStackPower(TestCase):

    def test_execute_stack_power(self):
        device = Mock()
        device.execute.return_value = None

        result = execute_stack_power(
            device,
            1,
            1,
            "enable",
        )

        self.assertIsNone(result)
        expected_commands = "stack-power switch 1 port 1 enable"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
