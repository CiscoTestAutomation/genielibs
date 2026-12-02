from unittest import TestCase
from genie.libs.sdk.apis.iosxe.interface.configure import unconfig_switchport_voice_vlan
from unittest.mock import Mock


class TestUnconfigSwitchportVoiceVlan(TestCase):

    def test_unconfig_switchport_voice_vlan(self):
        self.device = Mock()
        result = unconfig_switchport_voice_vlan(self.device, 'FiftyGigE1/1/3')
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['interface FiftyGigE1/1/3', 'no switchport voice vlan'],)
        )
