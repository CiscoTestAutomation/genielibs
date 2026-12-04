import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_service_instance_mac_access_group,
)


class TestConfigureServiceInstanceMacAccessGroup(unittest.TestCase):

    def test_configure_ingress_acl(self):
        device = Mock()

        configure_service_instance_mac_access_group(
            device,
            'TenGigabitEthernet3/1/4',
            '100',
            'Test',
            'in',
        )

        device.configure.assert_called_once_with([
            'interface TenGigabitEthernet3/1/4',
            'service instance 100 ethernet',
            'mac access-group Test in',
        ])


if __name__ == '__main__':
    unittest.main()
