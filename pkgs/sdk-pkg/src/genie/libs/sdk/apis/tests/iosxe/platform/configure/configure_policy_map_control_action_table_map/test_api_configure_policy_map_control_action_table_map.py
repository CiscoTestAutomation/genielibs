from unittest import TestCase
from genie.libs.sdk.apis.iosxe.platform.configure import configure_policy_map_control_action_table_map
from unittest.mock import Mock


class TestConfigurePolicyMapControlActionTableMap(TestCase):

    def test_configure_policy_map_control_action_table_map(self):
        self.device = Mock()
        result = configure_policy_map_control_action_table_map(self.device, 'CSCwv85932_REPRO', 10, 10, 'CSCwv85932_TEST_MAP', None, None)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['policy-map type control subscriber CSCwv85932_REPRO', 'event identity-update', '10 class always', '10 map attribute-to-service table CSCwv85932_TEST_MAP'],)
        )
