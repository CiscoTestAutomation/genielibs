from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    unconfigure_snmp_server_enable_traps_power_ethernet_group,
)


class TestUnconfigureSnmpServerEnableTrapsPowerEthernetGroup(TestCase):

    def test_unconfigure_snmp_server_enable_traps_power_ethernet_group(self):
        device = Mock()
        result = unconfigure_snmp_server_enable_traps_power_ethernet_group(
            device, 'traps', 'group', 1
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            ['no snmp-server enable traps power-ethernet group 1']
        )
