from unittest import TestCase
from genie.libs.sdk.apis.iosxe.snmp.configure import configure_snmp_mib_flash_cache
from unittest.mock import Mock


class TestConfigureSnmpMibFlashCache(TestCase):

    def test_configure_snmp_mib_flash_cache(self):
        self.device = Mock()
        result = configure_snmp_mib_flash_cache(self.device)
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            ('snmp mib flash cache',)
        )
