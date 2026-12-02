import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.ipv6.clear import (
    clear_ipv6_mld_group,
)


class TestClearIpv6MldGroup(TestCase):

    def test_clear_ipv6_mld_group(self):
        device = Mock()
        device.execute.return_value = None

        result = clear_ipv6_mld_group(
            device,
        )

        self.assertIsNone(result)
        expected_commands = "clear ipv6 mld group"
        device.execute.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
