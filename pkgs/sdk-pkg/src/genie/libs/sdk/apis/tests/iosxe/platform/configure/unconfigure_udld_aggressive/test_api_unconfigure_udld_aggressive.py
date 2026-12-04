from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    unconfigure_udld_aggressive,
)


class TestUnconfigureUdldAggressive(TestCase):

    def test_unconfigure_udld_aggressive(self):
        device = Mock()
        result = unconfigure_udld_aggressive(device)

        self.assertIsNone(result)
        device.configure.assert_called_once_with('no udld aggressive')
