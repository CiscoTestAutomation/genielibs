from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    configure_snmp_server_host_trap,
)


class TestConfigureSnmpServerHostTrap(TestCase):

    def test_configure_snmp_server_host_trap(self):
        device = Mock()
        result = configure_snmp_server_host_trap(
            device, '192.168.0.10', 'entity'
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'snmp-server host 192.168.0.10 traps myComm entity'
        )
