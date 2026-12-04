from unittest import TestCase
from genie.libs.sdk.apis.iosxe.aaa.configure import unconfigure_radius_group_deadtime
from unittest.mock import Mock


class TestUnconfigureRadiusGroupDeadtime(TestCase):

    def test_unconfigure_radius_group_deadtime(self):
        self.device = Mock()
        result = unconfigure_radius_group_deadtime(self.device, 'AAA_MD5_GROUP')
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['aaa group server radius AAA_MD5_GROUP', 'no deadtime'],)
        )
