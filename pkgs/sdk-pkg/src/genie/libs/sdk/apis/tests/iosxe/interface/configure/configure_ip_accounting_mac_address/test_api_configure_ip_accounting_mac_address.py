import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_ip_accounting_mac_address,
)


class TestConfigureIpAccountingMacAddress(unittest.TestCase):

    def test_configure_input_accounting(self):
        device = Mock()

        configure_ip_accounting_mac_address(
            device, 'GigabitEthernet0/0/0', 'input')

        device.configure.assert_called_once_with([
            'interface GigabitEthernet0/0/0',
            'ip accounting mac-address input',
        ])

    def test_configure_output_accounting(self):
        device = Mock()

        configure_ip_accounting_mac_address(
            device, 'GigabitEthernet0/0/0', 'output')

        device.configure.assert_called_once_with([
            'interface GigabitEthernet0/0/0',
            'ip accounting mac-address output',
        ])


if __name__ == '__main__':
    unittest.main()
