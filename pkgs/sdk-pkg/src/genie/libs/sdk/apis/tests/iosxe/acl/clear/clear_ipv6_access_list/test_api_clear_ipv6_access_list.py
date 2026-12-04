from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.acl.clear import clear_ipv6_access_list


class TestClearIpv6AccessList(TestCase):

    def test_clear_ipv6_access_list(self):
        device = Mock()

        result = clear_ipv6_access_list(device, 'URPF_V6')

        self.assertIsNone(result)
        device.execute.assert_called_once_with('clear ipv6 access-list URPF_V6')
