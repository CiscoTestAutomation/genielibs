from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.acl.clear import (
    platform_software_fed_fnf_sw_stats_clear,
)


class TestPlatformSoftwareFedFnfSwStatsClear(TestCase):

    def test_platform_software_fed_fnf_sw_stats_clear(self):
        device = Mock()
        result = platform_software_fed_fnf_sw_stats_clear(device, '1')

        self.assertIsNone(result)
        device.execute.assert_called_once_with(
            'show platform software fed switch active fnf sw-stats-clear'
        )
