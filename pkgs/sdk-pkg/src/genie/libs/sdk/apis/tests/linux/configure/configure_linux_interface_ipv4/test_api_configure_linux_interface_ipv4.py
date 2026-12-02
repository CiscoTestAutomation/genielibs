import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.linux.configure import configure_linux_interface_ipv4


class TestConfigureLinuxInterfaceIpv4(unittest.TestCase):

    def test_configures_interface(self):
        device = Mock()
        device.execute.return_value = ''
        configure_linux_interface_ipv4(
            device, 'ens224', '20.21.28.36', '255.255.255.0')
        device.execute.assert_called_once_with(
            'ifconfig ens224 20.21.28.36 netmask 255.255.255.0 up')

    def test_rejects_invalid_address_without_execution(self):
        device = Mock()
        with self.assertRaises(ValueError):
            configure_linux_interface_ipv4(
                device, 'ens224', '20.21.28.999', '255.255.255.0')
        device.execute.assert_not_called()


if __name__ == '__main__':
    unittest.main()
