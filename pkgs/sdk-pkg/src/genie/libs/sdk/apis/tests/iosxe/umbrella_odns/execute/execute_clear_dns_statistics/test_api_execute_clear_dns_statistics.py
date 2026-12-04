from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.umbrella_odns.execute import (
    execute_clear_dns_statistics,
)


class TestExecuteClearDnsStatistics(TestCase):

    def test_execute_clear_dns_statistics(self):
        device = Mock()
        device.execute.return_value = ''
        result = execute_clear_dns_statistics(device)

        self.assertEqual(result, '')
        device.execute.assert_called_once_with(
            'clear dns-umbrella statistics'
        )
