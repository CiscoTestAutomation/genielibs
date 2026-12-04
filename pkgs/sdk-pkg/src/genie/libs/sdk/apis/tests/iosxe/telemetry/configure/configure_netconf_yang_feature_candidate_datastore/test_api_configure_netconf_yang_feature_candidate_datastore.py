from unittest import TestCase
from genie.libs.sdk.apis.iosxe.telemetry.configure import configure_netconf_yang_feature_candidate_datastore
from unittest.mock import Mock


class TestConfigureNetconfYangFeatureCandidateDatastore(TestCase):

    def test_configure_netconf_yang_feature_candidate_datastore(self):
        self.device = Mock()
        result = configure_netconf_yang_feature_candidate_datastore(self.device)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            ('netconf-yang feature candidate-datastore',)
        )
