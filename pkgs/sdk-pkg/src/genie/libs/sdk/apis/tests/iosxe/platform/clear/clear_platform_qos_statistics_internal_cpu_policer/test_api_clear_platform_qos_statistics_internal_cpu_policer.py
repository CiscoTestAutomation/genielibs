import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.clear import (
    clear_platform_qos_statistics_internal_cpu_policer,
)


class TestClearPlatformQosStatisticsInternalCpuPolicer(TestCase):

    def test_clear_platform_qos_statistics_internal_cpu_policer(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_platform_qos_statistics_internal_cpu_policer(
            device,
            None,
            "1",
        )

        self.assertIsNone(result)
        expected_commands = (
            "clear platform hardware fed switch 1 qos statistics "
            "internal cpu policer"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
