import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_set_platform_hardware_fed_qos,
)


class TestExecuteSetPlatformHardwareFedQos(TestCase):

    def test_execute_set_platform_hardware_fed_qos(self):
        device = Mock()
        device.execute.return_value = None

        result = execute_set_platform_hardware_fed_qos(
            device,
            "active",
            "multicast",
            "Hu1/0/5",
            "switch",
            5,
            "attach",
        )

        self.assertIsNone(result)
        expected_commands = (
            "set platform hardware fed switch active qos multicast "
            "interface Hu1/0/5 oq_id 5 attach"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
