from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    unconfigure_stackpower_stack_switch_standalone,
)


class TestUnconfigureStackpowerStackSwitchStandalone(TestCase):

    def test_unconfigure_stackpower_stack_switch_standalone(self):
        device = Mock()
        result = unconfigure_stackpower_stack_switch_standalone(
            device,
            1,
            'Powerstack-Ring-1',
            True,
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            [
                'stack-power switch 1',
                'no stack Powerstack-Ring-1',
                'standalone',
            ]
        )
