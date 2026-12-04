from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    configure_snmp_server_manager,
)


class TestConfigureSnmpServerManager(TestCase):

    def test_configure_snmp_server_manager(self):
        device = Mock()
        result = configure_snmp_server_manager(device)

        self.assertIsNone(result)
        device.configure.assert_called_once_with('snmp-server manager')
