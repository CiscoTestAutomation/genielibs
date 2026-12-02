from unittest import TestCase
from genie.libs.sdk.apis.iosxe.snmp.configure import unconfigure_snmp_mib_flash_cache
from unittest.mock import Mock


class TestUnconfigureSnmpMibFlashCache(TestCase):

    def test_unconfigure_snmp_mib_flash_cache(self):
        self.device = Mock()
        result = unconfigure_snmp_mib_flash_cache(self.device)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            ('no snmp mib flash cache',)
        )
