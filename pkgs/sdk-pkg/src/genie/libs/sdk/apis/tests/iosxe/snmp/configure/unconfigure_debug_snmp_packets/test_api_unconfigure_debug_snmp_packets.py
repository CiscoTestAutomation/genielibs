from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    unconfigure_debug_snmp_packets,
)


class TestUnconfigureDebugSnmpPackets(TestCase):

    def test_unconfigure_debug_snmp_packets(self):
        device = Mock()
        result = unconfigure_debug_snmp_packets(device)

        self.assertIsNone(result)
        device.execute.assert_called_once_with('undebug snmp packets')
