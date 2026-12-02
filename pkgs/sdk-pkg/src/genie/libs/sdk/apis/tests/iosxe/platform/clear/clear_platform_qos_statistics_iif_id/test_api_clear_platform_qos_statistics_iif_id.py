import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.clear import (
    clear_platform_qos_statistics_iif_id,
)


class TestClearPlatformQosStatisticsIifId(TestCase):

    def test_clear_platform_qos_statistics_iif_id(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_platform_qos_statistics_iif_id(
            device,
            "active",
            16777217,
            "switch",
        )

        self.assertIsNone(result)
        expected_commands = (
            "clear platform hardware fed switch active qos statistics "
            "iif_id 16777217"
        )
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
