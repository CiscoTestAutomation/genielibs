from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    configure_snmp_server_enable_traps_power_ethernet_group,
)


class TestConfigureSnmpServerEnableTrapsPowerEthernetGroup(TestCase):

    def test_configure_snmp_server_enable_traps_power_ethernet_group(self):
        device = Mock()
        result = configure_snmp_server_enable_traps_power_ethernet_group(
            device, '1', '172.20.249.11', '2c', 'None', 'ro'
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            [
                'snmp-server enable traps power-ethernet group 1',
                'snmp-server host 172.20.249.11 2c',
                'snmp-server enable traps power-ethernet police',
                'snmp-server community None ro',
                'snmp-server manager',
            ]
        )
