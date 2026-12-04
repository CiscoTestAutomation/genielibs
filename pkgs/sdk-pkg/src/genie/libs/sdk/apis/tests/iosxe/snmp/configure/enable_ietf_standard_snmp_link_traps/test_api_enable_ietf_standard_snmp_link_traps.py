from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    enable_ietf_standard_snmp_link_traps,
)


class TestEnableIetfStandardSnmpLinkTraps(TestCase):

    def test_enable_ietf_standard_snmp_link_traps(self):
        device = Mock()
        result = enable_ietf_standard_snmp_link_traps(device)

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'snmp-server trap link ietf'
        )
