import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.policy_class_map.configure import (
    configure_class_map_match_any,
)


class TestConfigureClassMapMatchAny(unittest.TestCase):

    def test_configure_class_map_match_any(self):
        device = Mock()

        configure_class_map_match_any(device, 'traffic-class')

        device.configure.assert_called_once_with([
            'class-map match-all traffic-class',
            'match any',
        ])


if __name__ == '__main__':
    unittest.main()
