from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.ipv6.configure import (
    unconfig_disable_ipv6_routing,
)


class TestUnconfigDisableIpv6Routing(TestCase):

    def test_unconfig_disable_ipv6_routing(self):
        device = Mock()
        result = unconfig_disable_ipv6_routing(device)

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'no ipv6 unicast-routing'
        )
