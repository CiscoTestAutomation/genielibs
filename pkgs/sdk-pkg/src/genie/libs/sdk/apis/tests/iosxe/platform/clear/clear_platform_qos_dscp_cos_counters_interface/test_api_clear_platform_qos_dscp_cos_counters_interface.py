import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.clear import (
    clear_platform_qos_dscp_cos_counters_interface,
)


class TestClearPlatformQosDscpCosCountersInterface(TestCase):

    def test_clear_platform_qos_dscp_cos_counters_interface(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_platform_qos_dscp_cos_counters_interface(
            device,
            "FortyGigabitEthernet1/1/0/15",
            None,
            "1",
        )

        self.assertIsNone(result)
        expected_commands = (
            "clear platform hardware fed switch 1 qos dscp-cos counters "
            "interface FortyGigabitEthernet1/1/0/15"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
