import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.platform.execute import (
    execute_clear_ipdhcp_snooping_database_statistics,
)


class TestExecuteClearIpdhcpSnoopingDatabaseStatistics(TestCase):

    def test_execute_clear_ipdhcp_snooping_database_statistics(self):
        device = Mock()
        device.execute.return_value = None

        result = execute_clear_ipdhcp_snooping_database_statistics(
            device,
        )

        self.assertIsNone(result)
        expected_commands = "clear ip dhcp  snooping database statistics"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
