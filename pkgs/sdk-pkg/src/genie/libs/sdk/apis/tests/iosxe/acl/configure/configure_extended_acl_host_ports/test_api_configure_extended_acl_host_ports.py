import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.acl.configure import configure_extended_acl_host_ports


class TestConfigureExtendedAclHostPorts(unittest.TestCase):

    def test_configures_exact_host_port_ace(self):
        device = Mock()
        configure_extended_acl_host_ports(
            device, 101, 'permit', 'udp', '20.21.28.36', 6000,
            '20.21.3.216', 6000)
        device.configure.assert_called_once_with([
            'access-list 101 permit udp host 20.21.28.36 eq 6000 '
            'host 20.21.3.216 eq 6000'])

    def test_configures_named_acl_in_extended_acl_mode(self):
        device = Mock()
        configure_extended_acl_host_ports(
            device, 'SIP-TRAFFIC', 'permit', 'tcp', '192.0.2.10', 5060,
            '198.51.100.20', 5060, sequence_number=25)
        device.configure.assert_called_once_with([
            'ip access-list extended SIP-TRAFFIC',
            '25 permit tcp host 192.0.2.10 eq 5060 '
            'host 198.51.100.20 eq 5060'])

    def test_rejects_invalid_ports_without_configuring(self):
        device = Mock()
        with self.assertRaises(ValueError):
            configure_extended_acl_host_ports(
                device, 101, 'permit', 'udp', '20.21.28.36', 70000,
                '20.21.3.216', 6000)
        device.configure.assert_not_called()


if __name__ == '__main__':
    unittest.main()
