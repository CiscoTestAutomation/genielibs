from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    disable_ietf_standard_snmp_link_traps,
)


class TestDisableIetfStandardSnmpLinkTraps(TestCase):

    def test_disable_ietf_standard_snmp_link_traps(self):
        device = Mock()
        result = disable_ietf_standard_snmp_link_traps(device)

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'no snmp-server trap link ietf'
        )
