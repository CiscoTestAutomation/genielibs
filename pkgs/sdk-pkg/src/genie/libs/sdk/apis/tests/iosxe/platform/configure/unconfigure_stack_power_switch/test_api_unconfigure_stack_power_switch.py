from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    unconfigure_stack_power_switch,
)


class TestUnconfigureStackPowerSwitch(TestCase):

    def test_unconfigure_stack_power_switch(self):
        device = Mock()
        result = unconfigure_stack_power_switch(device, '10')

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'no stack-power switch 10'
        )
