import unittest
from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import config_ip_on_interface


class TestConfigIpOnInterface(TestCase):

    def test_config_ip_on_interface(self):
        device = Mock()
        device.state_machine.current_state = "enable"
        device.configure.return_value = ""

        result = config_ip_on_interface(
            device,
            "g1/0/1",
            None,
            None,
            None,
            None,
            None,
            None,
            False,
            False,
            "",
            None,
            None,
            False,
            "poo1",
        )

        self.assertIsNone(result)
        device.configure.assert_called_once()

        sent_commands = device.configure.call_args.args[0]
        self.assertIsInstance(sent_commands, str)
        self.assertIn("interface g1/0/1", sent_commands)
        self.assertIn("ipv6 dhcp client pd poo1", sent_commands)

    def test_config_ip_on_interface_1(self):
        self.device = Mock()
        self.device.configure.return_value = ""
        result = config_ip_on_interface(self.device,
                                        interface='GigabitEthernet1/0/13',
                                        disable_switchport=False,
                                        dhcpv4=True,
                                        dhcp_hostname='',
                                        secondary=False,
                                        client_id='GigabitEthernet1/0/13'
                                        )
        self.assertEqual(
            self.device.configure.mock_calls[0][1],
            ('interface GigabitEthernet1/0/13\nip address dhcp client-id GigabitEthernet1/0/13\n',)
        )

    def test_config_ip_on_interface_2(self):
        self.device = Mock()
        self.device.configure.return_value = ""
        result = config_ip_on_interface(self.device,
                                        interface='GigabitEthernet1/0/7',
                                        disable_switchport=False,
                                        dhcpv4=True,
                                        dhcp_hostname='dhcp-client-16',
                                        secondary=False
                                        )
        self.assertEqual(
            self.device.configure.mock_calls[0][1],
            ('interface GigabitEthernet1/0/7\nip address dhcp hostname dhcp-client-16\n',)
        )

    def test_config_ip_on_interface_3(self):
        self.device = Mock()
        self.device.configure.return_value = ""
        result = config_ip_on_interface(self.device,
                                        interface='GigabitEthernet1/0/13',
                                        disable_switchport=False,
                                        dhcpv4=True,
                                        dhcp_hostname='dhcp-client-14',
                                        secondary=False,
                                        client_id='GigabitEthernet1/0/13'
                                        )
        self.assertEqual(
            self.device.configure.mock_calls[0][1],
            ('interface GigabitEthernet1/0/13\nip address dhcp client-id GigabitEthernet1/0/13 hostname dhcp-client-14\n',)
        )

    def test_config_ip_on_interface_4(self):
        self.device = Mock()
        self.device.configure.return_value = ""
        result = config_ip_on_interface(self.device,
                                        interface='GigabitEthernet1/0/13',
                                        ipv6_address='2001:db8::1/64',
                                        disable_switchport=False,
                                        dhcpv4=False,
                                        dhcp_hostname='',
                                        secondary=False,
                                        prefix_name='poo1'
                                        )
        self.assertEqual(
            self.device.configure.mock_calls[0][1],
            ('interface GigabitEthernet1/0/13\nipv6 enable\nipv6 address 2001:db8::1/64\nipv6 dhcp client pd poo1\n',)
        )

if __name__ == "__main__":
    unittest.main()
