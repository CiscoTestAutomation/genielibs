import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.prefix_list.configure import (
    configure_ip_prefix_list_description,
)


class TestConfigureIpPrefixListDescription(TestCase):

    def test_configure_ip_prefix_list_description(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_ip_prefix_list_description(
            device,
            "bgp_prefix",
            "this is bgp_prefix description",
        )

        self.assertIsNone(result)
        expected_commands = (
            "ip prefix-list bgp_prefix description this is "
            "bgp_prefix description"
        )
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
