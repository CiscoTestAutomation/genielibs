import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.prefix_list.configure import (
    unconfigure_ip_prefix_list_deny_permit,
)


class TestUnconfigureIpPrefixListDenyPermit(TestCase):

    def test_unconfigure_ip_prefix_list_deny_permit(self):
        device = Mock()
        device.configure.return_value = None

        result = unconfigure_ip_prefix_list_deny_permit(
            device,
            "bgp_prefix",
            "deny",
            "7.7.7.0",
            24,
            "ge",
            32,
        )

        self.assertIsNone(result)
        expected_commands = [
            "no ip prefix-list bgp_prefix deny 7.7.7.0/24 ge 32",
        ]
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
