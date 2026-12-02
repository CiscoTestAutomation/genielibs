import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.clear import (
    platform_software_fed_punt_cpuq_clear,
)


class TestPlatformSoftwareFedPuntCpuqClear(TestCase):

    def test_platform_software_fed_punt_cpuq_clear(self):
        device = Mock()
        device.execute.return_value = None

        result = platform_software_fed_punt_cpuq_clear(
            device,
        )

        self.assertIsNone(result)
        expected_commands = "show platform software fed active punt cpuq clear"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
