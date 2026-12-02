import unittest
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.interface.configure import (
    configure_service_instance_with_second_dot1q,
)


class TestConfigureServiceInstanceWithSecondDot1q(unittest.TestCase):

    def test_configure_qinq_service_instance(self):
        device = Mock()

        configure_service_instance_with_second_dot1q(
            device,
            'TenGigabitEthernet3/1/4',
            '100',
            '100',
            '101',
            bridge_dom_num='200',
        )

        device.configure.assert_called_once_with([
            'interface TenGigabitEthernet3/1/4',
            'service instance 100 ethernet',
            'encapsulation dot1q 100 second 101',
            'bridge-domain 200',
        ])


if __name__ == '__main__':
    unittest.main()
