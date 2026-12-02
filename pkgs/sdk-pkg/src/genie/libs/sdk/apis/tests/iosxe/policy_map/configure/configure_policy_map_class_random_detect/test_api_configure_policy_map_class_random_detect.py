import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.policy_map.configure import (
    configure_policy_map_class_random_detect,
)


class TestConfigurePolicyMapClassRandomDetect(unittest.TestCase):

    def test_configure_dscp_based_random_detect(self):
        device = Mock()

        configure_policy_map_class_random_detect(
            device, 'policy', 'traffic-class', 'dscp-based')

        device.configure.assert_called_once_with([
            'policy-map policy',
            'class traffic-class',
            'random-detect dscp-based',
        ])


if __name__ == '__main__':
    unittest.main()
