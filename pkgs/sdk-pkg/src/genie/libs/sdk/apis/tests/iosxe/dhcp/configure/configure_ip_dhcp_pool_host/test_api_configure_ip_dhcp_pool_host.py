from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.dhcp.configure import (
    configure_ip_dhcp_pool_host,
)


class TestConfigureIpDhcpPoolHost(TestCase):

    def test_configure_ip_dhcp_pool_host(self):
        device = Mock()
        result = configure_ip_dhcp_pool_host(
            device,
            'test-pool',
            '100.10.10.10 255.255.255.0',
            None,
            None,
            'pi-dhcp-client',
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            [
                'ip dhcp pool test-pool',
                'host 100.10.10.10 255.255.255.0',
                'client-name pi-dhcp-client',
            ]
        )
