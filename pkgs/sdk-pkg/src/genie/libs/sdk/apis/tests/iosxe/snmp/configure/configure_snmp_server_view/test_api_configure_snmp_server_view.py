from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    configure_snmp_server_view,
)


class TestConfigureSnmpServerView(TestCase):

    def test_configure_snmp_server_view(self):
        device = Mock()
        result = configure_snmp_server_view(
            device, 'readwrite', 'iso', 'excluded'
        )

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'snmp-server view readwrite iso excluded'
        )
