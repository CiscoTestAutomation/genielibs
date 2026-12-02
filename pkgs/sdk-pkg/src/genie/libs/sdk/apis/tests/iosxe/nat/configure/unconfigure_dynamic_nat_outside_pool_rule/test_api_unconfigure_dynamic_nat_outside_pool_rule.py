from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.nat.configure import (
    unconfigure_dynamic_nat_outside_pool_rule,
)


class TestUnconfigureDynamicNatOutsidePoolRule(TestCase):

    def test_unconfigure_dynamic_nat_outside_pool_rule(self):
        device = Mock()
        unconfigure_dynamic_nat_outside_pool_rule(device, '2', 'outside-pool')
        device.configure.assert_called_once_with(
            'no ip nat outside source list 2 pool outside-pool'
        )
