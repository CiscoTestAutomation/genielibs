from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    unconfigure_stack_power_switch_power_priority,
)


class TestUnconfigureStackPowerSwitchPowerPriority(TestCase):

    def test_unconfigure_stack_power_switch_power_priority(self):
        device = Mock()
        result = unconfigure_stack_power_switch_power_priority(
            device, 1, 'high'
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            ['stack-power switch 1', 'no power-priority high']
        )
