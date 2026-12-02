import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.fqdn.clear import (
    clear_fqdn_packet_stats,
)


class TestClearFqdnPacketStats(TestCase):

    def test_clear_fqdn_packet_stats(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_fqdn_packet_stats(
            device,
        )

        self.assertIsNone(result)
        expected_commands = "clear fqdn packet statistics"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
