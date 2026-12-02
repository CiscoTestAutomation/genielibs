from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.nat.configure import unconfigure_nat_pool_by_name


class TestUnconfigureNatPoolByName(TestCase):

    def test_unconfigure_nat_pool_by_name(self):
        device = Mock()
        unconfigure_nat_pool_by_name(device, 'inside-pool')
        device.configure.assert_called_once_with('no ip nat pool inside-pool')
