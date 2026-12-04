import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.prefix_list.configure import (
    configure_ip_prefix_list_seq,
)


class TestConfigureIpPrefixListSeq(TestCase):

    def test_configure_ip_prefix_list_seq(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_ip_prefix_list_seq(
            device,
            "bgp_prefix",
            "7.7.7.0",
            24,
            1,
            "deny",
            "ge",
            32,
        )

        self.assertIsNone(result)
        expected_commands = [
            "ip prefix-list bgp_prefix seq 1 deny 7.7.7.0/24 ge 32",
        ]
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
