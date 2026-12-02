from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.configure import (
    unconfigure_time_range,
)


class TestUnconfigureTimeRange(TestCase):

    def test_unconfigure_time_range(self):
        device = Mock()
        result = unconfigure_time_range(device, 'test')

        self.assertIsNone(result)
        device.configure.assert_called_once_with(['no time-range test'])
