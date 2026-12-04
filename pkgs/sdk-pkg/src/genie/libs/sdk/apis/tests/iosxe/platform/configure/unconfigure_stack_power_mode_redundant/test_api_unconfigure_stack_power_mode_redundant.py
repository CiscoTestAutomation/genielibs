from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    unconfigure_stack_power_mode_redundant,
)


class TestUnconfigureStackPowerModeRedundant(TestCase):

    def test_unconfigure_stack_power_mode_redundant(self):
        device = Mock()
        result = unconfigure_stack_power_mode_redundant(
            device, 'test', 'yes'
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            ['stack-power stack test', 'no mode redundant strict']
        )
