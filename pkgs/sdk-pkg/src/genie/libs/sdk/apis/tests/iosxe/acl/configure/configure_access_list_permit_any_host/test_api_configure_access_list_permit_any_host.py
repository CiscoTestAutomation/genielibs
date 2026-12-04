from unittest import TestCase
from unittest.mock import Mock
from unicon.core.errors import SubCommandFailure
from genie.libs.sdk.apis.iosxe.acl.configure import (
    configure_access_list_permit_any_host,
)


class TestConfigureAccessListPermitAnyHost(TestCase):

    def test_configure_access_list_permit_any_host_established(self):
        self.device = Mock()
        configure_access_list_permit_any_host(
            self.device, '101', 'tcp', host_ip='33.1.1.1', flag='established'
        )
        self.device.configure.assert_called_once_with(
            "access-list 101 permit tcp any host 33.1.1.1 established"
        )

    def test_configure_access_list_permit_any_host_eq_domain(self):
        self.device = Mock()
        configure_access_list_permit_any_host(
            self.device, '101', 'udp', host_ip='33.1.1.1',
            port_operation='eq', port='domain'
        )
        self.device.configure.assert_called_once_with(
            "access-list 101 permit udp any host 33.1.1.1 eq domain"
        )

    def test_configure_access_list_permit_any_host_icmp(self):
        self.device = Mock()
        configure_access_list_permit_any_host(
            self.device, '101', 'icmp', host_ip='33.1.1.1'
        )
        self.device.configure.assert_called_once_with(
            "access-list 101 permit icmp any host 33.1.1.1"
        )

    def test_configure_access_list_permit_any_any(self):
        self.device = Mock()
        configure_access_list_permit_any_host(self.device, '101', 'ip')
        self.device.configure.assert_called_once_with(
            "access-list 101 permit ip any any"
        )

    def test_configure_access_list_permit_any_host_operation_without_port(self):
        self.device = Mock()
        with self.assertRaises(SubCommandFailure):
            configure_access_list_permit_any_host(
                self.device, '101', 'udp', host_ip='33.1.1.1',
                port_operation='eq'
            )
        self.device.configure.assert_not_called()

    def test_configure_access_list_permit_any_host_port_without_operation(self):
        self.device = Mock()
        with self.assertRaises(SubCommandFailure):
            configure_access_list_permit_any_host(
                self.device, '101', 'udp', host_ip='33.1.1.1', port='domain'
            )
        self.device.configure.assert_not_called()
