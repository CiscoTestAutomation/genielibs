from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    clear_ip_pim_rp_mapping,
)


class TestClearIpPimRpMapping(TestCase):

    def test_clear_ip_pim_rp_mapping(self):
        device = Mock()
        result = clear_ip_pim_rp_mapping(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('clear ip pim rp-mapping')
