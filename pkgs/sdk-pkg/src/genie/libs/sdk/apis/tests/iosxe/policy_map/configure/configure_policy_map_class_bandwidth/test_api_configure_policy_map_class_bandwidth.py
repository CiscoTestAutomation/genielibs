import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.policy_map.configure import (
    configure_policy_map_class_bandwidth,
)


class TestConfigurePolicyMapClassBandwidth(unittest.TestCase):

    def test_configure_class_bandwidth(self):
        device = Mock()

        configure_policy_map_class_bandwidth(
            device, 'policy', 'traffic-class', 1000)

        device.configure.assert_called_once_with([
            'policy-map policy',
            'class traffic-class',
            'bandwidth 1000',
        ])


if __name__ == '__main__':
    unittest.main()
