from unittest import TestCase
from genie.libs.sdk.apis.iosxe.telemetry.configure import unconfigure_netconf_yang_feature_candidate_datastore
from unittest.mock import Mock


class TestUnconfigureNetconfYangFeatureCandidateDatastore(TestCase):

    def test_unconfigure_netconf_yang_feature_candidate_datastore(self):
        self.device = Mock()
        result = unconfigure_netconf_yang_feature_candidate_datastore(self.device)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            ('no netconf-yang feature candidate-datastore',)
        )
