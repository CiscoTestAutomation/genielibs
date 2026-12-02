import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    platform_hardware_fed_switch_phy_debug,
)


class TestPlatformHardwareFedSwitchPhyDebug(TestCase):

    def test_platform_hardware_fed_switch_phy_debug(self):
        device = Mock()
        device.execute.return_value = None

        result = platform_hardware_fed_switch_phy_debug(
            device,
            "active",
            1,
            "MCUDebugLogs",
        )

        self.assertIsNone(result)
        expected_commands = (
            "test platform hardware fed switch active port 1 phy "
            "phy-debug Debug_Command MCUDebugLogs"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
