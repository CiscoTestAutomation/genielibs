import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_ipv6_dhcp_client_pd_on_interface,
)


class TestConfigureIpv6DhcpClientPdOnInterface(TestCase):

    def test_configure_ipv6_dhcp_client_pd_on_interface(self):
        device = Mock()
        device.configure.return_value = None

        result = configure_ipv6_dhcp_client_pd_on_interface(
            device,
            "loopback1",
            "pool1",
            True,
            None,
        )

        self.assertIsNone(result)
        expected_commands = [
            "interface loopback1",
            "ipv6 dhcp client pd pool1 rapid-commit",
        ]
        device.configure.assert_called_once_with(expected_commands)


if __name__ == "__main__":
    unittest.main()
