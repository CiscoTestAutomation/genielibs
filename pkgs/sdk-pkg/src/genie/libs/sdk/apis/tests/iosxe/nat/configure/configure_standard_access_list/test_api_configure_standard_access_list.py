from unittest import TestCase
from unittest.mock import Mock

from genie.libs.sdk.apis.iosxe.nat.configure import (
    configure_standard_access_list,
)


class TestConfigureStandardAccessList(TestCase):

    def test_configure_standard_access_list(self):
        device = Mock()

        configure_standard_access_list(device, '11', 'permit', 'any', None)

        device.configure.assert_called_once_with(
            ['access-list 11 permit any'])

    def test_configure_standard_access_list_without_log(self):
        device = Mock()

        configure_standard_access_list(
            device, '10', 'permit', '12.0.0.0', '0.0.0.255')

        device.configure.assert_called_once_with(
            ['access-list 10 permit 12.0.0.0 0.0.0.255'])

    def test_configure_standard_access_list_with_log(self):
        device = Mock()

        configure_standard_access_list(
            device, '10', 'permit', '12.0.0.0', '0.0.0.255',
            log_option='log')

        device.configure.assert_called_once_with(
            ['access-list 10 permit 12.0.0.0 0.0.0.255 log'])
