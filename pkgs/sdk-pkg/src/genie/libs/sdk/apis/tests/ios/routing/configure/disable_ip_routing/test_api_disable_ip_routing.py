from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.ios.routing.configure import disable_ip_routing


class TestDisableIpRouting(TestCase):

    def test_disable_ip_routing(self):
        device = Mock()
        disable_ip_routing(device)
        device.configure.assert_called_once_with(["no ip routing"])
