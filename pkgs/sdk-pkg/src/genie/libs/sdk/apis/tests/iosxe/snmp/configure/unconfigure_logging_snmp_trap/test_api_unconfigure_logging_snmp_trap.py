from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.snmp.configure import (
    unconfigure_logging_snmp_trap,
)


class TestUnconfigureLoggingSnmpTrap(TestCase):

    def test_unconfigure_logging_snmp_trap(self):
        device = Mock()
        result = unconfigure_logging_snmp_trap(device, 'warnings')

        self.assertIsNone(result)
        device.configure.assert_called_once_with(
            'no logging snmp-trap warnings'
        )
