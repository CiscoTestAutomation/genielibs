from unittest import TestCase
from genie.libs.sdk.apis.iosxe.aaa.configure import configure_radius_group_deadtime
from unittest.mock import Mock


class TestConfigureRadiusGroupDeadtime(TestCase):

    def test_configure_radius_group_deadtime(self):
        self.device = Mock()
        result = configure_radius_group_deadtime(self.device, 'AAA_MD5_GROUP', 1)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['aaa group server radius AAA_MD5_GROUP', 'deadtime 1'],)
        )
