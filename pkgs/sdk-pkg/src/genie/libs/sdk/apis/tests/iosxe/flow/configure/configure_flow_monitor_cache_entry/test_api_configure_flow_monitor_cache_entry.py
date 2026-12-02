from unittest import TestCase
from genie.libs.sdk.apis.iosxe.flow.configure import configure_flow_monitor_cache_entry
from unittest.mock import Mock


class TestConfigureFlowMonitorCacheEntry(TestCase):

    def test_configure_flow_monitor_cache_entry(self):
        self.device = Mock()
        result = configure_flow_monitor_cache_entry(self.device, 'test_monitor', 'test_record', '30', None, None, '30')
        self.assertEqual(
            self.device.configure.mock_calls[0].args,
            (['flow monitor test_monitor', 'cache timeout inactive 30', 'cache timeout active 30', 'record test_record'],)
        )
