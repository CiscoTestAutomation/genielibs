from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.umbrella_odns.execute import (
    execute_test_ngdns_lookup,
)


class TestExecuteTestNgdnsLookup(TestCase):

    def test_execute_test_ngdns_lookup(self):
        device = Mock()
        device.execute.return_value = ''
        result = execute_test_ngdns_lookup(device, 'www.facebook.com')

        self.assertEqual(result, '')
        device.execute.assert_called_once_with(
            'test ngdns lookup www.facebook.com'
        )
