from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    unconfigure_stackpower_stack,
)


class TestUnconfigureStackpowerStack(TestCase):

    def test_unconfigure_stackpower_stack(self):
        device = Mock()
        result = unconfigure_stackpower_stack(
            device, 'Powerstack-Ring-1'
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            ['no stack-power stack Powerstack-Ring-1']
        )
