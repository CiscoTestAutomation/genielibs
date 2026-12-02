from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    hardware_qfp_active_statistics_drop_clear,
)


class TestHardwareQfpActiveStatisticsDropClear(TestCase):

    def test_hardware_qfp_active_statistics_drop_clear(self):
        device = Mock()
        result = hardware_qfp_active_statistics_drop_clear(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'show platform hardware qfp active statistics drop clear'
        )
